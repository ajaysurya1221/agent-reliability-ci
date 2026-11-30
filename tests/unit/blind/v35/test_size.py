import os
import subprocess
from fractions import Fraction as F
from pathlib import Path

from cli_support import PYTHON, SCRIPT, Campaign, invoke, status
from oracle import displayed_wealth, looks


def test_hundred_thousand_pairs_full_prefix_replay(tmp_path: Path) -> None:
    # Round means very close to both nulls, with a one-task variation on
    # alternate rounds. Wealth must be formatted and replay the entire cap.
    cap = 40
    n = 2500
    margin, floor = F(8_000_000, 9_999_999), F(1_000_000, 9_999_999)
    row = "L" * 2000 + "T" * 250 + "F" * 250
    rows = [row if r % 2 else row[:-1] + "W" for r in range(cap)]
    expected = list(looks(rows, cap, cluster="round", margin=margin, floor=floor))
    assert len(expected) == cap and expected[-1].verdict == "INCONCLUSIVE"
    assert n * len(expected) == 100_000
    c = Campaign(tmp_path, rows)
    status(
        c.run(
            "--cluster",
            "round",
            "--margin",
            str(margin),
            "--floor",
            str(floor),
            "--max-rounds",
            str(cap),
            "--plan-only",
        ),
        0,
    )
    # Imported prefixes are a public entry point. Generating them directly
    # avoids running forty overlapping full-prefix verifications in check-change.
    args: list[str | Path] = ["verdict", c.path / "rule.yaml"]
    for arm in ("baseline", "candidate"):
        args.append("--" + arm)
        for r in range(1, cap + 1):
            output = tmp_path / f"{arm}-{r}.jsonl"
            subprocess.run(
                [PYTHON, "-S", SCRIPT, c.config, output, "test", "test"],
                cwd=tmp_path,
                env={**os.environ, "ARCI_CHANGE_ARM": arm, "ARCI_CHANGE_ROUND": str(r)},
                timeout=5,
                check=True,
                capture_output=True,
            )
            args.append(output)
    result = status(invoke(tmp_path, *args), 2)
    assert f"through round {cap} of {cap}" in result
    for component, exact in expected[-1].wealth.items():
        label = component.replace("_", " ").lower()
        line = next(
            line
            for line in result.splitlines()
            if line.lower().startswith(label) and "wealth" in line
        )
        shown = F(line.split("wealth ")[1].split(",")[0])
        assert shown == displayed_wealth(exact)
