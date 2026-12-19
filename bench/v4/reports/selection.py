"""Render a previously authenticated selection without conducting a new trial."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from bench import ledger_study as ledger
from bench.frontier import report, selection
from bench.night_eval_stats import Row
from bench.v4 import planning, publication, rehearsal, scoreboard, screen

PANELS = {
    "mixed": "Dedicated",
    "single": "Single design",
    "outside": "Embedded",
    "homogeneous": "Homogeneous",
    "transfer": "Transfer",
    "transition": "Alternating",
    "transport": "Transport",
    "stress": "Stress",
    "historical": "Historical",
}
HERE = screen.HERE


def pooled(sections: Mapping[str, Row]) -> list[str]:
    rows = []
    for key, panel in PANELS.items():
        if key not in sections:
            continue
        entry = sections[key]
        arms = entry["scores"]["all"]["methods"]
        cols = [panel, f"{arms['hybrid']['count']:,} / {entry['campaigns']:,}"]
        for name in scoreboard.ARMS:
            cols.append(f"{arms[name]['pct']:.3f} / {entry['accounts'][name]['mean']:.3f}")
        cols.extend((f"{arms['K10']['pct']:.3f}", f"{arms['K10']['gap_pp']:+.3f}"))
        rows.append("| " + " | ".join(cols) + " |")
    return rows


def details(positions: list[Row]) -> list[str]:
    k10 = selection.read(HERE / "k10-dev.json")
    expected = selection.read(HERE / "planning.json")["consumed"]["k10-dev.json"]["sha256"]
    if rehearsal.hash_input(HERE / "k10-dev.json") != expected or k10["launches"] != 20:
        raise ValueError("changed K10 diagnostic")
    base = selection.read(HERE.parent / "low_limits.json")
    adaptive = selection.read(HERE.parent / "frontier/bounds.json")
    unseen = set(k10["cells"])
    rows = []
    for item in positions:
        law = item["key"].removeprefix("loss_curve/")
        n = item["exposures"]
        if n != 14400 or law not in unseen or item["counts"]["K10"][0] != 20 * n:
            raise ValueError("unexpected exposure, law or K10 cost")
        unseen.remove(law)
        name, q = law.rsplit("/", 1)
        side = 1 if int(q) < 4 else 2
        study = k10["cells"][law]
        if study["correct"] != ("PASS" if side == 1 else "BLOCK"):
            raise ValueError("incorrect direction")
        cols = [name + f"/{int(q) / 4:.2f}\u00d7"]
        for arm in scoreboard.ARMS:
            counts = item["counts"][arm]
            spend = Fraction(counts[0], n)
            scale = scoreboard.ceiling(base, adaptive, law, (spend - 1) / 2)
            pct = 100 * counts[side] / n
            cols.append(f"{pct:.3f} / {float(spend):.3f} / {pct * scoreboard.UNITS / scale:.1f}")
        cols.append(f"{100 * item['counts']['K10'][side] / n:.3f}")
        for ref in ("raw", "matched"):
            hits = study["alternative"][study["correct"]][ref]
            cols.append(f"{100 * hits / k10['draws_per_split']:.3f}")
        rows.append("| " + " | ".join(cols) + " |")
    if unseen or len(rows) != 24:
        raise ValueError("incomplete roster")
    return rows


def render(root: Path, digest: str) -> str:
    """Require the compact result digest witnessed on a complete external replay."""
    if publication.audit(root) != "requires complete signed-beacon replay":
        raise ValueError("incomplete publication")
    data = selection.read(root / "result.json")
    reg = selection.read(root / "registration.json")
    number = reg["protocol"]["round"]
    capture = (root / "api.drand.sh.json").read_bytes()
    if capture != (root / "api2.drand.sh.json").read_bytes() or ledger.digest(data) != digest:
        raise ValueError("changed witnessed evidence")
    expected = screen.decision(
        reg,
        selection.read(root / "activity.json")["after"],
        screen.parse_capture(capture, number)["randomness"],
        sha256(capture).hexdigest(),
        data["studies"],
    )
    if ledger.encode(data) != ledger.encode(expected):
        raise ValueError("changed selection decision")
    sections = {k: report.audit_section(k, {0: v}) for k, v in data["studies"].items()}
    accounts = [s["accounts"]["hybrid"] for s in sections.values()]
    campaigns = sum(s["campaigns"] for s in sections.values())
    spent = sum(a["launches"] for a in accounts)
    if campaigns != screen.GOAL or set(sections) != set(PANELS):
        raise ValueError("incomplete selection")
    decision = "Retire this proposal." if data["failures"] else "Advance to confirmation only."
    lines = [
        "# Bellman gate 5 · one-shot screen",
        "",
        (
            f"**{decision}** The released rule stays in place. These are point checks. No "
            "qualification, live authorization or release follows from them."
        ),
        "",
        (
            f"The [registration](evidence/registration.json) used round {number}. The [full "
            f"receipt](evidence/result.json) has compact SHA-256 `{digest}`. Authenticate "
            "the [replay](SCREEN.md) separately."
        ),
        "",
        (
            f"Bellman spent {spent:,} launches across {campaigns:,} campaigns, averaging "
            f"{spent / campaigns:.4f}. Largest debit {max(a['maximum'] for a in accounts)}. "
            "Maximum prefix and rolling excess over 20K were "
            f"{max(a['prefix'] for a in accounts)} and {max(a['window'] for a in accounts)}."
        ),
        "",
        "## Primary and secondary panels",
        "",
        (
            "Each ARCI column gives correct decisions (%) and mean launches over all "
            "admissions including discovery. Raw K10 uses 20. The last column gives "
            "Bellman minus raw K10 in percentage points. Negative values identify losses. "
            "The embedded score counts eligible positions only."
        ),
        "",
        (
            "| Panel | Scored / admitted | Bellman | PR #95 | Ledger Apex | Released + "
            "ledger | Raw K10 % | Gap |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        *pooled(sections),
        "",
        "## Registered checks",
        "",
        (
            "| Panel / subset | Against | Correct difference / scored | Gap in points | "
            "Required | Outcome |"
        ),
        "|---|---|---:|---:|---:|---|",
    ]
    missed = 0
    for key, g, method, floor in (*planning.CHECKS, ("transport", "all", "pr95", -1)):
        ref = sections[key]["scores"][g]["methods"][method]
        delta, n = ref["paired_sum"], ref["count"]
        ok = delta > 0 if floor == 0 else 100 * delta >= floor * n
        missed += int(not ok)
        subset = (
            g.replace("q2", " 0.50\u00d7").replace("q3", " 0.75\u00d7").replace("q5", " 1.25\u00d7")
        )
        label = {"apex": "Ledger Apex", "pr95": "PR #95", "released": "Released + ledger"}[method]
        lines.append(
            f"| {PANELS[key]} / {subset.strip()} | {label} | {delta:+,} / {n:,} | "
            f"{100 * delta / n:+.4f} | {'> 0' if floor == 0 else f'≥ {floor}'} | "
            f"{'Met' if ok else 'Miss'} |"
        )
    if missed != len(data["failures"]):
        raise ValueError("disagreement with registered scoring")
    lines += [
        "",
        "## All dedicated laws",
        "",
        (
            "Each entry gives correct decisions (%), mean launches and percent of the "
            "modeled ceiling **if expected cost equals observed spend**. See the [bound "
            "limitations](SCOREBOARD.md). Each row has 14,400 screened campaigns. Some "
            "laws average more than 20. The original 1,084 per-law tests require a "
            "separate confirmation."
        ),
        "",
        (
            "Paired raw K10 shares the screen draws. The two right columns are a separate, "
            "frozen development diagnostic at 20 launches. The fit targets ARCI's "
            "directional alpha on each tilted boundary. It missed some validation targets "
            "and offers no composite or anytime guarantee. See the [calibration "
            "record](README.md)."
        ),
        "",
        (
            "| Law / tasks / margin / loss | Bellman | PR #95 | Ledger Apex | Released + "
            "ledger | Paired raw K10 % | Separate raw K10 % | Separate alpha-fitted K10 % |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        *details(data["studies"]["mixed"]["panels"][0]["positions"]),
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--digest", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    content = render(HERE / "evidence", args.digest)
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        out.write(content)


if __name__ == "__main__":
    main()
