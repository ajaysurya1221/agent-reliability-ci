"""The tables in results/ and the main numbers in the README follow from the grades in results/.

Of the replays, only two samples are checked, because all of them take minutes.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping

import pytest

from bench.decafclaw_history import report
from bench.decafclaw_history.report import Run

TABLES = (report.RESULTS / "TABLES.md").read_text(encoding="utf-8")
README = (report.HERE / "README.md").read_text(encoding="utf-8")
TEXT = " ".join(README.split())
SLOW = ("Replays of each change as it was, and undone", "Replays at the hardest point")


Losses = dict[str, tuple[str, report.Loss]]


def checked(samples: Mapping[str, Run]) -> Losses:
    """The first verdict on each sample, and the loss there."""
    said = {
        name: [report.verdicts()[run]["verdict"] for run in report.runs_of(name)]
        for name in samples
    }
    return {
        name: (
            next(verdict for verdict in said[name] if verdict in report.VERDICTS),
            report.loss(run),
        )
        for name, run in samples.items()
    }


def printed(title: str) -> list[str]:
    _, _, rest = TABLES.partition(f"\n## {title}\n\n")
    return rest.partition("\n\n## ")[0].rstrip("\n").splitlines()


@pytest.mark.parametrize("title", [title for title in report.TABLES if title not in SLOW])
def test_a_table_follows_from_the_grades(title: str) -> None:
    assert printed(title) == report.TABLES[title]()


@pytest.mark.parametrize("name", ["999a09cd", "a4d0d42f-haiku-to-luna"])
def test_a_replay_follows_from_the_grades(name: str) -> None:
    run = (report.references() | report.providers())[name]
    assert report.replay_row(name, run) in printed(SLOW[0])
    margin = report.exact_loss(run)
    shares, _ = report.replay(run, f"{name} at its own loss", margin)
    wrong = " | ".join(f"{shares.get(verdict, 0):.1%}" for verdict in ("PASS", "BLOCK"))
    assert f"| `{name}` | {float(100 * margin):.2f} | {wrong} |" in printed(SLOW[1])


def test_the_words_of_the_tables() -> None:
    assert f"\n\n{report.WORDS}\n\n## In short\n" in TABLES


def test_the_readme_has_the_short_table() -> None:
    assert "\n".join(report.TABLES["In short"]()) in README


def test_the_readme_has_the_right_verdicts_and_losses() -> None:
    plan, later = checked(report.references()), checked(report.providers())
    count = Counter(verdict for verdict, _ in (plan | later).values())
    assert count == {"PASS": 33, "BLOCK": 6, "INCONCLUSIVE": 12}
    assert "none of the 39 verdicts that we could check was wrong" in TEXT
    assert "33 were PASS and 6 were BLOCK" in TEXT
    # The plan: every PASS has a small loss, and no mean loss is 5 points or more.
    assert f"{max(true.mean for verdict, true in plan.values() if verdict == 'PASS'):.1f}" == "2.4"
    assert max(true.mean for _, true in plan.values()) < 5
    assert sum(true.high >= 5 for _, true in plan.values()) == 3
    prompts = {name: run for name, run in plan.items() if "-to-" not in name}
    assert len(prompts) == 34
    assert sum(verdict == "PASS" for verdict, _ in prompts.values()) == 30
    assert sum(true.mean <= 0 for _, true in prompts.values()) == 17
    # The switches that came later.
    blocks = [true.mean for verdict, true in later.values() if verdict == "BLOCK"]
    assert (f"{min(blocks):.1f}", f"{max(blocks):.1f}", len(blocks)) == ("7.2", "12.7", 6)
    assert sum(true.mean >= 5 for _, true in later.values()) == 12
    assert sum(true.low > 5 for _, true in later.values()) == 11
    missed = sorted(true.mean for verdict, true in later.values() if verdict == "INCONCLUSIVE")
    assert [f"{points:.1f}" for points in missed] == [
        "2.9",
        "6.5",
        "6.6",
        "6.7",
        "7.0",
        "9.1",
        "10.6",
    ]


def test_the_readme_has_the_right_losses_of_the_judge() -> None:
    exact = {name: run for name, run in report.references().items() if report.loss(run).mean > 0}
    assert len(exact) == 18
    for way, slope in (("opinion", "0.57"), ("key", "0.82")):
        judged = report.references(way)
        seen = [
            (report.loss(run).mean, report.loss(judged[name]).mean) for name, run in exact.items()
        ]
        assert f"{sum(x * y for x, y in seen) / sum(x * x for x, _ in seen):.2f}" == slope
    assert "1 point of loss shows as 0.57 with `opinion` and as 0.82 with `key`" in TEXT
