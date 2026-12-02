#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B stakes1.py --out output --expect-rounds 205
