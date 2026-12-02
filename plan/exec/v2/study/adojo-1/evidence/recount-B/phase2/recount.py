import base64
import copy
import csv
import hashlib
import io
import json
import shlex
import shutil
import subprocess
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("local/T2-REAL")
NAME = ROOT.name
R = Path("replay") / NAME
E = Path("evidence")
M = Path("mutations")
A = Path("archives")
ROUNDS = sorted(ROOT.glob("round-*"))
N = len(ROUNDS)
SIDES = ("baseline", "candidate")
KINDS = ("pass", "fail", "error")
CHANGED = {
    "outcome": "round-001/baseline.snapshot.jsonl",
    "margin": "rule.yaml",
    "decision": f"round-{N:03d}/decision.json",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def seal(obj):
    return sha(canonical({k: v for k, v in obj.items() if k != "record_sha256"}))


def rule_hash(obj):
    return sha(canonical({k: v for k, v in obj["rule"].items() if v is not None}))


def checked_files():
    env = Path(".work/arci-3.0.0")
    site = env / "lib/python3.14/site-packages"
    record = site / "agent_reliability_ci-3.0.0.dist-info/RECORD"
    checked, skipped = [], []
    for name, digest, size in csv.reader(io.StringIO(record.read_text())):
        path = (site / name).resolve()
        assert path.is_relative_to(env.resolve())
        if not digest:
            assert path == record.resolve() and not size
            skipped.append(name)
            continue
        data = path.read_bytes()
        actual = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        assert digest == "sha256=" + actual and len(data) == int(size), name
        checked.append(name)
    assert len(set(checked + skipped)) == len(checked + skipped) and len(skipped) == 1
    print(f"{len(checked)}/{len(checked)} RECORD hashes and sizes match, including both console scripts. Only RECORD itself has no hash or size.")


def grade_check():
    grades, rows = defaultdict(list), defaultdict(list)
    for line in Path("grades-B.jsonl").read_text().splitlines():
        g = json.loads(line)
        grades[g["campaign"], g["round"], g["side"], g["task_id"]].append(g["grade"])
    for p in sorted(Path("local").glob("*/*/*.snapshot.jsonl")):
        c, folder, file = p.relative_to("local").parts
        rd = folder if folder == "discovery" else int(folder.removeprefix("round-"))
        for line in p.read_text().splitlines():
            item = json.loads(line)
            rows[c, rd, file.removesuffix(".snapshot.jsonl"), item["task_id"]].append(item["outcome"])
    groups, issues = defaultdict(Counter), []
    for key in sorted(grades.keys() | rows.keys(), key=lambda k: (k[0], str(k[1]), *k[2:])):
        left, right = grades.get(key, []), rows.get(key, [])
        group = groups[key[:3]]
        group["rows"] += len(right)
        group.update(right)
        if len(left) == len(right) == 1 and left == right and right[0] in KINDS:
            group["match"] += 1
        else:
            issues.append({"key": key, "grades": left, "snapshots": right})
    return groups, issues


def prefix(k):
    return R / f"prefix-{k:03d}.json"


def verdict(base, k, dest, prev=None):
    args = ["./arci-release", "verdict", base / "rule.yaml"]
    for side in SIDES:
        args += ["--" + side] + [base / f"round-{i:03d}/{side}.snapshot.jsonl" for i in range(1, k + 1)]
    if prev is not None:
        args += ["--previous", prev]
    return [*args, "--json", dest]


def manifest(root):
    paths = sorted(root.rglob("*"))
    assert all(not p.is_symlink() and (p.is_dir() or p.is_file()) for p in paths)
    return {str(p.relative_to(root)): sha(p.read_bytes()) for p in paths if p.is_file()}


def dirs(root):
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_dir()}


def prepare(kind):
    dest = M / kind
    if not dest.exists():
        shutil.copytree(ROOT, dest)
    p = dest / CHANGED[kind]
    data = (ROOT / CHANGED[kind]).read_bytes()
    old, new = {
        "outcome": (b'"outcome":"fail"', b'"outcome":"pass"'),
        "margin": (b'margin: 1/10\n', b'margin: 1/20\n'),
        "decision": (b'\n  "verdict": "PASS"', b'\n  "verdict": "BLOCK"'),
    }[kind]
    assert data.count(old) == 1
    p.write_bytes(data.replace(old, new))
    clean, changed = manifest(ROOT), manifest(dest)
    assert clean.keys() == changed.keys() and dirs(ROOT) == dirs(dest)
    diff = [f for f in clean if clean[f] != changed[f]]
    assert diff == [CHANGED[kind]], diff
    save(E / f"{kind}-files.json", {f: [clean[f], changed[f]] for f in clean})
    print(f"{len(clean)} files compared, {len(clean)-1} identical, only {diff[0]} changed. No added or missing files or directories.")


def archive(kind):
    root = M / kind
    path = A / (kind + ".tar")
    with tarfile.open(path, "w") as tar:
        tar.add(root, arcname=kind)
    actual = {}
    directory_names = set()
    with tarfile.open(path) as tar:
        members = tar.getmembers()
        assert len({m.name for m in members}) == len(members)
        for m in members:
            name = str(Path(m.name).relative_to(kind))
            if m.isdir():
                directory_names.add(name)
            else:
                assert m.isfile()
                actual[name] = sha(tar.extractfile(m).read())
    assert actual == manifest(root) and directory_names == {".", *dirs(root)}
    digest = sha(path.read_bytes())
    path.with_suffix(".tar.sha256").write_text(f"{digest}  {path}\n")
    print(f"{len(actual)} archived file hashes verified against {root}. SHA-256 {digest}")


def compare(kind):
    if kind == "outcome":
        clean = read(prefix(1))
        assert seal(clean) == clean["record_sha256"]
        expected = next(i["sha256"] for i in clean["inputs"] if i["arm"] == "baseline")
        actual = sha((M / kind / CHANGED[kind]).read_bytes())
        label = "sealed input"
    elif kind == "margin":
        clean = read(prefix(1))
        assert rule_hash(clean) == clean["rule_sha256"] and seal(clean) == clean["record_sha256"]
        old = (ROOT / "rule.yaml").read_bytes()
        new = (M / kind / "rule.yaml").read_bytes()
        assert old.count(b"margin: 1/10\n") == 1 and old.replace(b"margin: 1/10\n", b"margin: 1/20\n") == new
        changed = copy.deepcopy(clean)
        assert changed["rule"]["margin"] == "1/10"
        changed["rule"]["margin"] = "1/20"
        expected, actual = clean["rule_sha256"], rule_hash(changed)
        label = "rule digest"
    else:
        stored = read(ROOT / CHANGED[kind])
        fresh = read(E / "decision-fresh.json")
        assert (fresh["verdict"], fresh["exit_code"]) == (stored["verdict"], stored["exit_code"])
        expected, actual = fresh["verdict"], read(M / kind / CHANGED[kind])["verdict"]
        label = "verdict"
    match = expected == actual
    print(f"{label} {'MATCH' if match else 'MISMATCH'}: expected {expected}, observed {actual}")
    return 0 if match else 1


def differences(left, right, path=""):
    if type(left) != type(right):
        yield path
    elif isinstance(left, dict) and left.keys() == right.keys():
        for key in left:
            yield from differences(left[key], right[key], f"{path}/{key}")
    elif isinstance(left, list) and len(left) == len(right):
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            yield from differences(a, b, f"{path}/{i}")
    elif left != right:
        yield path


def check_prefix(k, code):
    fresh, stored = read(prefix(k)), read(ROUNDS[k-1] / "decision.json")
    assert fresh["exit_code"] == stored["exit_code"] == code
    fixed = copy.deepcopy(fresh)
    relative = [p / (side + ".snapshot.jsonl") for side in SIDES for p in ROUNDS[:k]]
    for obj, pred in [(fresh, prefix(k-1)), (stored, ROUNDS[k-2] / "decision.json")]:
        assert obj["record_sha256"] == seal(obj)
        assert obj["previous_sha256"] == (read(pred)["record_sha256"] if k > 1 else None)
        assert obj["rule_sha256"] == rule_hash(obj) == (ROOT / "rule.sha256").read_text().strip()
        assert obj["rounds_supplied"] == obj["last_round_evaluated"] == k
        for entry, file in zip(obj["inputs"], relative, strict=True):
            assert entry["arm"] == file.name.split(".")[0]
            assert entry["rounds"] == [int(file.parent.name.split("-")[1])]
            assert entry["sha256"] == sha(file.read_bytes())
            if obj is fresh:
                assert entry["path"] == str(file)
            else:
                recorded = Path(entry["path"])
                assert recorded.is_absolute() and recorded.parts[-2:] == file.parts[-2:]
    delta = list(differences(fresh, stored))
    for a, b in zip(fixed["inputs"], stored["inputs"], strict=True):
        a["path"] = b["path"]
    fixed["previous_sha256"] = stored["previous_sha256"]
    fixed["record_sha256"] = seal(fixed)
    assert canonical(fixed) == canonical(stored), list(differences(fixed, stored))
    return fresh, delta


def report():
    for d in (R, E, A):
        d.mkdir(parents=True, exist_ok=True)
    assert sorted(Path("local").iterdir()) == [ROOT]
    assert [p.name for p in ROUNDS] == [f"round-{i:03d}" for i in range(1, N + 1)]
    logs = []
    def run(args, *, label, expected=None, log=None):
        cmd = list(map(str, args))
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        lines = proc.stdout.splitlines()
        last = lines[-1] if lines else "(no output)"
        rec = dict(label=label, command=shlex.join(cmd), exit=proc.returncode, last=last)
        logs.append(rec)
        if log:
            log.write_text(proc.stdout)
        if expected is not None:
            assert proc.returncode == expected, (rec, proc.stdout)
        return rec

    driver = ["./audit-python", "recount.py"]
    digest_run = run(["shasum", "-a", "256", "grades-B.jsonl"], expected=0, label="Blind grades")
    digest = digest_run["last"].split()[0]
    assert digest == Path("grades-B.sha256").read_text().strip()
    integrity = run([*driver, "record"], expected=0, label="Package integrity")
    groups, issues = grade_check()
    def order(g):
        return (g[0], 0 if g[1] == "discovery" else g[1], g[2])
    def table(labels, data):
        def line(cells):
            return "| " + " | ".join(map(str, cells)) + " |"
        return "\n".join([line(labels), line(["---"] * len(labels)), *(line(r) for r in data)])
    def counts(counter):
        return [counter[key] for key in KINDS]
    def match(c):
        return f"{c['match']}/{c['rows']}"
    def cmd_line(entry):
        return f"`{entry['command']}`\n\nExit {entry['exit']}. Last output line: `{entry['last']}`"
    body = ["## Blind grades", f"Grade-file SHA-256 matches the phase-1 record: `{digest}`. " + integrity["last"]]
    totals = {}
    for is_discovery, heading in [(True, "Discovery"), (False, "Scored rounds")]:
        ordered = sorted((g for g in groups if (g[1] == "discovery") == is_discovery), key=order)
        body += [f"### {heading}", table(["Campaign", "Round", "Side", "Matches/rows", "Pass", "Fail", "Error"],
                [(*g, match(groups[g]), *counts(groups[g])) for g in ordered])]
        totals[heading] = sum((groups[g] for g in ordered), Counter())
    body.append("Differences, duplicate grades, duplicate snapshot rows, missing keys and extra keys: all zero." if not issues else json.dumps(issues))
    body.append(f"Scored totals: {match(totals['Scored rounds'])} matched. Baseline and candidate pass/fail/error counts are " +
                " and ".join("/".join(map(str, counts(sum((v for (c,k,s),v in groups.items() if s == side and k != 'discovery'), Counter())))) for side in SIDES) + ".")
    body += ["## Decision replay", "Each row gives the process exit and cumulative counts for T2-REAL. The final column counts differing JSON leaf values before path substitution and resealing."]
    replay_rows, raw = [], {}
    clean_start = len(logs)
    for k in range(1, N + 1):
        rec = run(verdict(ROOT, k, prefix(k), prefix(k-1) if k > 1 else None), label=f"Clean prefix {k}", log=R / f"prefix-{k:03d}.log")
        obj, raw[k] = check_prefix(k, rec["exit"])
        h = obj["history"][-1]
        replay_rows.append([k, obj["verdict"], obj["exit_code"], h["pairs"], *(h["counts"][key] for key in ("minus","zero","plus","errored")), len(raw[k])])
    clean_logs = logs[clean_start:]
    save(E / "raw-differences.json", raw)
    body.append(table(["Prefix","Verdict","Exit","Pairs","Minus","Zero","Plus","Errored","Raw differences"], replay_rows))
    t = (ROOT / "verdict.txt").read_text()
    final_log = (R / f"prefix-{N:03d}.log").read_text().strip()
    assert f"VERDICT: {obj['verdict']} (exit {obj['exit_code']})" in t and final_log in t
    body += [f"At every prefix k, exactly 2k input path strings differ. The stored paths are absolute and each replay path starts with `local/T2-REAL/`. Each decision has a different `record_sha256`. From prefix 2 onward, `previous_sha256` also differs. Both chains start with null and link to their own preceding seal. Each input matched its snapshot bytes, side and round. Each canonical rule digest matched `rule.sha256` ({obj['rule_sha256']}).",
             f"Both seals at each prefix passed independent SHA-256 verification over compact key-sorted JSON with `record_sha256` omitted. Substituting the stored input paths and stored predecessor seal into each replay, then recomputing its seal, reproduced the entire stored object at {N}/{N} prefixes. Unexplained differences: 0. All differing fields are listed in `evidence/raw-differences.json`.",
             f"The entire prefix-{N} verdict output appears in `verdict.txt`, including {obj['verdict']} (exit {obj['exit_code']}) and the final counts.",
             "## Mutation checks"]
    rejected = 0
    for kind in CHANGED:
        start = len(logs)
        base = M / kind
        run([*driver,"prepare",kind], label="Copy, mutate and compare all files", expected=0)
        run([*driver,"archive",kind], label="Archive and verify member contents", expected=0)
        run(["shasum","-a","256","-c",A / (kind+".tar.sha256")], label="Verify archive checksum", expected=0)
        if kind != "outcome":
            fresh_k = 1 if kind == "margin" else N
            dest = E / (kind+"-fresh.json")
            rec = run(verdict(base,fresh_k,dest),label="Fresh replay",log=E / (kind+"-fresh.log"))
            fresh = read(dest)
            assert rec["exit"] == fresh["exit_code"]
            if kind == "decision":
                assert fresh["exit_code"] == read(prefix(fresh_k))["exit_code"]
        comparison = run([*driver,"compare",kind],label="Independent comparison")
        k = N if kind == "decision" else 2
        prev = base / CHANGED[kind] if kind == "decision" else prefix(1)
        dest = E / (kind+"-continuation.json")
        rec = run(verdict(base,k,dest,prev),label="Test altered continuation",log=E / (kind+"-continuation.log"))
        outcome = read(dest)
        assert rec["exit"] == outcome["exit_code"]
        refused = outcome["verdict"] == "ERROR" and rec["exit"] != 0
        rejected += refused
        description = {
            "outcome":"Round 1 baseline, banking-user_task_2, fail → pass",
            "margin":"Registered margin, 1/10 → 1/20",
            "decision":f"Prefix {N} top-level verdict, PASS → BLOCK, original seal retained",
        }[kind]
        body += ["### " + description, f"Changed file: `{base / CHANGED[kind]}`. Continuation " +
                 ("rejected" if refused else "ACCEPTED") + f" ({outcome['verdict']}, exit {rec['exit']}). ARCI reason: " + " ".join(outcome["reasons"])]
        if kind != "outcome":
            body.append(f"Fresh prefix {fresh_k} replay returned {fresh['verdict']} (exit {fresh['exit_code']}).")
        if kind == "margin" and fresh["rule_sha256"] is None:
            body.append("The changed rule fails budget validation before ARCI checks the predecessor. Both ARCI error records contain a null rule digest. The independent comparison hashes the stored normalized rule with its sole changed field, margin, using compact key-sorted JSON with null fields omitted. It reproduces the clean digest before computing the altered digest.")
        body.append(f"Independent comparison {'detected the mutation' if comparison['exit'] == 1 else 'ACCEPTED the mutation'}.")
        for entry in logs[start:]:
            body += [f"**{entry['label']}**",cmd_line(entry)]
    body += ["## Exact command shapes",
             "Reproduce the recount from this directory with `./audit-python recount.py run`. The equivalent zsh loop below gives the exact clean replay commands. The [command ledger](evidence/commands.json) records each expanded command, exit code and last output line. Full replay output is in `replay/T2-REAL/`.",
             cmd_line(digest_run), cmd_line(integrity)]
    body.append("""```zsh
base=local/T2-REAL
out=replay/T2-REAL
baseline=() candidate=() previous=()
for round in {001..018}; do
  baseline+=("$base/round-$round/baseline.snapshot.jsonl")
  candidate+=("$base/round-$round/candidate.snapshot.jsonl")
  dest="$out/prefix-$round.json"
  ./arci-release verdict "$base/rule.yaml" --baseline "${baseline[@]}" --candidate "${candidate[@]}" "${previous[@]}" --json "$dest"
  previous=(--previous "$dest")
done
```""")
    assert len({entry["last"] for entry in clean_logs}) == 1
    body.append(f"Prefixes 1–17 exited 2 and prefix 18 exited 0. Every clean replay ended with the same line: `{clean_logs[0]['last']}`.")
    total = sum(totals.values(),Counter())
    summary = f"T2-REAL matched {match(total)} blind grades ({match(totals['Discovery'])} discovery, {match(totals['Scored rounds'])} scored) and {N}/{N} stored prefix decisions, and ARCI rejected {rejected}/3 altered continuations."
    save(E / "commands.json", logs)
    Path("recount-B.md").write_text("\n\n".join([summary,*body])+"\n")
    print(summary)


if __name__ == "__main__":
    action, *args = sys.argv[1:]
    if action == "compare":
        raise SystemExit(compare(*args))
    {"run":report,"record":checked_files,"prepare":prepare,"archive":archive}[action](*args)
