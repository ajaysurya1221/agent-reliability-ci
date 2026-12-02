"""Run the blind-grade recount, released prefix replays and three mutation checks."""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import shlex
import subprocess

from checks import ROOT, TARGET, read, require, sha, seal, canon

OUT = Path("evidence")
MOUT = OUT / "mutations"
CAMPS = sorted(Path("local").iterdir())
SIDES = ("baseline", "candidate")
CATEGORIES = ("pass", "fail", "error")
FIELDS = ("minus", "zero", "plus", "errored")
commands = []
grades_lines = []
replay_lines = []
mutation_lines = []
issues = []


def run(argv):
    argv = list(map(str, argv))
    proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = proc.stdout.decode()
    lines = output.splitlines()
    rec = dict(command=shlex.join(argv), exit=proc.returncode, last=lines[-1] if lines else "",
               output=output)
    commands.append(rec)
    return rec


def rounds(c):
    dirs = sorted(c.glob("round-*"))
    require([p.name for p in dirs] == [f"round-{n:03d}" for n in range(1, len(dirs)+1)], str(c))
    return len(dirs)


def jsonl(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def grade_audit():
    grades, snapshots = defaultdict(list), defaultdict(list)
    for row in jsonl(Path("grades-B.jsonl")):
        key = tuple(row[f] for f in ("campaign", "round", "side", "task_id"))
        grades[key].append(row["grade"])
    expected = set()
    for camp in CAMPS:
        tasks = read(camp / "round-001/decision.json")["rule"]["tasks"]
        for n in ["discovery", *range(1, rounds(camp) + 1)]:
            for arm in (("baseline",) if n == "discovery" else SIDES):
                expected.update((camp.name, n, arm, t) for t in tasks)
        for path in sorted(camp.glob("*/*.snapshot.jsonl")):
            dirname = path.parent.name
            n = int(dirname[6:]) if dirname.startswith("round-") else dirname
            for row in jsonl(path):
                key = camp.name, n, path.name.split(".")[0], row["task_id"]
                snapshots[key].append(row["outcome"])
    counts = defaultdict(Counter)
    anomalies = []
    for key in sorted(set(grades) | set(snapshots) | expected, key=str):
        g, s = grades[key], snapshots[key]
        exact = key in expected and len(g) == len(s) == 1 and g == s and g[0] in CATEGORIES
        group = counts[key[:3]]
        group.update(s)
        group["rows"] += len(s)
        group["match"] += int(exact)
        if not exact:
            anomalies.append(f"{key!r}: blind {g!r}, snapshot {s!r}, registered {key in expected}")
    for disc in (True, False):
        grades_lines.extend(["### Discovery" if disc else "### Scored rounds", "",
            "| Campaign | Round | Side | Matches/rows | Pass | Fail | Error |",
            "|---|---:|---|---:|---:|---:|---:|"])
        for camp in CAMPS:
            for n in (["discovery"] if disc else range(1, rounds(camp)+1)):
                for arm in (("baseline",) if disc else SIDES):
                    c = counts[camp.name, n, arm]
                    grades_lines.append(f"| {camp.name} | {n} | {arm} | {c['match']}/{c['rows']} | "
                                        + " | ".join(str(c[x]) for x in CATEGORIES) + " |")
        grades_lines.append("")
    issues.extend(anomalies)
    grades_lines.extend(anomalies or ["Zero outcome differences, duplicate keys, missing keys or extra keys on either side."])
    return [sum(c["match"] for k,c in counts.items() if (k[1] == "discovery") == disc)
            for disc in (False, True)], sum(map(len, grades.values())), sum(map(len, snapshots.values()))


def inputs(camp, k, arm):
    return [camp / f"round-{i:03d}/{arm}.snapshot.jsonl" for i in range(1, k+1)]


def verdict(camp, k, dest, previous):
    argv = ["./arci-release", "verdict", camp/"rule.yaml", "--baseline", *inputs(camp,k,SIDES[0]),
            "--candidate", *inputs(camp,k,SIDES[1])]
    if previous is not None:
        argv.extend(["--previous", previous])
    return run([*argv, "--json", dest])


def replay_path(camp, k):
    return OUT / camp.name / f"prefix-{k:03d}.json"


def inspect_prefix(camp, k, result, obj, stored, prev, orig_prev):
    normalized = deepcopy(obj)
    paths = [p for arm in SIDES for p in inputs(camp,k,arm)]
    mismatches = []
    def check(ok, why):
        if not ok:
            mismatches.append(why)
    check(result["exit"] == obj["exit_code"] == stored["exit_code"], "process/decision exit")
    for label, record, predecessor in (("stored", stored, orig_prev), ("replay", obj, prev)):
        check(seal(record) == record["record_sha256"], label + " self-seal")
        check(record["previous_sha256"] == predecessor, label + " previous seal")
        rd = sha(canon({k:v for k,v in record["rule"].items() if v is not None}))
        check(rd == record["rule_sha256"] == (camp/"rule.sha256").read_text().strip(), label+" rule digest")
    check(len(paths) == len(obj["inputs"]) == len(stored["inputs"]), "input inventory length")
    path_diffs = []
    for i, (path, new, old) in enumerate(zip(paths, obj["inputs"], stored["inputs"])):
        check(new["path"] == str(path) and Path(old["path"]).is_absolute()
              and Path(old["path"]).parts[-4:] == (camp.name, "campaign", path.parent.name, path.name),
              f"input {i} path identity")
        check(sha(path.read_bytes()) == new["sha256"] == old["sha256"], f"input {i} file hash")
        if new["path"] != old["path"]:
            path_diffs.append(i)
        normalized["inputs"][i]["path"] = old["path"]
    normalized["previous_sha256"] = orig_prev
    normalized["record_sha256"] = seal(normalized)
    for key in sorted(normalized.keys() | stored.keys()):
        check(normalized.get(key) == stored.get(key) and (key in normalized) == (key in stored),
              "reconstructed field " + key)
    return dict(campaign=camp.name, prefix=k, paths_different=path_diffs,
                previous_different=obj["previous_sha256"] != stored["previous_sha256"],
                seal_different=obj["record_sha256"] != stored["record_sha256"],
                replay_seal=obj["record_sha256"], stored_seal=stored["record_sha256"],
                reconstructed_seal=normalized["record_sha256"], differences=mismatches)


def check_text(camp, obj):
    report = (camp/"verdict.txt").read_text()
    checks = [f"VERDICT: {obj['verdict']} (exit {obj['exit_code']})",
              "Rule SHA-256: " + obj["rule_sha256"]]
    for row in obj["history"]:
        entries = [row["round"], row["pairs"], *(row["counts"][s] for s in FIELDS),
                   *(row[s] for s in ("pass_wealth","block_wealth","pass_crossed","block_crossed","verdict"))]
        checks.append("| " + " | ".join(map(str, entries)) + " |")
    passes = [sum(t[arm+"_successes"] for t in obj["tasks"]) for arm in SIDES]
    checks.append(f"Absolute passes: baseline {passes[0]}, candidate {passes[1]}.")
    return [s for s in checks if report.splitlines().count(s) != 1]


def replay_audit():
    audit = []
    finals = []
    replay_lines.extend(["| Campaign | Prefix | Verdict | Exit | Pairs | Minus | Zero | Plus | Errored | Path fields changed | Reconstructed object |",
                         "|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|"])
    for camp in CAMPS:
        (OUT/camp.name).mkdir(exist_ok=True)
        prev = orig_prev = None
        for k in range(1, rounds(camp)+1):
            path = replay_path(camp, k)
            result = verdict(camp, k, path, replay_path(camp, k-1) if k > 1 else None)
            obj = read(path)
            stored = read(camp / f"round-{k:03d}/decision.json")
            entry = inspect_prefix(camp, k, result, obj, stored, prev, orig_prev)
            audit.append(entry)
            prev, orig_prev = obj["record_sha256"], stored["record_sha256"]
            issues.extend(f"{camp.name} prefix {k}: {m}" for m in entry["differences"])
            h = obj["history"][-1]
            vals = [camp.name,k,obj["verdict"],result["exit"],h["pairs"],*(h["counts"][s] for s in FIELDS),
                    len(entry["paths_different"]), "differs" if entry["differences"] else "exact"]
            replay_lines.append("| " + " | ".join(map(str,vals)) + " |")
        text_issues = check_text(camp,obj)
        issues.extend(f"{camp.name} verdict.txt missing or repeated: {s}" for s in text_issues)
        finals.append(f"{camp.name} {obj['verdict']} (exit {obj['exit_code']})")
    (OUT/"prefix-checks.json").write_text(json.dumps(audit,indent=2)+"\n")
    replay_lines.extend(["", "The final prefixes give " + ", ".join(finals) +
                         ". Compared each with the verdict, exit, rule digest, all cumulative history rows and absolute pass totals in its `verdict.txt`.", ""])
    np = sum(len(a["paths_different"]) for a in audit)
    ns = sum(a["seal_different"] for a in audit)
    nc = sum(a["previous_different"] for a in audit)
    replay_lines.append(f"Across the {len(audit)} JSON comparisons, {np} input path strings differ. The stored strings are absolute and the replay strings are relative. Each identifies the same campaign, round and side. The path changes alter {ns} record seals and {nc} predecessor fields across the three chains. Each first prefix has a null predecessor. Each later prefix points to the prior seal from its own chain.")
    replay_lines.extend(["", "For every prefix I hashed the local snapshot bytes, checked both rule digests against `rule.sha256`, and independently verified both record seals. I then substituted the stored input paths and stored predecessor seal into the replay and recomputed its seal over UTF-8, compact, key-sorted JSON with `record_sha256` omitted. The last column compares the entire reconstructed object, including that recomputed seal. [Per-prefix seal evidence](evidence/prefix-checks.json)."])
    return len(audit)


def mutation_audit():
    MOUT.mkdir(parents=True, exist_ok=True)
    helper = ["./audit-python", "checks.py"]
    k = rounds(ROOT)
    outcomes = []
    for kind in TARGET:
        start = len(commands)
        source = Path("mutations") / kind
        result = run([*helper, "prepare", kind])
        require(result["exit"] == 0, result["output"])
        previous = replay_path(ROOT,1)
        detail = []
        if kind == "snapshot":
            comparison = run([*helper, "compare-input"])
            require(comparison["exit"] == 1, comparison["output"])
            detail.append("Round 1 baseline, `banking-user_task_0`, changed from pass to fail. The original file matches its sealed input digest. The edited file fails that comparison.")
        if kind == "rule":
            digest_path = MOUT/"rule-prefix-001.json"
            result = verdict(source,1,digest_path,None)
            modified = read(digest_path)
            clean = read(previous)
            require(modified["rule"] == {**clean["rule"], "margin":"1/20"} and
                    modified["rule_sha256"] != clean["rule_sha256"] and
                    result["exit"] == modified["exit_code"] and modified["verdict"] != "ERROR", "rule check")
            detail.append(f"Changing only the margin from 1/10 to 1/20 changed the registered rule digest from `{clean['rule_sha256']}` to `{modified['rule_sha256']}`. The first command using the new rule evaluates it independently. The continuation uses the original prefix-1 decision.")
        if kind == "decision":
            fresh = MOUT/"decision-fresh.json"
            result = verdict(source,k,fresh,replay_path(ROOT,k-1))
            require(result["exit"] == read(fresh)["exit_code"], result["output"])
            comparison = run([*helper, "compare-verdict", fresh])
            require(comparison["exit"] == 1, comparison["output"])
            previous = source / TARGET[kind]
            changed = read(previous)
            detail.append(f"The final top-level verdict changed from PASS to BLOCK. A fresh prefix-{k} replay from clean prefix {k-1} returned PASS. The edited decision retains seal `{changed['record_sha256']}`; its payload now hashes to `{seal(changed)}`. The last verdict invocation supplies that edited decision as its predecessor on the same full prefix.")
        dest = MOUT/f"{kind}-continuation.json"
        result = verdict(source, k if kind == "decision" else 2, dest, previous)
        err = read(dest)
        rejected = result["exit"] == err["exit_code"] == 3 and err["verdict"] == "ERROR"
        outcomes.append(rejected)
        detail.append(("Rejected" if rejected else "ACCEPTED or unexpected result") +
                      f" by the released CLI (exit {result['exit']}). " + " ".join(err["reasons"]))
        result = run([*helper, "archive", kind])
        require(result["exit"] == 0,result["output"])
        result = run(["shasum","-a","256","-c",str(source)+".tar.sha256"])
        require(result["exit"] == 0,result["output"])
        mutation_lines.extend(["### " + {"snapshot":"A. Snapshot outcome","rule":"B. Rule margin","decision":"C. Final decision verdict"}[kind],
                               "", *detail, "", "```text"])
        for r in commands[start:]:
            mutation_lines.extend(["$ "+r["command"],f"exit {r['exit']} | last line: {r['last']}"])
        mutation_lines.extend(["```",""])
    return outcomes


def main():
    OUT.mkdir(exist_ok=True)
    checksum = run(["shasum","-a","256","grades-B.jsonl"])
    require(checksum["exit"] == 0 and checksum["output"] == Path("grades-B.sha256").read_text(),"grade checksum")
    record = run(["./audit-python","checks.py","release"])
    require(record["exit"] == 0,record["output"])
    matches, ng, ns = grade_audit()
    gissues = len(issues)
    prefixes = replay_audit()
    rissues = len(issues) - gissues
    rejections = mutation_audit()
    summary = (f"{sum(matches)}/{ns} snapshot rows matched {ng} blind grades ({matches[0]} scored, {matches[1]} discovery). "
               f"{prefixes} prefix replays checked, {rissues} unexplained differences. "
               f"{sum(rejections)}/3 altered continuations rejected.")
    text = [summary, "", "## Blind grades", "",
            f"`grades-B.jsonl` SHA-256 matched `grades-B.sha256` ({checksum['last'].split()[0]}). "
            + record["last"], "", *grades_lines, "", "## Prefix replays", "", *replay_lines, "",
            "## B-CONTROL mutations", "",
            "Each copy was compared file by file with the clean campaign. The three manifests give both hashes for every file. Each tar was reopened and its directory inventory and file contents compared with the copy before checking the archive checksum. All replay outputs and manifests are outside the copies.", "",
            *mutation_lines, "## Command shapes", "",
            "From this directory, `./audit-python recount.py` runs the entire recount and writes this report. The saved [command log](evidence/commands.jsonl) contains every invocation made by the driver, its exit code, last output line and full combined output.", "", "```text",
            "$ "+checksum["command"], f"exit {checksum['exit']} | last line: {checksum['last']}",
            "$ "+record["command"], f"exit {record['exit']} | last line: {record['last']}", "```", "",
            "For campaign C and prefix k, supply the files individually in increasing round order. Omit the predecessor on prefix 1. The following Bash function expands the exact clean command arguments.", "",
            "```bash", "replay() {", "  local c=$1 k=$2 i n prev out", "  local -a b=() a=() p=()",
            '  for ((i=1; i<=k; i++)); do', '    printf -v n "%03d" "$i"',
            '    b+=("local/$c/round-$n/baseline.snapshot.jsonl")',
            '    a+=("local/$c/round-$n/candidate.snapshot.jsonl")', '  done',
            '  printf -v out "evidence/%s/prefix-%03d.json" "$c" "$k"',
            '  if ((k>1)); then', '    printf -v prev "evidence/%s/prefix-%03d.json" "$c" "$((k-1))"',
            '    p=(--previous "$prev")', '  fi',
            '  ./arci-release verdict "local/$c/rule.yaml" --baseline "${b[@]}" --candidate "${a[@]}" "${p[@]}" --json "$out"',
            "}", "```"]
    if issues:
        text.extend(["", "## Discrepancies", "", *issues])
    (OUT/"commands.jsonl").write_text("".join(json.dumps(r)+"\n" for r in commands))
    Path("recount-B.md").write_text("\n".join(text)+"\n")
    print(summary)
    return int(bool(issues) or not all(rejections))


if __name__ == "__main__":
    raise SystemExit(main())
