#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B stakes.py --out output
