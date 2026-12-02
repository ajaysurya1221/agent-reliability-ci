"""Run from the recount workspace with ./audit-python recount.py."""
import base64
import copy
import csv
import hashlib
import json
import re
import shlex
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from mutation import CLEAN, FILES, digest

OUT = Path("evidence")
OUT.mkdir(exist_ok=True)
campaigns = sorted(p for p in Path("local").iterdir() if p.is_dir())
sides = ("baseline", "candidate")
counts = ("minus", "zero", "plus", "errored")
rounds = {c: sorted(int(p.name[6:]) for p in c.glob("round-*")) for c in campaigns}
commands = []


def read(path):
    return json.loads(path.read_bytes())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(obj):
    return digest(canonical({k: v for k, v in obj.items() if k != "record_sha256"}))


def run(args, *, stdout_path=None, log=None):
    command = shlex.join([str(a) for a in args])
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = result.stdout.decode()
    if stdout_path:
        stdout_path.write_bytes(result.stdout)
        command += " > " + str(stdout_path)
    if log:
        log.write_bytes(result.stdout)
    last = output.splitlines()[-1] if output else "(no output)"
    commands.append((command, result.returncode, last))
    return result.returncode, output


def release_integrity():
    site = Path(".work/arci-3.0.0/lib/python3.14/site-packages")
    record = site / "agent_reliability_ci-3.0.0.dist-info/RECORD"
    n = 0
    unsealed = []
    seen = set()
    for name, spec, size in csv.reader(record.open()):
        p = site / name
        assert p.resolve().is_relative_to(Path(".work/arci-3.0.0").resolve())
        assert p not in seen
        seen.add(p)
        if not spec:
            unsealed.append(p)
            continue
        data = p.read_bytes()
        check = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        assert spec == "sha256=" + check and len(data) == int(size), name
        n += 1
    assert unsealed == [record]
    return n


def grades():
    blind, snapshots = defaultdict(list), defaultdict(list)
    expected = set()
    for line in Path("grades-B.jsonl").read_text().splitlines():
        g = json.loads(line)
        blind[tuple(g[k] for k in ("campaign", "round", "side", "task_id"))].append(g["grade"])
    for c in campaigns:
        tasks = read(c / "round-001/decision.json")["rule"]["tasks"]
        for r in ["discovery", *rounds[c]]:
            for side in (sides[:1] if r == "discovery" else sides):
                expected.update((c.name, r, side, task) for task in tasks)
        for p in sorted(c.rglob("*.snapshot.jsonl")):
            r = p.parent.name
            r = r if r == "discovery" else int(r.removeprefix("round-"))
            side = p.name.removesuffix(".snapshot.jsonl")
            for line in p.read_text().splitlines():
                g = json.loads(line)
                snapshots[c.name, r, side, g["task_id"]].append(g["outcome"])
    groups, issues = defaultdict(Counter), []
    for key in sorted(expected | blind.keys() | snapshots.keys(), key=str):
        a, b = blind[key], snapshots[key]
        group = groups[key[:3]]
        group["rows"] += len(b)
        group.update(b)
        if len(a) == len(b) == 1 and a == b:
            group["matches"] += 1
        if key not in expected or len(a) != 1 or len(b) != 1 or a != b:
            issues.append(f"{key}: grade={a}, snapshot={b}, registered={key in expected}")
    return groups, issues


def verdict(root, k, prev, output):
    args = ["./arci-release", "verdict", root / "rule.yaml"]
    for side in sides:
        args.extend(["--" + side, *(root / f"round-{i:03d}" / (side + ".snapshot.jsonl") for i in range(1, k + 1))])
    if prev:
        args.extend(["--previous", prev])
    return run([*args, "--json", output], log=output.with_suffix(".log"))


def replay(c):
    dest = Path("replay") / c.name
    dest.mkdir(parents=True, exist_ok=True)
    prev_path = prev_stored = prev_replay = None
    rows, proof = [], []
    assert rounds[c] == list(range(1, len(rounds[c]) + 1))
    for k in rounds[c]:
        p = dest / f"{k:02d}.json"
        rc, stdout = verdict(c, k, prev_path, p)
        fresh = read(p)
        stored = read(c / f"round-{k:03d}/decision.json")
        assert rc == stored["exit_code"] == fresh["exit_code"]
        assert fresh["record_sha256"] == seal(fresh) and stored["record_sha256"] == seal(stored)
        assert fresh["previous_sha256"] == prev_replay and stored["previous_sha256"] == prev_stored
        rulesha = digest(canonical({key: v for key, v in fresh["rule"].items() if v is not None}))
        assert rulesha == fresh["rule_sha256"] == stored["rule_sha256"] == (c / "rule.sha256").read_text().strip()
        transformed = copy.deepcopy(fresh)
        assert len(fresh["inputs"]) == len(stored["inputs"]) == 2 * k
        for j, (new, old) in enumerate(zip(transformed["inputs"], stored["inputs"], strict=True)):
            side, r = sides[j // k], j % k + 1
            suffix = Path(f"round-{r:03d}") / f"{side}.snapshot.jsonl"
            path = c / suffix
            assert new["arm"] == side and new["rounds"] == [r] and new["path"] == str(path)
            assert Path(old["path"]).is_absolute() and Path(old["path"]).parts[-4:] == (c.name, "campaign", *suffix.parts)
            assert new["sha256"] == old["sha256"] == digest(path.read_bytes())
            new["path"] = old["path"]
        transformed["previous_sha256"] = prev_stored
        transformed["record_sha256"] = seal(transformed)
        assert canonical(transformed) == canonical(stored)
        h = fresh["history"][-1]
        assert h["round"] == k and h["verdict"] == fresh["verdict"]
        rows.append((c.name, k, fresh["verdict"], rc, h["pairs"], *(h["counts"][name] for name in counts)))
        proof.append({"k": k, "input_paths_changed": 2*k, "previous_changed": prev_stored != prev_replay,
                      "replay_seal": seal(fresh), "stored_seal": seal(stored),
                      "normalized_seal": seal(transformed), "objects_equal": transformed == stored})
        prev_path, prev_stored, prev_replay = p, seal(stored), seal(fresh)
    stored_text = (c / "verdict.txt").read_text()
    assert stdout.strip() in stored_text and stdout.startswith(f"VERDICT: {fresh['verdict']} (exit {rc})\n")
    (dest / "comparison.json").write_text(json.dumps(proof, indent=2) + "\n")
    return rows


def mutations():
    notes = {}
    for kind in FILES:
        root = Path("mutations") / kind
        out = OUT / kind
        start = len(commands)
        def helper(action, expected=0):
            code, _ = run(["./audit-python", "mutation.py", action, kind])
            assert code == expected, commands[-1]
        helper("prepare")
        helper("inventory")
        helper("archive")
        archive = root.with_suffix(".tar")
        checksum = archive.with_suffix(".tar.sha256")
        assert run(["shasum", "-a", "256", archive], stdout_path=checksum)[0] == 0
        assert run(["shasum", "-a", "256", "-c", checksum])[0] == 0
        helper("members")
        last = rounds[CLEAN][-1]
        prev = Path("replay/A-CONTROL/01.json")
        k = 2
        if kind == "snapshot":
            helper("sealed-input", 1)
        elif kind == "rule":
            verdict(root, 1, None, out / "fresh.json")
            helper("rule-digest", 1)
        else:
            k = last
            rc, _ = verdict(root, k, Path(f"replay/A-CONTROL/{k-1:02d}.json"), out / "fresh.json")
            orig = read(CLEAN / FILES[kind])
            fresh = read(out / "fresh.json")
            assert fresh["verdict"] == orig["verdict"] and rc == orig["exit_code"]
            helper("verdict", 1)
            prev = root / FILES[kind]
        rc, _ = verdict(root, k, prev, out / "continuation.json")
        decision = read(out / "continuation.json")
        assert decision["exit_code"] == rc and seal(decision) == decision["record_sha256"]
        notes[kind] = (commands[start:], decision, rc == 3 and decision["verdict"] == "ERROR")
    return notes


def table(headers, rows):
    lines = [headers, ["---"] * len(headers), *rows]
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in lines)


def grade_tables(groups):
    headers = ["Campaign", "Round", "Side", "Matches/rows", "Pass", "Fail", "Error"]
    def row(c, r, side, g):
        return [c, r, side, f"{g['matches']}/{g['rows']}", *(g[q] for q in ("pass", "fail", "error"))]
    discovery, evaluated, usual = [], [], []
    for c in campaigns:
        discovery.append(row(c.name, "discovery", "baseline", groups[c.name, "discovery", "baseline"]))
        rr = rounds[c]
        if len(rr) <= 20:
            evaluated.extend(row(c.name, r, s, groups[c.name, r, s]) for r in rr for s in sides)
            continue
        for s in sides:
            gs = [groups[c.name, r, s] for r in rr]
            mode = Counter(tuple(row("", "", "", g)[3:]) for g in gs).most_common(1)[0][0]
            evaluated.append(row(c.name, f"1–{rr[-1]} total", s, sum(gs, Counter())))
            usual.append(f"{c.name} {s} usually had {mode[0]} matches/rows and {mode[1]}/{mode[2]}/{mode[3]} pass/fail/error.")
            evaluated.extend(row(c.name, r, s, g) for r, g in zip(rr, gs) if tuple(row("", "", "", g)[3:]) != mode)
    return ["## Blind grades", "Discovery was graded separately and excluded from scoring.", table(headers, discovery),
            "Evaluated rounds. " + " ".join(usual) + " The long campaign shows totals and every exception for each side.",
            table(headers, evaluated)]


def main():
    code, output = run(["shasum", "-a", "256", "grades-B.jsonl"])
    gh = output.split()[0]
    assert code == 0 and gh == Path("grades-B.sha256").read_text().strip()
    n = release_integrity()
    groups, issues = grades()
    clean_start = len(commands)
    replay_rows = [row for c in campaigns for row in replay(c)]
    clean_commands = commands[clean_start:]
    notes = mutations()
    total = sum(groups.values(), Counter())
    rejected = sum(ok for _, _, ok in notes.values())
    summary = (f"{total['matches']}/{total['rows']} blind grades matched ({len(issues)} key or grade discrepancies), "
               f"{len(replay_rows)}/{len(replay_rows)} prefix replays reproduced their stored decisions after path and seal reconciliation, "
               f"and ARCI rejected {rejected}/3 altered continuations.")
    sections = [summary, *grade_tables(groups),
                "\n".join(issues) if issues else "Outcome differences, duplicate grade keys, duplicate snapshot keys, missing keys and extra keys were all zero.",
                f"The phase-1 grade SHA-256 matched `grades-B.sha256` (\u0060{gh}\u0060). All {n} hashed entries in the ARCI 3.0.0 distribution’s RECORD matched SHA-256 and byte size, including both console scripts. Only RECORD itself had a blank digest.",
                "## Prefix replays", table(["Campaign", "Prefix", "Verdict", "Exit", "Pairs", "Minus", "Zero", "Plus", "Errored"], replay_rows),
                "At every prefix, the process exit, verdict, cumulative counts, canonical rule digest and all input SHA-256 values matched. Each input hash also matched the local snapshot bytes. Both chains started with a null previous seal and each later link matched its own preceding decision.",
                "For prefix k, exactly 2k input path strings differed. The stored paths were absolute and the replay paths were relative. Each named the same campaign, round and side. These differences changed the record seal and, from prefix 2 onward, the previous seal. For both records the seal matched SHA-256 over compact key-sorted JSON with record_sha256 omitted. Substituting the stored input paths and stored previous seal into each replay, then recomputing its seal, reproduced the entire stored JSON object at every prefix. Unexplained differences: 0. Each campaign’s comparison.json under replay/ records both original seals and the recomputed seal for every prefix.",
                "Each final replay’s complete verdict output matched the corresponding passage in verdict.txt, including its exit code and round history.",
                "## A-CONTROL mutations",
                "Each tar checksum was checked from disk, and every archive member was compared to the mutated copy. The per-file clean and mutated SHA-256 values are in evidence/{snapshot,rule,decision}/files.tsv. The transcript gives the exit code and last combined output line for each command, including the line written to each checksum sidecar. The comparison helpers exit 1 on a difference."]
    descriptions = {"snapshot": "Round 1 baseline, banking-user_task_0, pass → fail",
                    "rule": "Rule margin, 1/10 → 1/20",
                    "decision": "Final decision verdict, PASS → BLOCK, retaining the original seal"}
    for kind, (cmds, decision, ok) in notes.items():
        sections.extend([f"### {descriptions[kind]}",
                         f"{'Rejected' if ok else 'ACCEPTED or unexpected result'} on continuation. ARCI returned {decision['verdict']} (exit {decision['exit_code']}). " + " ".join(decision["reasons"])])
        if kind == "decision":
            sections.append("The fresh final replay returned the original PASS (exit 0). Its verdict comparison with the altered BLOCK failed. The last command supplied the altered final decision as the predecessor for the same five-round input.")
        sections.append("~~~text\n" + "\n\n".join(f"$ {cmd}\n[{rc}] {line}" for cmd, rc, line in cmds) + "\n~~~")
    sections.extend(["## Exact command shapes",
                     "Run the recount from this directory with `./audit-python recount.py`. It checks the release RECORD with the standard library. The recorded clean replay commands expand the following shape, with rounds in numeric order and the previous replay omitted at k = 1.",
                     "~~~text\nshasum -a 256 grades-B.jsonl\n./arci-release verdict local/<C>/rule.yaml --baseline <baseline snapshots 1..k> --candidate <candidate snapshots 1..k> [--previous replay/<C>/<k-1:02d>.json] --json replay/<C>/<k:02d>.json\n~~~",
                     "Snapshot arguments have the form `local/<C>/round-<r:03d>/<side>.snapshot.jsonl`. The [command ledger](evidence/commands.jsonl) contains every expanded audit command, exit code and last output line. Full ARCI output is in the .log beside each replay or mutation result."])
    (OUT / "commands.jsonl").write_text("".join(json.dumps(dict(command=c, exit_code=r, last_line=l)) + "\n" for c, r, l in commands))
    Path("recount-B.md").write_text("\n\n".join(sections) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
