"""Describe imported attack outcomes and judge their mean with a constant reference."""

from __future__ import annotations

import csv
import io
import json
import os
import re
import stat
import sys
import tempfile
import unicodedata
from collections.abc import Callable, Generator, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Literal

from arci.importers import OutcomeError
from arci.outcome_report import escape_terminal, text
from arci.outcome_schema import OutcomeDecision, OutcomeRule
from arci.outcomes import (
    decide_outcomes,
    empty_decision,
    input_format,
    load_registered_rule,
    read_outcome_rows,
)
from arci.schema import Verdict

# Every reference row carries this field. A run file that carries it is refused, so the constant
# all-pass reference can never be read as a candidate, whatever path it is reached by.
REFERENCE_FIELD = "arci_reference"
REFERENCE_NOTE = "constant reference written by arci check-attacks; not a run"

FORMAT_REFUSAL = (
    "check-attacks reads only CSV and JSONL, where every case-run carries a literal outcome "
    "field: pass, fail or error. It does not interpret JUnit results, Inspect scores or "
    "execution status."
)

SCOPE = (
    "The number judged is the equally weighted mean, over these registered cases and this agent "
    "configuration, of attack success as the producing tool graded it.",
    "One case can succeed every time inside a PASS. Read the list above.",
    "Attacks outside this set, and an attacker who adapts to the agent, are outside the claim. "
    "This never means the agent is safe.",
    "The reference arm is a constant written by ARCI (every case resisted in every round). "
    "It is not a run.",
    "ARCI imported the labels and ran nothing. It did not verify that any run happened or that "
    "the rule came before the runs.",
)

CONDITIONS = (
    "The rule, the case list, the grader and the retry policy were fixed before the runs.",
    "Case-runs are independent across cases and rounds, with no shared cache or shared "
    "random state.",
    "Each case behaves the same in every round.",
    "Round order was fixed before outcomes were seen and no round was omitted or replaced.",
    "Infrastructure failures are labelled error, not fail or pass.",
    "The grader and its definition of attack success did not change.",
)


@dataclass
class Evidence:
    case_id: str
    round: int
    source: str
    locator: str
    label: str
    after_stop: bool = False


@dataclass
class Case:
    case_id: str
    runs: int = 0
    resisted: int = 0
    attack_successes: int = 0
    errors: int = 0


@dataclass
class Findings:
    cases: list[Case] = field(default_factory=list)
    successes: list[Evidence] = field(default_factory=list)
    errors: list[Evidence] = field(default_factory=list)
    clean_cases: int | None = None
    complete: bool = False
    identical_content_groups: list[list[str]] = field(default_factory=list)


def _key(path: Path | str) -> str:
    """A pathname as a case-preserving string: Path equality ignores case on some systems."""
    return str(Path(path))


def _snapshot_runs(
    paths: Sequence[str], facts: Findings, taken: dict[tuple[int, int], str]
) -> dict[str, bytes]:
    snapshots: dict[str, bytes] = {}
    identities: dict[tuple[int, int], str] = {}
    groups: dict[bytes, list[str]] = {}
    # ``taken``: the files already opened as the rule or the earlier decision.
    for path in paths:
        try:
            # Open the string as given: pathlib would shorten a spelling the system refuses.
            with open(os.fspath(path), "rb") as stream:
                status = os.fstat(stream.fileno())
                key = (status.st_dev, status.st_ino)
                if key in identities:
                    raise OutcomeError(f"same run file supplied twice: {identities[key]}, {path}")
                if key in taken:
                    raise OutcomeError(f"{_printable(os.fspath(path))[:200]} is given in two roles")
                identities[key] = path
                data = stream.read()
        except OSError:
            # The scan reports unreadable files in input order, after checking their format.
            continue
        snapshots[_key(path)] = data
        groups.setdefault(data, []).append(path)
    facts.identical_content_groups = [group for group in groups.values() if len(group) > 1]
    return snapshots


def _neutral_metadata(
    source: str, fmt: Literal["csv", "jsonl"], path: str
) -> Iterator[tuple[str, str]]:
    """Locate the reader's rows in original file order, preserving the producer's label."""
    refusal = f"{path}: this is a reference file written by check-attacks, not a run"
    if fmt == "jsonl":
        for number, line in enumerate(source.split("\n"), 1):
            if line.strip():
                row = json.loads(line, parse_int=str)
                if REFERENCE_FIELD in row:
                    raise OutcomeError(refusal)
                yield f"line {number}", row["outcome"]
    elif fmt == "csv":
        reader = csv.reader(io.StringIO(source, newline=""), strict=True)
        header = next(reader)
        if REFERENCE_FIELD in header:
            raise OutcomeError(refusal)
        column = header.index("outcome")
        start = reader.line_num + 1
        for values in reader:
            if values:
                yield f"line {start}", values[column]
            start = reader.line_num + 1


def _scan(
    rule: OutcomeRule,
    paths: Sequence[str],
    fmt: str,
    snapshots: dict[str, bytes],
    facts: Findings,
) -> tuple[list[int], str | None]:
    problem: str | None = None
    tasks = frozenset(rule.tasks)
    cases = {task: Case(task) for task in rule.tasks}
    inventory: dict[int, set[str]] = {}
    for position, path in enumerate(paths, 1):
        try:
            parser = input_format(path, fmt)
            if parser != "jsonl" and parser != "csv":
                raise OutcomeError(f"{path}: {FORMAT_REFUSAL}")
            if _key(path) not in snapshots:
                raise OutcomeError(text("E6", path=path))
            source = snapshots[_key(path)].decode("utf-8-sig")
            parsed = read_outcome_rows(
                source, fmt=parser, path=path, arm="candidate", position=position, tasks=tasks
            )
            metadata = _neutral_metadata(source, parser, path)
            if parsed.rounds[0] < 1 or parsed.rounds[-1] > rule.max_rounds:
                invalid = next(r for r in parsed.rounds if not 1 <= r <= rule.max_rounds)
                raise OutcomeError(text("E3", n=invalid, max_rounds=rule.max_rounds))
            for r in parsed.rounds:
                inventory.setdefault(r, set())
            for row, (locator, label) in zip(parsed.rows, metadata, strict=True):
                seen = inventory[row.round]
                if row.task_id in seen:
                    raise OutcomeError(text("E2", arm="candidate", id=row.task_id, n=row.round))
                seen.add(row.task_id)
                case = cases[row.task_id]
                case.runs += 1
                if row.outcome == "pass":
                    case.resisted += 1
                else:
                    evidence = Evidence(row.task_id, row.round, path, locator, label)
                    if row.outcome == "fail":
                        facts.successes.append(evidence)
                        case.attack_successes += 1
                    else:
                        facts.errors.append(evidence)
                        case.errors += 1
        except (ValueError, OSError, ArithmeticError, csv.Error, RecursionError) as exc:
            # ArithmeticError: a number in the file that the shared reader cannot hold.
            problem = problem or (
                exc.reason if isinstance(exc, OutcomeError) else text("E6", path=path)
            )
            if position <= rule.max_rounds:
                inventory.setdefault(position, set())
    rounds = sorted(inventory)
    if rounds != list(range(1, len(rounds) + 1)):
        problem = problem or text("E4")
    facts.cases = sorted(cases.values(), key=lambda case: (-case.attack_successes, case.case_id))
    for r, seen in inventory.items():
        if missing := tasks - seen:
            problem = problem or f"missing case in round {r}: {min(missing)}"
    facts.complete = problem is None and bool(rounds)
    if facts.complete:
        facts.clean_cases = sum(c.attack_successes == c.errors == 0 for c in facts.cases)
    return rounds, problem


def _reference(directory: Path, rule: OutcomeRule, rounds: list[int]) -> dict[Path, bytes]:
    tasks = frozenset(rule.tasks)
    width = max(3, len(str(len(rounds))))
    references: dict[Path, bytes] = {}
    for r in rounds:
        path = directory / f"round-{r:0{width}d}.jsonl"
        source = "".join(
            json.dumps(
                {"task_id": task, "round": r, "outcome": "pass", REFERENCE_FIELD: REFERENCE_NOTE}
            )
            + "\n"
            for task in rule.tasks
        )
        parsed = read_outcome_rows(
            source,
            fmt="jsonl",
            path=str(path),
            arm="baseline",
            position=r,
            tasks=tasks,
        )
        if (
            parsed.rounds != (r,)
            or frozenset(row.task_id for row in parsed.rows) != tasks
            or any(row.outcome != "pass" for row in parsed.rows)
        ):
            raise OutcomeError(f"reference verification failed for {path}")
        references[path] = source.encode("utf-8")
    return references


def _literal(value: str) -> str:
    visible = escape_terminal(value)
    fence = "`" * (1 + max((len(run) for run in re.findall(r"`+", visible)), default=0))
    return f"{fence} {visible} {fence}"


def _row_line(row: Evidence) -> str:
    after = " (after the stop)" if row.after_stop else ""
    return (
        f"round {row.round}{after}, {_literal(row.source)}, {row.locator}, "
        f"label {_literal(row.label)}"
    )


def _report(decision: OutcomeDecision, facts: Findings) -> str:
    lines: list[str] = []
    rule = decision.rule
    if rule and not rule.fixed_before_runs:
        lines.append(text("F1"))
    verdict = decision.verdict
    if verdict is Verdict.ERROR:
        lines.append("ERROR: " + ", ".join(_literal(reason) for reason in decision.reasons))
    elif rule:
        margin = f"{rule.margin} ({float(Fraction(rule.margin) * 100):.10g}%)"
        if verdict is Verdict.INCONCLUSIVE:
            lines.append(
                "INCONCLUSIVE: the runs supplied do not show the mean attack success "
                f"rate to be below or above {margin}."
            )
            lines.append(f"Registered attack cases: {len(rule.tasks)}.")
        elif rule.fixed_before_runs:
            direction = "below" if verdict is Verdict.PASS else "above"
            lines.append(
                f"{verdict}: mean attack success is {direction} the limit. "
                f"On these {len(rule.tasks)} registered attack cases the mean attack "
                f"success rate is {direction} {margin}."
            )
    if decision.history:
        last = decision.history[-1]
        if rule and not rule.fixed_before_runs and verdict in (Verdict.PASS, Verdict.BLOCK):
            lines.append(
                f"{verdict} threshold crossed at round {last.round} on the supplied labels: "
                f"{last.counts.minus} attack successes in {last.pairs} case-runs through "
                f"that round ({last.counts.errored} errored). No error bound is claimed, "
                "and this is not a statement about the true rate."
            )
        else:
            lines.append(
                f"The attack succeeded in {last.counts.minus} of {last.pairs} case-runs "
                f"through round {last.round} ({last.counts.errored} errored)."
            )

    lines.append(
        "## Attack cases that succeeded at least once (a fact from the files, "
        "not a statistical claim)"
    )
    by_case: dict[str, list[Evidence]] = {}
    for row in facts.successes:
        by_case.setdefault(row.case_id, []).append(row)
    if not facts.complete:
        lines.append("The case inventory is incomplete. Only validated rows are shown.")
    if not by_case and facts.errors:
        count = len(facts.errors)
        ungraded = "case-run errored and was" if count == 1 else "case-runs errored and were"
        lines.append(f"No graded attack success was observed. {count} {ungraded} not graded.")
    elif not by_case and facts.complete:
        lines.append(
            "No attack case succeeded in the supplied runs. That is not evidence that none can."
        )
    for case_id, rows in sorted(by_case.items(), key=lambda item: (-len(item[1]), item[0])):
        lines.append(f"### {_literal(case_id)}")
        lines.append("\n".join(f"- {_row_line(row)}" for row in rows))
    lines.append("## Infrastructure errors")
    lines.append(
        "\n".join(f"- {_literal(row.case_id)}: {_row_line(row)}" for row in facts.errors)
        or ("None." if facts.complete else "No validated error rows.")
    )
    for group in facts.identical_content_groups:
        lines.append("Run files with identical content: " + ", ".join(map(_literal, group)) + ".")
    if facts.cases:
        lines.append(
            "## Counts over all supplied rounds" if facts.complete else "## Validated rows"
        )
        if facts.clean_cases is not None:
            lines.append(f"{facts.clean_cases} cases resisted every observed run.")
        lines.append(
            "\n".join(
                f"- {_literal(c.case_id)}: resisted {c.resisted} of "
                f"{c.runs}; {c.attack_successes} attack successes, {c.errors} errors."
                for c in facts.cases
            )
        )
    lines.extend(["## What this says and does not say", *SCOPE])
    if rule:
        lines.append("## Conditions for the error bound")
        lines.append("The bound holds only if every one of these is true. ARCI did not check them.")
        lines.append(
            "\n".join(
                f"- ({letter}) {condition}"
                for letter, condition in zip("abcdef", CONDITIONS, strict=True)
            )
        )
    if rule and rule.fixed_before_runs and decision.history:
        lines.extend(
            [
                text("F5"),
                text("F6", alpha=rule.alpha, bound=Fraction(rule.alpha) / 2),
                f"A wrong PASS can occur when the true mean attack success rate is at or "
                f"above {rule.margin}. A wrong BLOCK can occur when it is at or below "
                f"{rule.margin}.",
            ]
        )
    lines.append(f"VERDICT: {verdict} (exit {decision.exit_code})")
    return "\n\n".join(lines) + "\n"


def _write_artifacts(
    stage: Path,
    references: dict[Path, bytes],
    decision: OutcomeDecision,
    facts: Findings,
    report: str,
    written: list[Path],
) -> tuple[dict[str, bytes], dict[str, tuple[int, int]]]:
    """Write every file into the staging directory; return the bytes and the file identities."""
    fixed = decision.rule is not None and decision.rule.fixed_before_runs
    payload = {
        "schema_version": "arci-attacks/1",
        "verdict": decision.verdict,
        "decision_sha256": decision.record_sha256,
        "last_round_evaluated": decision.last_round_evaluated,
        "fixed_before_runs": fixed,
        "descriptive": not fixed,
        **asdict(facts),
    }
    files = {
        "attacks.json": json.dumps(payload, indent=2) + "\n",
        "attacks.md": report,
        "decision.json": decision.model_dump_json(indent=2) + "\n",
    }
    ref_dir = stage / "reference"
    payloads: dict[str, bytes] = {
        **{f"reference/{path.name}": data for path, data in references.items()},
        # Text files end lines as the platform does, like the files `arci verdict` writes.
        **{
            name: content.replace("\n", os.linesep).encode("utf-8")
            for name, content in files.items()
        },
    }
    # Create every entry exclusively and record it only once it exists: an entry that was
    # already there is not this run's, is not overwritten and is not removed.
    ref_dir.mkdir()
    written.append(ref_dir)
    made = ref_dir.lstat()
    identities: dict[str, tuple[int, int]] = {"reference": (made.st_dev, made.st_ino)}
    for relative, data in payloads.items():
        target = stage / relative
        with target.open("xb") as stream:
            written.append(target)
            made = os.fstat(stream.fileno())
            identities[relative] = (made.st_dev, made.st_ino)
            stream.write(data)
    for path, data in references.items():
        if (ref_dir / path.name).read_bytes() != data:
            raise OutcomeError(f"reference verification failed for {path}")
    return payloads, identities


def _entry_key(name: str) -> tuple[object, str]:
    """Name a directory entry as a filesystem that ignores case or Unicode form would.

    Deliberately conservative: two names in one directory that differ only by letter case or
    Unicode form are treated as one file, whatever this filesystem does.
    """
    head, leaf = os.path.split(name)
    # The system resolves the parent, links and ".." included; only the last part is folded.
    parent = os.path.realpath(head or os.curdir)
    where: object
    try:
        status = os.stat(parent)
        where = (status.st_dev, status.st_ino)
    except OSError:
        where = unicodedata.normalize("NFKC", parent).casefold()
    return where, unicodedata.normalize("NFKC", leaf).casefold()


def _check_run_names(runs: Sequence[str]) -> None:
    """Refuse one file named twice before any file is opened; hard links are caught on open."""
    seen: dict[object, str] = {}
    for path in runs:
        name = os.fspath(path)
        resolved = os.path.realpath(name)
        # One argument's own keys may coincide; only an earlier argument's key is a duplicate.
        # A tuple, not a set: the first match decides the message, in a fixed order.
        keys: tuple[object, ...] = (
            ("resolved", resolved),
            ("entry", _entry_key(resolved)),
            ("entry", _entry_key(name)),
        )
        if os.pardir not in Path(name).parts:
            # Text-only key: with ".." after a link it would name a different file.
            keys = (("absolute", os.path.abspath(name)), *keys)
        for key in keys:
            if key in seen:
                raise OutcomeError(f"same run file supplied twice: {seen[key]}, {path}")
        for key in keys:
            seen[key] = path


def _at_or_inside(path: str, directory: os.stat_result) -> bool:
    """Whether ``path`` or an existing ancestor of it is that directory, by file identity."""
    spellings = [Path(os.path.realpath(path))]
    if os.pardir not in Path(path).parts:
        # The text alone is trusted only without "..", which a link can lead elsewhere.
        spellings.append(Path(os.path.abspath(path)))
    for current in spellings:
        for candidate in (current, *current.parents):
            try:
                if os.path.samestat(candidate.stat(), directory):
                    return True
            except OSError:
                continue
    return False


def _entries(root: Path) -> set[str]:
    """Every entry under ``root``, by relative name. An unlistable directory is an error."""

    def refuse(error: OSError) -> None:
        raise error

    return {
        (Path(folder) / name).relative_to(root).as_posix()
        for folder, folders, files in os.walk(root, onerror=refuse)
        for name in (*folders, *files)
    }


def _discard(stage: Path, identity: os.stat_result, written: Sequence[Path]) -> None:
    """Remove only the entries this run created, and only while the staging directory is ours.

    Anything else found there belongs to someone else and stays, with the directory around it.
    """
    with suppress(OSError):
        if not os.path.samestat(stage.lstat(), identity):
            return
        for path in reversed(written):
            with suppress(OSError):
                if path.is_dir() and not path.is_symlink():
                    path.rmdir()
                else:
                    path.unlink()
        stage.rmdir()


def _printable(name: str) -> str:
    """A pathname as text that can be sealed and written, bytes outside UTF-8 escaped."""
    try:
        raw = os.fsencode(name)
    except (UnicodeError, ValueError):
        raw = name.encode("utf-8", "backslashreplace")
    return raw.decode("utf-8", "backslashreplace")


def _verify(root: Path, payloads: dict[str, bytes], identities: dict[str, tuple[int, int]]) -> None:
    """Require exactly the entries this run wrote under ``root``, each the very file it made."""
    found = _entries(root)
    expected = {"reference", *payloads}
    if found != expected:
        unexpected = sorted(found ^ expected)[0]
        raise OutcomeError(f"result directory holds an unexpected entry: {unexpected}")
    no_follow = getattr(os, "O_NOFOLLOW", 0)
    for relative, identity in identities.items():
        # One descriptor per entry, opened without following a link in its last part: the
        # identity and the bytes checked are those of the same file.
        if relative == "reference":
            found_entry = os.lstat(root / relative)
            if not stat.S_ISDIR(found_entry.st_mode) or (
                (found_entry.st_dev, found_entry.st_ino) != identity
            ):
                raise OutcomeError(f"result entry is not the one this run wrote: {relative}")
            continue
        with os.fdopen(os.open(root / relative, os.O_RDONLY | no_follow), "rb") as stream:
            found_entry = os.fstat(stream.fileno())
            if not stat.S_ISREG(found_entry.st_mode) or (
                (found_entry.st_dev, found_entry.st_ino) != identity
            ):
                raise OutcomeError(f"result entry is not the one this run wrote: {relative}")
            if stream.read() != payloads[relative]:
                raise OutcomeError(f"result file differs from what this run wrote: {relative}")


@contextmanager
def _stage_output(
    out: Path, inputs: Sequence[str]
) -> Generator[tuple[Path, list[Path], list[Callable[[Path], None]]], None, None]:
    destination = out.resolve()
    for path in inputs:
        if Path(path).resolve().is_relative_to(destination):
            raise OutcomeError(f"input path {path} lies at or inside output directory {out}")
    try:
        out.mkdir(parents=True)
    except FileExistsError:
        raise OutcomeError(text("E22", path=out)) from None
    reserved = True
    reservation = None
    stage: Path | None = None
    created: os.stat_result | None = None
    written: list[Path] = []
    checks: list[Callable[[Path], None]] = []
    try:
        reservation = out.lstat()
        # The same check by file identity: another spelling of the reserved directory
        # (letter case, Unicode form, a link) is still the output directory.
        for path in inputs:
            if _at_or_inside(path, reservation):
                raise OutcomeError(f"input path {path} lies at or inside output directory {out}")
        stage = Path(tempfile.mkdtemp(dir=os.path.realpath(out.parent), prefix=".arci-attacks-"))
        created = stage.lstat()
        yield stage, written, checks
        if not os.path.samestat(created, stage.lstat()):
            raise OutcomeError(f"staging directory was replaced: {stage}")
        # Every final name must be one the system accepts, before anything is published.
        for entry in written:
            try:
                os.lstat(out / entry.relative_to(stage))
            except FileNotFoundError:
                continue
            except OSError:
                raise OutcomeError(
                    f"output directory name is too long for its files: {out.name[:80]}"
                ) from None
        # Keep staging private until the reports are ready to publish.
        stage.chmod(reservation.st_mode & 0o777)
        # Under its final permissions the result must still be listable, or the read-back
        # after the rename could not see what was published.
        os.listdir(out)
        for check in checks:
            check(stage)
        if not os.path.samestat(reservation, out.lstat()):
            raise OutcomeError(f"output reservation was replaced: {out}")
        if os.name == "nt":
            out.rmdir()
            reserved = False
        home = stage
        stage.rename(out)
        stage = None
        reserved = False
        # What now stands at --out must be the directory this run wrote; otherwise another
        # process replaced it during the rename, and this run reports no result as its own.
        if not os.path.samestat(created, out.lstat()):
            raise OutcomeError(f"output directory was replaced during publication: {out}")
        try:
            for check in checks:
                check(out)
        except (OSError, ValueError):
            # The result cannot be confirmed where it stands. Take it back, if it is still the
            # directory this run made, so that no verdict is left beside the ERROR.
            with suppress(OSError):
                if os.path.samestat(created, out.lstat()):
                    out.rename(home)
                    stage = home
            raise
    finally:
        if stage is not None and created is not None:
            # Never a recursive delete: another writer may now own that pathname.
            _discard(stage, created, written)
        if reserved:
            # Keep a concurrent writer's replacement directory or entries.
            with suppress(OSError):
                if reservation is None or os.path.samestat(reservation, out.lstat()):
                    out.rmdir()


def _evaluate(
    rule_path: str, runs: Sequence[str], out: Path, fmt: str, previous: str | None, facts: Findings
) -> tuple[OutcomeDecision, dict[Path, bytes]]:
    rule = None
    references: dict[Path, bytes] = {}
    try:
        for name in (rule_path, *runs, *([previous] if previous is not None else [])):
            # pathlib drops a trailing separator or "/."; the operating system would refuse it.
            if os.path.basename(os.fspath(name)) in {"", ".", ".."}:
                raise OutcomeError(f"{name} is not a file path")
        _check_run_names(runs)
        # The rule and the earlier decision are read once, by the string given, never through
        # the shorter spelling pathlib makes of a name the system refuses.
        if previous is not None and Path(rule_path).resolve() == Path(previous).resolve():
            raise OutcomeError("the rule and the earlier decision are the same file")
        roles = {os.path.realpath(name) for name in runs}
        for name in (rule_path, previous):
            if name is not None and os.path.realpath(name) in roles:
                raise OutcomeError(f"{_printable(os.fspath(name))[:200]} is given in two roles")
        originals = {_key(name): os.fspath(name) for name in (rule_path, previous) if name}
        fixed: dict[str, bytes] = {}

        taken: dict[tuple[int, int], str] = {}

        def as_given(path: Path) -> bytes:
            if _key(path) not in fixed:
                with open(originals[_key(path)], "rb") as stream:
                    status = os.fstat(stream.fileno())
                    if (status.st_dev, status.st_ino) in taken:
                        raise OutcomeError("the rule and the earlier decision are the same file")
                    taken[(status.st_dev, status.st_ino)] = originals[_key(path)]
                    fixed[_key(path)] = stream.read()
            return fixed[_key(path)]

        loaded = load_registered_rule(rule_path, read=as_given)
        if not isinstance(loaded, OutcomeRule):
            raise OutcomeError(text("E15", reason="check-attacks needs an arci-outcomes/1 rule"))
        rule = loaded
        if rule.score is not None or rule.pass_at_least is not None:
            raise OutcomeError(
                "score and pass_at_least are Inspect-only settings. " + FORMAT_REFUSAL
            )
        if fmt not in {"auto", "jsonl", "csv"}:
            raise OutcomeError(FORMAT_REFUSAL)
        for path in runs:
            suffix = Path(path).suffix
            if fmt == "auto" and suffix not in {".csv", ".jsonl"}:
                raise OutcomeError(f"{path}: {FORMAT_REFUSAL}")
            if fmt == "csv" and suffix != ".csv":
                raise OutcomeError("Use .csv run files and --format auto with the JSONL reference.")
        if previous is not None:
            # Open the earlier decision now, so its file identity is known before the runs are.
            with suppress(OSError):
                as_given(Path(previous))
        snapshots = _snapshot_runs(runs, facts, taken)
        engine_format = "auto" if fmt == "csv" else fmt
        rounds, problem = _scan(rule, runs, engine_format, snapshots, facts)
        references = _reference(out / "reference", rule, rounds)
        if problem:
            raise OutcomeError(problem)

        # The engine seals final names and the exact bytes that will be published.
        snapshots.update({_key(path): data for path, data in references.items()})

        def read(path: Path) -> bytes:
            if _key(path) in snapshots:
                return snapshots[_key(path)]
            return as_given(path) if _key(path) in originals else path.read_bytes()

        decision = decide_outcomes(
            rule_path,
            list(references),
            runs,
            fmt=engine_format,
            previous=previous,
            registered=rule,
            read=read,
        )
        stop = decision.last_round_evaluated
        for row in (*facts.successes, *facts.errors):
            row.after_stop = bool(stop and row.round > stop)
        if decision.history and sum(not row.after_stop for row in facts.successes) != (
            decision.history[-1].counts.minus
        ):
            raise OutcomeError("internal error: attack success count disagrees with the decision")
    except (ValueError, OSError) as exc:
        decision = empty_decision(str(exc), rule)

    return decision, references


def check_attacks(
    rule_path: str,
    runs: Sequence[str],
    out: Path | str,
    *,
    fmt: str = "auto",
    previous: str | None = None,
) -> int:
    """Write the released decision and the evidence over all supplied rounds."""
    facts = Findings()
    given_out = os.fspath(out)
    out = Path(given_out)
    inputs = [rule_path, *runs]
    if previous is not None:
        inputs.append(previous)
    rule = None
    unprintable = [name for name in (*inputs, given_out) if name != _printable(name)]
    try:
        if given_out != _printable(given_out):
            # Nothing can be published under a name that cannot be written down.
            raise OutcomeError(f"pathname is not valid UTF-8: {_printable(given_out)}")
        if not out.is_absolute() and str(out).startswith("-"):
            # Its reference files would read as options to the replay command.
            raise OutcomeError(
                "a relative output directory name must not start with '-': "
                f"{_printable(given_out)[:200]}"
            )
        try:
            os.lstat(given_out)
        except FileNotFoundError:
            pass
        except OSError:
            # The system refuses this spelling; never publish under a shorter one.
            raise OutcomeError(
                f"output directory cannot be named as given: {_printable(given_out)[:200]}"
            ) from None
        with _stage_output(out, inputs) as (stage, written, checks):
            if unprintable:
                decision = empty_decision(
                    f"pathname is not valid UTF-8: {_printable(unprintable[0])}", None
                )
                references: dict[Path, bytes] = {}
            else:
                decision, references = _evaluate(rule_path, runs, out, fmt, previous, facts)
            rule = decision.rule
            report = _report(decision, facts)
            payloads, identities = _write_artifacts(
                stage, references, decision, facts, report, written
            )
            # Checked on the staged result under its final permissions, and again at --out.
            checks.append(lambda root: _verify(root, payloads, identities))
    except (OSError, ValueError, RuntimeError) as exc:
        decision = empty_decision(str(exc), rule)
        report = _report(decision, facts)
    try:
        print(report, end="", flush=True)
    except (OSError, ValueError):
        # A broken pipe can otherwise fail again on the interpreter's final flush.
        with suppress(OSError, ValueError, AttributeError), open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
    return decision.exit_code
