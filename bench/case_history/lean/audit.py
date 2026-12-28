"""Check the report of Lean for Audit.lean: every module, every named theorem, no other axiom.

    python -m bench.case_history.lean.audit LOG

LOG is what `lake env lean Audit.lean` printed. Lean itself stops at an axiom that is not allowed.
This checks its report once more, and that nothing is missing from it. It also refuses the debug
options of Lean, because one of them lets a theorem in that Lean has not checked.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# The axioms of ordinary mathematics in Lean. An unfinished proof would show sorryAx here.
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
# The rule, and the theorems that README.md names.
MAIN = {
    "Arci.run",
    "Arci.case_history",
    "Arci.at_margin",
    "Arci.contract_verdict",
    "Arci.known_while_open",
    "Arci.coin_for_each_case",
    "Arci.OneCoin.one_coin_for_all_cases",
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


def refuse_debug_options(name: str, source: str) -> None:
    if option := re.search(r"\bdebug\.\w+", source):
        raise SystemExit(f"{name} uses the option {option[0]}")


def main() -> None:
    inside = sorted((ROOT / "Arci").rglob("*.lean"))
    for path in (*inside, *ROOT.glob("*.lean"), ROOT / "lakefile.toml"):
        refuse_debug_options(path.name, path.read_text())
    modules = {"Arci", "Main"} | {
        ".".join(source.relative_to(ROOT).with_suffix("").parts) for source in inside
    }
    number = check((ROOT / "Audit.lean").read_text(), modules, Path(sys.argv[1]).read_text())
    print(f"Checked {number} axiom reports for {len(modules)} modules.")


if __name__ == "__main__":
    main()
