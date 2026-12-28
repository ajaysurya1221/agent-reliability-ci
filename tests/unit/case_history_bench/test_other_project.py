"""Table 7 must be made from the answers that the other project published."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
from pathlib import Path
from random import Random
from statistics import fmean

import pytest

from bench.case_history import other_project as other
from bench.decafclaw_history.report import exact_loss


def test_the_file_has_the_grades_of_156_sides() -> None:
    sides = other.sides()
    assert len(sides) == 156
    assert {name for name, _, _ in sides} == set(other.SETS)
    assert all(set(letters) <= {"P", "f"} for x in sides.values() for letters in x.values())
    assert all(1 <= len(letters) <= 10 for x in sides.values() for letters in x.values())
    assert sum(len(letters) for x in sides.values() for letters in x.values()) == 50_882


def test_reports_become_the_file_and_the_file_becomes_the_sides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "questions" / "2026.1.1"
    folder.mkdir(parents=True)
    head = "task_id,model_id,category,label\n"
    # The trials are not in order. The second model has too few cases.
    lines = [
        f"lamp-{n}-on-{t},small,x,{'Good' if t else 'Bad'}\n" for t in (1, 0) for n in range(30)
    ]
    lines += [f"lamp-{n}-on-0,tiny,x,Good\n" for n in range(29)]
    (folder / "report.csv").write_text(head + "".join(lines), encoding="utf-8")
    found = other.published(tmp_path)
    assert found == {("questions", "2026.1.1", "small"): {f"lamp-{n}-on": "fP" for n in range(30)}}

    # Two grades for one answer would be a mistake, and the set with only 4 cases has them.
    (folder / "report.csv").write_text(head + lines[0] * 2, encoding="utf-8")
    with pytest.raises(ValueError, match="lamp-0-on-1 is there twice"):
        other.published(tmp_path)

    monkeypatch.setattr(other, "DATA", tmp_path / "data.csv")
    other.write(found, other.DATA)
    other.sides.cache_clear()
    try:
        assert other.sides() == found
    finally:
        other.sides.cache_clear()


def test_versions_are_sorted_by_age() -> None:
    old = ["2025.4.3", "2025.12.4", "2026.2.0b1", "2026.2.0b2", "2026.2.0", "2026.2.1", "2026.10.4"]
    assert sorted(reversed(old), key=other.by_age) == old
    assert other.by_age("2025.5.0.dev0") < other.by_age("2025.5.0")


def test_all_pairs_are_there_once() -> None:
    known = other.sides()
    versions, models = other.pairs()
    assert len(versions) == 16
    assert len(models) == 470
    names = [name for name, _, _ in versions + models]
    assert len(set(names)) == len(names)
    for name, old, new in versions:
        cases, before, _, after, model = name.split()
        assert other.by_age(before) < other.by_age(after)
        between = {v for c, v, m in known if (c, m) == (cases, model)} - {before, after}
        ages = other.by_age(before), other.by_age(after)
        assert not any(ages[0] < other.by_age(version) < ages[1] for version in between)
        for version, records in ((before, old), (after, new)):
            side = known[cases, version, model]
            assert records == {case: side[case] for case in records}
    for name, old, new in models:
        cases, version, one, _, two = name.split()
        a, b = known[cases, version, one], known[cases, version, two]
        both = a.keys() & b.keys()
        assert old == {case: a[case] for case in both}
        assert new == {case: b[case] for case in both}
        assert len(both) >= 30


def shares(weights: list[float], old: float, new: float) -> float:
    """The weight of all pairs of rates that are close to these two."""
    near = [
        weight
        for (a, b), weight in zip(other.BOTH, weights, strict=True)
        if abs(a - old) < 0.2 and abs(b - new) < 0.2
    ]
    return sum(near) / sum(weights)


def test_the_estimate_keeps_the_link_between_the_two_sides() -> None:
    assert list(other.RATES) == sorted(other.RATES)
    # All cases are hard or easy, but for both sides in the same way. One hard case passed once.
    hard, easy, mixed = (0, 5, 0, 5), (5, 0, 5, 0), (1, 4, 0, 5)
    found = other.estimate(Counter({hard: 20, easy: 20, mixed: 1}))
    assert shares(found[hard], 0, 0) > 0.95
    assert shares(found[easy], 1, 1) > 0.95
    assert shares(found[mixed], 0.05, 0) > 0.9
    # Some cases are perfect and the others pass 2 times in 5. The last one was perfect only for the
    # old side. That can be luck. If each side had its own estimate, this would have less than 0.02.
    good, shaky, luck = (5, 0, 5, 0), (2, 3, 2, 3), (5, 0, 2, 3)
    found = other.estimate(Counter({good: 20, shaky: 20, luck: 1}))
    assert shares(found[luck], 0.4, 0.4) > 0.2
    # Here half of the cases changed, and the estimate must see that too.
    lost = (5, 0, 0, 5)
    found = other.estimate(Counter({easy: 20, lost: 20}))
    assert shares(found[lost], 1, 0) > 0.95


def test_the_estimate_finds_the_rates_of_many_cases() -> None:
    """9 in 10 cases pass 95% of the time and the others half of the time, with both versions."""
    chance = Random(7)

    def seen(rate: float) -> tuple[int, int, int, int]:
        a, b = (sum(chance.random() < rate for _ in range(5)) for _ in range(2))
        return a, 5 - a, b, 5 - b

    cases = Counter(seen(0.5 if n % 10 == 0 else 0.95) for n in range(2000))
    found = other.estimate(cases)
    weights = [0.0] * len(other.BOTH)
    for case, count in cases.items():
        total = sum(found[case])
        weights = [w + count * x / total for w, x in zip(weights, found[case], strict=True)]
    assert shares(weights, 0.95, 0.95) == pytest.approx(0.9, abs=0.05)
    means = [
        sum(w * rates[side] for w, rates in zip(weights, other.BOTH, strict=True))
        for side in (0, 1)
    ]
    assert [mean / sum(weights) for mean in means] == pytest.approx([0.905, 0.905], abs=0.02)


def test_a_case_that_never_failed_may_fail_in_the_made_up_launches() -> None:
    old = {f"case-{n}": "PPPPP" if n < 60 else "PPPPf" for n in range(80)}
    made = [other.made_up(old, old, Random(seed)) for seed in range(20)]
    assert made[0] == other.made_up(old, old, Random(0))
    sides = [side for run in made for side in (run.old, run.new)]
    assert all(len(letters) == other.LAUNCHES for x in sides for letters in x.values())
    steady = [x[case].count("P") / other.LAUNCHES for x in sides for case in list(old)[:60]]
    shaky = [x[case].count("P") / other.LAUNCHES for x in sides for case in list(old)[60:]]
    assert 0.8 < fmean(shaky) < fmean(steady) < 1
    assert fmean([*steady, *shaky]) == pytest.approx(0.95, abs=0.01)


def test_launches_follow_the_rates() -> None:
    rates = {"up": (0.0, 1.0), "down": (1.0, 0.0), "half": (0.5, 0.25)}
    run = other.with_rates(rates.items(), Random(1))
    always, never = "P" * other.LAUNCHES, "f" * other.LAUNCHES
    assert (run.old["up"], run.new["up"]) == (never, always)
    assert (run.old["down"], run.new["down"]) == (always, never)
    assert run.old["half"].count("P") > run.new["half"].count("P") > 10


def test_the_rows_of_table_7() -> None:
    # The texts of the page name these numbers.
    assert (other.LAUNCHES, other.DRAWS, other.STEPS) == (100, 5, 150)
    versions, models = other.pairs()
    rows = other.played(versions, other.DRAWS)
    assert len(rows) == 2 * 16 * other.DRAWS
    changed = 0
    for name, old, new in versions:
        draws = [rows[f"{name}, draw {n + 1}"] for n in range(other.DRAWS)]
        assert [rows[f"{name}, draw {n + 1} undone"] for n in range(other.DRAWS)] == [
            run.undone for run in draws
        ]
        changed += draws[0] != draws[1]
        assert all(run.old.keys() == old.keys() == run.new.keys() for run in draws)
        before, after = (fmean(t.count("P") / len(t) for t in x.values()) for x in (old, new))
        made = fmean(float(exact_loss(run)) for run in draws)
        assert made == pytest.approx(before - after, abs=0.03)
    lost = [name for name, run in rows.items() if exact_loss(run) > Fraction(1, 2)]
    assert len(lost) == 2 * other.DRAWS, "the page says that two pairs lost more than 50 points"
    # In one pair, each case always had the same result, so all draws of it are the same.
    assert changed == 15
    assert len(other.played(models[:3])) == 6
