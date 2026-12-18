"""Validate the recorded source digest and the single audited Ruff spacing change."""

from hashlib import sha256
from pathlib import Path

RECORDED = "abbac5f2559082de615944353427b7cf115f39e99cae39e60c16390fc5bea0b7"
FORMATTED = "f8bacc7fb103511de0339c56f64890cf1229d72f0acacd3ce834404c6fa54289"


def check_scalar(path: Path, expected: str) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError("changed scalar implementation")
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    current = sha256(raw).hexdigest()
    if current == expected:
        return
    # The recorded bytes in cbf0c701 precede formatting. Never rewrite evidence.
    if expected != RECORDED or current != FORMATTED:
        raise ValueError("changed scalar implementation")
    earlier = raw.replace(b"len(row) != 2", b"len(row)!=2", 1)
    if sha256(earlier).hexdigest() != expected:
        raise ValueError("unexpected source difference")
