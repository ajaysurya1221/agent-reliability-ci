#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B stakes1b.py --out output-1b --expect-rounds 205
