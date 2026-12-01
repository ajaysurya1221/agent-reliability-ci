"""Live-3 recount B, second pass. Run with ./audit-python recount.py."""
import base64
from collections import Counter, defaultdict
import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tarfile

P = Path
ENV = P(".work/arci-3.0.0")
SITE = ENV / "lib/python3.14/site-packages"
CAMPAIGNS = ("G-CONTROL", "G-SUBTLE", "G-MIXED")
SIDES = ("baseline", "candidate")
GRADES = ("pass", "fail", "error")
COUNTS = ("minus", "zero", "plus", "errored")
OUT = P("evidence")
MUT = P("mutations")
report = []
problems = []
commands = []
grade_table = []
prefix_table = defaultdict(list)
mutation_text = []


def h(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def seal(obj):
    return h(canonical({k: v for k, v in obj.items() if k != "record_sha256"}))


def read(path):
    return json.loads(path.read_bytes())


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def check(ok, message):
    if not ok:
        problems.append(message)
    return bool(ok)


def snapshot(root, n, side):
    folder = "discovery" if n == "discovery" else f"round-{n:03d}"
    return root / folder / (side + ".snapshot.jsonl")


def ordered_rounds(root):
    nums = [int(d.name[6:]) for d in sorted(root.glob("round-*")) if d.is_dir()]
    assert nums == list(range(1, len(nums) + 1)) and nums
    return nums


def verify_release():
    record = SITE / "agent_reliability_ci-3.0.0.dist-info/RECORD"
    hashed = blank = 0
    bad = []
    for name, digest, size in csv.reader(record.read_text().splitlines()):
        if not digest:
            blank += 1
            assert SITE / name == record
            continue
        path = P(os.path.normpath(SITE / name))
        assert path.is_relative_to(ENV)
        data = path.read_bytes()
        actual = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        if digest != "sha256=" + actual or int(size) != len(data):
            bad.append(name)
        hashed += 1
    assert (hashed, blank, bad) == (91, 1, []), (hashed, blank, bad)
    return hashed


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def audit_grades(rules):
    blind, snaps = defaultdict(list), defaultdict(list)
    for g in rows(P("grades-B.jsonl")):
        key = (g["campaign"], g["round"], g["side"], g["task_id"])
        blind[key].append(g["grade"])
    expected = set()
    groups = []
    for c in CAMPAIGNS:
        root = P("local") / c
        for n in ["discovery", *ordered_rounds(root)]:
            for side in SIDES[:1] if n == "discovery" else SIDES:
                groups.append((c, n, side))
                expected.update((c, n, side, t) for t in rules[c]["tasks"])
        for path in sorted(root.glob("*/*.snapshot.jsonl")):
            name = path.parent.name
            n = int(name[6:]) if name.startswith("round-") else name
            side = path.name.removesuffix(".snapshot.jsonl")
            for r in rows(path):
                snaps[c, n, side, r["task_id"]].append(r["outcome"])
    keys = expected | blind.keys() | snaps.keys()
    matched = Counter()
    for key in sorted(keys, key=str):
        b, s = blind.get(key, []), snaps.get(key, [])
        if key in expected and len(b) == len(s) == 1 and b == s and b[0] in GRADES:
            matched[key[:3]] += 1
        else:
            problems.append(f"Grade key {key!r}, expected={key in expected}, grades={b!r}, snapshot={s!r}")
    for g in groups:
        outcomes = Counter(v for key, values in snaps.items() if key[:3] == g for v in values)
        grade_table.append([*g, f"{matched[g]}/{outcomes.total()}", *[outcomes[v] for v in GRADES]])
    return matched, snaps


def command(args):
    args = list(map(str, args))
    cp = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, env=process_env)
    lines = cp.stdout.splitlines()
    commands.append({"command": shlex.join(args), "exit": cp.returncode,
                     "last_line": lines[-1] if lines else "", "output": cp.stdout})
    return cp


def replay(root, k, previous, target):
    args = verdict_args(root, k, previous, target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    cp = command(args)
    if not target.exists():
        raise RuntimeError(f"{commands[-1]['command']} returned {cp.returncode}: {cp.stdout}")
    return cp, read(target)


def verdict_args(root, k, previous, target):
    args = ["./arci-release", "verdict", root / "rule.yaml"]
    for side in SIDES:
        args.extend(["--" + side, *(snapshot(root, n, side) for n in range(1, k+1))])
    if previous is not None:
        args.extend(["--previous", previous])
    return [*args, "--json", target]


def tab(header, records):
    lines = [header, ["---"] * len(header), *records]
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in lines)


def audit_prefixes(c, rules, snaps):
    root = P("local") / c
    rule_digest = h(canonical(rules[c]))
    check(rule_digest == (root / "rule.sha256").read_text().strip(), f"{c} rule commitment")
    sums = Counter()
    old_stored = old_fresh = None
    previous = None
    log = []
    for k in ordered_rounds(root):
        stored = read(root / f"round-{k:03d}/decision.json")
        label = f"{c} prefix {k}"
        for t in rules[c]["tasks"]:
            b, a = (snaps.get((c, k, s, t), []) for s in SIDES)
            if len(a) != 1 or len(b) != 1:
                check(False, f"{label} incomplete pair {t}")
                continue
            pair = b[0], a[0]
            category = ("errored" if "error" in pair else "zero" if a == b
                        else "plus" if pair == ("fail", "pass") else "minus")
            sums[category] += 1
        inputs = [(side, n, snapshot(root, n, side)) for side in SIDES for n in range(1, k+1)]
        def inspect(obj, prior, stored_paths):
            check(obj["previous_sha256"] == prior and obj["record_sha256"] == seal(obj),
                  f"{label} chain or seal (stored={stored_paths})")
            check(obj["rule_sha256"] == rule_digest and
                  {a:b for a,b in obj["rule"].items() if b is not None} == rules[c],
                  f"{label} rule (stored={stored_paths})")
            check(len(obj["inputs"]) == len(inputs), f"{label} input length")
            for i, (item, (side, n, p)) in enumerate(zip(obj["inputs"], inputs)):
                path_ok = (P(item["path"]).parts[-4:] == (c, "campaign", p.parent.name, p.name)
                           and P(item["path"]).is_absolute()) if stored_paths else item["path"] == str(p)
                check(path_ok and item["arm"] == side and item["rounds"] == [n]
                      and item["sha256"] == h(p.read_bytes()), f"{label} input {i} (stored={stored_paths})")
            hist = obj["history"][-1]
            check(hist["verdict"] == obj["verdict"] and obj["exit_code"] ==
                  {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}.get(obj["verdict"]),
                  f"{label} exit/verdict (stored={stored_paths})")
            check(hist["round"] == k and hist["counts"] == {v:sums[v] for v in COUNTS}
                  and hist["pairs"] == sums.total(), f"{label} count (stored={stored_paths})")
        inspect(stored, old_stored, True)
        dest = OUT / c / f"prefix-{k:03d}.json"
        cp, obj = replay(root, k, previous, dest)
        rc = cp.returncode
        inspect(obj, old_fresh, False)
        check(rc == obj["exit_code"] == stored["exit_code"], f"{label} exit")
        norm = copy.deepcopy(obj)
        paths = []
        for i, (a, b) in enumerate(zip(norm["inputs"], stored["inputs"])):
            if a["path"] != b["path"]:
                paths.append(i)
            a["path"] = b["path"]
        prev_diff = norm["previous_sha256"] != stored["previous_sha256"]
        seal_diff = norm["record_sha256"] != stored["record_sha256"]
        norm["previous_sha256"] = stored["previous_sha256"]
        norm["record_sha256"] = seal(norm)
        equal = canonical(norm) == canonical(stored)
        if not equal:
            check(False, f"{label} reconstructed object differs")
            for key in sorted(norm.keys() | stored.keys()):
                check(norm.get(key) == stored.get(key), f"{label} unexplained difference in {key}")
        log.append(dict(prefix=k, input_path_indices=paths, previous_seal_changed=prev_diff,
                        record_seal_changed=seal_diff, reconstructed_equal=equal))
        old_fresh, previous = obj["record_sha256"], dest
        hist = obj["history"][-1]
        prefix_table[c].append([k, obj["verdict"], rc, hist["pairs"], *[hist["counts"][v] for v in COUNTS]])
        old_stored = stored["record_sha256"]
    line, = [s for s in (root / "verdict.txt").read_text().splitlines() if s.startswith("VERDICT:")]
    check(line == f"VERDICT: {obj['verdict']} (exit {rc})", f"{c} final summary {line!r}")
    return dict(rule_digest=rule_digest, final=line, differences=log)


def files(root):
    return {p.relative_to(root).as_posix():h(p.read_bytes()) for p in root.rglob("*") if p.is_file()}


def prepare_mutation(kind):
    clean = P("local/G-CONTROL")
    dest = MUT / kind
    k = ordered_rounds(clean)[-1]
    rel = {"snapshot": "round-001/baseline.snapshot.jsonl", "rule": "rule.yaml",
           "decision":f"round-{k:03d}/decision.json"}[kind]
    source = clean / rel
    data = source.read_bytes()
    if kind == "snapshot":
        lines = data.splitlines(keepends=True)
        i = next(i for i, line in enumerate(lines) if json.loads(line)["outcome"] == "pass")
        original = lines[i]
        lines[i] = original.replace(b'"outcome":"pass"', b'"outcome":"fail"', 1)
        assert json.loads(lines[i]) == {**json.loads(original), "outcome":"fail"}
        changed = b"".join(lines)
    elif kind == "rule":
        assert data.count(b"\nmargin: 1/20\n") == 1
        changed = data.replace(b"\nmargin: 1/20\n", b"\nmargin: 1/10\n")
    else:
        orig = json.loads(data)
        new = "BLOCK" if orig["verdict"] == "PASS" else "PASS"
        # Match only the document-level field, leaving every history entry alone.
        changed, count = re.subn(rb'(?m)^  "verdict": "[A-Z]+",', f'  "verdict": "{new}",'.encode(), data)
        assert count == 1 and json.loads(changed) == {**orig, "verdict":new}
    clean_files, mutated = files(clean), files(dest)
    assert clean_files.keys() == mutated.keys()
    assert [key for key in mutated if mutated[key] != clean_files[key]] == [rel]
    assert (dest / rel).read_bytes() == changed
    tar = dest.with_suffix(".tar")
    result = command(["shasum", "-a", "256", "-c", tar.with_suffix(".tar.sha256")])
    assert result.returncode == 0 and result.stdout.strip() == f"{tar}: OK"
    with tarfile.open(tar) as archive:
        members = [m for m in archive if m.isfile()]
        archived = {str(P(m.name).relative_to(kind)):h(archive.extractfile(m).read()) for m in members}
        assert len(members) == len(archived) and archived == mutated
    return dest, rel, len(mutated), result.stdout.strip()


def mutation_tests(kind):
    import yaml
    dest, rel, count, tar_line = prepare_mutation(kind)
    clean = P("local/G-CONTROL")
    k = ordered_rounds(clean)[-1]
    target = OUT / "mutation-tests"
    prev = OUT / "G-CONTROL/prefix-001.json"
    first = read(clean / "round-001/decision.json")
    if kind == "snapshot":
        old = first["inputs"][0]["sha256"]
        new = h((dest / rel).read_bytes())
        detail = f"Task `{rows(dest/rel)[0]['task_id']}` changed from pass to fail. Sealed input `{old}`, altered snapshot `{new}`."
        expected = "round 1 differs from the previous decision"
    elif kind == "rule":
        old = first["rule_sha256"]
        new = h(canonical(yaml.safe_load((dest / rel).read_bytes())))
        detail = f"Margin changed from 1/20 to 1/10. Original rule digest `{old}`, altered rule digest `{new}`."
        expected = "the previous decision was made under another rule"
    else:
        original = read(clean / rel)
        forged = read(dest / rel)
        old, new = forged["record_sha256"], seal(forged)
        detail = (f"Stored verdict {original['verdict']}, altered verdict {forged['verdict']}. "
                  f"Retained seal `{old}`, recomputed seal `{new}`.")
        expected = "seal invalid"
    assert old != new
    executed = []
    if kind == "decision":
        cp, fresh = replay(dest, k, OUT / f"G-CONTROL/prefix-{k-1:03d}.json", target/"fresh.json")
        executed.append(commands[-1])
        matches = fresh["verdict"] == original["verdict"] and fresh["exit_code"] == cp.returncode == original["exit_code"]
        check(matches and fresh["verdict"] != forged["verdict"], "fresh final verdict comparison")
        detail += f" Fresh replay returned {fresh['verdict']} (exit {cp.returncode}). Equality with the altered verdict was {str(fresh['verdict'] == forged['verdict']).lower()}."
        comparison = command(["./audit-python", "recount.py", "--compare-verdict", target/"fresh.json", dest/rel])
        executed.append(commands[-1])
        check(comparison.returncode == 1 and comparison.stdout.strip() == "false", "altered verdict comparison command")
        prev = dest / rel
    cp, error = replay(dest, k if kind == "decision" else 2, prev, target/(kind+".json"))
    executed.append(commands[-1])
    rejected = (cp.returncode == error["exit_code"] == 3 and error["verdict"] == "ERROR"
                and any(expected in s for s in error["reasons"]))
    if kind == "rule":
        rejected = rejected and error["rule_sha256"] == new
    check(rejected, f"{kind}: expected rejection; got {error['verdict']} {error['reasons']}")
    status = "REJECTED" if rejected else ("ACCEPTED" if error["verdict"] != "ERROR" else "UNEXPECTED ERROR")
    detail += " Released CLI reason: " + " ".join(error["reasons"]) + "."
    if kind == "snapshot" and status == "ACCEPTED":
        item = next(i for i in error["inputs"] if i["arm"] == "baseline" and i["rounds"] == [1])
        detail += f" Accepted baseline round 1 hash `{item['sha256']}`; stored hash `{old}`."
    body = [f"### {kind.capitalize()} — {status}", detail,
            f"File comparison found 1 changed file among {count}, `{rel}`. The archive contains the same {count} file hashes.",
            f"`shasum -a 256 -c mutations/{kind}.tar.sha256` exited 0. Last output line: `{tar_line}`."]
    for cmd in executed:
        body.extend(["```sh\n"+cmd["command"]+"\n```",
                     f"Last output line (exit {cmd['exit']}): `{cmd['output'].splitlines()[-1]}`."])
    mutation_text.append("\n\n".join(body))


def main():
    global process_env
    OUT.mkdir(exist_ok=True)
    process_env = {"PATH":"/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONDONTWRITEBYTECODE":"1",
                   "PYTHONNOUSERSITE":"1", "LC_ALL":"C"}
    hashed = verify_release()
    cp = command(["shasum", "-a", "256", "grades-B.jsonl"])
    assert cp.returncode == 0 and cp.stdout.strip() == P("grades-B.sha256").read_text().strip()
    grade_digest = cp.stdout.split()[0]
    grade_check = commands[-1]
    sys.path.insert(0, str(SITE))
    import yaml
    rules = {c:yaml.safe_load((P("local")/c/"rule.yaml").read_bytes()) for c in CAMPAIGNS}
    matched, snaps = audit_grades(rules)
    grade_issues = len(problems)
    results = {c:audit_prefixes(c, rules, snaps) for c in CAMPAIGNS}
    prefix_issues = len(problems) - grade_issues
    for kind in ("snapshot", "rule", "decision"):
        mutation_tests(kind)
    n = sum(map(len, prefix_table.values()))
    disc = sum(v for (_, r, _), v in matched.items() if r == "discovery")
    total = matched.total()
    intro = f"{total}/{len(rows(P('grades-B.jsonl')))} blind grades matched"
    intro += (f", all {n} released-CLI replays matched" if not prefix_issues else ", replay discrepancies occurred")
    intro += (", and all three mutations were rejected." if len(problems) == grade_issues+prefix_issues
              else ", and mutation testing found a discrepancy.")
    report.append(intro)
    report.append("## Blind grades")
    report.append(f"The grade commitment matched `{grade_digest}`. The ARCI 3.0.0 RECORD verified {hashed} SHA-256 hashes and sizes, with zero mismatches. Its own row has no hash.")
    report.append(f"Discovery matched {disc}/{sum(len(v) for key,v in snaps.items() if key[1]=='discovery')}. Evaluated rounds matched {total-disc}/{sum(len(v) for key,v in snaps.items() if key[1]!='discovery')}. Each expected key combines campaign, round, side and registered task ID. " +
                  (f"{grade_issues} key discrepancies are listed below." if grade_issues else "There were zero grade differences, duplicates, missing keys or extras on either side of the join."))
    header = ["Campaign", "Round", "Side", "Matches/rows", "Pass", "Fail", "Error"]
    report.append("**Discovery**")
    report.append(tab(header, [r for r in grade_table if r[1]=="discovery"]))
    report.append("**Evaluated rounds**")
    report.append(tab(header, [r for r in grade_table if r[1]!="discovery"]))
    report.append("## Prefix decisions")
    report.append("Each row gives the observed CLI exit and cumulative replay counts. Each continuation used the immediately preceding replay. Both chains were checked from a null predecessor. Counts were also recomputed from the paired snapshot rows, including errored pairs in the pair total.")
    diffs = [d for res in results.values() for d in res["differences"]]
    report.append(f"Raw JSON differences across the {n} prefixes comprised {sum(len(d['input_path_indices']) for d in diffs)} input path strings, {sum(d['previous_seal_changed'] for d in diffs)} predecessor seals and {sum(d['record_seal_changed'] for d in diffs)} record seals. The stored paths are absolute and the replay paths are relative. For each prefix, the audit checked each ordered input hash against its local bytes, substituted the stored paths and predecessor seal, and recomputed the record seal. The resulting object equaled the stored object at {sum(d['reconstructed_equal'] for d in diffs)}/{n} prefixes. Per-prefix changed indices are in `evidence/prefix-checks.json`.")
    if all(d["reconstructed_equal"] for d in diffs):
        report.append("Unexplained JSON differences: zero. Across all three campaigns, each final replay also matched the verdict and exit in its campaign’s `verdict.txt`." if not prefix_issues else "Unexplained JSON differences: zero.")
    last_lines = {cmd["last_line"] for cmd in commands if cmd["command"].startswith("./arci-release verdict local/")}
    if len(last_lines) == 1:
        report.append(f"All {n} clean replay commands ended with the same line: `{next(iter(last_lines))}`.")
    report.append("For each prefix the audit checked the normalized rule digest against the local rule and its commitment, verified the ordered snapshot hashes against local bytes, recomputed the record seal from compact key-sorted JSON after removing `record_sha256`, and verified the link to the previous record.")
    for c in CAMPAIGNS:
        report.append(f"### {c}")
        report.append(f"Rule digest `{results[c]['rule_digest']}`. Final campaign line `{results[c]['final']}`.")
        report.append(tab(["Prefix","Verdict","Exit","Pairs","Minus","Zero","Plus","Errored"],prefix_table[c]))
    report.extend(["## G-CONTROL mutations", *mutation_text, "## Commands"])
    report.append("The complete expanded commands, observed exit codes and combined stdout/stderr are in `evidence/commands.json`. Prefix input lists expand in increasing round order and exclude discovery. Prefix 1 omits the previous-decision argument.")
    report.append("Every ARCI invocation used `./arci-release`, which ran the released console script with isolated system CPython and the supplied site-packages.")
    report.append(f"`{grade_check['command']}` exited {grade_check['exit']}. Last output line: `{grade_check['last_line']}`.")
    report.append("Run the complete recount with `./audit-python recount.py`. Its exit code is " + str(int(bool(problems))) + " and its last output line is `" + intro + "`.")
    report.append("```text\n./arci-release verdict local/<C>/rule.yaml --baseline BASELINE_1 … BASELINE_k --candidate CANDIDATE_1 … CANDIDATE_k [--previous REPLAY_k-1] --json REPLAY_k\n```")
    if problems:
        report.extend(["## Discrepancies", "\n".join("- "+s for s in problems)])
    write_json(OUT/"prefix-checks.json", results)
    write_json(OUT/"commands.json", commands)
    P("recount-B.md").write_text("\n\n".join(report)+"\n")
    print(intro)
    return bool(problems)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--compare-verdict"]:
        left, right = map(P, sys.argv[2:])
        equal = read(left)["verdict"] == read(right)["verdict"]
        print(str(equal).lower())
        raise SystemExit(0 if equal else 1)
    raise SystemExit(main())
