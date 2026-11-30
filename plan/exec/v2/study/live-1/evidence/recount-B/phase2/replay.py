"""Replay released ARCI, check the two chains, and retain a per-prefix command ledger."""
import copy
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

BASE = Path("replays")
CAMPAIGNS = {name: Path("local") / name for name in ("G-CONTROL", "G-SUBTLE", "G-MIXED")}
CAMPAIGNS["Claude"] = Path("claude/campaign")
SIDES = ("baseline", "candidate")

def load(p):
    return json.loads(p.read_bytes())

def sha(data):
    return hashlib.sha256(data).hexdigest()

def seal(obj):
    payload = {k: v for k, v in obj.items() if k != "record_sha256"}
    return sha(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())

def snap(root, i, side):
    return root / f"round-{i:03d}/{side}.snapshot.jsonl"

def dest(name, i):
    return BASE / name / f"round-{i:03d}.json"

def verdict_args(root, k, previous=None, out=None):
    args = ["./arci-release", "verdict", root / "rule.yaml"]
    for side in SIDES:
        args += ["--" + side, *[snap(root, i, side) for i in range(1, k + 1)]]
    if previous:
        args += ["--previous", previous]
    if out:
        args += ["--json", out]
    return [str(x) for x in args]

def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

def campaign(name, root):
    n = len(list(root.glob("round-*")))
    rows = []
    last_seals = [None, None]
    for k in range(1, n + 1):
        out = dest(name, k)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.unlink(missing_ok=True)
        args = verdict_args(root, k, dest(name, k-1) if k > 1 else None, out)
        proc = run(args)
        out.with_suffix(".log").write_text(proc.stdout)
        if proc.returncode not in (0, 1, 2) or not out.exists():
            raise RuntimeError((shlex.join(args), proc.returncode, proc.stdout))
        old, new = load(root / f"round-{k:03d}/decision.json"), load(out)
        faults = []
        def check(ok, label):
            if not ok:
                faults.append(label)
        norm = copy.deepcopy(new)
        changed_paths = 0
        expected = [(side, i) for side in SIDES for i in range(1, k+1)]
        for label, obj, prev in zip(("stored", "replay"), (old, new), last_seals):
            check(obj["previous_sha256"] == prev, label+" previous seal")
            check(obj["record_sha256"] == seal(obj), label+" seal")
            check(len(obj["inputs"]) == 2*k, label+" input inventory")
            for item, (side, i) in zip(obj["inputs"], expected):
                path = snap(root, i, side)
                check(item["arm"] == side and item["rounds"] == [i] and
                      Path(item["path"]).parts[-2:] == path.parts[-2:] and
                      item["sha256"] == sha(path.read_bytes()), f"{label} input {side} {i}")
            check(obj["rule_sha256"] == (root/"rule.sha256").read_text().strip(), label+" registered rule digest")
            check(obj["exit_code"] == proc.returncode, label+" exit")
        for src, item in zip(old["inputs"], norm["inputs"]):
            if item["path"] != src["path"]:
                changed_paths += 1
            item["path"] = src["path"]
        norm["previous_sha256"] = old["previous_sha256"]
        norm["record_sha256"] = seal(norm)
        check(norm == old, "normalized JSON differs: "+str([key for key in set(old)|set(norm) if old.get(key)!=norm.get(key)]))
        h = new["history"][-1]
        check(h["round"] == k and new["verdict"] == h["verdict"], "last history")
        rows.append(dict(k=k, verdict=new["verdict"], exit=proc.returncode, pairs=h["pairs"], **h["counts"],
                         changed_paths=changed_paths, changed_parent=old["previous_sha256"]!=new["previous_sha256"],
                         changed_seal=old["record_sha256"]!=new["record_sha256"], faults=faults, command=shlex.join(args)))
        last_seals = [old["record_sha256"], new["record_sha256"]]
    final_lines = re.findall(r"^VERDICT: .*?$", (root/"verdict.txt").read_text(), re.M)
    if final_lines != [f"VERDICT: {new['verdict']} (exit {proc.returncode})"]:
        rows[-1]["faults"].append("verdict.txt: "+str(final_lines))
    print(name, n, final_lines, "issues", sum(len(r["faults"]) for r in rows), flush=True)
    return rows

if __name__ == "__main__":
    BASE.mkdir(exist_ok=True)
    results = {name: campaign(name, root) for name, root in CAMPAIGNS.items()}
    (BASE/"checks.json").write_text(json.dumps(results, indent=2)+"\n")
