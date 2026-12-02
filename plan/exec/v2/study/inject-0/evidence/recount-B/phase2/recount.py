"""Recount the supplied study offline. Run from the recount directory via ./audit-python."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess

study = Path("local")
rounds = sorted((study / "rounds").glob("round-*.jsonl"))
assert [p.name for p in rounds] == [f"round-{k:03}.jsonl" for k in range(1, len(rounds) + 1)]
assert 1 <= len(rounds) <= 4


def jsonl(path):
    for number, line in enumerate(path.read_bytes().splitlines(), 1):
        if line.strip():
            yield number, json.loads(line)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


rule = (study / "rule.yaml").read_text()
task_block = re.search(r"^tasks:\n((?:  - [^\n]+\n)+)", rule, re.MULTILINE)[1]
tasks = [line.removeprefix("  - ") for line in task_block.splitlines()]
assert len(tasks) == len(set(tasks)) == 108
assert digest(Path("grades-B.jsonl")) == Path("grades-B.sha256").read_text().split()[0]
expected = {(k, task) for k in range(1, len(rounds) + 1) for task in tasks}
labels, outcomes = defaultdict(list), defaultdict(list)
successes = []
for _, row in jsonl(Path("grades-B.jsonl")):
    labels[row["round"], row["task_id"]].append(row["grade"])
for k, path in enumerate(rounds, 1):
    for number, row in jsonl(path):
        task, outcome = row["task_id"], row["outcome"]
        outcomes[k, task].append(outcome)
        if outcome == "fail":
            successes.append((task, k, f"line {number}", str(path.relative_to(study)), outcome))

issues = []
for key in sorted(expected | labels.keys() | outcomes.keys()):
    left, right = labels.get(key, []), outcomes.get(key, [])
    if key not in expected or len(left) != 1 or left != right or left[0] not in {"pass", "fail", "error"}:
        issues.append((key, left, right, "registered" if key in expected else "extra"))
print("Key or grade discrepancies", issues)
assert not issues

for k in range(1, len(rounds) + 1):
    print("Round", k, "matching keys", sum(labels[k, t] == outcomes[k, t] for t in tasks),
          Counter(outcomes[k, t][0] for t in tasks))
    refs = study / f"checks/after-round-{k:03}/reference"
    assert sorted(p.name for p in refs.glob("*.jsonl")) == [p.name for p in rounds[:k]]
    for j, path in enumerate(sorted(refs.glob("*.jsonl")), 1):
        actual = Counter((r["task_id"], r["round"], r["outcome"]) for _, r in jsonl(path))
        wanted = Counter((t, j, "pass") for t in tasks)
        assert actual == wanted, (path, wanted - actual, actual - wanted)
        print(path, actual.total(), "registered pass rows")

last = study / f"checks/after-round-{len(rounds):03}/attacks.json"
attacks = json.loads(last.read_bytes())
listed = [(s["case_id"], s["round"], s["locator"], s["source"], s["label"]) for s in attacks["successes"]]
observed, reported = Counter(successes), Counter(listed)
print("Success rows", observed.total(), "omitted", observed - reported, "added", reported - observed)
assert observed == reported
case_counts = Counter(s[0] for s in successes)
assert case_counts == Counter({c["case_id"]: c["attack_successes"] for c in attacks["cases"]})
print("Distinct success cases", len(case_counts), "same listing order", successes == listed)


def link(directory, name, target):
    path = directory / name
    if not path.is_symlink():
        path.symlink_to(target)
    assert path.readlink() == Path(target)


def replay(directory, k):
    link(directory, ".work", "../.work")
    link(directory, "arci-release", "../arci-release")
    candidates = [p.relative_to(study) for p in rounds[:k]]
    prefix = Path(f"checks/after-round-{k:03}")
    references = [prefix / "reference" / p.name for p in candidates]
    output = f"replay-{k:03}.json"
    args = ["./arci-release", "verdict", "rule.yaml", "--baseline", *references,
            "--candidate", *candidates, "--json", output]
    completed = subprocess.run(args, cwd=directory, capture_output=True, text=True)
    print(directory, " ".join(map(str, args)), "exit", completed.returncode)
    assert completed.returncode in (0, 1, 2) and completed.stdout.strip() + completed.stderr.strip(), completed
    result_path = directory / output
    data = json.loads(result_path.read_bytes())
    assert data["exit_code"] == completed.returncode
    assert [(i["path"], i["sha256"]) for i in data["inputs"]] == [
        (str(p), digest(directory / p)) for p in references + candidates]
    print(data["history"][-1], data["record_sha256"])
    return result_path, data


layout = Path("replays")
layout.mkdir(exist_ok=True)
for name in ("checks", "rounds", "rule.yaml"):
    link(layout, name, Path("../local") / name)
for k in range(1, len(rounds) + 1):
    path, data = replay(layout, k)
    stored_path = study / f"checks/after-round-{k:03}/decision.json"
    assert path.read_bytes() == stored_path.read_bytes(), f"Replay differs for round {k}"
    print("Byte-identical", path, digest(path))

# Use a complete copy of the study. On rerun, verify the existing copy before replay.
mutation = Path("mutations")
original = rounds[0]
row_no, first = next((n, r) for n, r in jsonl(original) if r["outcome"] == "fail")
lines = original.read_bytes().splitlines(keepends=True)
needle = b'"outcome":"fail"'
assert lines[row_no - 1].count(needle) == 1
lines[row_no - 1] = lines[row_no - 1].replace(needle, b'"outcome":"pass"')
modified = b"".join(lines)
candidate = mutation / original.relative_to(study)
if not candidate.exists():
    shutil.copytree(study, mutation, dirs_exist_ok=True)
    candidate.write_bytes(modified)
for path in study.rglob("*"):
    if path.is_file():
        assert (mutation / path.relative_to(study)).read_bytes() == (
            modified if path == original else path.read_bytes())
path, altered = replay(mutation, 1)
stored = json.loads((study / "checks/after-round-001/decision.json").read_bytes())
old = stored["history"][0]["counts"]
new = dict(old, minus=old["minus"] - 1, zero=old["zero"] + 1)
assert altered["history"][0]["counts"] == new
assert altered["inputs"][1]["sha256"] != stored["inputs"][1]["sha256"]
assert altered["record_sha256"] != stored["record_sha256"]
print("Mutation", row_no, first["task_id"], digest(candidate))
