"""Verify all hashed rows against the supplied installation without following home symlinks."""
import base64
import csv
import hashlib
from pathlib import Path

ROOT = Path(".work/arci-3.0.0")
SITE = ROOT / "lib/python3.14/site-packages"
REC = SITE / "agent_reliability_ci-3.0.0.dist-info/RECORD"

def verify():
    hashed = 0
    errors = []
    unhashed = []
    for name, digest, size in csv.reader(REC.read_text().splitlines()):
        path = SITE / name
        if not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("RECORD member outside installation")
        if not digest:
            unhashed.append(name)
            continue
        algo, encoded = digest.split("=", 1)
        data = path.read_bytes()
        actual = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        hashed += 1
        if algo != "sha256" or actual != encoded or len(data) != int(size):
            errors.append(name)
    print(f"RECORD: {hashed} hashed files, {len(errors)} mismatches, {len(unhashed)} unhashed.")
    if errors or unhashed != [str(REC.relative_to(SITE))]:
        raise ValueError((errors, unhashed))
    return hashed

if __name__ == "__main__":
    verify()
