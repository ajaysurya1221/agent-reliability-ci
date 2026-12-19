"""Record 0032: the experimental "rounds differ" flag of the interval rule."""

from __future__ import annotations

import ast
import json
import math
import shlex
import shutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

import pytest

from arci import change_interval, change_report, change_rounds
from arci.change_interval import (
    IntervalDecision,
    IntervalLook,
    IntervalState,
    build_rule,
    render_interval,
    render_replay,
)
from arci.change_report import IntervalReport, build_report, markdown, verified_report
from arci.change_rounds import (
    CRITICAL_99,
    MAX_DEGREES,
    MIN_DIFFERING_PER_ROUND,
    RoundCounts,
    RoundsDiffer,
    critical_value,
    flag_text,
    per_round,
    rounds_differ,
    rounds_differ_flags,
)
from arci.cli import main
from arci.schema import Verdict
from bench.rounds_differ import critical_values, limits, simulate
from tests.unit.change.test_interval_replay import GAIN, LOSS, TIE, Round, replay, rule_for, uniform
from tests.unit.change.test_interval_report import reseal

Capture = pytest.CaptureFixture[str]
SCRIPT = Path(__file__).with_name("rounds_fake.py").resolve()

# The swing campaign of rounds_fake.py: 50 tasks, six losses in odd rounds and six gains in
# even rounds, eight rounds. By hand: N = 400, L = G = 24, so L - G = 0 and every round has
# (D N)^2 / n = (6 * 400)^2 / 50 = 115200. Q = 8 * 115200 / (400 * 48) = 48, on 7 degrees.
SWING: list[RoundCounts] = [(6, 44, 0), (0, 44, 6)] * 4
STEADY: list[RoundCounts] = [(6, 38, 6)] * 8
SWING_FLAG = (
    "Rounds differ: the loss changed from round to round by more than independent tasks "
    "would give (statistic 48.00 on 7 degrees of freedom; chance alone passes 18.47 one time "
    "in 100). If whole runs shift together, the campaign's error bound does not apply."
)
# The swing-error campaign: three pairs of round 3 are errored, so that round counts 47
# pairs. N = 397, L = G = 24, and Q = (7 * 2382^2 / 50 + 2382^2 / 47) / (397 * 48), which is
# 451389 / 9400 = 48.0201... If the errored pairs were counted as ties, Q would be 48.
SWING_ERROR_STATISTIC = Fraction(451389, 9400)
SWING_ERROR_FLAG = SWING_FLAG.replace("statistic 48.00 on", "statistic 48.02 on")


# --- the statistic -----------------------------------------------------------------


def test_hand_computed_cases() -> None:
    result = rounds_differ(SWING)
    assert result == RoundsDiffer(Fraction(48), 7, Fraction(18475307, 1000000), True)
    assert result is not None and flag_text(result) == SWING_FLAG

    # Four rounds of ten pairs. N = 40, L = 8, G = 4, L - G = 4. D = 2, 0, -1, 3, so
    # D N - n (L - G) = 40, -40, -80, 80 and the numerator is (1600 + 1600 + 6400 + 6400) / 10
    # = 1600. The denominator is 40 * 12 - 16 = 464. Q = 1600 / 464 = 100 / 29.
    result = rounds_differ([(3, 6, 1), (1, 8, 1), (0, 9, 1), (4, 5, 1)])
    assert result == RoundsDiffer(Fraction(100, 29), 3, Fraction(11344867, 1000000), False)

    # Rounds of 3, 5, 4 and 8 pairs. N = 20, L = G = 3. D = 2, -1, 0, -1. The numerator is
    # 40^2 / 3 + 20^2 / 5 + 0 + 20^2 / 8 = 1990 / 3 and the denominator 20 * 6 = 120.
    result = rounds_differ([(2, 1, 0), (0, 4, 1), (1, 2, 1), (0, 7, 1)])
    assert result is not None
    assert (result.statistic, result.degrees, result.fired) == (Fraction(199, 36), 3, False)

    assert rounds_differ(STEADY) == RoundsDiffer(Fraction(0), 7, critical_value(7), False)


def float_reference(rounds: Sequence[RoundCounts]) -> float:
    """The textbook form: sum of n (mean of the round - overall mean)^2 over the variance."""
    kept = [(lost + tied + won, lost - won, lost + won) for lost, tied, won in rounds]
    kept = [entry for entry in kept if entry[0]]
    pairs = sum(n for n, _, _ in kept)
    mean = sum(d for _, d, _ in kept) / pairs
    variance = sum(v for _, _, v in kept) / pairs - mean * mean
    return sum(n * (d / n - mean) ** 2 for n, d, _ in kept) / variance


def test_statistic_agrees_with_a_float_reference_on_random_rounds() -> None:
    rng = Random(3201)
    checked = 0
    for _ in range(400):
        rounds: list[RoundCounts] = []
        for _ in range(rng.randrange(4, 13)):
            pairs = rng.randrange(0, 60)
            losses = rng.randrange(0, pairs + 1)
            gains = rng.randrange(0, pairs - losses + 1)
            rounds.append((losses, pairs - losses - gains, gains))
        result = rounds_differ(rounds, min_differing_per_round=0)
        if result is None:
            continue
        checked += 1
        assert result.degrees == sum(1 for r in rounds if sum(r)) - 1
        assert float(result.statistic) == pytest.approx(float_reference(rounds), rel=1e-9)
        assert result.fired == (result.statistic >= critical_value(result.degrees))
    assert checked > 300


def test_tasks_that_never_vary_make_the_statistic_smaller() -> None:
    # The record says the check errs toward silence when task rates differ. Add to every
    # swing round five tasks that always lose, five that always gain and thirty that always
    # tie. They add nothing to the spread between rounds, but they add to the denominator:
    # N = 720, L = G = 64, numerator 8 * (6 * 720)^2 / 90, denominator 720 * 128. Q = 18.
    fixed: list[RoundCounts] = [(lost + 5, tied + 30, won + 5) for lost, tied, won in SWING]
    mixed, alike = rounds_differ(fixed), rounds_differ(SWING)
    assert mixed is not None and alike is not None
    assert mixed.statistic == 18 < alike.statistic == 48
    assert alike.fired and not mixed.fired


# --- when it is not evaluated ------------------------------------------------------


def test_fewer_than_four_rounds_are_not_evaluated() -> None:
    assert rounds_differ([]) is None
    assert rounds_differ(SWING[:3]) is None
    assert rounds_differ(SWING[:4]) is not None


def test_rounds_without_a_counted_pair_are_left_out() -> None:
    with_empty = [SWING[0], (0, 0, 0), *SWING[1:], (0, 0, 0)]
    assert rounds_differ(with_empty) == rounds_differ(SWING)
    assert rounds_differ([*SWING[:3], (0, 0, 0)]) is None  # three rounds kept


def test_a_zero_denominator_is_not_evaluated() -> None:
    assert rounds_differ([(0, 50, 0)] * 5, min_differing_per_round=0) is None  # no differing pair
    assert rounds_differ([(50, 0, 0)] * 5) is None  # every pair a loss
    assert rounds_differ([(0, 0, 50)] * 5) is None  # every pair a gain
    assert rounds_differ([(50, 0, 0)] * 4 + [(49, 1, 0)]) is not None


def test_too_few_differing_pairs_are_not_evaluated() -> None:
    assert MIN_DIFFERING_PER_ROUND == 1
    sparse: list[RoundCounts] = [(1, 49, 0), (0, 50, 0), (0, 49, 1), (1, 49, 0), (0, 50, 0)]
    assert rounds_differ(sparse) is None  # 3 differing pairs, 5 rounds
    assert rounds_differ(sparse, min_differing_per_round=0) is not None
    enough = [*sparse[:4], (1, 48, 1)]  # 5 differing pairs, 5 rounds
    assert rounds_differ(enough) is not None
    assert rounds_differ(enough, min_differing_per_round=2) is None
    # Empty rounds do not count toward the rounds the condition is measured against.
    assert rounds_differ([*enough, (0, 0, 0)]) is not None


def test_the_table_ends_at_199_degrees_and_the_rule_can_go_further() -> None:
    rounds: list[RoundCounts] = [(2, 0, 0), (0, 0, 2)] * 100
    result = rounds_differ(rounds)
    assert result is not None and result.degrees == MAX_DEGREES == 199
    assert rounds_differ([*rounds, (1, 0, 1)]) is None  # 201 rounds: beyond the table
    # The interval rule accepts more planned rounds than the table covers.
    assert build_rule("suite", ["a", "b"], 5000).max_rounds == 5000
    for degrees in (0, 200, True):
        with pytest.raises(ValueError):
            critical_value(degrees)


@pytest.mark.parametrize(
    "rounds",
    [[(1, 2)], [(1, 2, -1)], [(1, 2, 3.0)], [(True, 2, 3)], [("1", 2, 3)]],
)
def test_malformed_counts_are_refused(rounds: Any) -> None:
    with pytest.raises(ValueError):
        rounds_differ(rounds)
    with pytest.raises(ValueError):
        rounds_differ(SWING, min_differing_per_round=-1)


# --- the table ---------------------------------------------------------------------


def _prefactor(a: float, x: float) -> float:
    return math.exp(a * math.log(x) - x - math.lgamma(a))


def lower_gamma_series(a: float, x: float) -> float:
    """Regularized lower incomplete gamma P(a, x) by its power series."""
    term = total = 1.0 / a
    n = 0
    while term > total * 1e-17:
        n += 1
        term *= x / (a + n)
        total += term
    return total * _prefactor(a, x)


def upper_gamma_fraction(a: float, x: float) -> float:
    """Regularized upper incomplete gamma Q(a, x) by its continued fraction (Lentz)."""
    tiny = 1e-300
    b = x + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / b
    h = d
    for i in range(1, 100_000):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            return h * _prefactor(a, x)
    raise ArithmeticError("the continued fraction did not converge")


def chi_square_cdf(degrees: int, x: float) -> float:
    return 1.0 - upper_gamma_fraction(degrees / 2, x / 2)


def chi_square_density(degrees: int, x: float) -> float:
    a = degrees / 2
    return 0.5 * math.exp((a - 1) * math.log(x / 2) - x / 2 - math.lgamma(a))


def test_every_table_entry_is_the_99th_percentile_to_six_decimals() -> None:
    assert len(CRITICAL_99) == MAX_DEGREES == 199
    half_step = 5e-7
    worst = 0.0
    for degrees, entry in enumerate(CRITICAL_99, 1):
        whole, _, decimals = entry.partition(".")
        assert whole.isdigit() and decimals.isdigit() and len(decimals) == 6
        assert critical_value(degrees) == Fraction(int(whole + decimals), 10**6)
        value = float(entry)
        chance = chi_square_cdf(degrees, value)
        # Two independent sums of the same function agree.
        assert lower_gamma_series(degrees / 2, value / 2) == pytest.approx(chance, abs=1e-12)
        # The entry is the nearest six-decimal number to the percentile...
        assert (
            chi_square_cdf(degrees, value - half_step)
            < 0.99
            < chi_square_cdf(degrees, value + half_step)
        )
        # ...so its chance differs from 0.99 by no more than half a step allows.
        assert abs(chance - 0.99) <= chi_square_density(degrees, value) * half_step + 1e-12
        worst = max(worst, abs(chance - 0.99))
    # Six decimals cannot do better than about 3e-9 at one degree of freedom. So the chance
    # at an entry is within 1e-9 of 0.99 for most entries and not for all: see the next test.
    assert 1e-9 < worst < 3e-9
    assert all(critical_value(d) < critical_value(d + 1) for d in range(1, MAX_DEGREES))
    # Textbook values.
    assert CRITICAL_99[:4] == ("6.634897", "9.210340", "11.344867", "13.276704")


def test_the_generator_reproduces_the_table(capsys: Capture) -> None:
    assert critical_values.table() == CRITICAL_99
    assert critical_values.main(["--check"]) == 0
    assert capsys.readouterr().out == "table matches the source\n"


def test_which_entries_are_further_than_one_part_in_a_billion() -> None:
    # The registered criterion is "the nearest six-decimal number". A chance within 1e-9 of
    # 0.99 is not reachable with six decimals for eleven entries; the record lists them.
    with localcontext() as context:
        context.prec = critical_values.DIGITS
        pi = Decimal(str(math.pi))  # only the odd degrees use it; 1e-16 is enough here
        far = [
            degrees
            for degrees, entry in enumerate(CRITICAL_99, 1)
            if abs(critical_values.cdf(degrees, Decimal(entry), pi) - Decimal("0.99"))
            > Decimal("1e-9")
        ]
    assert far == [1, 2, 3, 5, 9, 11, 13, 17, 22, 29, 36]


# --- exact comparison --------------------------------------------------------------


def test_equal_to_the_critical_value_fires_and_just_below_does_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Four swing rounds give Q = 24 exactly, on 3 degrees. Put the critical value there.
    rounds = SWING[:4]

    def with_entry(entry: str) -> RoundsDiffer:
        table = (*CRITICAL_99[:2], entry, *CRITICAL_99[3:])
        monkeypatch.setattr(change_rounds, "CRITICAL_99", table)
        result = rounds_differ(rounds)
        assert result is not None and result.statistic == 24 and result.degrees == 3
        return result

    assert with_entry("24.000000").fired
    assert not with_entry("24.000001").fired
    assert with_entry("23.999999").fired
    assert rounds_differ_flags(_looks(rounds)) == [
        "Rounds differ: the loss changed from round to round by more than independent tasks "
        "would give (statistic 24.00 on 3 degrees of freedom; chance alone passes 23.99 one "
        "time in 100). If whole runs shift together, the campaign's error bound does not apply."
    ]


def test_a_difference_too_small_for_floats_still_decides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Rounds of 10^20 pairs give Q = 24 + 4.5e-40 on 3 degrees. Put the critical value just
    # below Q and just above it. As floats Q and both values are 24.0, so a comparison that
    # turned either side into a float would fire in both cases or in neither.
    pairs = 10**20
    rounds = [(6, pairs - 6, 0), (0, pairs - 6, 6), (6, pairs - 6, 0), (0, pairs - 5, 6)]

    def with_entry(entry: str) -> RoundsDiffer:
        table = (*CRITICAL_99[:2], entry, *CRITICAL_99[3:])
        monkeypatch.setattr(change_rounds, "CRITICAL_99", table)
        result = rounds_differ(rounds)
        assert result is not None and result.degrees == 3
        assert result.critical == Fraction(entry) and float(result.critical) == 24.0
        return result

    just_below, just_above = "24." + "0" * 40 + "1", "24." + "0" * 38 + "1"
    low, high = with_entry(just_below), with_entry(just_above)
    assert low.statistic == high.statistic and float(low.statistic) == 24.0
    assert Fraction(just_below) < low.statistic < Fraction(just_above)
    assert low.fired and not high.fired
    # The module compares fractions: no float literal, no float(), no math or decimal.
    tree = ast.parse(Path(change_rounds.__file__).read_text())
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float))
        assert not (isinstance(node, ast.Name) and node.id == "float")
        assert not isinstance(node, ast.Import)
        if isinstance(node, ast.ImportFrom):
            assert node.module in (
                "__future__",
                "collections.abc",
                "dataclasses",
                "fractions",
                "typing",
            )
    result = rounds_differ(SWING)
    assert result is not None
    assert type(result.statistic) is Fraction and type(result.critical) is Fraction


def test_the_printed_numbers_are_cut_not_rounded() -> None:
    text = flag_text(RoundsDiffer(Fraction(18429999, 10**6), 4, critical_value(4), True))
    assert "(statistic 18.42 on 4 degrees of freedom; chance alone passes 13.27 one" in text
    assert "statistic 0.09 on" in flag_text(RoundsDiffer(Fraction(99, 1000), 4, Fraction(5), True))
    assert "statistic 7.00 on" in flag_text(RoundsDiffer(Fraction(7), 4, Fraction(5), True))


# --- from totals to rounds ---------------------------------------------------------


def _look(
    number: int, losses: int, ties: int, gains: int, errored: int = 0, **limits: int
) -> IntervalLook:
    values = {"lo_now": -200, "hi_now": 200, "lo": -200, "hi": 200} | limits
    return IntervalLook(
        round=number,
        errored_pairs=errored,
        losses=losses,
        ties=ties,
        gains=gains,
        verdict=Verdict.INCONCLUSIVE,
        **values,
    )


def _looks(rounds: Sequence[RoundCounts]) -> list[IntervalLook]:
    looks: list[IntervalLook] = []
    losses = ties = gains = 0
    for number, (lost, tied, won) in enumerate(rounds, 1):
        losses, ties, gains = losses + lost, ties + tied, gains + won
        looks.append(_look(number, losses, ties, gains))
    return looks


def test_per_round_counts_come_from_differences_of_the_totals() -> None:
    assert per_round([]) == []
    assert per_round(_looks(SWING)) == SWING
    assert rounds_differ_flags(_looks(SWING)) == [SWING_FLAG]
    assert rounds_differ_flags(_looks(STEADY)) == []
    assert rounds_differ_flags(_looks(SWING[:3])) == []


def test_errored_pairs_are_not_counted() -> None:
    # The kernel's own looks: 50 tasks, eight rounds, errored pairs in rounds 3 and 7.
    state = IntervalState(rule_for(50, 8))
    rounds = [(6, 44, 0, 0), (0, 44, 6, 0), (6, 43, 0, 1), (0, 44, 6, 0)] * 2
    looks = [state.advance(*counts) for counts in rounds]
    assert [look.errored_pairs for look in looks] == [0, 0, 1, 1, 1, 1, 2, 2]
    alone = per_round(looks)
    assert alone is not None and alone == [counts[:3] for counts in rounds]
    # By hand: rounds 3 and 7 have 49 pairs. N = 398, L = G = 24.
    # Numerator 6 * (6 * 398)^2 / 50 + 2 * (6 * 398)^2 / 49, denominator 398 * 48.
    expected = (6 * Fraction(2388**2, 50) + 2 * Fraction(2388**2, 49)) / (398 * 48)
    result = rounds_differ(alone)
    assert result is not None and result.statistic == expected == Fraction(117609, 2450)
    assert rounds_differ_flags(looks) == [SWING_FLAG]  # 48.0036... is cut to 48.00
    # Counted as ties, the two errored pairs would give 48 exactly: a different statistic.
    as_ties = [k.model_copy(update={"ties": k.ties + k.errored_pairs}) for k in looks]
    counted = rounds_differ(per_round(as_ties) or [])
    assert counted is not None and counted.statistic == 48 != expected


def test_a_round_with_every_pair_errored_is_left_out() -> None:
    # Totals that do not move between two looks: a round with no counted pair.
    looks = _looks(SWING)
    stalled = [*looks[:2], _look(3, 6, 88, 6, errored=50)]
    for look in looks[2:]:
        stalled.append(look.model_copy(update={"round": look.round + 1, "errored_pairs": 50}))
    assert per_round(stalled) == [*SWING[:2], (0, 0, 0), *SWING[2:]]
    assert rounds_differ_flags(stalled) == [SWING_FLAG]
    assert rounds_differ_flags(stalled[:4]) == []  # four looks, three rounds kept


def test_totals_that_fall_give_no_flag() -> None:
    looks = _looks(SWING)
    looks[5] = looks[5].model_copy(update={"gains": 0})
    assert per_round(looks) is None
    assert rounds_differ_flags(looks) == []


# --- the transcript and the replay -------------------------------------------------


def _cells(rule: change_interval.IntervalRule, counts: RoundCounts) -> Round:
    losses, _, gains = counts
    changes = {task: LOSS for task in rule.tasks[:losses]}
    changes |= {task: GAIN for task in rule.tasks[losses : losses + gains]}
    return uniform(rule, TIE, **changes)


def _decision(tmp_path: Path, rounds: Sequence[RoundCounts]) -> IntervalDecision:
    rule = rule_for(50, 8)
    return replay(rule, tmp_path / "snapshots", [_cells(rule, counts) for counts in rounds])


def _without_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both wirings as they were before record 0032: no line about the rounds."""

    def silent(looks: object) -> list[str]:
        return []

    monkeypatch.setattr(change_interval, "rounds_differ_flags", silent)
    monkeypatch.setattr(change_report, "rounds_differ_flags", silent)


@pytest.mark.parametrize("markdown_text", [False, True])
def test_transcript_and_replay_show_the_flag_when_rounds_differ(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, markdown_text: bool
) -> None:
    decision = _decision(tmp_path, SWING)
    assert decision.verdict is Verdict.PASS and decision.last_round_evaluated == 8
    assert [(h.losses, h.gains) for h in decision.history][-1] == (24, 24)
    text = render_interval(decision, markdown=markdown_text)
    lines = text.splitlines()
    assert lines[-1] == SWING_FLAG and lines.count(SWING_FLAG) == 1
    assert lines[-2].startswith("Evaluated through round 8 of 8.")
    replayed = render_replay(decision, markdown=markdown_text)
    assert replayed.splitlines().count(SWING_FLAG) == 1 and replayed.startswith(text + "\n")
    with monkeypatch.context() as patch:
        _without_flag(patch)
        before = render_interval(decision, markdown=markdown_text)
    assert text == before + "\n" + SWING_FLAG


@pytest.mark.parametrize("rounds", [STEADY, SWING[:3], [(1, 49, 0), (0, 49, 1)] * 4])
def test_transcript_and_replay_are_unchanged_when_the_flag_does_not_fire(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rounds: list[RoundCounts]
) -> None:
    decision = _decision(tmp_path, rounds)
    texts = [render_interval(decision), render_interval(decision, markdown=True)]
    texts += [render_replay(decision), render_replay(decision, markdown=True)]
    assert all("Rounds differ" not in text for text in texts)
    _without_flag(monkeypatch)
    assert texts == [
        render_interval(decision),
        render_interval(decision, markdown=True),
        render_replay(decision),
        render_replay(decision, markdown=True),
    ]


def test_the_flag_follows_the_other_flag_lines(tmp_path: Path) -> None:
    # Round 3 has two errored pairs and no other round has any, so the errored-round line
    # is printed too. The new line comes after it.
    rule = rule_for(50, 8)
    cells = [_cells(rule, counts) for counts in SWING]
    cells[2] |= {rule.tasks[-1]: ("pass", "error"), rule.tasks[-2]: ("error", "pass")}
    decision = replay(rule, tmp_path / "snapshots", cells)
    lines = render_interval(decision).splitlines()
    assert lines[-2].startswith("Round 3 had 2 errored pairs, more than three times")
    assert lines[-1].startswith("Rounds differ: ") and "on 7 degrees of freedom" in lines[-1]


# --- campaigns: transcript, report and sealed files --------------------------------


def _command(mode: str) -> str:
    return shlex.join([sys.executable, str(SCRIPT), mode, "50", "--junitxml={out}"])


def _run(root: Path, mode: str) -> int:
    template = _command(mode)
    sides = ["--baseline", template, "--candidate", template, "--out-dir", str(root)]
    return main(
        ["check-change", *sides, "--format", "csv", "--rule", "interval", "--max-rounds", "8"]
    )


@dataclass(frozen=True)
class Pair:
    """One campaign run twice at the same absolute path: before record 0032 and now."""

    old: Path  # written without the flag, as the release before this record wrote it
    new: Path
    old_code: int
    new_code: int


Campaigns = Callable[[str], Pair]


@pytest.fixture(scope="module")
def campaigns(tmp_path_factory: pytest.TempPathFactory) -> Campaigns:
    made: dict[str, Pair] = {}

    def campaign(mode: str) -> Pair:
        if mode not in made:
            base = tmp_path_factory.mktemp(mode)
            root = base / "campaign"
            with pytest.MonkeyPatch.context() as patch:
                _without_flag(patch)
                old_code = _run(root, mode)
            old = Path(shutil.move(root, base / "old"))
            made[mode] = Pair(old, root, old_code, _run(root, mode))
        return made[mode]

    return campaign


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _transcript(root: Path) -> list[str]:
    """The transcript without the elapsed time and without the manifest digest at its end."""
    lines = (root / "verdict.txt").read_text().splitlines()
    assert len(lines[-1]) == 64
    return [line for line in lines[:-1] if not line.startswith("Budget summary: ")]


def _written(root: Path, folder: Path) -> tuple[int, dict[str, Any], str, bytes]:
    folder.mkdir()
    paths = folder / "report.json", folder / "report.md"
    code = main(["change-report", str(root), "--json", str(paths[0]), "--markdown", str(paths[1])])
    raw = paths[0].read_bytes()
    return code, json.loads(raw), paths[1].read_text(), raw


# Files whose bytes depend on the clock, whatever the flag does: the transcript holds the
# elapsed minutes, the provenance the start time, and the manifest the digests of both.
CLOCK = {"verdict.txt", "provenance.json", "manifest.json"}


@pytest.mark.parametrize(
    "mode,code,flag",
    [("swing", 0, [SWING_FLAG]), ("steady", 2, []), ("swing-error", 2, [SWING_ERROR_FLAG])],
)
def test_sealed_files_do_not_depend_on_the_flag(
    campaigns: Campaigns, mode: str, code: int, flag: list[str]
) -> None:
    pair = campaigns(mode)
    assert pair.old_code == pair.new_code == code
    old, new = _files(pair.old), _files(pair.new)
    assert set(old) == set(new) and set(old) > CLOCK
    sealed = [name for name in old if name.endswith("decision.json")]
    assert len(sealed) == 8 and {"rule.yaml", "rule.sha256", "plan.json"} < set(old)
    # Every file but the three that hold the clock is the same, byte for byte: the rule, its
    # digest, the plan, every sealed decision, every snapshot and every launch output.
    for name in set(old) - CLOCK:
        assert old[name] == new[name], name
    # The manifest: the same verdict line, stop reason and entry for every such file.
    manifests = [json.loads(files["manifest.json"]) for files in (old, new)]
    assert manifests[0]["verdict_line"] == manifests[1]["verdict_line"]
    assert manifests[0]["stop_reason"] == manifests[1]["stop_reason"]
    entries = [
        [entry for entry in manifest["files"] if entry["path"] not in CLOCK]
        for manifest in manifests
    ]
    assert entries[0] == entries[1] and len(entries[0]) == len(old) - len(CLOCK)
    # The transcript: the same lines, and the one new line when the rounds differ.
    before, after = _transcript(pair.old), _transcript(pair.new)
    assert [line for line in after if line.startswith("Rounds differ: ")] == flag
    assert all("Rounds differ" not in line for line in before)
    assert [line for line in after if line not in flag] == before
    assert len(after) == len(before) + len(flag)
    if flag:
        # It is the last of the flag lines: after the errored-round line when there is one.
        previous = "Round 3 had 3 errored pairs" if mode == "swing-error" else "Evaluated through"
        assert after[after.index(flag[0]) - 1].startswith(previous)
        assert after[after.index(flag[0]) + 1].startswith("Old version passed ")


def test_a_campaign_written_before_this_record_still_verifies_and_shows_the_flag(
    campaigns: Campaigns, tmp_path: Path, capsys: Capture
) -> None:
    pair = campaigns("swing")
    assert "Rounds differ" not in (pair.old / "verdict.txt").read_text()
    capsys.readouterr()
    code, data, text, _ = _written(pair.old, tmp_path / "old")
    assert code == 0 and capsys.readouterr().err == ""
    assert data["schema"] == "arci-change-report/2" and data["verdict"] == "PASS"
    assert data["flags"] == [SWING_FLAG]
    assert text.splitlines().count(SWING_FLAG) == 1
    # The new campaign gives the same report apart from the clock.
    new_code, new_data, new_text, _ = _written(pair.new, tmp_path / "new")
    assert new_code == 0 and new_data["flags"] == data["flags"]
    assert new_data["history"] == data["history"]
    assert [line for line in new_text.splitlines() if "started_at" not in line] == [
        line.replace(data["budget"]["elapsed_minutes"], new_data["budget"]["elapsed_minutes"])
        for line in text.splitlines()
        if "started_at" not in line
    ]
    # Standard output without a destination is the same Markdown.
    assert main(["change-report", str(pair.old)]) == 0
    assert capsys.readouterr().out == text


def test_the_report_checks_only_the_verdict_line_of_the_transcript(
    campaigns: Campaigns, tmp_path: Path
) -> None:
    # The report never compares the transcript with a fresh rendering. It reads the verdict
    # line, the cancellation line and the budget line, and the manifest covers the bytes.
    # So a transcript with or without the new line verifies, as long as its manifest agrees.
    pair = campaigns("swing")
    root = tmp_path / "copy"
    shutil.copytree(pair.new, root)
    transcript = root / "verdict.txt"
    text = transcript.read_text()
    assert text.count(SWING_FLAG + "\n") == 1
    transcript.write_text(text.replace(SWING_FLAG + "\n", ""))
    with pytest.raises(ValueError, match="campaign file differs from manifest"):
        build_report(root)
    transcript.write_text(text)
    reseal(root)
    assert build_report(root).flags == [SWING_FLAG]
    transcript.write_text(transcript.read_text().replace(SWING_FLAG + "\n", ""))
    reseal(root)
    assert build_report(root).flags == [SWING_FLAG]


def test_the_report_differs_only_by_the_flag(
    campaigns: Campaigns, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pair = campaigns("swing")
    code, data, text, _ = _written(pair.new, tmp_path / "now")
    report, task_counts = verified_report(pair.new)
    assert isinstance(report, IntervalReport) and markdown(report, task_counts) == text
    _without_flag(monkeypatch)
    old_code, old_data, old_text, _ = _written(pair.new, tmp_path / "before")
    assert code == old_code == 0
    assert old_data.pop("flags") == [] and data.pop("flags") == [SWING_FLAG]
    assert data == old_data
    lines = text.splitlines()
    index = lines.index(SWING_FLAG)
    assert lines[:index] + lines[index + 1 :] == old_text.splitlines()
    # In the Markdown the flag closes the evidence section, where the other flags are.
    assert lines[index - 1].startswith("Limits are percentage points of mean pass-rate loss")
    assert lines[index + 1 : index + 3] == ["", "### Tasks lost in two or more rounds"]


def test_the_report_is_byte_identical_when_the_flag_does_not_fire(
    campaigns: Campaigns, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number, root in enumerate((campaigns("steady").new, campaigns("steady").old)):
        code, data, text, raw = _written(root, tmp_path / f"now-{number}")
        assert code == 2 and data["flags"] == [] and "Rounds differ" not in text
        with monkeypatch.context() as patch:
            _without_flag(patch)
            assert _written(root, tmp_path / f"before-{number}") == (code, data, text, raw)


def test_errored_pairs_are_left_out_in_the_transcript_and_in_the_report(
    campaigns: Campaigns, tmp_path: Path
) -> None:
    # The printed statistic tells the two readings apart: 48.02 with the three errored pairs
    # of round 3 left out, 48.00 if either wiring counted them as ties.
    statistic = (7 * Fraction(2382**2, 50) + Fraction(2382**2, 47)) / (397 * 48)
    assert statistic == SWING_ERROR_STATISTIC and SWING_ERROR_FLAG != SWING_FLAG
    assert Fraction(4802, 100) <= statistic < Fraction(4803, 100)
    pair = campaigns("swing-error")
    code, data, text, _ = _written(pair.new, tmp_path / "report")
    assert code == 2
    assert [h["errored_pairs"] for h in data["history"]] == [0, 0, 3, 3, 3, 3, 3, 3]
    assert len(data["flags"]) == 2
    assert data["flags"][0].startswith("Round 3 had 3 errored pairs")
    assert data["flags"][1] == SWING_ERROR_FLAG
    assert text.splitlines().count(SWING_ERROR_FLAG) == 1 and SWING_FLAG not in text
    transcript = (pair.new / "verdict.txt").read_text().splitlines()
    assert transcript.count(SWING_ERROR_FLAG) == 1 and SWING_FLAG not in transcript
    # A campaign written before this record gives the same two lines in its report.
    _, old_data, _, _ = _written(pair.old, tmp_path / "old-report")
    assert old_data["flags"] == data["flags"]


# --- the simulation script ---------------------------------------------------------


@pytest.mark.parametrize("shift", [Fraction(0), Fraction(3, 100)])
def test_the_simulation_stops_where_the_kernel_stops(shift: Fraction) -> None:
    rng = Random(3202)
    verdicts: set[Verdict] = set()
    for tasks, cap, differing in ((20, 10, Fraction(1, 5)), (96, 5, Fraction(1, 20))) * 15:
        campaign = simulate.run_campaign(rng, tasks, cap, differing, shift, count_wrong=True)
        state = IntervalState(rule_for(tasks, cap))
        looks = [state.advance(*counts, 0) for counts in campaign.rounds]
        assert all(look.verdict is Verdict.INCONCLUSIVE for look in looks[:-1])
        assert looks[-1].verdict is campaign.verdict
        assert campaign.verdict is not Verdict.INCONCLUSIVE or len(looks) == cap
        truth = simulate.long_run_loss(differing, shift) * 200
        wrong = looks[-1].lo >= truth or looks[-1].hi <= truth
        assert campaign.wrong == wrong
        verdicts.add(campaign.verdict)
    assert Verdict.PASS in verdicts and Verdict.INCONCLUSIVE in verdicts


def test_the_simulation_draws_and_tables(capsys: Capture) -> None:
    rng = Random(3203)
    draws = [simulate.draw_round(rng, 200, 0.05, 0.10) for _ in range(2000)]
    assert all(sum(counts) == 200 and min(counts) >= 0 for counts in draws)
    assert sum(c[0] for c in draws) / 2000 == pytest.approx(10, abs=0.3)
    assert sum(c[2] for c in draws) / 2000 == pytest.approx(20, abs=0.4)
    assert simulate.binomial(rng, 7, 0.0) == 0 and simulate.binomial(rng, 7, 1.0) == 7
    assert simulate.long_run_loss(Fraction(1, 10), Fraction(3, 100)) == 0
    assert simulate.long_run_loss(Fraction(1, 20), Fraction(3, 100)) == Fraction(1, 400)
    assert simulate.main(["--campaigns", "2"]) == 0
    out = capsys.readouterr().out
    assert out.count("\n| ") == 2 + 48 + 1 + 48  # two headers, 48 cells each, one summary row
    assert "2 campaigns for each cell." in out
    # A short run does not announce a choice of m: its 1.5% bar is noise.
    assert "The choice of m needs the full run of 4000 campaigns for each cell." in out
    assert "Smallest m with every cell" not in out and "No candidate keeps" not in out
    for bad in ("0", "-3"):
        with pytest.raises(SystemExit):
            simulate.main(["--campaigns", bad])
        with pytest.raises(SystemExit):
            limits.main(["--campaigns", bad])
        assert "--campaigns must be positive" in capsys.readouterr().err
    cells = [
        simulate.NullCell(20, Fraction(1, 5), 5, 1, 1000, dict.fromkeys((1, 2, 3, 5), 900), fired)
        for fired in ({1: 16, 2: 15, 3: 3, 5: 0}, {1: 2, 2: 16, 3: 16, 5: 1})
    ]
    assert simulate.choose_minimum(cells[:1]) == 2
    assert simulate.choose_minimum(cells) == 5


# --- the further simulations -------------------------------------------------------


def test_a_campaign_without_stopping_continues_the_stopped_one() -> None:
    shift, differing = Fraction(3, 100), Fraction(1, 10)
    truth = simulate.long_run_loss(differing, shift)
    for seed in range(40):
        loss_in = limits.shifting(differing / 2, shift)
        stopped = simulate.run_plan(Random(seed), 96, 10, loss_in, 0.05, truth=truth)
        full = simulate.run_plan(Random(seed), 96, 10, loss_in, 0.05, truth=truth, stop=False)
        # The same draws: the stopped campaign is the start of the full one.
        assert stopped == simulate.run_campaign(
            Random(seed), 96, 10, differing, shift, count_wrong=True
        )
        assert len(full.rounds) == 10 and full.rounds[: full.stopped_at] == stopped.rounds
        assert (full.verdict, full.stopped_at) == (stopped.verdict, len(stopped.rounds))
        assert full.wrong == stopped.wrong and (not stopped.wrong or full.wrong_at > 0)
        # A wrong statement after the stop is seen only by the full campaign.
        state = IntervalState(rule_for(96, 10))
        looks = [state.advance(*counts, 0) for counts in full.rounds]
        first = next((k.round for k in looks if k.lo >= truth * 200 or k.hi <= truth * 200), 0)
        assert full.wrong_at == first


def test_fixed_tasks_and_the_loss_chances_of_the_further_tables() -> None:
    rng = Random(3204)
    campaign = simulate.run_plan(rng, 96, 6, limits.steady(Fraction(0)), 0.0, fixed=3, stop=False)
    assert campaign.rounds == ((3, 90, 3),) * 6 and campaign.wrong_at == 0
    rising = limits.drifting(Fraction(5, 100), Fraction(8, 100), 5)
    assert [rising(rng, k) for k in range(1, 6)] == pytest.approx([0.01, 0.03, 0.05, 0.07, 0.09])
    falling = limits.drifting(Fraction(5, 100), Fraction(-4, 100), 3)
    assert [falling(rng, k) for k in (1, 2, 3)] == pytest.approx([0.07, 0.05, 0.03])
    bad = limits.one_bad_round(Fraction(5, 100), 2, Fraction(10, 100))
    assert [bad(rng, k) for k in (1, 2, 3)] == pytest.approx([0.05, 0.15, 0.05])
    shifted = {limits.shifting(Fraction(1, 100), Fraction(3, 100))(rng, 1) for _ in range(50)}
    assert shifted == {0.04, 0.0}


def test_the_exact_chance_with_losses_only() -> None:
    assert list(limits.partitions(4, 3, 4)) == [(4, 0, 0), (3, 1, 0), (2, 2, 0), (2, 1, 1)]
    assert list(limits.partitions(5, 2, 3)) == [(3, 2)]
    # Four losses in four rounds: the flag fires only when all four fall in one round
    # (Q = 12.1 against 11.34 at 96 tasks; three in one round give Q = 6.1).
    alone = rounds_differ([(4, 92, 0), (0, 96, 0), (0, 96, 0), (0, 96, 0)])
    three = rounds_differ([(3, 93, 0), (1, 95, 0), (0, 96, 0), (0, 96, 0)])
    assert alone is not None and alone.fired and three is not None and not three.fired
    chance = limits.loss_only_chance(96, 4, 4)
    assert chance == Fraction(4 * math.comb(96, 4), math.comb(384, 4))
    assert Fraction(1489, 100000) < chance < Fraction(1490, 100000)  # 1.49% in the table
    assert limits.loss_only_chance(96, 4, 3) == 0  # fewer differing pairs than rounds
    assert limits.loss_only_chance(1, 4, 4) == 0  # every pair a loss


def test_the_further_tables_print(capsys: Capture) -> None:
    assert limits.main(["--campaigns", "1", "--table", "mixed"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Table mixed: 1 campaigns for each cell")
    assert out.count("\n| ") == 1 + 4 and "| 96 | 20 | 3 | 3 | 3 | 3% | 11.875% | 322303 |" in out
    for table, rows in (("no-stopping", 12), ("drift", 16), ("bad-round", 7), ("null-large", 4)):
        assert limits.main(["--campaigns", "1", "--table", table]) == 0
        assert capsys.readouterr().out.count("\n| ") == 1 + rows
