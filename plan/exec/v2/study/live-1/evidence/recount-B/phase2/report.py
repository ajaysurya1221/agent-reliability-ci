"""Render the audit from the retained check ledgers. Fail loudly on an unexpected result."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import shlex
from replay import CAMPAIGNS, SIDES, load

def table(headers, rows):
    def line(xs):
        return "| " + " | ".join(map(str,xs)) + " |"
    return "\n".join([line(headers),line(["---"]*len(headers)),*[line(row) for row in rows]])

def stats(g):
    return [g.get(k,0) for k in ("matches","grades","pass","fail","error")]

def run():
    grades=load(Path("grades-check.json"))
    groups=grades["groups"]
    replays=load(Path("replays/checks.json"))
    exports=load(Path("claude-check/checks.json"))
    mutations=load(Path("replays/mutations/checks.json"))
    matched=sum(g["matches"] for g in groups)
    total=sum(g["grades"] for g in groups)
    n=sum(map(len,replays.values()))
    assert not grades["issues"] and matched==total==sum(g["snapshots"] for g in groups)
    assert not any(r["faults"] for rs in replays.values() for r in rs)
    assert all(v["rejected"] for v in mutations.values())
    assert all(x["exit"]==0 and x["all_equal"] and x["byte_equal"] for x in exports)
    paragraphs=[]
    add=paragraphs.append
    add(f"All {matched:,} blind grades matched, all {n} prefix replays matched their stored decisions, and all three G-CONTROL mutations were rejected.")
    add("## Blind grades")
    add(f"The computed and committed SHA-256 of `grades-B.jsonl` is `{grades['digest']}`. Each registered key had exactly one grade and one snapshot row. There were zero outcome differences, duplicate keys, missing keys or extra keys. Pass, fail and error are counts of task outcomes.")
    cols=["Campaign","Round","Side","Matches / rows","Pass","Fail","Error"]
    def grade_row(name,label,side,values):
        m,n,p,f,e=values
        return [name,label,side,f"{m}/{n}",p,f,e]
    add("### Discovery")
    add(table(cols,[grade_row(g["campaign"],"discovery",g["side"],stats(g)) for g in groups if g["round"]=="discovery"]))
    add("### Evaluated rounds")
    grade_rows=[]
    for name in ("G-CONTROL","G-SUBTLE"):
        for g in groups:
            if g["campaign"]==name and g["round"]!="discovery":
                grade_rows.append(grade_row(name,g["round"],g["side"],stats(g)))
    add(table(cols,grade_rows))
    add("**G-MIXED.** The totals span all 50 evaluated rounds. Modal rows show counts for one round. Both sides are shown for each round where either side departed from its mode.")
    mixed=[g for g in groups if g["campaign"]=="G-MIXED" and g["round"]!="discovery"]
    rows=[]
    exceptional=set()
    for side in SIDES:
        subset=[g for g in mixed if g["side"]==side]
        freq=Counter(tuple(stats(g)) for g in subset)
        modal,f=freq.most_common(1)[0]
        rows.append(grade_row("G-MIXED","1–50 total",side,map(sum,zip(*(stats(g) for g in subset)))))
        rows.append(grade_row("G-MIXED",f"modal ({f}/50 rounds)",side,modal))
        exceptional.update(g["round"] for g in subset if tuple(stats(g))!=modal)
    for g in mixed:
        if g["round"] in exceptional:
            rows.append(grade_row("G-MIXED",g["round"],g["side"],stats(g)))
    add(table(cols,rows))
    add("## Decision replay")
    add("Independent RECORD verification checked 91 SHA-256 hashes and file sizes in the supplied ARCI 3.0.0 installation. All matched. RECORD itself was the single unhashed entry. The supplied launcher's interpreter symlink points into a home folder. `arci-release` ran the unchanged console script and its supplied packages using system CPython 3.14.7 with isolated imports, site initialization disabled and bytecode writing disabled.")
    add("Each prefix used the snapshot files for rounds 1 through *k* in numerical order for each side. Prefix 1 had no previous decision. Each later prefix used the preceding decision from this recount. Each table shows the actual process exit and cumulative counts from the final history entry.")
    add("For every prefix, the process exit matched both decision records. The verdict, counts and registered rule digest matched. Both input lists had exactly two entries per supplied round. For each entry, the side, round, filename and SHA-256 agreed with the local snapshot bytes. Both chains started with a null previous seal and linked to their own recomputed parent seals thereafter.")
    add("The raw differences are counted below. For each replay object, the check substituted the corresponding stored input path strings and stored previous seal, then recomputed `record_sha256` over UTF-8 compact key-sorted JSON without that field. The resulting object equaled the entire stored decision at every prefix. Unexplained differences totaled **zero**.")
    add(table(["Campaign","Prefixes","Changed input paths","Changed previous seals","Changed record seals","Final line in verdict.txt"],[
        [name,len(rs),sum(r["changed_paths"] for r in rs),sum(r["changed_parent"] for r in rs),sum(r["changed_seal"] for r in rs),
         next(x for x in (CAMPAIGNS[name]/"verdict.txt").read_text().splitlines() if x.startswith("VERDICT:"))] for name,rs in replays.items()]))
    def replay_table(name):
        rs=replays[name]
        add(table(["Prefix","Verdict","Exit","Pairs","Minus","Zero","Plus","Errored"],[[r[k] for k in ("k","verdict","exit","pairs","minus","zero","plus","errored")] for r in rs]))
    for name in CAMPAIGNS:
        if name!="Claude":
            add("### "+name)
            replay_table(name)
    add("## Claude plugin-eval")
    cost=sum(Decimal(x["cost"]) for x in exports)
    add(f"All {len(exports)} exports converted with exit 0. The sum of the top-level `costUsd` fields, parsed as exact decimals and counted once per file, was **USD {cost}**. Files with `partial: true` totaled **{sum(x['partial'] for x in exports)}**.")
    rows=[]
    for stage,side in [("Discovery","baseline"),("Rounds 1–23","baseline"),("Rounds 1–23","candidate"),("All","both")]:
        sub=[x for x in exports if stage=="All" or ((x["folder"]=="discovery")==(stage=="Discovery") and x["side"]==side)]
        counts=Counter()
        for x in sub:
            counts.update(x["outcomes"])
        rows.append([stage,side,len(sub),sum(x["rows"] for x in sub),sum(x["own_saved"] for x in sub),sum(x["converted_saved"] for x in sub),sum(x["own_converted"] for x in sub),counts["pass"],counts["fail"],counts["error"]])
    add(table(["Stage","Side","Files","Rows","Own / stored matches","Convert / stored matches","Own / convert matches","Pass","Fail","Error"],rows))
    add("The stdlib reader in `claude_rows.py` derived outcomes from the selected runs and scored graders. Comparison used campaign round, side, task ID and outcome, including task-ID uniqueness. Every independent JSONL and released conversion also matched the stored snapshot byte for byte, including row order, reader ID and source hash. Exported case-definition digests matched registration. Historical trace paths were treated as identifiers in the independent recount, with filesystem aliases resolved against the local empty trace root. The original trace files were outside the supplied evidence.")
    add("### Claude prefixes")
    replay_table("Claude")
    add("## G-CONTROL mutations")
    add("Each directory is a full copy of G-CONTROL. The check compared every relative filename and its bytes with the clean tree, compared each tar member with the mutated copy, and verified each tar against its SHA-256 file. A comparison exit of 1 means the deliberate change was detected. Each continuation command exited 3. Commands below include their actual last output lines.")
    descriptions={"a":"A. Round 1 baseline, live1-1001 changed from pass to fail","b":"B. Rule margin changed from 1/10 to 1/5","c":"C. Final stored verdict changed from PASS to BLOCK"}
    for key,result in mutations.items():
        add("### "+descriptions[key]+" — REJECTED")
        lines=[]
        for step in result["steps"]:
            args=shlex.split(step["command"])
            cmd=shlex.join(args)
            if args[:2]==["./arci-release","verdict"]:
                for flag in ("--baseline","--candidate","--previous","--json"):
                    cmd=cmd.replace(" "+flag+" ", " "+chr(92)+"\n  "+flag+" ")
            lines.extend(["$ "+cmd, f"[exit {step['exit']}] {step['last']}"])
        add("```text\n"+"\n".join(lines)+"\n```")
    add("## Reproduction")
    add("Commands use this directory as their working directory. The two local launchers select a non-home system interpreter. All audit scripts, third-party packages, inputs and outputs are local to this directory.")
    add("""```sh
shasum -a 256 grades-B.jsonl
shasum -a 256 -c grades-B.sha256
./audit-python verify_record.py
./audit-python grades_check.py
./arci-release convert --help
./arci-release verdict --help
./audit-python claude_check.py
./audit-python replay.py
./audit-python mutations.py
./audit-python report.py
```""")
    add("The exact per-file and per-prefix argument lists are in [the conversion ledger](claude-check/checks.json) and [the replay ledger](replays/checks.json). The released command shapes were:")
    add("""```text
./arci-release convert --from claude-plugin-eval SOURCE.json --out OUTPUT.jsonl
./arci-release verdict RULE.yaml --baseline BASELINE_1 ... BASELINE_k --candidate CANDIDATE_1 ... CANDIDATE_k [--previous REPLAY_k-1.json] --json REPLAY_k.json
```""")
    add("The independent reader can also print one export's rows directly:")
    add("""```sh
./audit-python claude_rows.py claude/campaign/discovery/baseline.json --trace-root .work/tmp
```""")
    Path("recount-B.md").write_text("\n\n".join(paragraphs)+"\n")

if __name__=="__main__":
    run()
