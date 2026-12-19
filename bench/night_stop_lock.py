"""Reconstruct the compact continuation lock from development receipts.

The final choices in PICKS are manual. They are not a holdout, a max-power
certificate, or an estimate of performance after correcting for selection.
Review scripts use fresh streams. Old panels and all simulated tuning laws
remain development evidence only.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from typing import Any

from bench.night_stop_fit import decode
from bench.night_stop_model import LABEL, LOOKS
from bench.tuned.archive import dump, read

HERE = Path(__file__).resolve().parent
# (tasks, margin points) -> receipt name and fitted condition.
PICKS = {
    (100, 2): ("night_stop_ext_100_2_f.json", "light-support"),
    (100, 3): ("night_stop_ext_100_3_f.json", "priority-tiers"),
    (200, 2): ("night_stop_ext_200_2_f.json", "focus-rare"),
    (200, 3): ("night_stop_ext_200_3.json", "arms"),
}


def build() -> dict[str, Any]:
    designs: dict[str, Any] = {}
    for (n, m), (receipt, name) in PICKS.items():
        raw = read(HERE / receipt)
        if (raw["n"], raw["m"]) != (n, m) or raw["eligible_for_ci"] is not False:
            raise ValueError("unexpected source")
        original = raw["variants"][name]["controller"]
        profile, trees = decode(n, m, original)
        designs[f"{n}:{m}"] = dict(
            digest=original["digest"],
            profile=profile._asdict(),
            trees=trees,
            receipt=receipt,
            condition=name,
            receipt_sha256=sha256(dump(raw)).hexdigest(),
        )
    return dict(version=LABEL, looks=LOOKS, designs=designs, eligible_for_ci=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    payload = dump(build())
    with args.out.open("xb") as f:
        f.write(payload + b"\n")
    print(sha256(payload).hexdigest())
