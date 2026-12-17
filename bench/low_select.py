"""One deterministic integer choice on the registered selection streams."""

from __future__ import annotations

from bench import ledger_study as ls
from bench import low_policy as lp
from bench.night_eval_stats import Row

FINALISTS = ("steady", "flex", "guard")


def policy(name: str) -> str:
    if name not in FINALISTS:
        raise ValueError("unknown finalist")
    return ls.digest(["low-disagreement/1", name, lp.RULES[name], lp.TABLE_DIGEST, 16, 12, 60, 0])


def admissible(summary: dict[str, Row]) -> bool:
    low = summary["low"]
    score = low["groups"]["all"]
    if (
        score["candidate"]["correct"] <= score["prior"]["correct"]
        or 4 * low["active"] < 3 * score["candidate"]["draws"]
    ):
        return False
    if any(s["max_excess"] > 60 for s in summary.values()):
        return False
    for key in ("stress", "historical", "other"):
        group = summary[key]
        rows = group["cells"]
        if any(
            4 * (r["launches"]["candidate"] - r["launches"]["prior"]) > group["streams"]
            for r in rows
        ):
            return False
        if key != "other":
            pair = group["groups"]["all"]
            if (
                500 * (pair["prior"]["correct"] - pair["candidate"]["correct"])
                > pair["prior"]["draws"]
            ):
                return False
    return True


def select(results: dict[str, dict[str, Row]]) -> str:
    if set(results) != set(FINALISTS):
        raise ValueError("wrong contenders")

    def rank(name: str) -> tuple[int, int]:
        x = results[name]["low"]["groups"]["all"]["candidate"]
        return int(x["correct"]), -int(x["launches"])

    allowed = [k for k in FINALISTS if admissible(results[k])]
    if not allowed:
        raise ValueError("no finalist qualified for confirmation")
    return max(allowed, key=rank)
