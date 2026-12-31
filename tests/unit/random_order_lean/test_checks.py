"""The scripts around the Lean proof must notice what they are there for. No Lean is needed."""

from __future__ import annotations

import hashlib
import re
from random import Random

import pytest

from bench.case_history.lean import bootstrap as older
from bench.random_order.lean import audit, bootstrap, samples

ASKED = (bootstrap.ROOT / "Audit.lean").read_text()
NAMES = sorted(set(re.findall(r"^#print axioms (\S+)", ASKED, re.M)))
MODULES = audit.modules_in(audit.ROOT)
REPORT = f"Project modules [{', '.join(sorted(MODULES))}]\nAudited 9 declarations\n" + "".join(
    f"'{name}' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\n" for name in NAMES
)


@pytest.mark.parametrize("name", ["lean-toolchain", "lake-manifest.json", "Recheck.lean"])
def test_both_proofs_use_the_same_lean_packages_and_kernel_check(name: str) -> None:
    # The unit tests of the older proof look at these files and at the script that fetches them.
    assert (bootstrap.ROOT / name).read_bytes() == (older.ROOT / name).read_bytes()


def test_both_proofs_fetch_the_packages_with_the_same_script() -> None:
    here, there = ((folder / "bootstrap.py").read_text() for folder in (bootstrap.ROOT, older.ROOT))
    assert here == there.replace("bench.case_history.lean", "bench.random_order.lean")


def test_a_complete_axiom_report_is_accepted() -> None:
    assert audit.check(ASKED, MODULES, REPORT) == len(NAMES) == 102
    assert {"Arci", "Main", "Arci.RandomOrder"} <= MODULES


@pytest.mark.parametrize("name", sorted(audit.MAIN))
def test_a_main_theorem_cannot_leave_the_audit(name: str) -> None:
    with pytest.raises(SystemExit, match=re.escape(f"does not ask for ['{name}']")):
        audit.check(ASKED.replace(f"#print axioms {name}\n", ""), MODULES, REPORT)


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("Classical.choice", "sorryAx", "uses the unexpected axioms .'sorryAx'"),
        ("'Arci.random_order' depends", "'Arci.other' depends", "missing or unexpected"),
        ("Project modules [", "Project modules [Arci.More, ", "not audit exactly the modules"),
        ("Audited 9", "Skipped 9", "audit of all declarations is missing"),
    ],
)
def test_a_bad_axiom_report_is_refused(old: str, new: str, reason: str) -> None:
    assert old in REPORT
    with pytest.raises(SystemExit, match=reason):
        audit.check(ASKED, MODULES, REPORT.replace(old, new, 1))


def test_the_bets_do_not_depend_on_the_python_version() -> None:
    # reference.json counts what these bets do, so every supported Python must draw the same.
    drawn = hashlib.sha256()
    for trial in samples.trials(Random(samples.BET_SEED), 5):
        drawn.update(repr(trial).encode("ascii"))
    assert drawn.hexdigest() == "26f154ef7424ea3c238d841fe231fea10bce72af4b68ccccfe5078d72a5bc9f4"
