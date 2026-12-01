"""Count registered Shortcut-0 windows on the Live-2 roster.

Use --roster ../live-2/analysis/roster.json --dispositions FILE --out results.json.
Roster paths are relative to the repository containing the registered roster (or the
current directory for a standalone copy). With --only, dispositions may cover the
whole roster or just the selected labels, always in roster order.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any, Literal, Protocol, TypedDict, TypeVar

Row = dict[str, Any]
ANALYSIS = Path(__file__).resolve().parents[1] / "live-2/analysis"
ROSTER_PATH = Path("plan/exec/v2/study/live-2/analysis/roster.json")
READER_SHA256 = "b8737cfa22dc5c15d3d6d7b15adb2679d089b209ce1dca874f82224ee03b1f6e"
IDENTICAL = "identical configuration"
BUILT_IN = "built-in change"
OTHER = "other changes"
MODELS = {
    "g12": "gemma4:12b-mlx-ctx32k",
    "q2": "qwen3.5:2b-nvfp4-ctx32k",
    "q4": "qwen3.5:4b-mlx-ctx32k",
    "q9": "qwen3.5:9b-nvfp4-ctx32k",
}
Q4_NULL = tuple(f"Q4-NULL-{i:02}" for i in range(1, 13))
METADATA = {
    "G-CONTROL": ("Live-1", IDENTICAL, MODELS["g12"]),
    "G-SUBTLE": ("Live-1", OTHER, MODELS["g12"]),
    "G-MIXED": ("Live-1", OTHER, MODELS["g12"]),
    "Claude": ("Live-1", OTHER, "Claude Haiku"),
    "Q9-FLOOR": ("Live-2", IDENTICAL, MODELS["q9"]),
    "G-PLANTED": ("Live-2", BUILT_IN, MODELS["g12"]),
    "G-MIXED-CRIT": ("Live-2", OTHER, MODELS["g12"]),
    **{label: ("Live-2", IDENTICAL, MODELS["q4"]) for label in Q4_NULL},
    **{
        f"size0-{day}-{slot}-{condition}": ("Size-0", IDENTICAL, model)
        for day in ("d1", "d2")
        for slot, model in MODELS.items()
        if day == "d1" or slot != "g12"
        for condition in ("clean", "null")
    },
}
CODES = {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}
TEN_POINTS = Fraction(1, 10)
WIDTHS = (1, 3)
POOL_NOTE = (
    "Pooled shares weight campaigns by the rounds they reached, which ARCI's stopping "
    "made depend on the outcomes. Descriptive only; no interval."
)


class Pair(Protocol):
    @property
    def d(self) -> int | None: ...


class Campaign(Protocol):
    @property
    def tasks(self) -> tuple[str, ...]: ...

    @property
    def rounds(self) -> Mapping[int, Mapping[str, Pair]]: ...


class Window(TypedDict):
    start: int
    end: int
    retained: int
    excluded: int
    gap: str | None
    ten_point: Literal["drop", "rise", "within ten points"] | None
    any_drop: Literal["observed drop", "no observed drop"] | None


class WindowSummary(TypedDict):
    windows: list[Window]
    trailing_rounds_dropped: int
    counts: dict[str, int]


def fraction_text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def read_window(campaign: Campaign, start: int, end: int) -> Window:
    retained = excluded = difference = 0
    for number in range(start, end + 1):
        for pair in campaign.rounds[number].values():
            d = pair.d
            if d is None:
                excluded += 1
            else:
                retained += 1
                difference += d
    window: Window = {
        "start": start,
        "end": end,
        "retained": retained,
        "excluded": excluded,
        "gap": None,
        "ten_point": None,
        "any_drop": None,
    }
    if retained:
        gap = Fraction(difference, retained)
        window["gap"] = fraction_text(gap)
        window["ten_point"] = (
            "drop" if gap <= -TEN_POINTS else "rise" if gap >= TEN_POINTS else "within ten points"
        )
        window["any_drop"] = "observed drop" if gap < 0 else "no observed drop"
    return window


def count_windows(campaign: Campaign, w: int) -> WindowSummary:
    full, trailing = divmod(len(campaign.rounds), w)
    windows = [read_window(campaign, s, s + w - 1) for s in range(1, full * w + 1, w)]
    return window_summary(windows, trailing)


def window_summary(windows: list[Window], trailing: int) -> WindowSummary:
    counts = dict(drop=0, rise=0, within=0, observed_drop=0, empty=0, eligible=0)
    for window in windows:
        reading = window["ten_point"]
        if reading is None:
            counts["empty"] += 1
        else:
            counts["eligible"] += 1
            counts["within" if reading == "within ten points" else reading] += 1
            counts["observed_drop"] += int(window["any_drop"] == "observed drop")
    return {"windows": windows, "trailing_rounds_dropped": trailing, "counts": counts}


def summarize(campaign: Campaign, _rng: object) -> Row:
    inventory = "\n".join(sorted(campaign.tasks)).encode("utf-8")
    return dict(
        task_set=dict(tasks=len(campaign.tasks), id=hashlib.sha256(inventory).hexdigest()[:12]),
        evaluated_rounds=len(campaign.rounds),
        windows={str(w): count_windows(campaign, w) for w in WIDTHS},
    )


def load_reader() -> ModuleType:
    path = ANALYSIS / "depcount.py"
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest() != READER_SHA256:
        raise ValueError("depcount.py differs from the registered SHA-256")
    spec = importlib.util.spec_from_file_location("_shortcut0_depcount", path)
    if spec is None:
        raise ImportError(str(path))
    reader = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = reader  # Required by the reader's dataclasses.
    exec(compile(source, str(path), "exec"), reader.__dict__)
    # count() owns the ordered roster, disposition checks, and reader dispatch.
    # In this private import only, consume each validated campaign with our statistic.
    reader.__dict__["count_campaign"] = summarize
    return reader


def decision_verdict(record: Row, root: Path, fallback: str | None = None) -> str:
    value = record.get("verdict", fallback)
    if value not in CODES:
        raise ValueError(f"{root}: unknown verdict {value!r}")
    return value


def final_verdict(root: Path, row: Row, decision: Row) -> str | None:
    status = row["status"]
    # The pinned readers have verified the stop against the transcript or Size-0
    # decision/execution. Earlier evaluated rounds do not decide a stopped prefix.
    if status == "interrupted-prefix":
        return None
    if status == "error-prefix":
        return "ERROR"
    if row["format"] == "size-0":
        return decision_verdict(decision, root)
    transcript = root / "verdict.txt"
    verdict = None
    if transcript.is_file():
        lines = transcript.read_text(encoding="utf-8").splitlines()
        conclusions = [line for line in lines if line.startswith("VERDICT:")]
        if conclusions:
            verdict = next(
                (v for v, code in CODES.items() if conclusions == [f"VERDICT: {v} (exit {code})"]),
                None,
            )
            if verdict is None:
                raise ValueError(f"{transcript}: invalid verdict line")
    number = row["evaluated_rounds"]
    if number:
        last = decision_verdict(decision, root, verdict)
        if verdict is not None and verdict != last:
            raise ValueError(f"{root}: transcript and last decision disagree")
        verdict = last
    if verdict is None or verdict == "ERROR":
        raise ValueError(f"{root}: missing or inconsistent final verdict for counted campaign")
    return verdict


def crossed(component: object, name: str) -> bool:
    if not isinstance(component, dict) or not isinstance(component.get("crossed"), bool):
        raise ValueError(f"expected a boolean {name}.crossed in decision history")
    return component["crossed"]


def deciding_components(decision: Row, verdict: str | None) -> list[str]:
    history = decision.get("history")
    last = history[-1] if isinstance(history, list) and history else None
    rc = decision.get("schema_version") == "arci-change-decision/2"
    if not history and verdict in ("INCONCLUSIVE", "ERROR", None):
        return []
    if not rc and not (isinstance(last, dict) and "main_block" in last):
        return ["main"] if verdict in ("PASS", "BLOCK") else []
    if (
        not isinstance(last, dict)
        or not {"main_block", "floor_block", "critical_block", "floor_pass"} <= last.keys()
    ):
        raise ValueError("missing component fields in release-candidate decision history")
    main = crossed(last["main_block"], "main_block")
    floor = last["floor_block"] is not None and crossed(last["floor_block"], "floor_block")
    critical = last["critical_block"]
    if not isinstance(critical, list):
        raise ValueError("expected a critical_block list in decision history")
    tasks: list[str] = []
    for entry in critical:
        if not isinstance(entry, dict) or not isinstance(entry.get("task_id"), str):
            raise ValueError("missing critical_block task_id in decision history")
        if crossed(entry, "critical_block"):
            tasks.append(f"critical:{entry['task_id']}")
    if verdict == "BLOCK":
        return (["main"] if main else []) + (["floor"] if floor else []) + tasks
    if verdict == "PASS":
        return ["main", "floor"] if last["floor_pass"] is not None else ["main"]
    return []


def campaign_disposition(root: Path, row: Row) -> Row:
    rounds = row["evaluated_rounds"]
    decision: Row = {}
    if row["format"] == "size-0" or rounds:
        directory = root if row["format"] == "size-0" else root / f"round-{rounds:03d}"
        decision = json.loads((directory / "decision.json").read_bytes())
    verdict = final_verdict(root, row, decision)
    return dict(
        verdict=verdict, rounds_used=rounds, deciding=deciding_components(decision, verdict)
    )


def first_windows(campaigns: list[Row], width: str) -> Row:
    rows: list[Row] = []
    never: list[str] = []
    for campaign in campaigns:
        windows = campaign["windows"][width]["windows"]
        first = next((window for window in windows if window["retained"]), None)
        if first is None:
            never.append(campaign["label"])
        else:
            rows.append(
                dict(
                    label=campaign["label"],
                    condition=campaign["condition"],
                    start=first["start"],
                    gap=first["gap"],
                    ten_point=first["ten_point"],
                    any_drop=first["any_drop"],
                )
            )
    return dict(windows=rows, never_reached=never)


Key = TypeVar("Key")
COUNT_FIELDS = ("eligible", "drop", "rise", "within", "observed_drop")


def grouped_counts(
    campaigns: list[Row], width: str, key: Callable[[Row], Key]
) -> dict[Key, dict[str, int]]:
    groups: dict[Key, dict[str, int]] = {}
    for campaign in campaigns:
        totals = groups.setdefault(key(campaign), dict.fromkeys(("campaigns", *COUNT_FIELDS), 0))
        totals["campaigns"] += 1
        counts = campaign["windows"][width]["counts"]
        for field in COUNT_FIELDS:
            totals[field] += counts[field]
    return groups


def all_windows(campaigns: list[Row], width: str) -> Row:
    return dict(
        by_campaign=grouped_counts(campaigns, width, lambda c: c["label"]),
        by_study=grouped_counts(campaigns, width, lambda c: c["study"]),
        by_task_set=grouped_counts(campaigns, width, lambda c: c["task_set"]["id"]),
        by_condition=grouped_counts(campaigns, width, lambda c: c["condition"]),
    )


def disposition_key(campaign: Row) -> tuple[str, str, str]:
    disposition = campaign["disposition"]
    return (
        campaign["condition"],
        disposition["verdict"] or "none",
        "+".join(disposition["deciding"]) or "none",
    )


def beside_arci(campaigns: list[Row], width: str) -> list[Row]:
    groups = grouped_counts(campaigns, width, disposition_key)
    return [
        dict(condition=condition, verdict=verdict, deciding=deciding, **counts)
        for (condition, verdict, deciding), counts in groups.items()
    ]


def percentage(value: Fraction) -> str:
    hundredths = round(value * 10_000)
    return f"{hundredths // 100}.{hundredths % 100:02}%"


def expectations(campaigns: list[Row], main_alarms: list[str]) -> Row:
    nulls = [c for c in campaigns if c["label"] in Q4_NULL]
    eligible_campaigns = sum(c["disposition"]["verdict"] is not None for c in nulls)
    assessable = eligible_campaigns >= 8
    q4: Row = dict(eligible_campaigns=eligible_campaigns, assessable=assessable)
    for width, low, high in (("1", 35, 65), ("3", 15, 40)):
        counts = [c["windows"][width]["counts"] for c in nulls]
        eligible = sum(c["eligible"] for c in counts)
        directional = sum(c["drop"] + c["rise"] for c in counts)
        share = Fraction(directional, eligible) if eligible else None
        result = "not scored (E4 not assessable)"
        if assessable:
            inside = share is not None and Fraction(low, 100) <= share <= Fraction(high, 100)
            result = "inside range" if inside else "miss"
        q4[width] = dict(
            range=[f"{low}/100", f"{high}/100"],
            drop_or_rise=directional,
            eligible=eligible,
            share=fraction_text(share) if share is not None else None,
            percent=percentage(share) if share is not None else None,
            result=result,
        )
    planted = next((c for c in campaigns if c["label"] == "G-PLANTED"), None)
    return dict(
        q4_null=q4,
        arci_q4_main_blocks=[label for label in main_alarms if label in Q4_NULL],
        g_planted="not in this run"
        if planted is None
        else {
            str(w): [
                dict(start=win["start"], gap=win["gap"], ten_point=win["ten_point"])
                for win in planted["windows"][str(w)]["windows"]
                if win["retained"] and win["ten_point"] != "drop"
            ]
            for w in WIDTHS
        },
    )


def reports(campaigns: list[Row]) -> Row:
    included = [c for c in campaigns if c["disposition"] is not None]
    identical_blocks = [
        c
        for c in included
        if c["condition"] == IDENTICAL and c["disposition"]["verdict"] == "BLOCK"
    ]
    main = [c["label"] for c in identical_blocks if "main" in c["disposition"]["deciding"]]
    other = [c["label"] for c in identical_blocks if "main" not in c["disposition"]["deciding"]]
    return dict(
        campaigns=campaigns,
        report_1_first_window={str(w): first_windows(included, str(w)) for w in WIDTHS},
        report_2_all_windows={
            **{str(w): all_windows(included, str(w)) for w in WIDTHS},
            "note": POOL_NOTE,
        },
        report_3_next_to_arci={
            **{str(w): beside_arci(included, str(w)) for w in WIDTHS},
            "false_regression_alarms": main,
            "other_identical_blocks": other,
        },
        expectations=expectations(included, main),
        excluded=[
            dict(label=c["label"], status=c["status"])
            for c in campaigns
            if c["status"] in ("void", "unstarted")
        ],
    )


def count(
    reader: ModuleType,
    roster: list[Row],
    dispositions: object,
    repo: Path,
    only: Sequence[str] | None = None,
) -> Row:
    labels = [r["label"] for r in roster]
    if len(labels) != len(set(labels)):
        raise ValueError("duplicate campaign label in roster")
    if unknown_labels := set(labels) - METADATA.keys():
        raise ValueError(f"unknown campaign labels: {sorted(unknown_labels)}")
    selected = set(labels if only is None else only)
    unknown = selected.difference(labels)
    if unknown:
        raise ValueError(f"unknown --only labels: {sorted(unknown)}")
    subset = [r for r in roster if r["label"] in selected]
    if not isinstance(dispositions, list) or not all(isinstance(d, dict) for d in dispositions):
        raise ValueError("expected an ordered disposition array")
    if [d["label"] for d in dispositions] == labels:
        for d in dispositions:
            if d["label"] not in selected and (
                d.keys() != {"label", "disposition"}
                or d["disposition"]
                not in ("counted", "void", "unstarted", "error-prefix", "interrupted-prefix")
            ):
                raise ValueError("invalid disposition")
        dispositions = [d for d in dispositions if d["label"] in selected]
    included = {c["label"]: c for c in reader.count(subset, dispositions, repo)["campaigns"]}
    campaigns: list[Row] = []
    for r in roster:
        label = r["label"]
        study, condition, model = METADATA[label]
        row = included.get(label, {"status": "not in this run"})
        status = row["status"]
        if status in ("void", "unstarted", "not in this run"):
            task_set = disposition = None
            windows = {str(w): window_summary([], 0) for w in WIDTHS}
        else:
            task_set = row["task_set"]
            disposition = campaign_disposition(repo / r["path"], row)
            windows = row["windows"]
        campaigns.append(
            dict(
                label=label,
                study=study,
                condition=condition,
                model=model,
                task_set=task_set,
                status=status,
                disposition=disposition,
                windows=windows,
            )
        )
    return reports(campaigns)


def table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    def line(cells: Sequence[object]) -> str:
        escaped = (str(cell).replace("|", r"\|").replace("\n", " ") for cell in cells)
        return "| " + " | ".join(escaped) + " |"

    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)])


def markdown(report: Row) -> str:
    first_rows: list[list[object]] = []
    condition_rows: list[list[object]] = []
    arci_rows: list[list[object]] = []
    expectation_rows: list[list[object]] = []
    all_windows_report = report["report_2_all_windows"]
    arci = report["report_3_next_to_arci"]
    expected = report["expectations"]
    q4 = expected["q4_null"]
    count_keys = ("campaigns", *COUNT_FIELDS)
    for w in WIDTHS:
        width = str(w)
        first = report["report_1_first_window"][width]
        first_rows.extend(
            [
                w,
                row["label"],
                row["condition"],
                row["start"],
                row["gap"],
                row["ten_point"],
                row["any_drop"],
            ]
            for row in first["windows"]
        )
        if first["never_reached"]:
            first_rows.append(
                [w, ", ".join(first["never_reached"]), "—", "never reached", "—", "—", "—"]
            )
        condition_rows.extend(
            [w, condition, *(counts[key] for key in count_keys)]
            for condition, counts in all_windows_report[width]["by_condition"].items()
        )
        arci_rows.extend(
            [
                w,
                row["condition"],
                row["verdict"],
                row["deciding"],
                *(row[key] for key in count_keys),
            ]
            for row in arci[width]
        )
        scored = q4[width]
        low, high = scored["range"]
        share = (
            f"{scored['share']} ({scored['percent']})"
            if scored["eligible"]
            else "undefined (no eligible windows)"
        )
        expectation_rows.append(
            [
                f"Q4-NULL drop or rise ({q4['eligible_campaigns']} final verdicts)",
                w,
                f"{low} to {high}",
                share,
                scored["result"],
            ]
        )
        planted = expected["g_planted"]
        if isinstance(planted, str):
            exceptions = planted
        else:
            exceptions = (
                ", ".join(
                    f"round {win['start']} ({win['gap']}, {win['ten_point']})"
                    for win in planted[width]
                )
                or "none"
            )
        expectation_rows.append(
            ["G-PLANTED", w, "drop in every eligible window", "exceptions", exceptions]
        )
    expectation_rows.append(
        [
            "Q4-NULL main BLOCKs",
            "—",
            "none",
            ", ".join(expected["arci_q4_main_blocks"]) or "none",
            "—",
        ]
    )
    count_headers = ("campaigns", "eligible", "drop", "rise", "within ten points", "observed drop")
    return "\n\n".join(
        [
            "### First windows",
            table(
                ("w", "campaign", "condition", "start", "gap", "ten-point rule", "any-drop rule"),
                first_rows,
            ),
            "### All windows by condition",
            table(("w", "condition", *count_headers), condition_rows),
            all_windows_report["note"],
            "### Next to ARCI",
            table(("w", "condition", "verdict", "deciding", *count_headers), arci_rows),
            "False regression alarms: "
            + (", ".join(arci["false_regression_alarms"]) or "none")
            + ".",
            "Other identical-configuration BLOCKs: "
            + (", ".join(arci["other_identical_blocks"]) or "none")
            + ".",
            "### Expectations",
            table(("campaigns", "w", "expected", "observed", "result"), expectation_rows),
        ]
    )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--dispositions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", nargs="+", metavar="LABEL")
    args = parser.parse_args(argv)
    try:
        reader = load_reader()
        path = args.roster.resolve()
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != reader.ROSTER_SHA256:
            raise ValueError("roster differs from the registered SHA-256")
        repo = path.parents[len(ROSTER_PATH.parts) - 1] if path.match(ROSTER_PATH) else Path.cwd()
        dispositions = json.loads(
            args.dispositions.read_bytes(), object_pairs_hook=reader.disposition_fields
        )
        report = count(reader, json.loads(raw), dispositions, repo, args.only)
        args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"shortcut: {exc}\n")
    print(markdown(report))


if __name__ == "__main__":
    main()
