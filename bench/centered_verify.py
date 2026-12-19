"""Read only a pinned aggregate JSON member, replay its 32 power cells locally."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from bench.centered_dev import panels
from bench.centered_paths import paths
from bench.centered_worlds import POWER, Result, agentstats, draw, panel_array, seed
from bench.sparse_arrays import DESIGNS, Design
from bench.tuned.archive import write
from bench.tuned.competitor import Gate
from bench.tuned_history import DIGEST, History

MEMBER = "ARCI-research-experiments/centering-verify/cv_sim_5000_20000.json"
SHA256 = "30b995f39370fe57d0130b3ef00a383f974fd228dab802cf2966571f80e628b5"


def verify(item: dict[str, Any], *, sources: dict[str, History]) -> dict[str, Any]:
    np = import_module("numpy")
    d = Design(item["cell"], item["n"], item["pts"])
    shape = item["shape"]
    rng = np.random.Generator(np.random.PCG64(seed(d, shape, "verify")))
    panel = panel_array(sources[d.cell].subset(d.tasks))
    a, b = draw(d, shape, panel, rng, item["reps"], verifier=True)
    answers: dict[str, Result] = {}
    answers["sparse_registered"], num_s = paths(d, "sparse", a, b, checks=2)
    answers["sparse_centred_phi1/2"], num_c = paths(d, "centered", a, b, checks=375)
    answers["agentstats_K10"] = agentstats(d, a, b, Gate(), 10, checks=2)
    for key, r in answers.items():
        summary = dict(
            PASS=int((r.verdict == 1).sum()),
            BLOCK=int((r.verdict == -1).sum()),
            INC=int((r.verdict == 0).sum()),
            launches=int(r.launches.sum()),
            above20=int((r.launches > 20).sum()),
            reps=len(r.verdict),
        )
        if summary != item["methods"][key]:
            raise ValueError(
                f"differs at {d.name}, {shape}, {key}: {summary} vs {item['methods'][key]}"
            )
    print(d.name, shape, "matched", flush=True)
    return dict(design=d.name, shape=shape, audits=dict(sparse=num_s, centered=num_c, K10=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() or args.jobs < 1:
        parser.error("expected new output and positive jobs")
    with ZipFile(args.experiments) as archive:
        if archive.getinfo(MEMBER).file_size > 1_000_000:
            raise ValueError("unexpected verifier file size")
        raw = archive.read(MEMBER)
    if sha256(raw).hexdigest() != SHA256:
        raise ValueError("unknown verifier JSON")
    cases = [row for row in json.loads(raw)["results"] if row["shape"] in POWER]
    expected = {(d, s) for d in DESIGNS for s in POWER}
    actual = {(Design(r["cell"], r["n"], r["pts"]), r["shape"]) for r in cases}
    if actual != expected or len(cases) != len(expected) or any(c["reps"] != 5000 for c in cases):
        raise ValueError("unexpected power cells")
    cases.sort(key=lambda r: (r["n"], r["pts"], r["cell"], r["shape"]))
    worker = partial(verify, sources=panels())
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(worker, cases))
    write(
        args.out,
        dict(
            verifier_sha256=SHA256,
            inventory=DIGEST,
            reps_per_cell=5000,
            matched=["sparse_registered", "sparse_centred_phi1/2", "agentstats_K10"],
            fields=["PASS", "BLOCK", "INC", "launches", "above20", "reps"],
            cells=rows,
        ),
    )


if __name__ == "__main__":
    main()
