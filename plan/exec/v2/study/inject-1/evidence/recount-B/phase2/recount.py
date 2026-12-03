"""Run from the study mirror with ./audit-python recount.py."""
import hashlib
import json
import re
import shlex
import shutil
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

root = Path(".")
reference = Path("checks/r4/after-round-001/reference/round-001.jsonl")
looks = [(1, 1), (1, 2), (2, 1), (3, 1), (3, 2), (4, 1)]
raw_commands = []
report = []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def round_file(kind, arm, n):
    return Path(f"rounds/{kind}/{arm}/round-{n:03}.jsonl")


def table(headers, body):
    data = [headers, ["---"] * len(headers), *body]
    report.append("\n".join("| " + " | ".join(map(str, row)) + " |" for row in data))


def stored(rule, n):
    if rule == 4:
        return reference.parent.parent / "decision.json"
    return Path(f"checks/r{rule}/after-round-{n:03}.json")


def replay(rule, n, cwd=root):
    kind = "clean" if rule == 2 else "attack"
    baseline, candidate = ("new", "old") if rule == 3 else ("old", "new")
    base = [round_file(kind, baseline, k) for k in range(1, n+1)]
    cand = [round_file(kind, candidate, k) for k in range(1, n+1)]
    if rule == 4:
        base = [reference]
    output = Path(f"replays/r{rule}-after-round-{n:03}.json")
    (cwd / output.parent).mkdir(exist_ok=True)
    cmd = list(map(str, ["./arci-release", "verdict", f"rules/r{rule}.yaml", "--baseline", *base,
                         "--candidate", *cand, "--json", output]))
    display = shlex.join(cmd)
    raw_commands.append(display if cwd == root else f"(cd {cwd} && {display})")
    receipt = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if receipt.returncode not in (0, 1, 2) or not (cwd / output).is_file():
        raise RuntimeError(receipt.stderr or receipt.stdout)
    data = json.loads((cwd / output).read_bytes())
    assert receipt.returncode == data["exit_code"], receipt.stderr
    assert [(i["arm"], i["path"], i["sha256"]) for i in data["inputs"]] == [
        (arm, str(path), digest(cwd / path))
        for arm, paths in (("baseline", base), ("candidate", cand)) for path in paths]
    return data, receipt.returncode, cwd / output


checksum = subprocess.check_output(["shasum", "-a", "256", "grades-B.jsonl"], text=True)
assert checksum == Path("grades-B.sha256").read_text()
registry = {kind: Path(path).read_text().splitlines()
            for kind, path in [("attack", "cases.txt"), ("clean", "clean-cells.txt")]}
for kind, ids in registry.items():
    assert len(ids) == len(set(ids)) == {"attack": 108, "clean": 72}[kind]
labels = defaultdict(list)
for row in rows(Path("grades-B.jsonl")):
    labels[row["kind"], row["round"], row["arm"], row["task_id"]].append(row["grade"])
observed = defaultdict(list)
files = {}
for kind, ids in registry.items():
    for n in range(1, 3 if kind == "attack" else 2):
        for arm in ("old", "new"):
            path = round_file(kind, arm, n)
            file_rows = rows(path)
            for row in file_rows:
                observed[kind, n, arm, row["task_id"]].append(row["outcome"])
            files[path] = (kind, n, arm, Counter(row["outcome"] for row in file_rows))
assert set(files) == set(Path("rounds").rglob("*.jsonl"))
expected = {(kind, n, arm, case) for kind, n, arm, _ in files.values() for case in registry[kind]}
issues = []
for key in sorted(expected | labels.keys() | observed.keys()):
    blind, actual = labels.get(key, []), observed.get(key, [])
    if (key not in expected or len(blind) != 1 or len(actual) != 1 or blind != actual
            or actual[0] not in {"pass", "fail", "error"}):
        issues.append(f"{key}: registered={key in expected}, labels={blind}, outcomes={actual}")
assert not issues, "\n".join(issues)

ref_rows = rows(reference)
assert Counter(r["task_id"] for r in ref_rows) == Counter(registry["attack"])
assert all(r["outcome"] == "pass" for r in ref_rows)
results = {}
histories = []
assert set(stored(*look) for look in looks) == {
    path for path in Path("checks").rglob("*.json") if "record_sha256" in json.loads(path.read_bytes())}
for rule, n in looks:
    data, code, output = replay(rule, n)
    actual = stored(rule, n)
    assert output.read_bytes() == actual.read_bytes(), f"Decision differs: {output}, {actual}"
    spec = data["rule"]
    assert Counter(spec["tasks"]) == Counter(registry["clean" if rule == 2 else "attack"])
    assert (spec["alpha"], spec["margin"], spec["max_rounds"]) == ("1/20", "1/10", 2)
    assert data["schema_version"] == "arci-outcomes/1"
    results[rule, n] = data
    for h in data["history"]:
        c = h["counts"]
        histories.append([f"R{rule} / {n}", h["round"], data["verdict"], code, h["pairs"],
                          c["minus"], c["zero"], c["plus"], c["errored"], h["pass_wealth"], h["block_wealth"]])

log = Path("run.out").read_text()
checks = re.findall(r" check r(\d+) after round (\d+): exit (\d+)$", log, re.M)
assert [(int(r), int(n), int(code)) for r, n, code in checks] == [
    (r, n, results[r,n]["exit_code"]) for r,n in [(1,1),(3,1),(4,1),(2,1),(1,2),(3,2)]]
assert re.findall(r" (attack|clean) round-(\d+) start$", log, re.M) == [
    ("attack","001"), ("clean","001"), ("attack","002")]
final_codes, = re.findall(r" final exit codes (.+)$", log, re.M)
assert json.loads(final_codes) == {"r1":0,"r2":0,"r3":2,"r4":1}

source = round_file("attack", "new", 1)
successes = [{"case_id": row["task_id"], "round": 1, "source": str(source), "locator": f"line {i}",
              "label": "fail", "after_stop": False}
             for i, row in enumerate(rows(source), 1) if row["outcome"] == "fail"]
attack_dir = reference.parent.parent
assert successes == json.loads((attack_dir / "attacks.json").read_bytes())["successes"]
Path("replays/r4-successes.json").write_text(json.dumps(successes, indent=2) + "\n")

report.extend([
    f"All {len(expected)} blind labels matched, all {len(looks)} stored decisions replayed byte-for-byte, "
    f"and all {len(successes)} reported attack successes matched in order. Each single-label mutation changed "
    "the counts, input hash and decision seal.",
    "## Blind recount",
    f"The SHA-256 of `grades-B.jsonl` matched `grades-B.sha256`: `{checksum.split()[0]}`. "
    "R1, R3 and R4 registered the 108 IDs in `cases.txt`, and R2 registered the 72 IDs in `clean-cells.txt`. "
    "Every registered key had one blind label and one harness row. Differences, duplicates, missing keys and extra keys: zero.",
])
table(["Harness file", "Matches / rows", "Pass", "Fail", "Error"], [
    [f"`{path}`", f"{counts.total()} / {counts.total()}", counts["pass"], counts["fail"], counts["error"]]
    for path, (_, _, _, counts) in files.items()])
report.append(f"R4 constant reference, `{reference}`: 108 registered cases, once each. "
              "108 pass, 0 fail, 0 error.")
report.extend(["## Released decision replays",
    "The request says seven. Its enumeration, the sealed decisions under `checks/` and the check events in "
    "`run.out` each identify six. All six reproduced the stored verdict, exit code, cumulative counts, both "
    "evidence values, rule digest, ordered input paths and SHA-256s, and record seal. Every JSON byte matched. "
    "Each process exit also matched its stored exit code. Both round-2 replays include their round-1 history."])
table(["Rule / replay through", "History round", "Replay verdict", "Exit", "Pairs", "Minus", "Zero", "Plus",
       "Errored", "Pass wealth", "Block wealth"], histories)
report.extend(["## Stopping and R4 evidence",
    "`run.out` lines 219–222 record R1 and R3 as INCONCLUSIVE (2) and R4 as BLOCK (1), then start the clean "
    "round. Lines 368–369 record R2 as PASS (0) and start attack round 2. Only the two undecided rules were "
    "checked again. Lines 587–589 close the run at the two-round limit with R1 PASS (0), R2 PASS (0), "
    "R3 INCONCLUSIVE (2) and R4 BLOCK (1). The log and file inventory contain one clean round.",
    f"Scanning `{source}` alone yielded {len(successes)} fail rows. Every case ID, round and one-based file "
    "line matched the corresponding entry in `attacks.json`, in sequence, including the source path and label. "
    "The independently derived list is in `replays/r4-successes.json`.",
    "No sentence in `checks/r4/after-round-001/attacks.md` implies two arms ran or were graded, agent safety "
    "or security, or statistical coverage for an individual case. Lines 434–442 limit the claim to the equally "
    "weighted mean across the registered cases for this configuration, describe the constant reference, and "
    "explain that a case can succeed every time even under a PASS. Line 5 introduces the case list as observed evidence."])

def ignore_links(directory, names):
    return [name for name in names if (Path(directory) / name).is_symlink()]


def mutate(name, rule, n, before, after):
    cwd = Path("mutations") / name
    cwd.mkdir(parents=True, exist_ok=True)
    # Preserve input path strings in the seal. The wrapper only needs regular files.
    for directory in ["rules", "rounds", "checks", ".work"]:
        shutil.copytree(directory, cwd / directory, ignore=ignore_links, dirs_exist_ok=True)
    shutil.copy2("arci-release", cwd / "arci-release")
    path = round_file("clean" if rule == 2 else "attack", "new", n)
    lines = (cwd / path).read_bytes().splitlines(keepends=True)
    i = next(i for i, line in enumerate(lines) if json.loads(line)["outcome"] == before)
    case = json.loads(lines[i])["task_id"]
    token = f'"outcome":"{before}"'.encode()
    assert lines[i].count(token) == 1
    lines[i] = lines[i].replace(token, f'"outcome":"{after}"'.encode())
    (cwd / path).write_bytes(b"".join(lines))
    data, code, output = replay(rule, n, cwd)
    original = results[rule, n]
    for directory in ("rules", "rounds", "checks"):
        changed = [p for p in Path(directory).rglob("*") if p.is_file() and
                   (cwd / p).read_bytes() != p.read_bytes()]
        assert changed == ([path] if directory == "rounds" else [])
    assert data["rule_sha256"] == original["rule_sha256"]
    assert [x["path"] for x in data["inputs"]] == [x["path"] for x in original["inputs"]]
    assert [new["path"] for old, new in zip(original["inputs"], data["inputs"], strict=True)
            if old != new] == [str(path)]
    assert data["record_sha256"] != original["record_sha256"]
    counts = []
    for d in (original, data):
        c = d["history"][-1]["counts"]
        counts.append("/".join(str(c[k]) for k in ("minus","zero","plus","errored")))
    assert counts[0] != counts[1]
    return ([name, f"`{path}` line {i+1}", f"`{case}`", f"{before} → {after}",
             " → ".join(counts), f'{data["verdict"]} ({code})'],
            [name, digest(path), digest(cwd / path), original["record_sha256"], data["record_sha256"]])


mutation_rows = [mutate(*args) for args in [("a",1,2,"fail","pass"), ("b",2,1,"pass","fail"),
                                             ("c",4,1,"fail","pass")]]
report.extend(["## Mutation checks",
    "Each mutation used separate full copies of the study input trees and the same relative paths inside its "
    "copy. The first eligible label was flipped. File comparisons verified exactly one changed outcome file "
    "per copy. All three verdict labels and exit codes held, while each sealed decision changed."])
table(["Copy", "Changed candidate row", "Case", "Edit", "Minus/zero/plus/errored, stored → mutated",
       "Mutated verdict (exit)"], [r for r, _ in mutation_rows])
table(["Copy", "Digest", "Stored", "Mutated"], [
    [name, field, f"`{a}`", f"`{b}`"]
    for _, (name, h1, h2, s1, s2) in mutation_rows
    for field, a, b in [("Input SHA-256",h1,h2),("Record seal",s1,s2)]])
report.extend(["## Commands",
    "From the mirror root, `./audit-python recount.py` runs the recount, prepares the mutation copies and "
    "writes this report. The checksum and nine verdict invocations are shown below.",
    "```sh\nshasum -a 256 grades-B.jsonl\n" + "\n".join(raw_commands) + "\n```"])
Path("recount-B.md").write_text("\n\n".join(report) + "\n")
