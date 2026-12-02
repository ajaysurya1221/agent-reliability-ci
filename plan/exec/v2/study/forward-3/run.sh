#!/bin/sh
set -eu
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" -B forward3.py --out output
