#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B forward1.py --out output
