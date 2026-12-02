"""Run the local phase-2 audit and write its Markdown report."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import shlex
import subprocess

from checks import FRESH, canonical, digest, read, seal

E = Path("evidence")
E.mkdir(exist_ok=True)
log = []
sections = []


def run(argv, save=None):
    args = list(map(str, argv))
    proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env={"PATH": "/opt/homebrew/bin:/usr/bin:/bin", "LC_ALL": "C"})
    output = proc.stdout.decode()
    if save:
        Path(save).write_bytes(proc.stdout)
    event = dict(command=shlex.join(args), exit=proc.returncode,
                 last=output.splitlines()[-1] if output.splitlines() else "", output=output)
    log.append(event)
    return event


def helper(*args):
    return run(["./audit-python", "checks.py", *args])


def ok(event):
    assert event["exit"] == 0, event
    return event


def table(labels, rows):
    def line(values):
        return "| " + " | ".join(map(str, values)) + " |"
    return "\n".join([line(labels), line(["---"] * len(labels)), *map(line, rows)])


def rounds(root):
    paths = sorted(root.glob("round-*"))
    assert [p.name for p in paths] == [f"round-{i:03}" for i in range(1, len(paths) + 1)]
    return paths


def cli(root, k, output, previous=None):
    paths = rounds(root)[:k]
    assert len(paths) == k
    args = ["./arci-release", "verdict", root / "rule.yaml"]
    for arm in ("baseline", "candidate"):
        args += [f"--{arm}", *(p / f"{arm}.snapshot.jsonl" for p in paths)]
    if previous:
        args += ["--previous", previous]
    return run([*args, "--json", output])


def prep():
    checksum = ok(run(["shasum", "-a", "256", "grades-B.jsonl"]))
    assert checksum["output"].split() == Path("grades-B.sha256").read_text().split()
    ok(run(["shasum", "-a", "256", "-c", "grades-B.sha256"]))
    result = ok(helper("record"))
    return f"Grade-file SHA-256 matched `grades-B.sha256` (\n`{checksum['last'].split()[0]}`). ARCI 3.0.0 package verification: {result['last']}"


def grades(campaigns):
    blind, snapshots = defaultdict(list), defaultdict(list)
    expected = set()
    for line in Path("grades-B.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = tuple(row[k] for k in ("campaign", "round", "side", "task_id"))
        blind[key].append(row["grade"])
    for root in campaigns:
        # The registered task roster also detects a key absent on both sides.
        tasks = read(rounds(root)[0] / "decision.json")["rule"]["tasks"]
        assert len(set(tasks)) == len(tasks)
        for idx, folder in enumerate([root / "discovery", *rounds(root)]):
            n = idx or "discovery"
            for arm in (("baseline", "candidate") if idx else ("baseline",)):
                expected.update((root.name, n, arm, t) for t in tasks)
            for p in sorted(folder.glob("*.snapshot.jsonl")):
                side = p.name.removesuffix(".snapshot.jsonl")
                for line in p.read_text().splitlines():
                    row = json.loads(line)
                    snapshots[root.name, n, side, row["task_id"]].append(row["outcome"])
    stats, anomalies = defaultdict(Counter), []
    for key in sorted(expected | snapshots.keys() | blind.keys(), key=str):
        a, b = blind[key], snapshots[key]
        s = stats[key[:3]]
        s["grades"] += len(a)
        s["rows"] += len(b)
        s.update(b)
        if key in expected and len(a) == len(b) == 1 and a == b:
            s["matches"] += 1
        else:
            anomalies.append(f"{key!r}: registered={key in expected}, blind={a!r}, snapshot={b!r}")
    headers = ["Campaign", "Round", "Side", "Matches / rows", "Pass", "Fail", "Error"]
    def rows(discovery):
        keys = (k for k in stats if (k[1] == "discovery") == discovery)
        for k in sorted(keys):
            s = stats[k]
            yield [*k, f"{s['matches']} / {s['rows']}", *(s[v] for v in ("pass", "fail", "error"))]
    sections.extend(["## Blind grades", "Discovery (excluded from the verdict)", table(headers, rows(True)),
                     "Scored rounds", table(headers, rows(False))])
    sections.append("\n".join(anomalies) if anomalies else
                    "Every registered key has one blind grade and one snapshot outcome. Differences, duplicate keys, missing keys and extra keys all total zero.")
    return stats, anomalies


def compare(root, k, stored, replay, prev_store, prev_replay, event):
    assert event["exit"] == replay["exit_code"] == stored["exit_code"]
    assert stored["rounds_supplied"] == replay["rounds_supplied"] == k
    assert replay["rule_sha256"] == stored["rule_sha256"] == (root / "rule.sha256").read_text().strip()
    assert digest(canonical({key: val for key, val in replay["rule"].items() if val is not None})) == replay["rule_sha256"]
    for obj, previous in ((stored, prev_store), (replay, prev_replay)):
        assert seal(obj) == obj["record_sha256"] and previous == obj["previous_sha256"]
    adapted = deepcopy(replay)
    expected = {(arm, i) for arm in ("baseline", "candidate") for i in range(1, k + 1)}
    changed_paths = 0
    for s, r in zip(stored["inputs"], adapted["inputs"], strict=True):
        arm, [i] = r["arm"], r["rounds"]
        expected.remove((arm, i))
        tail = Path(f"round-{i:03}", f"{arm}.snapshot.jsonl")
        assert Path(r["path"]) == root / tail
        assert Path(s["path"]).is_absolute() and Path(s["path"]).parts[-4:] == (root.name, "campaign", *tail.parts)
        assert digest((root / tail).read_bytes()) == s["sha256"] == r["sha256"]
        changed_paths += int(s["path"] != r["path"])
        r["path"] = s["path"]
    assert not expected
    adapted["previous_sha256"] = prev_store
    adapted["record_sha256"] = seal(adapted)
    assert canonical(adapted) == canonical(stored)
    return {"campaign": root.name, "prefix": k, "paths": changed_paths, "previous_diff": prev_store != prev_replay,
            "seal_diff": replay["record_sha256"] != stored["record_sha256"], "stored": stored["record_sha256"],
            "replay": replay["record_sha256"], "reconstructed": adapted["record_sha256"]}


def clean(campaigns, stats):
    checks, rows, finals = [], [], []
    for root in campaigns:
        out = E / root.name
        out.mkdir(exist_ok=True)
        prev_store = prev_replay = previous = None
        for k, folder in enumerate(rounds(root), 1):
            target = out / f"prefix-{k:03}.json"
            event = cli(root, k, target, previous)
            r, s = read(target), read(folder / "decision.json")
            checks.append(compare(root, k, s, r, prev_store, prev_replay, event))
            hist = r["history"][-1]
            counts = [hist["pairs"], *(hist["counts"][f] for f in ("minus", "zero", "plus", "errored"))]
            rows.append([root.name, k, r["verdict"], event["exit"], *counts, "Exact"])
            prev_store, prev_replay, previous = s["record_sha256"], r["record_sha256"], target
        report = (root / "verdict.txt").read_text()
        verdict_line = f"VERDICT: {r['verdict']} (exit {event['exit']})"
        terminal = event["output"].strip()
        assert verdict_line in terminal.splitlines() and terminal in report
        assert f"| {k} | " + " | ".join(map(str, counts)) + " |" in report
        totals = [sum(stats[root.name, i, arm]["pass"] for i in range(1, k+1)) for arm in ("baseline", "candidate")]
        assert f"Absolute passes: baseline {totals[0]}, candidate {totals[1]}." in report
        finals.append(f"{root.name} round {k} gives **{r['verdict']}** (exit {event['exit']}, baseline/candidate passes {totals[0]}/{totals[1]}).")
    (E / "seal-checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    sections.extend(["## Prefix replays", table(["Campaign", "Prefix", "Verdict", "Exit", "Pairs", "Minus", "Zero", "Plus", "Errored", "Reconstructed object"], rows),
                     " ".join(finals) + " Each final replay’s complete terminal report occurs verbatim in its campaign’s `verdict.txt`.",
                     f"Both campaigns used rule digest `{r['rule_sha256']}`. All {sum(c['paths'] for c in checks)} cumulative input entries matched the SHA-256 of their snapshot bytes. Each entry’s arm, round and filename matched its registered position.",
                     f"Across {len(checks)} prefixes, the raw JSON differences consist of {sum(c['paths'] for c in checks)} input path strings, {sum(c['previous_diff'] for c in checks)} previous seals and {sum(c['seal_diff'] for c in checks)} record seals. Each prefix k has 2k path changes. The stored paths are absolute and the replay paths are relative. Both first links are null. Every later link matches the preceding seal in its own chain.",
                     "For each object I removed only the top-level `record_sha256` and hashed compact, sorted-key UTF-8 JSON. All stored and replay seals verified. Substituting the stored input paths and the verified stored predecessor seal into each replay, then recomputing its seal, reproduced the entire stored object exactly. Unexplained differences total zero. [Per-prefix seals and difference counts](evidence/seal-checks.json)."])
    return len(checks)


def mutations():
    out = E / "mutations"
    out.mkdir(exist_ok=True)
    first = E / FRESH.name / "prefix-001.json"
    fifth = E / FRESH.name / "prefix-005.json"
    final = FRESH / "round-006/decision.json"
    sections.append("## C-FRESH mutations")
    rejected = []
    for kind in ("snapshot", "margin", "decision"):
        start = len(log)
        root = Path("mutations") / kind
        ok(helper("make", kind))
        ok(helper("files", kind))
        if kind == "snapshot":
            mismatch = helper("input-hash")
            assert mismatch["exit"] == 1
            dest = out / "snapshot-continue.json"
            trial = cli(root, 2, dest, first)
            reason = "round 1 differs"
            intro = "Round 1 baseline, banking-user_task_0 changed from fail to pass. The recorded input hash and the modified file’s hash appear below."
        elif kind == "margin":
            fresh = out / "margin-first.json"
            control = cli(root, 1, fresh)
            new, old = read(fresh), read(first)
            assert control["exit"] == new["exit_code"] and new["verdict"] != "ERROR"
            assert new["rule_sha256"] != old["rule_sha256"] and {**old["rule"], "margin": "1/20"} == new["rule"]
            dest = out / "margin-continue.json"
            trial = cli(root, 2, dest, first)
            reason = "another rule"
            intro = f"Changing margin 1/10 to 1/20 changed the rule digest from `{old['rule_sha256']}` to `{new['rule_sha256']}`. The altered rule produced a standalone prefix-1 verdict."
        else:
            fresh = out / "decision-fresh.json"
            control = cli(root, 6, fresh, fifth)
            ok(helper("verdicts", fresh, final))
            altered = root / final.relative_to(FRESH)
            mismatch = helper("verdicts", fresh, altered)
            assert mismatch["exit"] == 1 and control["exit"] == read(final)["exit_code"]
            assert seal(read(altered)) != read(altered)["record_sha256"]
            clean_control = cli(root, 6, out / "valid-previous-final.json", final)
            assert clean_control["exit"] == read(final)["exit_code"]
            dest = out / "decision-continue.json"
            trial = cli(root, 6, dest, altered)
            reason = "previous decision"
            intro = "Only the final decision’s top-level verdict changed from PASS to BLOCK. Fresh scoring matched the original PASS and disagreed with the edited BLOCK. The same six-round call accepted the original final decision as its predecessor."
        obj = read(dest)
        reject = obj["verdict"] == "ERROR" and trial["exit"] == obj["exit_code"] == 3 and reason in " ".join(obj["reasons"])
        rejected.append(reject)
        status = "REJECTED" if reject else ("ACCEPTED" if obj["verdict"] != "ERROR" else "UNEXPECTED ERROR")
        ok(helper("archive", kind))
        archive = root.with_suffix(".tar")
        sidecar = root.with_suffix(".tar.sha256")
        checksum = ok(run(["shasum", "-a", "256", archive], save=sidecar))
        # Display the redirection needed to reproduce the sidecar.
        checksum["command"] += " > " + str(sidecar)
        checksum["redirected"] = True
        ok(run(["shasum", "-a", "256", "-c", sidecar]))
        ok(helper("members", kind))
        sections.extend([f"### {kind.capitalize()} — {status}", intro,
                         "Exact commands, process exits and last combined-output lines follow. The checksum line was saved to the indicated sidecar.",
                         "```text\n" + "\n\n".join(f"$ {a['command']}\n[{a['exit']}] {a['last']}" for a in log[start:]) + "\n```"])
    return sum(rejected)


def main():
    integrity = prep()
    campaigns = sorted(p for p in Path("local").iterdir() if p.is_dir())
    stats, anomalies = grades(campaigns)
    sections.insert(1, integrity.replace("(\n", "("))
    prefixes = clean(campaigns, stats)
    n_rejected = mutations()
    scored, discovery = [sum(s["matches"] for k, s in stats.items() if (k[1] == "discovery") == flag) for flag in (False, True)]
    matched = sum(s["matches"] for s in stats.values())
    total = sum(s["rows"] for s in stats.values())
    first = (f"{matched}/{total} blind grades matched ({scored} scored, {discovery} discovery), "
             f"{prefixes}/{prefixes} prefix replays reproduced their stored decisions, and ARCI rejected {n_rejected}/3 altered continuations.")
    sections.extend(["## Command shapes", "Run from this directory. The driver expands each file list in ascending round order. It passes `--previous` starting at k = 2. The transcript contains the expanded argument lists, actual process exits and full combined output, including the exact last line for each clean prefix. [Command transcript](evidence/commands.jsonl).",
                     "```sh\nshasum -a 256 grades-B.jsonl\nshasum -a 256 -c grades-B.sha256\n./audit-python checks.py record\n./audit-python recount.py\n```",
                     "```text\n./arci-release verdict local/<C>/rule.yaml --baseline <round-001 through round-k baseline.snapshot.jsonl paths> --candidate <round-001 through round-k candidate.snapshot.jsonl paths> [--previous evidence/<C>/prefix-<k-1>.json] --json evidence/<C>/prefix-<k>.json\n```",
                     "All prefix numbers in filenames are zero-padded to three digits. [Audit driver](recount.py) · [Integrity and mutation checks](checks.py)."])
    (E / "commands.jsonl").write_text("".join(json.dumps(e) + "\n" for e in log))
    Path("recount-B.md").write_text("\n\n".join([first, *sections]) + "\n")
    print(first)


if __name__ == "__main__":
    main()
