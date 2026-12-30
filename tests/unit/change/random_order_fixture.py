"""Campaigns for the random-order rule, and the program that stores their balances.

The rule was first written as an independent program, together with the proof. That program is
frozen: src/arci/random_order_offers.py and src/arci/random_order_bets.py have to give the same
balances, to the last unit. test_random_order_engine.json holds the balances of the frozen program.
This is how the file was made, with Python 3.13:

    python -m tests.unit.change.random_order_fixture path/to/the/frozen/program.py

It takes about a minute. The campaigns use only Random.random(), because the other methods of Random
may change in a later version of Python.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterable, Iterator, Sequence
from fractions import Fraction
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from random import Random
from types import FrameType, ModuleType
from typing import Any, NamedTuple

PROGRAM_SHA256 = "2951eebceae8f8dd86adf53d6a5b32bb93196746eaaf0daa5a6cbf8266bfda09"
STORED = Path(__file__).with_name("test_random_order_engine.json")

Pair = tuple[int, int] | None
WIN, LOSS, RIGHT, WRONG, LOST = "+-10x"  # one letter for each case in a row
PAIRS: dict[str, Pair] = {WIN: (0, 1), LOSS: (1, 0), RIGHT: (1, 1), WRONG: (0, 0), LOST: None}


class Setting(NamedTuple):
    style: str
    cases: int
    rounds: int
    margin: str
    seed: int


class Campaign(NamedTuple):
    first: list[bool]  # whether the old version ran first
    rows: list[str]

    def played(self) -> Iterator[tuple[bool, list[Pair]]]:
        for first, row in zip(self.first, self.rows, strict=True):
            yield first, [PAIRS[letter] for letter in row]


# --- campaigns ----------------------------------------------------------------


def _coin(rng: Random, yes: str, no: str, chance: float = 0.5) -> str:
    return yes if rng.random() < chance else no


def _noise(rng: Random) -> str:
    """Two results that have nothing to do with each other."""
    return _coin(rng, _coin(rng, RIGHT, LOSS), _coin(rng, WIN, WRONG))


# A style gives the row of round t. `turn` is a win if the old version ran first and a loss if the
# new one did, so these cases follow the order alone. `calm` holds one tie for each case.
Style = Callable[[Random, int, str, str], str]


def _shock(rng: Random, t: int, turn: str, calm: str) -> str:
    keep = max(0, len(calm) - (1 if t < 4 else 3))
    return turn * keep + calm[keep:]


def _part_vanish(rng: Random, t: int, turn: str, calm: str) -> str:
    kept = [_coin(rng, tie, turn, 0.8 * (t >= 7)) for tie in calm[1:]]
    return "".join(kept) + _noise(rng)


def _residue_far(rng: Random, t: int, turn: str, calm: str) -> str:
    n = len(calm)
    if t < 4 or n < 3:
        return turn * (n - 2) + calm[-2:]
    return turn + calm[1:-1] + WIN


def _residue_back(rng: Random, t: int, turn: str, calm: str) -> str:
    n = len(calm)
    if t < 4 or n < 3:
        return turn * (n - 2) + calm[-2:]
    return (WIN + LOSS if t < 8 else LOSS + WIN) + calm[2:]


def _residue_heavy(rng: Random, t: int, turn: str, calm: str) -> str:
    n = len(calm)
    if t < 4 or n < 3:
        return turn * (n - 2) + calm[-2:]
    return WIN * (n // 5) + calm[n // 5 :]


def _switch_win(rng: Random, t: int, turn: str, calm: str) -> str:
    return (WIN * 2 + turn * (len(calm) - 3) + _noise(rng))[: len(calm)]


def _erase_one(rng: Random, t: int, turn: str, calm: str) -> str:
    n = len(calm)
    return LOST + WIN * (n - 1) if t in (5, 8) else WIN * n


def _late_tie(rng: Random, t: int, turn: str, calm: str) -> str:
    noisy = "".join(_noise(rng) for _ in calm[:3])
    rest = calm[3:]
    if t >= 9 and rest:
        rest = (WRONG if rest[0] == RIGHT else RIGHT) + rest[1:]
    return noisy + rest


def _mix(rng: Random, t: int, turn: str, calm: str) -> str:
    half = len(calm) // 2
    return turn * half + calm[half:]


def _one_order(rng: Random, t: int, turn: str, calm: str) -> str:
    if turn == WIN:
        return "".join(LOSS if i % 3 else WIN for i in range(len(calm)))
    return "".join(_noise(rng) for _ in calm)


def _part_loss(rng: Random, t: int, turn: str, calm: str) -> str:
    return LOSS * (len(calm) - 1) + _noise(rng)


def _outage(rng: Random, t: int, turn: str, calm: str) -> str:
    if t in (5, 6):
        return LOST * len(calm)
    return "".join(_noise(rng) for _ in calm[:3]) + calm[3:]


def _few_lost(rng: Random, t: int, turn: str, calm: str) -> str:
    """1 to 7 cases change, the others never do, and after round 5 a pair is lost now and then."""
    active = 1 + len(calm) % 7
    row = "".join(_noise(rng) for _ in calm[:active]) + calm[active:]
    if t < 5 or rng.random() >= 0.1:
        return row
    place = int(rng.random() * len(row))
    return row[:place] + LOST + row[place + 1 :]


def _short_wave(rng: Random, t: int, turn: str, calm: str) -> str:
    n = len(calm)
    if t < 2 + n % 5:
        return turn * (3 * n // 4) + calm[3 * n // 4 :]
    return turn * (n // 8) + calm[n // 8 :]


def _wins(rng: Random, t: int, turn: str, calm: str) -> str:
    return WIN * len(calm)


def _losses(rng: Random, t: int, turn: str, calm: str) -> str:
    return LOSS * len(calm)


def _quiet(rng: Random, t: int, turn: str, calm: str) -> str:
    return calm


def _open(rng: Random, t: int, turn: str, calm: str) -> str:
    """Some cases can go either way. In every second campaign the second launch is harder."""
    row = ""
    for i, tie in enumerate(calm):
        chance = (3 * i + 2) % 11 / 10
        if chance > 1 or i % 3 == 0:
            row += tie
            continue
        old = rng.random() < chance * (0.8 if turn == LOSS else 1)
        new = rng.random() < chance * (0.8 if turn == WIN else 1)
        row += {(True, True): RIGHT, (True, False): LOSS, (False, True): WIN}.get((old, new), WRONG)
    return row


def _worse(rng: Random, t: int, turn: str, calm: str) -> str:
    """The new version often fails where the old one passes, and now and then a pair is lost."""
    row = [_coin(rng, LOSS, tie, 0.3 if i % 2 else 0.02) for i, tie in enumerate(calm)]
    return "".join(_coin(rng, LOST, letter, 0.03) for letter in row)


def _lossy(rng: Random, t: int, turn: str, calm: str) -> str:
    """Pairs are lost in some rounds, sometimes most of them."""
    chance = (0, 0, 0.1, 0, 0.7, 0)[t % 6]
    row = [_coin(rng, turn, tie, 0.4) if i % 2 else tie for i, tie in enumerate(calm)]
    return "".join(_coin(rng, LOST, letter, chance) for letter in row)


STYLES: dict[str, Style] = {
    "shock": _shock,
    "part-vanish": _part_vanish,
    "residue-far": _residue_far,
    "residue-back": _residue_back,
    "residue-heavy": _residue_heavy,
    "switch-win": _switch_win,
    "erase-one": _erase_one,
    "late-tie": _late_tie,
    "mix": _mix,
    "one-order": _one_order,
    "part-loss": _part_loss,
    "outage": _outage,
    "few-lost": _few_lost,
    "short-wave": _short_wave,
    "wins": _wins,
    "losses": _losses,
    "quiet": _quiet,
    "open": _open,
    "worse": _worse,
    "lossy": _lossy,
}


def campaign(setting: Setting) -> Campaign:
    """The same setting gives the same campaign in every version of Python."""
    rng = Random("/".join(map(str, setting)))
    # Some campaigns get many rounds of one order, which a fair draw gives rarely.
    lean = (0.5, 0.5, 0.5, 0.9, 0.1)[int(rng.random() * 5)]
    first = [rng.random() < lean for _ in range(setting.rounds)]
    calm = "".join(_coin(rng, RIGHT, WRONG, 0.7) for _ in range(setting.cases))
    style = STYLES[setting.style]
    rows = [
        style(rng, t, WIN if old_first else LOSS, calm)[: setting.cases]
        for t, old_first in enumerate(first)
    ]
    return Campaign(first, rows)


def digest(balances: Iterable[Sequence[int]]) -> str:
    """One SHA-256 of both balances after every round."""
    text = "".join(f"{passed} {blocked}\n" for passed, blocked in balances)
    return sha256(text.encode()).hexdigest()


# --- the stored file ----------------------------------------------------------


def settings() -> Iterator[Setting]:
    """Small campaigns of every style, for the cover search and for the stored digests."""
    sizes = (1, 2, 3, 4, 5, 6, 9, 12, 20, 30, 40)
    lengths = (6, 7, 12, 20, 40)
    margins = ("1/100", "1/20", "1/10", "1/4", "2/5", "7/10", "9999998/9999999", "1/9999999")
    rng = Random("settings")
    for seed in range(40):
        for style in STYLES:
            yield Setting(
                style,
                sizes[int(rng.random() * len(sizes))],
                lengths[int(rng.random() * len(lengths))],
                margins[int(rng.random() * len(margins))],
                seed,
            )


# Large campaigns, and ways through the program that a random setting hardly ever takes.
CHOSEN = (
    Setting("open", 106, 40, "3/100", 1),
    Setting("open", 400, 12, "1/50", 2),
    Setting("wins", 1, 6, "9999998/9999999", 3),
    Setting("wins", 5, 7, "9999998/9999999", 4),
    Setting("outage", 20, 40, "1/4", 5),
    Setting("short-wave", 40, 6, "1/100", 6),
    Setting("losses", 12, 6, "1/20", 7),
    Setting("wins", 106, 6, "9999998/9999999", 8),
    Setting("worse", 106, 40, "3/100", 9),
    Setting("mix", 106, 40, "1/50", 10),
    Setting("lossy", 60, 40, "1/20", 11),
    Setting("open", 48, 40, "1/20", 12),
)


def load(path: Path) -> ModuleType:
    """The frozen program. Any other file is refused before it runs."""
    found = sha256(path.read_bytes()).hexdigest()
    if found != PROGRAM_SHA256:
        raise SystemExit(f"{path} is not the frozen program: its SHA-256 is {found}")
    spec = spec_from_file_location("frozen_random_order_program", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def balances(program: ModuleType, setting: Setting) -> tuple[list[list[int]], str | None]:
    """Both balances after every round up to the verdict, and the verdict."""
    rule: Any = program.Rule(setting.cases, setting.rounds, Fraction(setting.margin))
    seen: list[list[int]] = []
    for first, pairs in campaign(setting).played():
        verdict: str | None = rule.add(first, pairs)
        seen.append(list(rule.wealth))
        if verdict is not None:
            return seen, verdict
    return seen, None


def clear(module: ModuleType) -> None:
    """Empty every cache of a module."""
    for value in vars(module).values():
        if hasattr(value, "cache_clear"):
            value.cache_clear()


Step = tuple[str, int, int]  # a function of the program and two lines that ran one after the other


def steps(program: ModuleType, setting: Setting) -> set[Step]:
    """Every way from one line of the program to the next that a campaign takes."""
    taken: set[Step] = set()

    def follow(frame: FrameType, event: str, arg: object) -> Any:
        if frame.f_code.co_filename != program.__file__:
            return None
        name, last = frame.f_code.co_name, 0

        def line(frame: FrameType, event: str, arg: object) -> Any:
            nonlocal last
            now = frame.f_lineno if event == "line" else 0
            if event in ("line", "return"):
                taken.add((name, last, now))
                last = now
            return line

        return line

    clear(program)  # a cached value would hide the lines that it came from
    sys.settrace(follow)
    try:
        balances(program, setting)
    finally:
        sys.settrace(None)
    return taken


def cover(program: ModuleType, candidates: Sequence[Setting]) -> list[Setting]:
    """A few campaigns that take every step that any of the candidates takes."""
    taken = {setting: steps(program, setting) for setting in candidates}
    missing = set[Step]().union(*taken.values())
    chosen: list[Setting] = []
    while missing:
        best = max(candidates, key=lambda s: (len(taken[s] & missing), -s.cases * s.rounds))
        chosen.append(best)
        missing -= taken[best]
    return chosen


def stored(program: ModuleType) -> dict[str, Any]:
    """The content of the file."""
    everything = list(settings())
    full = [*CHOSEN, *(s for s in cover(program, [*CHOSEN, *everything]) if s not in CHOSEN)]
    campaigns: list[dict[str, Any]] = []
    for setting in full:
        seen, verdict = balances(program, setting)
        first, rows = campaign(setting)
        campaigns.append(
            {
                "name": f"{setting.style}-{setting.seed}",
                "cases": setting.cases,
                "rounds": setting.rounds,
                "margin": setting.margin,
                "old_first": "".join("1" if x else "0" for x in first[: len(seen)]),
                "rows": rows[: len(seen)],
                "balances": seen,
                "verdict": verdict,
            }
        )
    digests = [
        [*setting, digest(balances(program, setting)[0])]
        for setting in everything
        if setting not in full
    ][:400]
    return {
        "program_sha256": PROGRAM_SHA256,
        "letters": {letter: list(pair) if pair else None for letter, pair in PAIRS.items()},
        "campaigns": campaigns,
        "digests": digests,
    }


def written(content: dict[str, Any]) -> str:
    """JSON with one line for each campaign, so that a change is easy to see."""
    parts: list[str] = []
    for key, value in content.items():
        if isinstance(value, list):
            lines = ",\n".join(json.dumps(entry, separators=(",", ":")) for entry in value)
            parts.append(f'"{key}": [\n{lines}\n]')
        else:
            parts.append(f'"{key}": {json.dumps(value)}')
    return "{\n" + ",\n".join(parts) + "\n}\n"


def main(argv: Sequence[str]) -> int:
    if len(argv) != 1:
        raise SystemExit("usage: python -m tests.unit.change.random_order_fixture PROGRAM")
    text = written(stored(load(Path(argv[0]))))
    STORED.write_text(text, encoding="utf-8")
    print(f"{STORED.name}: {len(text)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
