"""Replay the researcher's 12,000 exact decisions using the native kernel.

The versioned receipt holds SHA-256 of ordered (verdict, round, held) triples
matched one by one against cv_exact.exact_sparse on the check streams.
The reference source is identified in that file. Replaying requires only
the local historical manifest, the isolated validator and those digests.
"""

from __future__ import annotations

import json
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any

from arci.change_tuned import TunedRule, TunedState, build_rule
from arci.schema import Verdict
from bench.centered_worlds import draw, panel_array
from bench.sparse_arrays import DESIGNS
from bench.tuned_history import history, load

SHAPES = ("identical", "uniform_2m", "swap_zero", "uniform_m", "conc_det_m", "swap_plus_m")
CODES = {Verdict.PASS: 1, Verdict.BLOCK: -1, Verdict.INCONCLUSIVE: 0}


def replay(rule: TunedRule, a: Any, b: Any) -> tuple[int, int, bool]:
    state = TunedState(rule, study_variant="centered")
    for old, new in zip(a, b, strict=True):
        verdict = state.step_pairs(
            list(zip(old.astype(int).tolist(), new.astype(int).tolist(), strict=True))
        )
        if state.held or verdict != Verdict.INCONCLUSIVE:
            break
    return CODES[state.verdict], state.round, state.held


def verify() -> int:
    np = import_module("numpy")
    reference = json.loads(
        Path(__file__).with_name("center_oracle_results.json").read_text("utf-8")
    )
    blobs = load()
    count = 0
    for design in DESIGNS:
        panel = panel_array(history(blobs, design.cell).subset(design.tasks))
        rule = build_rule(
            "oracle",
            [f"t{i:03d}" for i in range(design.tasks)],
            20,
            margin=str(design.margin),
            centered=True,
        )
        for shape in SHAPES:
            label = f"centering-verify|check|{design.cell}|{design.tasks}|{design.points}|{shape}"
            seed = int.from_bytes(sha256(label.encode()).digest()[:16], "big")
            pa, pb = draw(design, shape, panel, np.random.default_rng(seed), 250, verifier=True)
            records = [replay(rule, a, b) for a, b in zip(pa, pb, strict=True)]
            actual = sha256(json.dumps(records).encode()).hexdigest()
            if len(records) != 250 or actual != reference["decision_hashes"][design.name][shape]:
                raise ValueError(f"oracle mismatch for {design.name} {shape}")
            count += len(records)
    if count != 12000:
        raise ValueError("incomplete oracle replay")
    return count


if __name__ == "__main__":
    print(f"{verify()} ordered decisions verified against the research receipt")
