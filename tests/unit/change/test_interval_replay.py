"""Record 0030: replay of an interval rule campaign at the outcomes layer."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from random import Random
from typing import Any

import pytest
import yaml

from arci.change_interval import (
    IntervalDecision,
    IntervalLook,
    IntervalRule,
    IntervalState,
    InvalidIntervalRule,
    build_rule,
    render_replay,
)
from arci.change_rule import ChangeRule, InvalidChangeRule
from arci.change_rule import from_mapping as change_from_mapping
from arci.importers import OutcomeError
from arci.outcome_schema import OutcomeRule
from arci.outcomes import (
    decide_change,
    decide_interval,
    invalid_interval_decision,
    load_registered_rule,
    outcome_rule_from_mapping,
)
from arci.schema import EXIT_CODES, Verdict

# One round: for each task the (old, new) outcomes. None leaves the row out of the file.
Cell = tuple[str | None, str | None]
Round = dict[str, Cell]

LOSS: Cell = ("pass", "fail")
TIE: Cell = ("pass", "pass")
FAIL_TIE: Cell = ("fail", "fail")
GAIN: Cell = ("fail", "pass")


def rule_for(tasks: int, rounds: int, **options: Any) -> IntervalRule:
    return build_rule("suite", [f"t{i:03d}" for i in range(tasks)], rounds, **options)


def uniform(rule: IntervalRule, cell: Cell, **changes: Cell) -> Round:
    return {task: cell for task in rule.tasks} | changes


def write(
    folder: Path, rounds: Sequence[Round], *, first: int = 1
) -> tuple[list[Path], list[Path]]:
    """One labelled CSV per arm and round, as a campaign stores its snapshots."""
    folder.mkdir(parents=True, exist_ok=True)
    paths: tuple[list[Path], list[Path]] = ([], [])
    for r, cells in enumerate(rounds, first):
        for side, name in enumerate(("baseline", "candidate")):
            path = folder / f"{name}-{r:03d}.csv"
            rows = [f"{r},{task},{cell[side]}" for task, cell in cells.items() if cell[side]]
            path.write_text("round,task_id,outcome\n" + "".join(row + "\n" for row in rows))
            paths[side].append(path)
    return paths


def replay(
    rule: IntervalRule, folder: Path, rounds: Sequence[Round], **options: Any
) -> IntervalDecision:
    baseline, candidate = write(folder, rounds)
    return decide_interval(rule, baseline, candidate, **options)


def counts_of(cells: Round) -> tuple[int, int, int, int]:
    """(losses, ties, gains, errored) of one round, written out independently of src."""
    losses = ties = gains = errored = 0
    for old, new in cells.values():
        if old in (None, "error") or new in (None, "error"):
            errored += 1
        elif old == new:
            ties += 1
        elif new == "pass":
            gains += 1
        else:
            losses += 1
    return losses, ties, gains, errored


def expected_history(rule: IntervalRule, rounds: Sequence[Round]) -> tuple[IntervalLook, ...]:
    state = IntervalState(rule)
    looks: list[IntervalLook] = []
    for cells in rounds:
        looks.append(state.advance(*counts_of(cells)))
        if looks[-1].verdict is not Verdict.INCONCLUSIVE:
            break
    return tuple(looks)


def save(path: Path, decision: IntervalDecision) -> Path:
    path.write_text(decision.model_dump_json(indent=2) + "\n")
    return path


def resealed(decision: IntervalDecision, **changes: Any) -> IntervalDecision:
    fields: dict[str, Any] = {
        name: getattr(decision, name)
        for name in IntervalDecision.model_fields
        if name != "record_sha256"
    }
    return IntervalDecision.create(**(fields | changes))


def refused(decision: IntervalDecision, rule: IntervalRule) -> bool:
    """The sealed ERROR record of a refused replay: the rule and nothing inferred."""
    assert decision.validate_seal()
    assert (decision.verdict, decision.exit_code) == (Verdict.ERROR, 3)
    assert decision.rule == rule and decision.rule_sha256 == rule.digest()
    assert decision.rounds_registered == rule.max_rounds
    assert (decision.rounds_supplied, decision.last_round_evaluated) == (0, 0)
    assert decision.history == () and decision.tasks == () and decision.inputs == ()
    assert decision.round_digests == () and decision.previous_sha256 is None
    return len(decision.reasons) == 1


# --- verdict sequences -----------------------------------------------------------


def check_record(decision: IntervalDecision, rule: IntervalRule, rounds: Sequence[Round]) -> None:
    history = expected_history(rule, rounds)
    last = history[-1]
    assert decision.validate_seal()
    assert decision.schema_version == "arci-change-decision/3"
    assert decision.history == history
    assert decision.rule == rule and decision.rule_sha256 == rule.digest()
    assert decision.rounds_registered == rule.max_rounds
    assert decision.rounds_supplied == len(rounds)
    assert decision.last_round_evaluated == last.round == len(history)
    assert decision.stopped_at_round == (0 if last.verdict is Verdict.ERROR else last.round)
    assert decision.verdict is last.verdict
    assert decision.exit_code == EXIT_CODES[last.verdict]
    assert decision.reasons == last.reasons(rule)
    assert [d.round for d in decision.round_digests] == list(range(1, len(rounds) + 1))
    assert tuple(t.task_id for t in decision.tasks) == rule.tasks
    for task in decision.tasks:
        seen = [cells[task.task_id] for cells in rounds[: last.round]]
        assert task.pairs == last.round
        assert task.baseline_successes == sum(old == "pass" for old, _ in seen)
        assert task.candidate_successes == sum(new == "pass" for _, new in seen)
        losses, ties, gains, errored = counts_of(dict(enumerate(map(tuple, seen))))  # pyright: ignore[reportArgumentType]
        c = task.counts
        assert (c.minus, c.zero, c.plus, c.errored) == (losses, ties, gains, errored)


def test_each_verdict_on_hand_made_rounds(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    assert (rule.stake_64ths, rule.max_errored_pairs) == (24, 3)
    ties, losses = uniform(rule, TIE), uniform(rule, LOSS)
    cases: list[tuple[str, list[Round], Verdict, int]] = [
        ("pass", [ties] * 5, Verdict.PASS, 4),  # the record's plan table: round 4
        ("block", [losses] * 2, Verdict.BLOCK, 1),
        ("open", [ties] * 3, Verdict.INCONCLUSIVE, 3),
        ("gains", [uniform(rule, GAIN)] * 3, Verdict.PASS, 1),
        (
            "error",
            [uniform(rule, TIE, t000=("error", "pass"), t001=("pass", "error"))] * 3,
            Verdict.ERROR,
            2,
        ),
    ]
    for name, rounds, verdict, last in cases:
        decision = replay(rule, tmp_path / name, rounds)
        check_record(decision, rule, rounds)
        assert (decision.verdict, decision.last_round_evaluated) == (verdict, last), name
        assert IntervalDecision.model_validate(json.loads(decision.model_dump_json())) == decision
        assert render_replay(decision).startswith(f"VERDICT: {verdict} (exit {decision.exit_code})")
    # The first decision stands: rounds supplied after it are digested but not evaluated.
    decision = replay(rule, tmp_path / "after", [ties] * 4 + [losses])
    assert (decision.verdict, decision.rounds_supplied, decision.stopped_at_round) == (
        Verdict.PASS,
        5,
        4,
    )
    assert len(decision.round_digests) == 5 and len(decision.history) == 4
    assert all(task.pairs == 4 for task in decision.tasks)


def test_error_is_checked_before_block_and_stops_at_zero(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    cells = uniform(rule, LOSS) | {f"t{i:03d}": ("error", "fail") for i in range(4)}
    decision = replay(rule, tmp_path, [cells])
    check_record(decision, rule, [cells])
    assert (decision.verdict, decision.exit_code, decision.stopped_at_round) == ("ERROR", 3, 0)
    assert decision.last_round_evaluated == 1
    assert decision.reasons == ("errored pairs exceed max_errored_pairs",)
    assert decision.history[0].lo >= rule.block_above_j  # BLOCK would have been reached


@pytest.mark.parametrize(("tasks", "rounds"), [(12, 12), (50, 5), (115, 4), (7, 30)])
def test_random_campaigns_equal_the_round_state(tmp_path: Path, tasks: int, rounds: int) -> None:
    rule = rule_for(tasks, rounds)
    rng = Random(tasks * 1000 + rounds)
    verdicts: set[Verdict] = set()
    for case in range(12):
        loss, error = rng.choice([0.0, 0.05, 0.2, 0.6]), rng.choice([0.0, 0.0, 0.01, 0.08])
        supplied: list[Round] = []
        for _ in range(rng.randint(1, rounds)):
            cells: Round = {}
            for task in rule.tasks:
                old = "pass" if rng.random() < 0.8 else "fail"
                new = "fail" if rng.random() < loss else old
                if rng.random() < error:
                    broken = rng.choice([None, "error"])
                    old, new = rng.choice([(broken, new), (old, broken), (broken, broken)])
                cells[task] = (old, new)
            supplied.append(cells)
        decision = replay(rule, tmp_path / str(case), supplied)
        check_record(decision, rule, supplied)
        verdicts.add(decision.verdict)
    assert len(verdicts) >= 3


# --- errored and missing results ---------------------------------------------------


def test_errored_and_missing_results_are_errored_pairs(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    kinds: dict[str, Cell] = {
        "t000": ("error", "pass"),
        "t001": ("pass", "error"),
        "t002": (None, "fail"),
        "t003": ("fail", None),
        "t004": (None, None),
        "t005": ("error", None),
    }
    for task, cell in kinds.items():
        cells = uniform(rule, TIE, **{task: cell})
        decision = replay(rule, tmp_path / task, [cells])
        look = decision.history[0]
        assert (look.errored_pairs, look.losses, look.ties, look.gains) == (1, 0, 49, 0), task
        counted = {t.task_id: t for t in decision.tasks}[task]
        assert counted.counts.errored == 1 and counted.pairs == 1
        assert counted.baseline_successes == (cell[0] == "pass")
        assert counted.candidate_successes == (cell[1] == "pass")
    # errored_pairs is cumulative over rounds, and the limit is the registered one.
    one = uniform(rule, TIE, t000=("error", "pass"))
    decision = replay(rule, tmp_path / "three", [one] * 3)
    assert [look.errored_pairs for look in decision.history] == [1, 2, 3]
    assert decision.verdict is Verdict.INCONCLUSIVE
    decision = replay(rule, tmp_path / "four", [one] * 4)
    assert [look.errored_pairs for look in decision.history] == [1, 2, 3, 4]
    assert [look.verdict for look in decision.history] == ["INCONCLUSIVE"] * 3 + ["ERROR"]


def test_an_errored_pair_only_widens_the_replayed_interval(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    clean = [uniform(rule, TIE, t001=LOSS, t002=GAIN)] * 3
    for i, cell in enumerate([("error", "pass"), ("pass", None), (None, None)]):
        dirty = [uniform(rule, TIE, t001=LOSS, t002=GAIN, t003=cell)] * 3
        a = replay(rule, tmp_path / f"clean{i}", clean).history
        b = replay(rule, tmp_path / f"dirty{i}", dirty).history
        assert len(a) == len(b) == 3
        for x, y in zip(a, b, strict=True):
            assert y.lo <= x.lo and y.hi >= x.hi and y.lo_now <= x.lo_now and y.hi_now >= x.hi_now


# --- whole rounds only, exactly as rule 2 ------------------------------------------


def v2_rule(rule: IntervalRule) -> ChangeRule:
    return change_from_mapping(
        dict(
            schema_version="arci-change/2",
            suite_id=rule.suite_id,
            tasks=list(rule.tasks),
            fixed_before_runs=True,
            max_rounds=rule.max_rounds,
            cluster="none",
            critical=[],
            floor=None,
            critical_margin="0",
        )
    )


def test_malformed_round_sets_are_refused_as_by_rule_2(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    old = v2_rule(rule)
    ties = uniform(rule, TIE)
    b, c = write(tmp_path / "ok", [ties] * 3)
    late_b, late_c = write(tmp_path / "late", [ties], first=6)
    gap_b, gap_c = write(tmp_path / "gap", [ties], first=3)
    unlabelled = tmp_path / "plain.csv"
    unlabelled.write_text("task_id,outcome\n" + "".join(f"{t},pass\n" for t in rule.tasks))
    stranger = tmp_path / "stranger.csv"
    stranger.write_text("round,task_id,outcome\n1,not-registered,pass\n")
    twice = tmp_path / "twice.csv"
    twice.write_text("round,task_id,outcome\n1,t000,pass\n1,t000,pass\n")
    bad_value = tmp_path / "value.csv"
    bad_value.write_text("round,task_id,outcome\n1,t000,maybe\n")
    cases: dict[str, tuple[list[Path], list[Path]]] = {
        "candidate lacks the last round": (b, c[:2]),
        "baseline lacks the last round": (b[:2], c),
        "a round in the middle is absent": (b[:1] + gap_b, c[:1] + gap_c),
        "round beyond max_rounds": (b + late_b, c + late_c),
        "no candidate": (b, []),
        "no inputs": ([], []),
        "absent file": ([tmp_path / "absent.csv"], c[:1]),
        "unknown extension": ([tmp_path / "x.txt"], c[:1]),
        "unregistered task": ([stranger], c[:1]),
        "duplicate row": ([twice], c[:1]),
        "unknown outcome": ([bad_value], c[:1]),
        "same round twice in one arm": ([b[0], b[0]], c[:1]),
    }
    for name, (baseline, candidate) in cases.items():
        decision = decide_interval(rule, baseline, candidate)
        assert refused(decision, rule), name
        reference = decide_change(old, baseline, candidate)
        assert reference.verdict is Verdict.ERROR and reference.last_round_evaluated == 0, name
        assert decision.reasons == reference.reasons, name
    # A round whose files hold only some of the tasks is a whole round with errored pairs,
    # for both rules.
    partial = uniform(rule, TIE, t000=(None, "pass"), t001=("pass", None))
    pb, pc = write(tmp_path / "partial", [partial])
    decision = decide_interval(rule, pb, pc)
    assert decision.history[0].errored_pairs == 2 and decision.last_round_evaluated == 1
    assert decide_change(old, pb, pc).history[0].errored_pairs == 2
    # Positional rounds (no round column) are accepted as rule 2 accepts them.
    decision = decide_interval(rule, [unlabelled, unlabelled], [unlabelled, unlabelled])
    reference = decide_change(old, [unlabelled, unlabelled], [unlabelled, unlabelled])
    assert decision.rounds_supplied == reference.rounds_supplied == 2
    assert [i.rounds for i in decision.inputs] == [i.rounds for i in reference.inputs]
    assert decision.round_digests == reference.round_digests
    assert decision.inputs == reference.inputs and decision.tasks == reference.tasks


def test_the_format_option_and_the_reader_are_passed_through(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    b, c = write(tmp_path, [uniform(rule, TIE)])
    assert refused(decide_interval(rule, b, c, fmt="jsonl"), rule)
    assert refused(decide_interval(rule, b, c, fmt="nonsense"), rule)
    opened: list[Path] = []

    def read(path: Path) -> bytes:
        opened.append(path)
        return path.read_bytes()

    first = decide_interval(rule, b, c, fmt="csv", read=read)
    assert first.verdict is Verdict.INCONCLUSIVE and opened == [*b, *c]
    previous = save(tmp_path / "decision.json", first)
    again = decide_interval(rule, b, c, previous=previous, read=read)
    assert again.previous_sha256 == first.record_sha256 and opened[-1] == previous

    def denied(path: Path) -> bytes:
        raise PermissionError(path)

    assert refused(decide_interval(rule, b, c, read=denied), rule)


# --- item 9: replay and the predecessor chain ----------------------------------------


def test_replay_is_the_same_record_apart_from_seal_and_paths(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    rounds = [uniform(rule, TIE, t001=LOSS), uniform(rule, FAIL_TIE, t002=GAIN)] * 2
    here, there = replay(rule, tmp_path / "a", rounds), replay(rule, tmp_path / "b", rounds)
    assert here.record_sha256 != there.record_sha256

    def content(decision: IntervalDecision) -> dict[str, Any]:
        raw = json.loads(decision.model_dump_json())
        del raw["record_sha256"]
        for item in raw["inputs"]:
            del item["path"]
        return raw

    assert content(here) == content(there)
    b, c = write(tmp_path / "a", rounds)
    assert decide_interval(rule, b, c) == here
    # One file for all rounds of an arm gives the same inference and the same digests.
    merged = [tmp_path / "old.csv", tmp_path / "new.csv"]
    for path, parts in zip(merged, (b, c), strict=True):
        rows = [line for part in parts for line in part.read_text().splitlines()[1:]]
        path.write_text("round,task_id,outcome\n" + "".join(row + "\n" for row in rows))
    single = decide_interval(rule, merged[:1], merged[1:])
    assert single.history == here.history and single.round_digests == here.round_digests
    assert single.tasks == here.tasks and single.reasons == here.reasons


def test_predecessor_chain_is_accepted(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    rounds = [uniform(rule, TIE, t001=LOSS), uniform(rule, TIE), uniform(rule, TIE)] * 2
    rounds = rounds[:5]
    b, c = write(tmp_path / "runs", rounds)
    previous: Path | None = None
    seals: list[str] = []
    for k in range(1, 6):
        decision = decide_interval(rule, b[:k], c[:k], previous=previous)
        assert decision.validate_seal() and decision.rounds_supplied == k
        assert decision.previous_sha256 == (seals[-1] if seals else None)
        check_record(decision, rule, rounds[:k])
        seals.append(decision.record_sha256)
        previous = save(tmp_path / f"decision-{k}.json", decision)
    final = decide_interval(rule, b, c, previous=tmp_path / "decision-5.json")
    assert final.verdict is Verdict.PASS and final.previous_sha256 == seals[-1]
    # A predecessor of the same prefix, and one several rounds back, are accepted too.
    skipped = decide_interval(rule, b, c, previous=tmp_path / "decision-2.json")
    assert skipped.previous_sha256 == seals[1] and skipped.history == final.history


def test_chain_continues_past_a_decision(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    rounds = [uniform(rule, TIE)] * 5
    b, c = write(tmp_path / "runs", rounds)
    at_four = decide_interval(rule, b[:4], c[:4])
    assert (at_four.verdict, at_four.stopped_at_round) == (Verdict.PASS, 4)
    later = decide_interval(rule, b, c, previous=save(tmp_path / "four.json", at_four))
    assert later.previous_sha256 == at_four.record_sha256
    assert (later.verdict, later.rounds_supplied, later.stopped_at_round) == (Verdict.PASS, 5, 4)


def test_changed_rule_digest_history_or_prefix_is_refused(tmp_path: Path) -> None:
    rule = rule_for(50, 5)
    rounds = [uniform(rule, TIE, t001=LOSS), uniform(rule, TIE, t002=GAIN), uniform(rule, TIE)]
    b, c = write(tmp_path / "runs", rounds)
    good = decide_interval(rule, b[:2], c[:2])
    assert good.verdict is Verdict.INCONCLUSIVE
    assert decide_interval(
        rule, b, c, previous=save(tmp_path / "good.json", good)
    ).previous_sha256 == (good.record_sha256)

    other_margin = rule_for(50, 5, pass_below="3/50")
    other_rounds = rule_for(50, 6)
    other_tasks = build_rule("suite", [*rule.tasks[:-1], "other"], 5)
    other_suite = build_rule("other", list(rule.tasks), 5)
    edited_look = good.history[1].model_copy(update={"ties": 48, "gains": 2})
    lower_limit = good.history[1].model_copy(update={"lo": good.history[1].lo + 1})
    alternative = [uniform(rule, TIE, t003=LOSS), rounds[1]]
    ab, ac = write(tmp_path / "alt", alternative)
    error_round = uniform(rule, TIE) | {f"t{i:03d}": ("error", "pass") for i in range(4)}
    eb, ec = write(tmp_path / "err", [error_round, rounds[1]])
    error = decide_interval(rule, eb[:1], ec[:1])
    assert error.verdict is Verdict.ERROR and error.last_round_evaluated == 1
    bad: dict[str, tuple[IntervalDecision | str, list[Path], list[Path]]] = {
        "rule: other margin": (resealed(good, rule=other_margin), b, c),
        "rule: other margin and its digest": (
            resealed(good, rule=other_margin, rule_sha256=other_margin.digest()),
            b,
            c,
        ),
        "rule: other planned rounds": (
            decide_interval(other_rounds, b[:2], c[:2]),
            b,
            c,
        ),
        "rule: other suite": (decide_interval(other_suite, b[:2], c[:2]), b, c),
        "rule: other tasks": (resealed(good, rule=other_tasks), b, c),
        "rule: absent": (resealed(good, rule=None, rule_sha256=None), b, c),
        "digest: other": (resealed(good, rule_sha256=other_margin.digest()), b, c),
        "digest: absent": (resealed(good, rule_sha256=None), b, c),
        "history: counts": (resealed(good, history=(good.history[0], edited_look)), b, c),
        "history: limit": (resealed(good, history=(good.history[0], lower_limit)), b, c),
        "history: shorter": (resealed(good, history=good.history[:1]), b, c),
        "history: empty": (resealed(good, history=()), b, c),
        "verdict": (resealed(good, verdict=Verdict.PASS, exit_code=0), b, c),
        "exit code": (resealed(good, exit_code=0), b, c),
        "reasons": (resealed(good, reasons=("other",)), b, c),
        "stopped round": (resealed(good, stopped_at_round=1), b, c),
        "registered rounds": (resealed(good, rounds_registered=6), b, c),
        "task counts": (resealed(good, tasks=good.tasks[:-1]), b, c),
        "round digests": (resealed(good, round_digests=good.round_digests[::-1]), b, c),
        "inputs": (resealed(good, inputs=good.inputs[:1]), b, c),
        "seal: edited field": (good.model_copy(update={"rounds_supplied": 1}), b, c),
        "seal: edited look": (
            good.model_copy(update={"history": (good.history[0], edited_look)}),
            b,
            c,
        ),
        "seal: absent": (good.model_copy(update={"record_sha256": ""}), b, c),
        "outcomes of the prefix changed": (good, ab + b[2:], ac + c[2:]),
        "predecessor is longer than the prefix": (good, b[:1], c[:1]),
        "predecessor is an ERROR": (error, eb, ec),
        "not JSON": ("{", b, c),
        "another record": (json.dumps({"schema_version": "arci-change-decision/2"}), b, c),
        "a rule 2 decision": (
            decide_change(v2_rule(rule), b[:2], c[:2]).model_dump_json(),
            b,
            c,
        ),
    }
    for i, (name, (record, baseline, candidate)) in enumerate(bad.items()):
        path = tmp_path / f"bad-{i}.json"
        if isinstance(record, str):
            path.write_text(record)
        else:
            save(path, record)
        decision = decide_interval(rule, baseline, candidate, previous=path)
        assert refused(decision, rule), name
        assert "invalid v3 predecessor" in decision.reasons[0], name
    absent = decide_interval(rule, b, c, previous=tmp_path / "absent.json")
    assert refused(absent, rule) and "invalid v3 predecessor" in absent.reasons[0]
    # The current rule changed while the predecessor kept the registered one.
    for changed in (other_margin, other_suite):
        decision = decide_interval(changed, b, c, previous=tmp_path / "good.json")
        assert refused(decision, changed) and "invalid v3 predecessor" in decision.reasons[0]


# --- rule files --------------------------------------------------------------------


def rule_file(path: Path, fields: dict[str, Any]) -> Path:
    path.write_text(yaml.safe_dump(fields, sort_keys=False))
    return path


def test_a_v3_rule_file_loads_to_the_registered_rule(tmp_path: Path) -> None:
    for i, rule in enumerate(
        [
            rule_for(50, 5),
            rule_for(500, 5, block_above="0", pass_below="0.03"),
            rule_for(20, 8, score="accuracy", pass_at_least="1/2"),
        ]
    ):
        path = rule_file(tmp_path / f"rule-{i}.yaml", rule.rule_fields())
        loaded = load_registered_rule(path)
        assert isinstance(loaded, IntervalRule) and loaded == rule
        assert loaded.digest() == rule.digest()
        reordered = dict(reversed(list(rule.rule_fields().items())))
        assert load_registered_rule(rule_file(tmp_path / "reordered.yaml", reordered)) == rule
        with_bom = tmp_path / "bom.yaml"
        with_bom.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
        assert load_registered_rule(with_bom) == rule
        data = path.read_bytes()
        assert load_registered_rule("ignored", read=lambda _, data=data: data) == rule


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"stake_64ths": 23}, "stake_64ths must be 24 for 50 tasks and 5 rounds"),
        ({"stake_64ths": 32}, "stake_64ths must be 24"),
        ({"stake_64ths": "24"}, "stake_64ths"),
        ({"max_errored_pairs": 2}, "max_errored_pairs must be 3 for 50 tasks and 5 rounds"),
        ({"max_errored_pairs": 4}, "max_errored_pairs must be 3"),
        ({"max_errored_pairs": 0}, "max_errored_pairs must be 3"),
        ({"max_rounds": 6}, "stake_64ths must be 22 for 50 tasks and 6 rounds"),
        ({"max_rounds": 4}, "stake_64ths must be 27"),
        ({"margin": "1/10"}, "unknown rule fields: margin"),
        ({"stakes": ["1/4", "1/2"]}, "unknown rule fields: stakes"),
        ({"floor": None}, "unknown rule fields: floor"),
        ({"score": None}, "score must not be null"),
        ({"pass_at_least": None}, "pass_at_least must not be null"),
        ({"alpha": "1/10"}, "alpha"),
        ({"grid": 100}, "grid"),
        ({"cluster": "round"}, "cluster"),
        ({"fixed_before_runs": False}, "fixed_before_runs"),
        ({"block_above": "1/20"}, "block_above must be below pass_below"),
        ({"pass_below": "1/300"}, "pass_below must be a whole multiple of 1/200"),
        ({"pass_below": 0.05}, "pass_below must be a rational string"),
        ({"tasks": ["a", "a"]}, "tasks"),
    ],
)
def test_a_v3_rule_file_with_other_values_is_refused(
    tmp_path: Path, change: dict[str, Any], message: str
) -> None:
    fields = rule_for(50, 5).rule_fields() | change
    path = rule_file(tmp_path / "rule.yaml", fields)
    with pytest.raises(InvalidIntervalRule) as caught:
        load_registered_rule(path)
    reason = caught.value.reason
    assert reason.startswith("the rule file is not a valid") and message in reason
    assert isinstance(caught.value, OutcomeError)
    assert not isinstance(caught.value, InvalidChangeRule)


def test_a_v3_rule_file_missing_a_field_or_malformed_is_refused(tmp_path: Path) -> None:
    fields = rule_for(50, 5).rule_fields()
    for name in fields:
        if name == "schema_version":
            continue
        rest = {k: v for k, v in fields.items() if k != name}
        with pytest.raises(InvalidIntervalRule, match=name):
            load_registered_rule(rule_file(tmp_path / "rule.yaml", rest))
    text = yaml.safe_dump(fields, sort_keys=False)
    for i, source in enumerate(
        [
            text.replace("stake_64ths: 24", "stake_64ths: 0x18"),
            text.replace("stake_64ths: 24", "stake_64ths: 24.0"),
            text.replace("grid: 200", "grid: 2_00"),
            text.replace("max_rounds: 5", "max_rounds: 99999999999"),
        ]
    ):
        assert source != text
        path = tmp_path / f"malformed-{i}.yaml"
        path.write_text(source)
        with pytest.raises(InvalidIntervalRule):
            load_registered_rule(path)
    # A file that does not parse never declared a schema: the plain refusal, as for rule 2.
    path = tmp_path / "duplicate.yaml"
    path.write_text(text + "stake_64ths: 24\n")
    with pytest.raises(OutcomeError, match="duplicate key: stake_64ths") as duplicate:
        load_registered_rule(path)
    assert type(duplicate.value) is OutcomeError


def test_a_v3_rule_file_that_fails_the_plan_check_is_refused(tmp_path: Path) -> None:
    # 20 tasks and 7 rounds: the record's table refuses it and names K = 8.
    rule = rule_for(20, 7)
    with pytest.raises(InvalidIntervalRule, match="the smallest --max-rounds that can is 8"):
        load_registered_rule(rule_file(tmp_path / "rule.yaml", rule.rule_fields()))
    assert load_registered_rule(
        rule_file(tmp_path / "ok.yaml", rule_for(20, 8).rule_fields())
    ) == rule_for(20, 8)


def test_v1_and_v2_rule_files_still_load_to_the_same_objects(tmp_path: Path) -> None:
    v1: dict[str, Any] = dict(
        schema_version="arci-outcomes/1",
        suite_id="suite",
        tasks=[f"t{i:03d}" for i in range(50)],
        fixed_before_runs=True,
    )
    loaded = load_registered_rule(rule_file(tmp_path / "v1.yaml", v1))
    assert type(loaded) is OutcomeRule and loaded == outcome_rule_from_mapping(v1)
    assert (loaded.margin, loaded.stakes) == ("1/10", ("1/4", "1/2"))
    v2 = v1 | dict(
        schema_version="arci-change/2",
        cluster="round",
        critical=["t001"],
        floor="1/10",
        critical_margin="0",
        margin="1/2",
    )
    loaded = load_registered_rule(rule_file(tmp_path / "v2.yaml", v2))
    assert type(loaded) is ChangeRule and loaded == change_from_mapping(v2)
    # Their refusals keep their classes and reasons.
    with pytest.raises(InvalidChangeRule) as v2_error:
        load_registered_rule(rule_file(tmp_path / "bad2.yaml", v2 | {"cluster": "task"}))
    assert not isinstance(v2_error.value, InvalidIntervalRule)
    assert v2_error.value.reason.endswith("invalid cluster or critical tasks")
    for bad in (v1 | {"margin": "2"}, v1 | {"schema_version": "arci-change/99"}, ["a list"]):
        with pytest.raises(OutcomeError) as v1_error:
            load_registered_rule(rule_file(tmp_path / "bad1.yaml", bad))  # pyright: ignore[reportArgumentType]
        assert type(v1_error.value) is OutcomeError
    with pytest.raises(OutcomeError) as absent:
        load_registered_rule(tmp_path / "absent.yaml")
    assert type(absent.value) is OutcomeError
    # A v3 field in a file of another schema does not select the v3 loader.
    with pytest.raises(OutcomeError) as mixed:
        load_registered_rule(rule_file(tmp_path / "mixed.yaml", v1 | {"stake_64ths": 24}))
    assert type(mixed.value) is OutcomeError and "unknown rule fields" in mixed.value.reason


def test_the_error_record_for_a_refused_v3_rule_file() -> None:
    decision = invalid_interval_decision("the reason")
    assert decision.validate_seal() and decision.schema_version == "arci-change-decision/3"
    assert (decision.verdict, decision.exit_code, decision.reasons) == ("ERROR", 3, ("the reason",))
    assert decision.rule is None and decision.rule_sha256 is None
    assert (decision.rounds_registered, decision.last_round_evaluated) == (0, 0)
    assert render_replay(decision) == "VERDICT: ERROR (exit 3)\nthe reason"
