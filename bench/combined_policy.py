"""Single research policy registered for the four-design replication."""

from __future__ import annotations

from hashlib import sha256
from types import ModuleType

from bench import edge_eval, edge_predict, next_best, next_eval, night_eval, v21
from bench.night_eval_cells import ROOT

# Preserve the exact component code from the two completed studies.
INPUTS = "83dbe862da040e13a5bc9dfab59417a537bd2f12d92ed3375f96b9eb645d41e9"
DESIGNS = {
    "100:2": "20b7d69faef50a6baf6f82b3ee293afe51b06458861831def7617d1439cf07b2",
    "100:3": "24b7a90625c8d8b85fce4a9d728b5455e2aa4d0a90e3a21faee3e1bef58bc5a0",
    "200:2": "2cc3de046d5b6adac24c2dca9b67ba7e66d8585c51d6618c1f8680665ff21b71",
    "200:3": "d47b25955c7d04eceb64661637adf53efa74180a789bf395d295f458da910e1b",
}


def choose(n: int, points: int) -> ModuleType:
    key = f"{n}:{points}"
    if type(n) is not int or type(points) is not int or key not in DESIGNS:
        raise ValueError("unsupported research design")
    module = edge_predict if key == "100:2" else next_best
    if module.policy(n, points).digest != DESIGNS[key]:
        raise ValueError("unregistered policy")
    return module


def policy(n: int, points: int) -> edge_predict.Policy | v21.Policy:
    return choose(n, points).policy(n, points)


def state(n: int, points: int) -> edge_predict.State | v21.State:
    return choose(n, points).state(n, points)


def decision() -> dict[str, str]:
    if set(DESIGNS) != set(next_eval.DESIGN_KEYS):
        raise ValueError("incomplete decision")
    return {f"{n}:{m}": policy(n, m).digest for n, m in next_eval.DESIGNS}


def sources() -> dict[str, str]:
    pins, _ = edge_eval.provenance()
    if night_eval.digest(pins) != INPUTS:
        raise ValueError("previously scored components changed")
    for ref in ("bench/combined_policy.py", "bench/combined_eval.py", "bench/COMBINED_PROTOCOL.md"):
        path = ROOT / ref
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid registration input")
        pins[ref] = sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return dict(sorted(pins.items()))
