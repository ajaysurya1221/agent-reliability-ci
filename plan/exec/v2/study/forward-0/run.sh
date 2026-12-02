#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B forward0.py --out output
