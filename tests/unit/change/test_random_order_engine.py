"""The random-order rule against the frozen program that it was ported from.

random_order_fixture.py explains where test_random_order_engine.json comes from. The balances have
to be equal to the last unit after every round. The other tests here are about the state: what a
round may do to a balance, what must not change it, and which rounds are refused.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterable, Sequence
from fractions import Fraction
from pathlib import Path
from random import Random
from typing import Any

import pytest

from arci import random_order_bets, random_order_offers
from arci.random_order_bets import Play
from arci.random_order_offers import TARGET, UNIT, IllegalBet, Pair
from tests.unit.change.random_order_fixture import (
    PAIRS,
    PROGRAM_SHA256,
    RIGHT,
    STORED,
    STYLES,
    WRONG,
    Campaign,
    Setting,
    campaign,
    clear,
    digest,
    load,
)

FIXTURE: dict[str, Any] = json.loads(STORED.read_text(encoding="utf-8"))
CAMPAIGNS: list[dict[str, Any]] = FIXTURE["campaigns"]
DIGESTS: list[list[Any]] = FIXTURE["digests"]
WINS, LOSSES = [(0, 1)], [(1, 0)]


def balances(play: Play, rounds: Iterable[tuple[bool, Sequence[Pair]]]) -> list[list[int]]:
    """Both balances after every round, up to the first one that reaches the target."""
    seen: list[list[int]] = []
    for old_first, pairs in rounds:
        play.advance(old_first, pairs)
        seen.append(list(play.wealth))
        if max(play.wealth) >= TARGET:
            break
    return seen


def started(setting: Setting) -> Play:
    return Play(setting.cases, setting.rounds, Fraction(setting.margin))


def examples() -> list[Setting]:
    """One small campaign of each style."""
    return [
        Setting(style, 4 + 3 * (i % 5), 12, ("1/10", "1/4", "1/50")[i % 3], 1000 + i)
        for i, style in enumerate(STYLES)
    ]


# --- the same balances as the frozen program ----------------------------------


@pytest.mark.parametrize("stored", CAMPAIGNS, ids=[c["name"] for c in CAMPAIGNS])
def test_the_balances_of_the_frozen_program(stored: dict[str, Any]) -> None:
    first = [bit == "1" for bit in stored["old_first"]]
    play = Play(stored["cases"], stored["rounds"], Fraction(stored["margin"]))
    seen = balances(play, Campaign(first, stored["rows"]).played())
    assert seen == stored["balances"]
    assert play.round == len(first)
    # The frozen program says PASS first if both sides cross at once. No stored campaign does that.
    crossed = [name for name, w in zip(("PASS", "BLOCK"), play.wealth, strict=True) if w >= TARGET]
    assert crossed == ([stored["verdict"]] if stored["verdict"] else [])


@pytest.mark.parametrize("style", STYLES)
def test_the_digests_of_the_frozen_program(style: str) -> None:
    """Many more campaigns, drawn again here, with one SHA-256 for all balances of each."""
    entries = [(Setting(*entry[:-1]), entry[-1]) for entry in DIGESTS if entry[0] == style]
    assert len(entries) >= 15
    wrong = [
        setting
        for setting, expected in entries
        if digest(balances(started(setting), campaign(setting).played())) != expected
    ]
    assert not wrong


def test_the_stored_campaigns_are_worth_something() -> None:
    assert FIXTURE["program_sha256"] == PROGRAM_SHA256
    assert {letter: tuple(p) if p else None for letter, p in FIXTURE["letters"].items()} == PAIRS
    assert len(DIGESTS) == 400
    assert {c["verdict"] for c in CAMPAIGNS} == {"PASS", "BLOCK", None}
    assert {106, 400} <= {c["cases"] for c in CAMPAIGNS}
    assert any("x" in row for c in CAMPAIGNS for row in c["rows"])


def test_another_program_is_not_loaded(tmp_path: Path) -> None:
    other = tmp_path / "program.py"
    other.write_text("raise AssertionError('this ran')\n")
    with pytest.raises(SystemExit, match="not the frozen program"):
        load(other)


# --- what a round does to the balances ----------------------------------------


@pytest.mark.parametrize("setting", examples(), ids=lambda s: s.style)
def test_a_balance_at_most_doubles_and_is_never_negative(setting: Setting) -> None:
    before = [UNIT, UNIT]
    for after in balances(started(setting), campaign(setting).played()):
        assert all(
            type(new) is int and 0 <= new <= 2 * old for old, new in zip(before, after, strict=True)
        )
        before = after


@pytest.mark.parametrize("cases", [1, 5, 48, 106])
@pytest.mark.parametrize(("pairs", "side"), [(WINS, 0), (LOSSES, 1)])
def test_no_verdict_before_round_6(cases: int, pairs: list[Pair], side: int) -> None:
    """Not even if every case always gives the same clear result."""
    play = Play(cases, 40, Fraction(1, 20))
    seen = balances(play, ((r % 2 == 0, pairs * cases) for r in range(40)))
    assert play.wealth[side] >= TARGET
    assert play.wealth[1 - side] < UNIT
    assert 6 <= len(seen) <= 40


@pytest.mark.parametrize("setting", examples(), ids=lambda s: s.style)
def test_the_order_of_the_cases_does_not_matter(setting: Setting) -> None:
    first, rows = campaign(setting)
    places = Random(7).sample(range(setting.cases), setting.cases)
    mixed = Campaign(first, ["".join(row[i] for i in places) for row in rows])
    expected = balances(started(setting), Campaign(first, rows).played())
    assert balances(started(setting), mixed.played()) == expected


@pytest.mark.parametrize("setting", examples(), ids=lambda s: s.style)
def test_both_right_and_both_wrong_count_the_same(setting: Setting) -> None:
    first, rows = campaign(setting)
    swap = str.maketrans(RIGHT + WRONG, WRONG + RIGHT)
    swapped = Campaign(first, [row.translate(swap) for row in rows])
    expected = balances(started(setting), Campaign(first, rows).played())
    assert balances(started(setting), swapped.played()) == expected


def test_the_draw_matters() -> None:
    """The same results in other orders give other balances. Else the draw would have no use."""
    rows: list[list[Pair]] = [[(0, 1), (0, 1), (1, 1)], [(1, 0), (1, 0), (1, 1)]] * 6
    follows = balances(Play(3, 12, Fraction(1, 4)), zip([True, False] * 6, rows, strict=True))
    ignores = balances(Play(3, 12, Fraction(1, 4)), zip([True, True, False] * 4, rows, strict=True))
    assert follows != ignores


def test_a_lost_pair_is_a_loss_for_both_sides() -> None:
    """In the first round. Later, a lost pair also teaches the rule something else than a loss."""
    for cases in (1, 3, 12):
        for old_first in (True, False):
            after: dict[Pair, list[int]] = {}
            for pair in PAIRS.values():
                play = Play(cases, 40, Fraction(1, 10))
                play.advance(old_first, [pair, *[(1, 1)] * (cases - 1)])
                after[pair] = play.wealth
            assert after[None] == [after[1, 0][0], after[0, 1][1]]
            assert after[None][0] == min(w[0] for w in after.values())
            assert after[None][1] == min(w[1] for w in after.values())


def test_after_an_outage_most_of_the_balance_is_held_back() -> None:
    """If all pairs of a round are lost, the next round risks at most 1/8 of a balance."""

    def after_two(first_round: list[Pair]) -> int:
        play = Play(12, 40, Fraction(1, 10))
        play.advance(True, first_round)
        before = play.wealth[0]
        play.advance(False, LOSSES * 12)
        return play.wealth[0] * UNIT // before

    assert after_two([None] * 12) >= 7 * UNIT // 8 - 1
    assert after_two([(1, 1)] * 12) < 7 * UNIT // 8


def test_one_lost_pair_does_not_take_almost_the_whole_balance() -> None:
    """Only 3 of 20 cases ever differ. Then nothing differs in a round, but a quiet pair is lost.

    The bet from the plan for few cases has a part that counts only these 3, and it pays nothing if
    another case loses. A lost pair is a loss. So what is left is the part that counts all cases.
    The first program put less on that part in each round. From round 12 on, 1% was left.
    """
    rng = Random(20)
    quiet: list[Pair] = [(1, 1)] * 17
    tried = 0
    for _ in range(8):
        rounds: list[tuple[bool, list[Pair]]] = []
        for _ in range(20):
            noise = [(int(rng.random() < 0.5), int(rng.random() < 0.5)) for _ in range(3)]
            rounds.append((rng.random() < 0.5, [*noise, *quiet]))
        for length in range(5, 20, 2):
            plays = [Play(20, 40, Fraction(1, 20)) for _ in range(2)]
            for play in plays:
                balances(play, rounds[:length])
            before = plays[0].wealth[0]
            if max(plays[0].wealth) >= TARGET:
                break
            for play, pair in zip(plays, ((1, 1), None), strict=True):
                play.advance(True, [(1, 1), (0, 0), (1, 1), pair, *quiet[1:]])
            without, lost = (play.wealth[0] for play in plays)
            assert 8 * lost > 3 * before  # 38% of the balance before this round is left
            assert 4 * lost > without  # and 29% of what it would be without the loss
            assert lost < before < without
            tried += 1
    assert tried >= 30


# --- a campaign can be played again -------------------------------------------


@pytest.mark.parametrize("setting", examples(), ids=lambda s: s.style)
def test_a_replay_of_each_prefix_gives_the_same_balances(setting: Setting) -> None:
    rounds = list(campaign(setting).played())
    whole = balances(started(setting), rounds)
    for length in range(1, len(whole) + 1):
        assert balances(started(setting), rounds[:length]) == whole[:length]


def test_the_caches_change_nothing() -> None:
    setting = Setting("late-tie", 12, 20, "1/10", 3)
    rounds = list(campaign(setting).played())
    warm = balances(started(setting), rounds)
    cold: list[list[int]] = []
    play = started(setting)
    for old_first, pairs in rounds[: len(warm)]:
        clear(random_order_bets)
        clear(random_order_offers)
        play.advance(old_first, pairs)
        cold.append(list(play.wealth))
    assert cold == warm


def test_an_import_builds_no_table() -> None:
    """Every arci command imports the module, so tables wait for the first use."""
    code = (
        "from arci import random_order_bets as bets, random_order_offers as offers\n"
        "names = {**vars(bets), **vars(offers)}\n"
        "caches = [x for x in names.values() if hasattr(x, 'cache_info')]\n"
        "assert len(caches) == 13\n"
        "assert not any(cache.cache_info().currsize for cache in caches)\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)


# --- refused rounds and campaigns ---------------------------------------------


@pytest.mark.parametrize(
    ("cases", "rounds", "margin"),
    [
        (0, 40, "1/20"),
        (3, 5, "1/20"),
        (3, 41, "1/20"),
        (3, 40, "0"),
        (3, 40, "1"),
        (3, 40, "-1/20"),
    ],
)
def test_a_campaign_out_of_range_is_refused(cases: int, rounds: int, margin: str) -> None:
    with pytest.raises(ValueError, match="out of range"):
        Play(cases, rounds, Fraction(margin))


BAD_PAIRS: list[Any] = [
    (True, 0),
    (1, False),
    (1.0, 0),
    (2, 0),
    (0, -1),
    (1,),
    (1, 0, 1),
    [0, 1],
    "01",
]


@pytest.mark.parametrize("bad", BAD_PAIRS, ids=repr)
def test_a_pair_that_is_not_two_bits_is_refused(bad: Any) -> None:
    play = Play(2, 6, Fraction(1, 10))
    play.advance(True, [(0, 1), (1, 1)])
    before = list(play.wealth), play.round
    with pytest.raises(ValueError, match="two results of 0 or 1"):
        play.advance(True, [(0, 1), bad])
    assert (play.wealth, play.round) == before


def test_rounds_that_do_not_fit_are_refused_and_change_nothing() -> None:
    play = Play(3, 6, Fraction(1, 10))
    for pairs in ([], [(1, 1)] * 2, [(1, 1)] * 4):
        with pytest.raises(ValueError, match="one pair for every case"):
            play.advance(True, pairs)
    order: Any
    for order in (1, 0, None, "baseline"):
        with pytest.raises(ValueError, match="old_first"):
            play.advance(order, [(1, 1)] * 3)
    assert (play.wealth, play.round) == ([UNIT, UNIT], 0)
    for r in range(6):
        play.advance(r % 2 == 0, [(1, 1), (0, 0), (1, 1)])
    before = list(play.wealth)
    with pytest.raises(ValueError, match="more rounds than planned"):
        play.advance(True, [(1, 1)] * 3)
    assert (play.wealth, play.round) == (before, 6)


def test_nothing_is_played_after_a_balance_has_reached_the_target() -> None:
    play = Play(12, 40, Fraction(1, 20))
    seen = balances(play, ((r % 2 == 0, LOSSES * 12) for r in range(40)))
    assert len(seen) < 40
    with pytest.raises(ValueError, match="campaign is over"):
        play.advance(True, LOSSES * 12)
    assert (play.wealth, play.round) == (seen[-1], len(seen))


def too_near(distance: int, length: int, cap: int, needs_wins: int) -> tuple[int, int]:
    return 4, 0


def too_much(x: int, y: int, u: int, v: int, budget: int, balance: int) -> tuple[int, int]:
    return 2 * UNIT, 2 * UNIT


@pytest.mark.parametrize(
    ("name", "wrong", "rounds", "reason"),
    [
        ("_boundaries", too_near, 1, "a boundary is out of range"),
        ("_reallocate", too_much, 4, "it pays too much"),
    ],
)
def test_a_wrong_choice_is_not_paid(
    monkeypatch: pytest.MonkeyPatch, name: str, wrong: Any, rounds: int, reason: str
) -> None:
    """The check stands between the choice and the payment, and it comes before any change."""
    play = Play(12, 40, Fraction(1, 10))
    row: list[Pair] = [(0, 1), *[(1, 1)] * 11]
    for r in range(rounds):
        play.advance(r % 2 == 0, row)
    before = list(play.wealth), play.round
    with monkeypatch.context() as patched:
        patched.setattr(random_order_bets, name, wrong)
        with pytest.raises(IllegalBet, match=reason):
            play.advance(True, row)
    assert (play.wealth, play.round) == before
    play.advance(True, row)
