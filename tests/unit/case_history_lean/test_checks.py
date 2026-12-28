"""The scripts around the Lean proof must notice what they are there for. No Lean is needed."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tomllib
from collections import Counter
from io import StringIO
from pathlib import Path

import pytest

from arci import change_case_history as ch
from arci.schema import Verdict
from bench.case_history.lean import audit, bootstrap, compare

ASKED = "".join(f"#print axioms {name}\n" for name in sorted(audit.MAIN))
MODULES = {"Arci", "Arci.Rule", "Main"}
REPORT = """Project modules [Arci.Rule,
 Arci,
 Main]
Audited 541 declarations from 3 project modules. Axioms [propext, Quot.sound]
'Arci.run' does not depend on any axioms
""" + "".join(
    f"'{name}' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\n"
    for name in sorted(audit.MAIN - {"Arci.run"})
)
SMALL = 10_004  # a campaign of 5 cases and 26 rounds


def test_the_pinned_versions_agree() -> None:
    toolchain = (bootstrap.ROOT / "lean-toolchain").read_text().strip()
    assert toolchain == f"leanprover/lean4:v{bootstrap.LEAN_VERSION}"
    lakefile = tomllib.loads((bootstrap.ROOT / "lakefile.toml").read_text())
    manifest = json.loads((bootstrap.ROOT / "lake-manifest.json").read_text())
    fetched = {package["name"]: package["rev"] for package in manifest["packages"]}
    assert {package["name"]: package["rev"] for package in lakefile["require"]}.items() <= (
        fetched.items()
    )


def test_a_complete_axiom_report_is_accepted() -> None:
    assert audit.check(ASKED, MODULES, REPORT) == 7


@pytest.mark.parametrize("name", sorted(audit.MAIN))
def test_a_main_theorem_cannot_leave_the_audit(name: str) -> None:
    with pytest.raises(SystemExit, match=re.escape(f"does not ask for ['{name}']")):
        audit.check(ASKED.replace(f"#print axioms {name}\n", ""), MODULES, REPORT)


def git(folder: Path, *args: str) -> str:
    names = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    command = ["git", "-C", str(folder), *names, *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def test_a_package_is_fetched_again_only_after_a_broken_download(tmp_path: Path) -> None:
    origin, copy = tmp_path / "origin", tmp_path / "copy"
    origin.mkdir()
    git(origin, "init", "-q")
    (origin / "file").write_text("text")
    git(origin, "add", "file")
    git(origin, "commit", "-q", "-m", "one")
    commit = git(origin, "rev-parse", "HEAD")

    def fetched() -> bool:
        bootstrap.checkout(copy, str(origin), commit)
        return (copy / "file").read_text() == "text"

    assert fetched() and fetched()
    # Git was killed: before it wrote anything useful, or during the download, which leaves a lock.
    shutil.rmtree(copy)
    (copy / ".git").mkdir(parents=True)
    assert fetched()
    shutil.rmtree(copy)
    git(tmp_path, "init", "-q", str(copy))
    (copy / ".git" / "shallow.lock").touch()
    assert fetched()
    # What somebody may still need stays.
    (copy / "file").write_text("changed")
    with pytest.raises(SystemExit, match="has changed files"):
        fetched()
    git(copy, "checkout", "-q", "file")
    with pytest.raises(SystemExit, match="delete it and run this again"):
        bootstrap.checkout(copy, str(origin), "0" * 40)
    shutil.rmtree(copy / ".git")
    with pytest.raises(SystemExit, match="is not a Git checkout"):
        fetched()
    git(tmp_path, "init", "-q", str(copy))
    with pytest.raises(SystemExit, match="is incomplete: delete it"):
        fetched()


def test_every_lean_file_counts_as_a_part_of_the_proof(tmp_path: Path) -> None:
    for name in ("Audit", "Recheck", "Arci", "Arci/Law", "Extra", "More/Deep/File", ".lake/x/Y"):
        path = tmp_path / f"{name}.lean"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    assert audit.modules_in(tmp_path) == {"Arci", "Arci.Law", "Extra", "More.Deep.File"}
    assert {"Arci", "Main", "Arci.Known"} <= audit.modules_in(audit.ROOT)


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("Classical.choice", "sorryAx", "uses the unexpected axioms .'sorryAx'"),
        ("'Arci.run' does not depend on any axioms\n", "", "missing or unexpected .*Arci.run"),
        (" Main]", " Main, Arci.More]", "not audit exactly the modules"),
        ("Audited 541", "Skipped 541", "audit of all declarations is missing"),
    ],
)
def test_a_bad_axiom_report_is_refused(old: str, new: str, reason: str) -> None:
    assert old in REPORT
    with pytest.raises(SystemExit, match=reason):
        audit.check(ASKED, MODULES, REPORT.replace(old, new))


def test_the_campaigns_do_not_depend_on_the_python_version() -> None:
    # reference.json counts what these campaigns do, so every supported Python must draw the same.
    drawn = hashlib.sha256()
    for index in range(0, compare.DRAWN, 199):
        drawn.update(compare.encode(*compare.campaign(index)).encode("ascii"))
    assert drawn.hexdigest() == ("783b6fc940f62962249e1688570455c900e5a5442b202ad24e858dc7a2d6cad9")


@pytest.mark.parametrize("line", compare.AT_A_LIMIT)
def test_the_written_campaigns_are_at_a_limit(line: str) -> None:
    n, margin, rows = case = compare.written_case(line)
    assert compare.encode(*case).split() == line.split()
    state = ch.CaseHistoryState(
        ch.build_rule("limit", [f"t{i}" for i in range(n)], len(rows), margin=str(margin))
    )
    a, b = margin.numerator, margin.denominator
    t = 0
    while state.verdict is Verdict.INCONCLUSIVE:
        state.advance([compare.PAIRS[x] for x in rows[t]])
        t += 1
    # The side with the verdict: G, I and b H of the contract.
    book = state.sides["pass" if state.verdict is Verdict.PASS else "block"]

    def q(z: list[int]) -> int:
        return t * sum(x * x for x in z) - sum(z) ** 2

    old, new = [x for x, _ in book.launches], [y for _, y in book.launches]
    g = q([y - x for x, y in book.launches])
    if t < len(rows) - t:
        g = max(g, q(old) + q(new))
    i = sum(k * (t - k) for k in (*book.old, *book.new))
    h = b * (sum(new) - sum(old)) + a * n * t
    first, second = 3 * g - 4 * i, h * h * (t - 3) - 10 * g * b * b
    assert (first == 0 and second < 0) or (first > 0 and second == 0)


def answers() -> list[list[str]]:
    return list(compare.play(compare.campaign(SMALL), Counter()))


def read(lines: list[list[str]]) -> None:
    text = "".join(" ".join(line) + "\n" for line in lines)
    compare.compare_one(SMALL, compare.campaign(SMALL), StringIO(), StringIO(text), Counter[str]())


def test_equal_answers_are_accepted() -> None:
    lines = answers()
    assert len(lines) == 26
    read(lines)
    with pytest.raises(AssertionError, match="got 0 fields"):
        read(lines[:-1])


@pytest.mark.parametrize("field", compare.FIELDS)
def test_one_different_field_in_one_round_is_found(field: str) -> None:
    lines = answers()
    lines[19][compare.FIELDS.index(field)] += "1"
    with pytest.raises(AssertionError, match=rf"round 20, .*\{{'{re.escape(field)}': "):
        read(lines)
