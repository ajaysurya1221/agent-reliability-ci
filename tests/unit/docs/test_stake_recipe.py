"""Check the stake example and its all-tied PASS rounds against ARCI."""

import re
from fractions import Fraction
from pathlib import Path

import pytest

from arci.outcomes import load_rule
from arci.suite_stats import SuiteRule, never_differs_pass_round

RECIPE = Path(__file__).resolve().parents[3] / "docs/recipes/verdict.md"


@pytest.mark.parametrize(
    ("stakes", "first_round", "noisy_pass"),
    [(("1/4", "1/2"), 7, "76.2%"), (("1/4", "1/2", "3/4"), 5, "71.9%")],
)
def test_stake_tradeoff(stakes: tuple[str, ...], first_round: int, noisy_pass: str) -> None:
    rule = SuiteRule(
        alpha=Fraction(1, 20),
        delta=Fraction(1, 10),
        stakes=tuple(map(Fraction, stakes)),
        n_cells=12,
        max_rounds=30,
    )
    assert never_differs_pass_round(rule) == first_round
    label = f"`{', '.join(stakes)}`"
    if stakes == ("1/4", "1/2"):
        label += " (default)"
    assert f"| {label} | round {first_round} | {noisy_pass} |" in RECIPE.read_text("utf-8")


def test_stake_example_loads(tmp_path: Path) -> None:
    (example,) = re.findall(r"^```yaml\n(stakes:\n[\s\S]*?)^```$", RECIPE.read_text("utf-8"), re.M)
    path = tmp_path / "rule.yaml"
    path.write_text(
        "schema_version: arci-outcomes/1\nsuite_id: recipe\ntasks: [one]\n"
        "fixed_before_runs: true\n" + example,
        encoding="utf-8",
    )
    assert load_rule(path).stakes == ("1/4", "1/2")
