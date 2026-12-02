"""ADR 0025 item 10. Evaluate and replay the entire registered 100000-pair prefix."""

import re
import shlex
from decimal import ROUND_DOWN, Decimal, localcontext
from pathlib import Path

from arci.change_rule import ChangeDecision
from arci.cli import main


def test_extreme_denominators_and_full_round_prefix(tmp_path: Path) -> None:
    # D=-0.1 throughout, close to the main margin. A tiny floor produces
    # wealth beyond the interpreter's integer-to-string digit limit before the cap.
    tasks = [f"t{i:03d}" for i in range(100)]
    inventory = tmp_path / "inventory.csv"
    inventory.write_text("task_id,outcome\n" + "".join(f"{t},pass\n" for t in tasks))
    cmd = shlex.join(["cp", str(inventory), "{out}"])
    root = tmp_path / "registration"
    assert (
        main(
            [
                "check-change",
                "--baseline",
                cmd,
                "--candidate",
                cmd,
                "--format",
                "csv",
                "--cluster",
                "round",
                "--margin",
                "1000000/9999999",
                "--floor",
                "1/9999999",
                "--max-rounds",
                "1000",
                "--plan-only",
                "--out-dir",
                str(root),
            ]
        )
        == 0
    )
    args = ["verdict", str(root / "rule.yaml")]
    for arm in ("baseline", "candidate"):
        path = tmp_path / f"{arm}.csv"
        with path.open("w") as stream:
            print("task_id,outcome,round", file=stream)
            for r in range(1, 1001):
                for i, task in enumerate(tasks):
                    value = "fail" if arm == "candidate" and i < 10 else "pass"
                    print(f"{task},{value},{r}", file=stream)
        args.extend(["--" + arm, str(path)])
    sealed = tmp_path / "sealed.json"
    assert main([*args, "--json", str(sealed)]) == 2
    decision = ChangeDecision.model_validate_json(sealed.read_bytes())
    assert decision.validate_seal() and len(decision.history) == decision.stopped_at_round == 1000
    assert sum(t.pairs for t in decision.tasks) == 100000
    for look in decision.history:
        for c in (look.main_pass, look.main_block, look.floor_pass, look.floor_block):
            assert c and re.fullmatch(r"[1-9]\.\d{5}e[+-]\d{2,}", c.wealth)
    floor = decision.history[-1].floor_pass
    assert floor and floor.crossed and int(floor.wealth.split("e")[1]) > 4300
    # Independent six-digit truncation of the mixture for C=0.9 in all 1000 rounds.
    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_DOWN
        excess = Decimal("0.9") * 9999999 - 1
        mixture = ((1 + excess / 4) ** 1000 + (1 + excess / 2) ** 1000) / 2
        assert floor.wealth == format(mixture, ".5e")
    replayed = tmp_path / "replayed.json"
    assert main([*args, "--json", str(replayed)]) == 2
    assert replayed.read_bytes() == sealed.read_bytes()
