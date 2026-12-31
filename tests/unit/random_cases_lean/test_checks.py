"""The scripts around the Lean proof must notice what they are there for. No Lean is needed."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

import pytest

from arci import case_accounts, change_random_cases
from arci.case_accounts import CAP, SCALE, UNIT, Accounts, Plan, Tickets
from bench.random_cases.lean import audit, bootstrap, compare, exact, samples
from bench.random_order.lean import bootstrap as older

FOLDER = bootstrap.ROOT
ASKED = (FOLDER / "Audit.lean").read_text()
README = (FOLDER / "README.md").read_text()
NAMES = sorted(set(re.findall(r"^#print axioms (\S+)", ASKED, re.M)))
MODULES = audit.modules_in(audit.ROOT)
DRAWN = "1d786e353525f15241d87860751a58e64228b07be4d35385ab8a4eb015935688"
REPORT = f"Project modules [{', '.join(sorted(MODULES))}]\nAudited 9 declarations\n" + "".join(
    f"'{name}' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\n" for name in NAMES
)


# --- the same Lean as the other proof ------------------------------------------------


def test_both_proofs_use_the_same_lean_and_the_same_packages() -> None:
    assert (FOLDER / "lean-toolchain").read_bytes() == (older.ROOT / "lean-toolchain").read_bytes()
    here, there = (
        json.loads((folder / "lake-manifest.json").read_text()) for folder in (FOLDER, older.ROOT)
    )
    assert here["packages"] == there["packages"]


def test_both_proofs_fetch_the_packages_with_the_same_script() -> None:
    here, there = ((folder / "bootstrap.py").read_text() for folder in (FOLDER, older.ROOT))
    assert here == there.replace("bench.random_order.lean", "bench.random_cases.lean")


def test_both_proofs_go_through_the_same_kernel_check() -> None:
    here, there = ((folder / "Recheck.lean").read_text() for folder in (FOLDER, older.ROOT))
    assert here == there.replace("`Arci", "`Cases")


# --- the report about the axioms -------------------------------------------------------


def test_a_complete_axiom_report_is_accepted() -> None:
    assert audit.check(ASKED, MODULES, REPORT) == len(NAMES)
    assert {"Cases", "Main", "Cases.Rule", "Cases.Limit"} <= MODULES


@pytest.mark.parametrize("name", sorted(audit.MAIN))
def test_a_main_theorem_cannot_leave_the_audit(name: str) -> None:
    with pytest.raises(SystemExit, match=re.escape(f"does not ask for ['{name}']")):
        audit.check(ASKED.replace(f"#print axioms {name}\n", ""), MODULES, REPORT)


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("Classical.choice", "sorryAx", "uses the unexpected axioms .'sorryAx'"),
        ("'Cases.random_cases' depends", "'Cases.other' depends", "missing or unexpected"),
        ("Project modules [", "Project modules [Cases.More, ", "not audit exactly the modules"),
        ("Audited 9", "Skipped 9", "audit of all declarations is missing"),
    ],
)
def test_a_bad_axiom_report_is_refused(old: str, new: str, reason: str) -> None:
    assert old in REPORT
    with pytest.raises(SystemExit, match=reason):
        audit.check(ASKED, MODULES, REPORT.replace(old, new, 1))


# --- the comparison ----------------------------------------------------------------------


def test_the_comparison_stops_at_the_first_wrong_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    tests = compare.page()
    right = dict(tests)

    def good(requests: Sequence[str]) -> list[str]:
        return [right[request] for request in requests]

    def bad(requests: Sequence[str]) -> list[str]:
        return [right[request].replace("running", "pass") for request in requests]

    monkeypatch.setattr(compare, "ask", good)
    assert compare.compare("page", tests, 5) == compare.compare("page", tests, 100)
    monkeypatch.setattr(compare, "ask", bad)
    with pytest.raises(SystemExit, match="Lean says 1 0 pass"):
        compare.compare("page", tests, 5)


@pytest.mark.parametrize(
    ("module", "mistake"),
    [
        *((case_accounts, m) for m in compare.PAYMENT_MISTAKES),
        *((change_random_cases, m) for m in compare.VERDICT_MISTAKES),
    ],
)
def test_each_mistake_still_has_its_place_in_arci(module: Any, mistake: tuple[str, ...]) -> None:
    # `mistakes` puts these into copies of ARCI. It must find the lines that it changes.
    _, old, new = mistake
    assert compare.changed(module, old, new).__name__ == module.__name__


def test_a_campaign_goes_to_lean_as_it_was_played() -> None:
    tally = compare.Tally()
    rng = Random(5)
    rule = compare.rule_for(rng, 2, "1/3", 4, 2, allowed=3)
    lost = {2}
    request, answer = compare.play(
        rule,
        samples.Same((1, 1)),
        lambda pair, _case: None if pair in lost else (0, 1),
        rng,
        tally,
    )
    head, *items = re.split(r" (?=[TP] )", request)
    assert head == "C 2 4 3 1 3 1 5000000 1 1 7500000 1"
    # ARCI chooses new tickets after 3 pairs, and here they are the same.
    assert [i for i, item in enumerate(items) if item == "T 1 1 1 1 1 1"] == [0, 4]
    pairs = [item for item in items if item[0] == "P"]
    # Groups of 1, 2 and 1 pairs, and then two pairs after the end, which change nothing.
    assert [p.split()[1] for p in pairs] == ["1", "0", "1", "1", "1", "1"]
    readings = [r.split() for r in answer.split(" | ")]
    assert [r[:3] for r in readings] == [
        ["1", "0", "running"],
        ["2", "1", "running"],
        ["3", "1", "running"],
        ["4", "1", "inconclusive"],
        ["4", "1", "inconclusive"],
        ["4", "1", "inconclusive"],
    ]
    assert readings[-1] == readings[-3]
    assert (tally.campaigns, tally.pairs, tally.bets) == (1, 4, 8)


def test_the_made_up_inputs_do_not_depend_on_the_python_version() -> None:
    # reference.json counts what happens with them, so every supported Python must draw the same.
    drawn = hashlib.sha256()
    for request, answer in compare.payments(Random(samples.PAYMENT_SEED), 3, compare.Tally()):
        drawn.update(f"{request}\n{answer}\n".encode("ascii"))
    for request, answer in compare.made(Random(samples.MADE_SEED), 1, compare.Tally()):
        drawn.update(f"{request}\n{answer}\n".encode("ascii"))
    assert drawn.hexdigest() == DRAWN


# --- the exact examples --------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(30))
def test_the_exact_examples_pay_like_arci(seed: int) -> None:
    rng = Random(seed)
    for side in (exact.PASS, exact.BLOCK):
        cases = rng.randrange(1, 4)
        stake = samples.stake(rng)
        margin = samples.margin(rng)
        draw, cash = (tuple(rng.randrange(1, 50) for _ in range(cases)) for _ in range(2))
        one = Plan((stake,), (1,))
        accounts = Accounts(cases, margin, (one, one))
        paid = accounts.passing if side == exact.PASS else accounts.blocking
        paid.values = [before] = [samples.balance(rng)]
        accounts.offer(Tickets(tuple(range(cases)), draw, (cash, cash)))
        case = accounts.pick(rng.randrange(sum(draw)))
        pair = rng.choice(samples.RESULTS)
        accounts.pay([pair])

        offer = exact.Offer(draw, cash)
        offers: dict[exact.Last, exact.Offer] = {None: offer}
        rule = exact.Rule("one pair", side, margin, 1, (stake,), (1,), offers.__getitem__)
        x = None if pair is None else pair[1] - pair[0]
        assert exact.balance(rule, stake, before, offer, case, x) == paid.values[0]


def test_the_largest_chance_is_found_and_is_the_one_of_its_courses() -> None:
    for number, chance in ((0, Fraction(1, 64)), (2, Fraction(17, 800))):
        rule, _, expected = exact.SMALL[number]
        found = exact.largest(rule, 2)
        assert found.chance == chance == expected == exact.chance_of_wrong(rule, found.nature)
    assert exact.SMALL[2][0].name == "uneven"


@pytest.mark.parametrize("k", [1, 7, 10**6, 10**30])
def test_no_limit_below_one_in_forty_would_hold(k: int) -> None:
    # ARCI's own accounts, with both sides, so BLOCK does not come first and take the PASS away.
    half, small, even = Plan((SCALE // 2,), (1,)), Plan((1,), (1,)), (1,) * 4
    for side in (exact.PASS, exact.BLOCK):
        draw, cash = exact.near_offer(side, k)
        comes = 0
        for case, pair in enumerate(((0, 1), (1, 0), (1, 0), (1, 0))):
            passes = side == exact.PASS
            accounts = Accounts(4, Fraction(1, 2), (half, small) if passes else (small, half))
            rows = (cash, even) if passes else (even, cash)
            accounts.offer(Tickets((0, 1, 2, 3), draw, rows))
            assert accounts.pick(sum(draw[:case])) == case
            accounts.pay([pair])
            block = accounts.blocking.reached
            comes += draw[case] * (accounts.passing.reached and not block if passes else block)
        assert Fraction(comes, sum(draw)) == Fraction(k, 40 * k + 3) == exact.near_limit(side, k)


def test_the_numbers_of_the_contract_for_stakes_that_change() -> None:
    assert (exact.S, exact.U, exact.CAP) == (SCALE, UNIT, CAP)
    exact.example()
    exact.changing_stakes()


# --- the texts -------------------------------------------------------------------------------


def test_the_texts_have_the_numbers_that_the_program_counted() -> None:
    counted = json.loads((FOLDER / "reference.json").read_text())
    groups = [counted[name] for name in ("payments", "limits", "lost", "made", "own")]
    details = (FOLDER / "COMPARISON.md").read_text()
    totals = {
        "campaigns": sum(g["campaigns"] for g in groups),
        "single payments": counted["payments"]["pairs"],
        "pairs": sum(g["pairs"] for g in groups),
        "bets": sum(g["bets"] for g in groups),
    }
    for name, number in totals.items():
        assert f"{number:,} {name}" in " ".join(README.split())
        assert f"{number:,} {name}" in " ".join(details.split())
    for name in ("own", "made"):
        for verdict, number in counted[name]["verdicts"].items():
            assert re.search(rf"\| {verdict} \|.*\b{number:,} \|", details), (name, verdict)
    both, block = (
        [counted[g]["seen"][f"group ends with 40 on both sides{end}"] for g in ("made", "limits")]
        for end in ("", " and BLOCK")
    )
    assert (
        f"at {both[0]} ends of a group in `made` and at {both[1]} in `limits`. Then the verdict is "
        f"BLOCK, unless there is an ERROR, which comes first. {sum(block)} of these {sum(both)} "
        f"ended in BLOCK and {sum(both) - sum(block)} in ERROR."
    ) in " ".join(details.split())
    for number in counted["mistakes that were noticed"].values():
        assert re.search(rf"\| {number:,} of [\d,]+ \|", details), number


def test_the_table_of_small_campaigns_has_every_one_of_them() -> None:
    # `exact.search` stops if it finds another chance than the one in SMALL.
    assert re.findall(r"^\| (?:PASS|BLOCK) \|.*$", README, re.M) == [
        f"| {'PASS' if rule.side == exact.PASS else 'BLOCK'} | {rule.name} "
        f"| {len(rule.tickets(None).draw)} | {rule.margin} | {rule.pairs} "
        f"| {chance} = {float(chance):.4f} |"
        for rule, _, chance in exact.SMALL
    ]


def test_the_texts_have_the_numbers_for_the_chance_near_the_limit() -> None:
    assert f"For `k = 1,000,000` this is {float(exact.near_limit(exact.PASS, 10**6)):.10f}" in (
        " ".join(README.split())
    )


def test_the_texts_name_only_files_that_are_there() -> None:
    for text in ("README.md", "STATEMENTS.md", "COMPARISON.md"):
        for link in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", (FOLDER / text).read_text()):
            if not link.startswith("https://"):
                assert (FOLDER / Path(link)).exists(), (text, link)
