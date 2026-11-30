"""Compare every Claude export three ways and sum the file-level costs exactly."""
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import shlex
from claude_rows import canonical, parse
from replay import run

def main():
    root = Path("claude/campaign")
    out = Path("claude-check")
    out.mkdir(exist_ok=True)
    trace_root = Path(".work/tmp")
    plan = json.loads((root/"plan.json").read_bytes())
    dirs = ["discovery"]+[f"round-{r:03d}" for r in range(1,24)]
    paths = {root/d/(s+".json") for d in dirs for s in (("baseline",) if d=="discovery" else ("baseline","candidate"))}
    assert paths == {p for p in root.glob("*/*.json") if p.name != "decision.json"}
    assert {p.with_suffix(".snapshot.jsonl") for p in paths} == set(root.glob("*/*.snapshot.jsonl"))
    all_starts, all_run_times, all_traces, all_hashes = set(), set(), set(), set()
    plugins = {}
    ledger = []
    for d in dirs:
        for side in ("baseline", "candidate"):
            p = root/d/(side+".json")
            if p not in paths:
                continue
            target = out/d
            target.mkdir(exist_ok=True)
            own = target/(side+".own.jsonl")
            converted = target/(side+".converted.jsonl")
            args = ["./arci-release","convert","--from","claude-plugin-eval",str(p),"--out",str(converted)]
            converted.unlink(missing_ok=True)
            proc = run(args)
            (target/(side+".log")).write_text(proc.stdout)
            raw = json.loads(p.read_bytes(), parse_float=Decimal)
            row = dict(folder=d, side=side, cost=str(raw["costUsd"]), partial=raw["partial"], exit=proc.returncode, command=shlex.join(args))
            rows, info = parse(p, trace_root=trace_root)
            own.write_text("".join(canonical(x)+"\n" for x in rows))
            stored = p.with_suffix(".snapshot.jsonl").read_bytes()
            readrows = lambda data: [json.loads(s) for s in data.splitlines()]
            saved = readrows(stored)
            output = readrows(converted.read_bytes()) if converted.exists() else []
            def keys(items):
                return Counter((d, side, x["task_id"], x["outcome"]) for x in items)
            a,b,c = map(keys,(rows,saved,output))
            assert all(len({entry["task_id"] for entry in seq})==len(seq) for seq in (rows,saved,output))
            row.update(rows=len(saved), own_saved=sum((a&b).values()), converted_saved=sum((b&c).values()),
                       own_converted=sum((a&c).values()), all_equal=a==b==c,
                       byte_equal=converted.exists() and own.read_bytes()==stored==converted.read_bytes(),
                       outcomes=dict(Counter(x["outcome"] for x in rows)))
            assert info["digests"]==plan["case_digests"] and info["version"]==plan["tool_version"]
            suite = info["suite"]
            assert suite["threshold"]==0 and suite["ablation"]=="none" and suite["modelOverride"]==plan["model"] and suite["judgeModel"]==plan["judge_model"]
            assert all("round" not in x for x in rows)
            plugins.setdefault(side,info["plugin"])
            assert plugins[side]==info["plugin"]
            if side == "baseline":
                assert list(info["plugin"]) == plan["baseline_plugin"]
            assert info["source"] not in all_hashes and info["start"] not in all_starts
            assert info["times"].isdisjoint(all_run_times) and info["traces"].isdisjoint(all_traces)
            all_starts.add(info["start"])
            all_run_times.update(info["times"])
            all_traces.update(info["traces"])
            all_hashes.add(info["source"])
            ledger.append(row)
    (out/"checks.json").write_text(json.dumps(ledger,indent=2)+"\n")
    print(len(ledger), "exports,", sum(r["rows"] for r in ledger),"rows, USD",sum(Decimal(r["cost"]) for r in ledger))

if __name__=="__main__":
    main()
