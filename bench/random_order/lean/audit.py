"""Check the report of Lean for Audit.lean: every module, every named theorem, no other axiom.

    python -m bench.random_order.lean.audit LOG

LOG is what `lake env lean Audit.lean` printed. Lean itself stops at an axiom that is not allowed.
This checks its report once more, and that nothing is missing from it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# The axioms of ordinary mathematics in Lean. An unfinished proof would show sorryAx here.
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
# The rule, and the principal results in STATEMENTS.md.
MAIN = {
    "Arci.random_order",
    "Arci.at_margin",
    "Arci.not_before_round_six",
    "Arci.random_order_counts",
    "Arci.random_order_plainCounts",
    "Arci.random_order_everyCase",
    "Arci.random_order_forecasts",
    "Arci.not_empty",
    "Arci.frame",
    "Arci.frame_at_margin",
    "Arci.frame_not_before_round_six",
    "Arci.run",
    "main",
}


def split(names: str) -> set[str]:
    return {name.strip() for name in names.split(",") if name.strip()}


def check(audit: str, modules: set[str], log: str) -> int:
    """The number of checked axiom reports. SystemExit if one is missing or says too much."""
    requested = set(re.findall(r"^#print axioms (\S+)", audit, re.M))
    if missing := MAIN - requested:
        raise SystemExit(f"Audit.lean does not ask for {sorted(missing)}")
    found = re.search(r"Project modules \[([^\]]*)\]", log)
    if not found or split(found[1]) != modules:
        raise SystemExit("Lean did not audit exactly the modules in this folder")
    if "Audited " not in log:
        raise SystemExit("the audit of all declarations is missing")
    seen: set[str] = set()
    for name, axioms in re.findall(
        r"'([^']+)' (?:depends on axioms:\s*\[([^\]]*)\]|does not depend on any axioms)", log
    ):
        if extra := split(axioms) - ALLOWED:
            raise SystemExit(f"{name} uses the unexpected axioms {sorted(extra)}")
        seen.add(name)
    if requested != seen:
        raise SystemExit(f"missing or unexpected axiom reports: {sorted(requested ^ seen)}")
    return len(seen)


def modules_in(root: Path) -> set[str]:
    """Every Lean file has to be part of the proof, except the two programs that check it."""
    sources = [*root.glob("*.lean"), *root.glob("[!.]*/**/*.lean")]
    names = {".".join(path.relative_to(root).with_suffix("").parts) for path in sources}
    return names - {"Audit", "Recheck"}


def main() -> None:
    modules = modules_in(ROOT)
    number = check((ROOT / "Audit.lean").read_text(), modules, Path(sys.argv[1]).read_text())
    print(f"Checked {number} axiom reports for {len(modules)} modules.")


if __name__ == "__main__":
    main()
