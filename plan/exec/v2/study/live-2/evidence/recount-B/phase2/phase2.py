"""Offline Live-2 recount. Run with a copied environment's Python, -I -B."""
import base64
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "phase2-replay"
GRADES = ROOT / "grades-B.jsonl"
BLIND_SHA = "71cd6676b36ce7ecd0a4420441dbe4dc4c861d8e93e4d465dd8e047a3e95de4d"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    grade_bytes = GRADES.read_bytes()
    actual = sha(grade_bytes)
    checks = {}
    errors = []
    if actual != BLIND_SHA:
        errors.append(f"Blind digest {actual} differs from {BLIND_SHA}")
    for name in ("arci-3.0.0", "arci-rc"):
        env = ROOT / "env" / name
        site = env / "lib/python3.14/site-packages"
        records = sorted(site.glob("*.dist-info/RECORD"))
        if not records:
            errors.append(f"{name}: no RECORDs")
        checks[name] = {}
        for record in records:
            hashed = skipped = 0
            with record.open(newline="") as stream:
                for path, digest, size in csv.reader(stream):
                    if not digest:
                        skipped += 1
                        continue
                    target = (site / path).resolve()
                    if not target.is_relative_to(env) or not target.is_file():
                        errors.append(f"{name}/{path}: outside copy or missing")
                        continue
                    data = target.read_bytes()
                    algorithm, expected = digest.split("=", 1)
                    value = base64.urlsafe_b64encode(hashlib.new(algorithm, data).digest()).rstrip(b"=").decode()
                    if value != expected or (size and len(data) != int(size)):
                        errors.append(f"{name}/{path}: digest or size differs")
                    else:
                        hashed += 1
            checks[name][record.parent.name] = [hashed, skipped]
    return grade_bytes, {"blind_sha256": actual, "records": checks, "errors": errors}


from collections import Counter, defaultdict
import os
import re
import shlex
import shutil
import subprocess
import tempfile

SOURCE = ROOT / "phase2"
SIDES = ("baseline", "candidate")
TASKS = [f"live1-{n}" for n in range(1001, 1017)]
CAMPAIGNS = ["G-PLANTED", "Q9-FLOOR", "G-MIXED-CRIT"] + [
    f"Q4-NULL-{n:02}" for n in range(1, 13)
]
RC = {"Q9-FLOOR", "G-MIXED-CRIT"}
VERDICT = re.compile(r"^VERDICT: (\w+) \(exit (\d+)\)$", re.M)


def jsonfile(path):
    return json.loads(path.read_bytes())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()


def program(c):
    package = "arci-rc" if c in RC else "arci-3.0.0"
    return [f"env/{package}/bin/python", "-IB", f"env/{package}/bin/arci"]


def command(c, args):
    argv = program(c) + [str(x.relative_to(ROOT) if isinstance(x, Path) else x) for x in args]
    run = subprocess.run(argv, cwd=ROOT, env={"PATH": os.defpath, "HOME": str(ROOT),
                         "TMPDIR": str(OUT)}, stdin=subprocess.DEVNULL, capture_output=True,
                         text=True, check=False)
    return {"cmd": shlex.join(argv), "status": run.returncode,
            "stdout": run.stdout, "stderr": run.stderr}


def verdict(c, directory, k, dest, previous=None):
    args = ["verdict", directory / "rule.yaml"]
    for side in SIDES:
        args.append("--" + side)
        args.extend(directory / f"round-{i:03}" / f"{side}.snapshot.jsonl"
                    for i in range(1, k + 1))
    if previous:
        args += ["--previous", previous]
    return command(c, args + ["--json", dest])


def diff(a, b, where, issues):
    """Record every differing leaf, with the stored/expected value first."""
    if type(a) is not type(b):
        issues.append(f"{where}: {a!r} != {b!r}")
    elif isinstance(a, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                issues.append(f"{where}.{key}: {a.get(key, '<absent>')!r} != {b.get(key, '<absent>')!r}")
            else:
                diff(a[key], b[key], f"{where}.{key}", issues)
    elif isinstance(a, list):
        if len(a) != len(b):
            issues.append(f"{where}: lengths {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{where}[{i}]", issues)
    elif a != b:
        issues.append(f"{where}: {a!r} != {b!r}")


def compare_decision(stored, replay, prev_stored, prev_local, source_root, original_root, issues):
    # Check the two physical chains before comparing their path-independent payloads.
    for record, prev, root, label in [(stored, prev_stored, original_root, "stored"),
                                      (replay, prev_local, source_root, "replay")]:
        body = {k: v for k, v in record.items() if k != "record_sha256"}
        diff(record["record_sha256"], sha(canonical(body)), label + " seal", issues)
        diff(prev, record["previous_sha256"], label + " predecessor", issues)
        for entry in record["inputs"]:
            number, = entry["rounds"]
            suffix = Path(f"round-{number:03}") / (entry["arm"] + ".snapshot.jsonl")
            diff(str(root / suffix), entry["path"], label + " input path", issues)

    def comparable(record):
        return {**{k: v for k, v in record.items()
                   if k not in ("record_sha256", "previous_sha256", "inputs")},
                "inputs": [{k: v for k, v in x.items() if k != "path"} for x in record["inputs"]]}
    diff(comparable(stored), comparable(replay), "decision", issues)


def grade_comparison(rows):
    blind, snaps = defaultdict(list), defaultdict(list)
    expected = set()
    for line in rows.splitlines():
        row = json.loads(line)
        key = (row["campaign"], row["round"], row["side"], row["task_id"])
        blind[key].append(row["outcome"])
    rounds = {}
    meta = {}
    for c in CAMPAIGNS:
        src = SOURCE / c
        numbers = sorted(int(p.name[6:]) for p in src.glob("round-[0-9][0-9][0-9]"))
        if not numbers or numbers != list(range(1, max(numbers) + 1)):
            raise ValueError(f"{c}: evaluated rounds are missing or out of sequence: {numbers}")
        rounds[c] = numbers
        plan = jsonfile(src / "plan.json")
        assert plan["tasks"] == TASKS, c
        meta[c] = (plan, (src / "rule.sha256").read_text().strip(),
                   VERDICT.findall((src / "verdict.txt").read_text()))
        for n in [0] + numbers:
            folder = src / (f"round-{n:03}" if n else "discovery")
            for side in (SIDES if n else ("baseline",)):
                expected.update((c, n, side, t) for t in TASKS)
            for path in sorted(folder.glob("*.snapshot.jsonl")):
                side = path.name.removesuffix(".snapshot.jsonl")
                for line in path.read_bytes().splitlines():
                    item = json.loads(line)
                    snaps[c, n, side, item["task_id"]].append(item["outcome"])
    issues, matches = [], Counter()
    for key in sorted(expected | blind.keys() | snaps.keys()):
        problems = []
        for index, label in [(blind, "blind"), (snaps, "snapshot")]:
            values = index.get(key, [])
            if not values:
                problems.append(f"missing {label}")
            if len(values) > 1:
                problems.append(f"duplicate {label} ({values!r})")
            if values and key not in expected:
                problems.append(f"extra {label}")
        if key in blind and key in snaps and blind[key] != snaps[key]:
            problems.append(f"outcome difference {blind[key]!r} vs {snaps[key]!r}")
        if problems:
            issues.append(f"{key}: {', '.join(problems)}")
        else:
            matches[key[:3]] += 1
    return rounds, meta, matches, issues


def replay_campaign(c, rounds, meta):
    src, dest = SOURCE / c, OUT / c
    dest.mkdir(exist_ok=True)
    previous = stored_hash = local_hash = original_root = None
    issues, results, log = [], [], []
    plan, registered_hash, transcript = meta
    for n in rounds:
        stored = jsonfile(src / f"round-{n:03}" / "decision.json")
        if original_root is None:
            original_root = Path(stored["inputs"][0]["path"]).parent.parent
        path = dest / f"round-{n:03}.json"
        run = verdict(c, src, n, path, previous)
        log.append(run)
        replay = jsonfile(path)
        errors = []
        compare_decision(stored, replay, stored_hash, local_hash, src.relative_to(ROOT),
                         original_root, errors)
        diff(registered_hash, replay["rule_sha256"], "rule.sha256", errors)
        diff(plan["rule_sha256"], replay["rule_sha256"], "plan.rule_sha256", errors)
        diff(stored["exit_code"], run["status"], "process status", errors)
        diff([(stored["verdict"], str(stored["exit_code"]))], VERDICT.findall(run["stdout"]),
             "CLI verdict", errors)
        diff(n, replay["stopped_at_round"], "prefix stop", errors)
        if n == rounds[-1]:
            diff(transcript, VERDICT.findall(run["stdout"]), "campaign transcript", errors)
        issues.extend(f"{c} round {n}: {msg}" for msg in errors)
        results.append((n, replay["verdict"], run["status"], not errors))
        previous, stored_hash, local_hash = path, stored["record_sha256"], replay["record_sha256"]
    if c in RC:
        output = dest / "change-report.json"
        run = command(c, ["change-report", src, "--json", output])
        log.append(run)
        diff(results[-1][2], run["status"], f"{c} change-report status", issues)
        report = jsonfile(output)
        for key, value in [("verdict", results[-1][1]), ("exit_code", results[-1][2]),
                           ("rounds", rounds[-1])]:
            diff(value, report[key], f"{c} change-report {key}", issues)
    (dest / "commands.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    return results, issues


def tree_digest(directory):
    # Names and contents are both bound, in reproducible order.
    files = [(p.relative_to(directory).as_posix(), sha(p.read_bytes()))
             for p in sorted(directory.rglob("*")) if p.is_file()]
    return sha(canonical(files))


def mutate(c, kind, last, parent):
    src = SOURCE / c
    work = parent / f"{c}-{kind}"
    work.mkdir()
    copy = work / "campaign"
    shutil.copytree(src, copy)
    if kind == "snapshot":
        path = copy / "round-001/baseline.snapshot.jsonl"
        lines = path.read_bytes().splitlines(keepends=True)
        item = json.loads(lines[0])
        before = item["outcome"]
        after = {"pass": "fail", "fail": "pass"}[before]
        old = f'"outcome":"{before}"'.encode()
        assert lines[0].count(old) == 1
        lines[0] = lines[0].replace(old, f'"outcome":"{after}"'.encode())
        path.write_bytes(b"".join(lines))
        edit = f"round 1 baseline, {item['task_id']}, {before} → {after}"
        if c in RC:
            # Renew both layers of the outer package manifest. Keep sealed decisions as evidence.
            manifest_path = copy / "manifest.json"
            manifest = jsonfile(manifest_path)
            entry, = [x for x in manifest["files"] if x["path"] == path.relative_to(copy).as_posix()]
            entry.update(size=path.stat().st_size, sha256=sha(path.read_bytes()))
            old_footer = sha(manifest_path.read_bytes()).encode() + b"\n"
            raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
            transcript = copy / "verdict.txt"
            contents = transcript.read_bytes()
            assert contents.endswith(old_footer)
            manifest_path.write_bytes(raw)
            transcript.write_bytes(contents[:-len(old_footer)] + sha(raw).encode() + b"\n")
    elif kind == "margin":
        path = copy / "rule.yaml"
        raw = path.read_bytes()
        assert raw.count(b"margin: 1/10\n") == 1
        path.write_bytes(raw.replace(b"margin: 1/10\n", b"margin: 1/5\n"))
        edit = "rule.yaml margin, 1/10 → 1/5"
    else:
        path = copy / f"round-{last:03}/decision.json"
        raw = path.read_bytes()
        target = b'\n  "verdict": "BLOCK"'
        assert raw.count(target) == 1
        path.write_bytes(raw.replace(target, b'\n  "verdict": "PASS"'))
        edit = f"round {last} decision verdict, BLOCK → PASS"

    digest = tree_digest(copy)
    (work / "copy.sha256").write_text(digest + "\n")
    n = last if kind == "decision" else 1
    recorded = jsonfile(copy / f"round-{n:03}/decision.json")
    clean_path = work / "fresh.json"
    prev = copy / f"round-{n-1:03}/decision.json" if n > 1 else None
    independent = verdict(c, copy, n, clean_path, prev)
    fresh = jsonfile(clean_path)
    key = {"margin": "rule_sha256", "decision": "verdict", "snapshot": "round_digests"}[kind]
    x, y = recorded[key], fresh[key]
    if key == "round_digests":
        x, y = x[0]["outcomes_sha256"], y[0]["outcomes_sha256"]
    assert x != y and fresh["last_round_evaluated"] == n and independent["status"] == fresh["exit_code"] != 3
    run = verdict(c, copy, n if kind == "decision" else 2, work / "checked.json",
                  copy / f"round-{n:03}/decision.json")
    log = [independent, run]
    diagnostic = jsonfile(work / "checked.json")["reasons"]
    output = (run["stdout"] + run["stderr"]).splitlines()
    excerpts = [line for line in output if line in diagnostic or line.startswith("VERDICT:")]
    if not any(line in diagnostic for line in excerpts):
        excerpts += [line for line in output if "previous" in line.lower() or "E24" in line]
    assert run["status"] == 3 and any(line != "VERDICT: ERROR (exit 3)" for line in excerpts), output
    extra = []
    if c in RC:
        # Verify the refreshed manifest on its own, then run the documented campaign replay.
        checker = "from arci.change_manifest import verify_manifest; import sys; from pathlib import Path; verify_manifest(Path(sys.argv[1])); print('Manifest verified')"
        args = [program(c)[0], "-IBc", checker, str(copy.relative_to(ROOT))]
        ok = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, check=True)
        extra.append((shlex.join(args), ok.stdout.strip(), ok.returncode))
        report = command(c, ["change-report", copy, "--json", work / "report.json"])
        log.append(report)
        assert report["status"] == 3
        extra.append((report["cmd"], report["stderr"].strip(), report["status"]))
    assert tree_digest(copy) == digest
    (work / "commands.jsonl").write_text("".join(json.dumps(r) + "\n" for r in log))
    return (c, kind, edit, digest, key, x, y, independent["cmd"], run["cmd"], excerpts, extra)


def main():
    raw, checks = verify()
    report = ROOT / "recount-B.md"
    doc = ["# Live-2 recount B, phase 2", "", "## Integrity checks", "",
           f"Blind grades SHA-256: `{checks['blind_sha256']}`. Expected `{BLIND_SHA}`.", "",
           "| Distribution | Released 3.0.0 hashes matched | 3.5.0 RC hashes matched |",
           "|---|---:|---:|"]
    records = list(checks["records"].values())
    for (left, (a, _)), (right, (b, _)) in zip(*[sorted(r.items()) for r in records], strict=True):
        label = left.removesuffix(".dist-info")
        if left != right:
            label += " / " + right.removesuffix(".dist-info")
        doc.append(f"| {label} | {a} | {b} |")
    totals = [sum(v[0] for v in r.values()) for r in records]
    skips = [sum(v[1] for v in r.values()) for r in records]
    doc += [f"| **Total** | **{totals[0]}** | **{totals[1]}** |", "",
            f"Unhashed RECORD entries omitted by design: {skips[0]} released, {skips[1]} RC. "
            "Every hashed entry was checked against its specified algorithm and listed size.",
            "", "Integrity differences: " + ("; ".join(checks["errors"]) or "none") + "."]
    if checks["errors"]:
        report.write_text("\n".join(doc) + "\n")
        raise SystemExit(1)

    OUT.mkdir(exist_ok=True)
    assert {p.name for p in SOURCE.iterdir() if p.is_dir()} == set(CAMPAIGNS)
    rounds, meta, matches, grades = grade_comparison(raw)
    all_results, replays = {}, []
    for c in CAMPAIGNS:
        all_results[c], errors = replay_campaign(c, rounds[c], meta[c])
        replays.extend(errors)
        print(c, all_results[c][-1], len(errors), flush=True)

    disc = sum(n for (_, r, _), n in matches.items() if r == 0)
    total = sum(matches.values())
    replay_total = sum(len(group) for group in all_results.values())
    replay_ok = sum(row[-1] for group in all_results.values() for row in group)
    doc += ["", "## Blind grades and verdict replays", "",
            f"**{total:,} matching grades**, comprising {disc:,} discovery grades and "
            f"{total-disc:,} evaluated grades. **{replay_ok}/{replay_total} matching round decisions**.",
            "", "| Campaign | Discovery matches | Evaluated baseline matches | Evaluated candidate matches | Prefixes matched / replayed | Final verdict | Stop round | Exit |",
            "|---|---:|---:|---:|---:|---|---:|---:|"]
    for c, group in all_results.items():
        n, final, status, _ = group[-1]
        counts = [sum(matches[c, r, side] for r in rounds[c]) for side in SIDES]
        doc.append(f"| {c} | {matches[c,0,'baseline']} | {counts[0]} | {counts[1]} | "
                   f"{sum(row[-1] for row in group)}/{len(group)} | {final} | {n} | {status} |")
    doc += ["", "Grade differences, duplicate keys, missing keys or extra keys: " +
            ("\n\n" + "\n".join("- " + s for s in grades) if grades else "none."),
            "", "Decision, process-status, chain, RC manifest/report or final transcript differences: " +
            ("\n\n" + "\n".join("- " + s for s in replays) if replays else "none."),
            "", "Discovery contributed only baseline grades. Each evaluated round contributed "
            "both sides. Keys include campaign, round, side and task ID. Both inputs were also "
            "checked against the 16-task roster, so a key absent from both could be detected.",
            "", "## Replay commands and comparisons", "",
            "Reproduce from the workspace root with `env/arci-3.0.0/bin/python -IB phase2.py`. "
            "The copied interpreters run their own arci entry points in isolated, bytecode-free mode. "
            "Exact commands, stdout, stderr and process exit codes for every look are in "
            "`phase2-replay/<campaign>/commands.jsonl`. Each sealed decision is in the same "
            "directory as `round-NNN.json`.", "",
            "Each call used `arci verdict RULE --baseline B1 … Bk --candidate C1 … Ck "
            "[--previous PREV] --json OUT`, with numeric ordering and the newly produced predecessor "
            "from round two onward. Both packages accepted their registered rule. The two RC "
            "campaigns also ran `arci change-report CAMPAIGN --json OUT` for manifest verification.",
            "", "Each prefix comparison covered all decision payload fields, including verdict, "
            "exit code, stopping and evaluated rounds, task counts, round history and, for RC, "
            "every component wealth string and crossed flag. Each process exit and printed verdict "
            "was checked. The single campaign-level VERDICT line was checked at the final prefix.",
            "", "Stored input paths refer to the original campaign location. Their round, filename "
            "and arm were checked under a consistent original root, with each replay path checked "
            "under its local root. All input digests and other input fields were compared exactly. "
            "Each record seal was recomputed over its own payload and each predecessor link checked "
            "within its own chain. Physical path changes therefore do not count as decision differences.",
            "", "## Mutation checks", "",
            "Each trial used a fresh full campaign copy. After editing, a SHA-256 digest was "
            "computed over canonical JSON containing sorted relative filenames and their SHA-256 "
            "digests. It was checked again after replay. The RC trial also refreshed the manifest "
            "entry and transcript footer before verifying the manifest independently."]
    parent = Path(tempfile.mkdtemp(prefix="mutations-", dir=OUT))
    for c, kind in [("G-PLANTED", "snapshot"), ("G-PLANTED", "margin"),
                    ("G-PLANTED", "decision"), ("Q9-FLOOR", "snapshot")]:
        _, _, edit, digest, key, x, y, cmd1, cmd2, excerpt, extra = mutate(c, kind, rounds[c][-1], parent)
        doc += ["", f"### {c} · {kind}", "", f"Edited {edit}. Fresh copy digest `{digest}`.",
                "", f"Independent replay compared `{key}`. Stored `{x}`, replayed `{y}`.",
                "", "```sh", cmd1, "```", "", "Predecessor check (exit 3):", "",
                "```text", "$ " + cmd2, *excerpt, "```"]
        for cmd, output, exit_code in extra:
            doc += ["", f"Additional package check (exit {exit_code}):", "",
                    "```text", "$ " + cmd, output, "```"]
    doc += ["", "## Execution note", "", 'A shell startup hook printed `no oauth token found for github.com` during workspace inspection. Its activity was not independently verified. The recount script ran using local files and copied package entry points.']
    report.write_text("\n".join(doc) + "\n")
    print(f"{total=} {disc=} replay={replay_ok}/{replay_total}; grade issues={len(grades)}; replay issues={len(replays)}")
    return bool(grades or replays)


if __name__ == "__main__":
    raise SystemExit(main())
