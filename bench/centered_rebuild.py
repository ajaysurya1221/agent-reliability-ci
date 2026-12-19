"""Cold rebuild of the historical Centered v2 tables from pinned panel inputs."""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
import zlib
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from pathlib import Path

from bench.tuned.archive import dump, read, write
from bench.v8_release import SEAL, decision

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    "v8_train --out runs/v8-dev-a",
    "v8_train --out runs/v8-dev-b --mode fine --fit 2400 --dev 900",
    "v8_train --out runs/v8-dev-c --mode plain --jobs 2",
    "v8_train --out runs/v8-dev-d --mode delayed --jobs 2",
    "v8_select --out runs/v8-search-a --steps 1060 --reps 280 --review 2900",
    "v8_select --out runs/v8-search-b --initial runs/v8-search-a"
    " --steps 1430 --reps 410 --review 4050",
    "v8_refine --out runs/v8-final",
    "v8_refine --assemble runs/v8-final --out runs/v8-choice",
    "v8_freeze --source runs/v8-choice --lock rebuilt.json --module rebuilt.py",
)
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")


def environment() -> dict[str, str]:
    blas = import_module("numpy").show_config(mode="dicts")["Build Dependencies"]["blas"]
    return {
        "python": platform.python_version(),
        **{p: version(p) for p in ("numpy", "scipy", "agentstats")},
        "blas": blas["version"],
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
    }


def run(dest: Path) -> None:
    reference = read(ROOT / "bench" / "v8_lock.json")
    decision()
    env = environment()
    if env != read(ROOT / "bench" / "centered_environment.json"):
        raise ValueError(f"historical rebuild environment mismatch: {env}")
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "runs").mkdir()
    # The historical recipe addresses banks and source fingerprints relative to cwd.
    # Feed freeze only the verified source inputs. Never copy a pre-existing bank.
    for name in (*reference["sources"], "bench/v8_protocol.json"):
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
    child = dict(os.environ, **dict.fromkeys(THREADS, "1"))
    child["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT), str(ROOT / "src"), *filter(None, os.getenv("PYTHONPATH", "").split(os.pathsep))]
    )
    for step in STEPS:
        print(step, flush=True)
        subprocess.run(
            [sys.executable, "-B", "-m", *("bench." + step).split()],
            check=True,
            cwd=dest,
            env=child,
        )
    lock = sha256(dump(read(dest / "rebuilt.json"))).hexdigest()
    module = sha256((dest / "rebuilt.py").read_bytes()).hexdigest()
    decision()
    ok = lock == SEAL and module == reference["module_sha256"]
    write(
        dest / "receipt.json",
        dict(
            environment=env,
            threads=dict.fromkeys(THREADS, 1),
            steps=STEPS,
            canonical_lock=lock,
            module_sha256=module,
            matches=ok,
        ),
    )
    if not ok:
        raise ValueError("rebuild mismatch, original evidence left intact")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    run(parser.parse_args().destination.resolve())
