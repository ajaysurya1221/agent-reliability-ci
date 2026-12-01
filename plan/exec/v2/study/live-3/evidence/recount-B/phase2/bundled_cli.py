"""Alternate launcher for use only if the system interpreter is authorized."""
from pathlib import Path
import runpy
import sys

env = Path(".work/arci-3.0.0")
sys.path.insert(0, str(env / "lib/python3.14/site-packages"))
runpy.run_path(str(env / "bin/arci"), run_name="__main__")
