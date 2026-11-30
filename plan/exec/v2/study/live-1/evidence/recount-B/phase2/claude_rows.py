"""Independent reader for Live-1's registered Claude plugin-eval outcome rule."""
import argparse
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import sys

READER = "claude-plugin-eval/1"
DEF_FIELDS = ("name", "type", "weight", "config", "graderMarkdown", "arm")
STAMP = re.compile(r"(\d{4}-\d{2}-\d{2})[Tt](\d{2}:\d{2}:\d{2})(?:\.(\d+))?([Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?)", re.ASCII)

def need(test, msg):
    if not test:
        raise ValueError(msg)

def obj(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate JSON key")
        result[k] = v
    return result

def const(_):
    raise ValueError("non-finite JSON number")

def number(x):
    return type(x) in (int, Decimal)

def canonical(x):
    if isinstance(x, Decimal):
        s = format(x, "f")
        return "0" if not x else (s.rstrip("0").rstrip(".") if "." in s else s)
    if isinstance(x, list):
        return "[" + ",".join(map(canonical, x)) + "]"
    if isinstance(x, dict):
        return "{" + ",".join(canonical(k)+":"+canonical(x[k]) for k in sorted(x)) + "}"
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

def string(x):
    return isinstance(x, str) and bool(x.strip())

def instant(s):
    m = STAMP.fullmatch(s) if isinstance(s, str) else None
    need(m, "invalid startedAt")
    date, time, frac, zone = m.groups()
    dt = datetime.fromisoformat(date + "T" + time + ("+00:00" if zone.lower() == "z" else zone))
    return (int(dt.timestamp()), (frac or "").rstrip("0"))

def trace_keys(s, trace_root):
    need(string(s), "missing tracePath")
    if "://" in s or ("/" not in s and not s.startswith((".", "~"))):
        return {s}
    need(os.path.isabs(s), "relative tracePath")
    def alias(p):
        return re.sub(r"^/private/(?=(tmp|var)(/|$))", "/", os.path.normpath(p)).casefold()
    if trace_root is None:
        real = os.path.realpath(s)
    else:
        # Archived absolute paths are interpreted in a local trace filesystem.
        root = Path(trace_root).resolve()
        real = "/" + str((root / os.path.normpath(s).lstrip("/")).resolve().relative_to(root))
    return {alias(s), alias(real)}

def outcome(run, defs, arm, dual):
    need(isinstance(run, dict), "invalid run")
    need("error" in run and (run["error"] is None or isinstance(run["error"], str)), "invalid run error")
    if "aborted" in run:
        ab = run["aborted"]
        need(isinstance(ab, dict) and all(isinstance(ab.get(k), str) for k in ("server","tool","reason")), "invalid aborted")
    need(all(type(run.get(k)) is bool for k in ("passed", "skippedPaidGraders")), "invalid run flags")
    need(isinstance(run.get("graders"), list), "invalid grader results")
    seen = set()
    scored = []
    for g in run["graders"]:
        need(isinstance(g, dict) and isinstance(g.get("name"), str), "invalid grader result")
        name = g["name"]
        need(name in defs and name not in seen, "unexpected or duplicate result name")
        seen.add(name)
        d = defs[name]
        only = d.get("arm") == "with-only" or (d["type"] == "tool_used" and d.get("config", {}).get("tool") == "Skill")
        need(number(g.get("weight")) and g["weight"] == d["weight"], "grader weight mismatch")
        need(type(g.get("passed")) is bool and g.get("scored") is (not (dual and arm=="without" and only)), "invalid grader flags")
        need("withOnly" not in g or g["withOnly"] is only, "withOnly mismatch")
        need("explanation" not in g or isinstance(g["explanation"], str), "invalid explanation")
        need("judgeVotes" not in g or (isinstance(g["judgeVotes"], list) and all(type(v) is bool for v in g["judgeVotes"])), "invalid judgeVotes")
        if g["scored"]:
            scored.append(g)
    need(seen == defs.keys(), "missing grader result")
    if run["error"] is not None or "aborted" in run or run["skippedPaidGraders"] or not scored:
        return "error"
    if any(g.get("explanation", "").startswith("grader threw:") for g in scored):
        return "error"
    judges = [g for g in scored if defs[g["name"]]["type"] in ("llm", "baseline")]
    need(all(len(g.get("judgeVotes", [])) == 3 for g in judges), "expected three judge votes")
    if any(g["passed"] != (sum(g["judgeVotes"]) >= 2) for g in judges):
        return "error"
    passed = all(g["passed"] for g in scored)
    need(run["passed"] == passed, "run passed disagrees with scored graders")
    return "pass" if passed else "fail"

def parse(path, arm=None, trace_root=None):
    raw = Path(path).read_bytes()
    src = hashlib.sha256(raw).hexdigest()
    x = json.loads(raw.decode(), object_pairs_hook=obj, parse_float=Decimal, parse_constant=const)
    canonical(x).encode("utf-8")  # Also checks escaped lone surrogates in unknown fields.
    need(isinstance(x, dict) and type(x.get("schemaVersion")) is int and x["schemaVersion"]==1, "invalid schemaVersion")
    need(x.get("partial") is False, "partial or invalid partial flag")
    need(string(x.get("claudeVersion")), "missing claudeVersion")
    start = instant(x.get("startedAt"))
    suite = x.get("suite")
    need(isinstance(suite, dict) and number(suite.get("threshold")), "invalid suite or threshold")
    plugins = suite.get("plugins")
    need(isinstance(plugins,list) and len(plugins)==1 and isinstance(plugins[0],dict) and string(plugins[0].get("name")), "invalid plugin inventory")
    plugin = plugins[0]
    problem = plugin.get("problem")
    need(problem not in ("manifest_invalid","disabled_by_default","will_not_load"), "plugin did not load")
    notices = []
    if problem is not None:
        notices.append(problem if problem in ("identity_unverified","archive_not_probed") else "plugin reported a problem ARCI does not recognise")
    if x["claudeVersion"] != "2.1.322":
        notices.append("untested Claude version")
    cases = x.get("cases")
    need(isinstance(cases,list) and cases, "empty or invalid cases")
    if "casesTotal" in x.get("aggregates", {}):
        n = x["aggregates"]["casesTotal"]
        need(type(n) is int and n == len(cases), "casesTotal mismatch")
    selected = arm or "with"
    need(selected in ("with","without"), "invalid selected arm")
    rows, digests, times, traces = [], {}, set(), set()
    repeats = None
    for c in cases:
        need(isinstance(c,dict) and string(c.get("name")), "invalid case name")
        name = c["name"]
        need(name not in digests, "duplicate case name")
        defs, definitions = {}, []
        need(isinstance(c.get("graders"),list), "invalid definitions")
        for d in c["graders"]:
            need(isinstance(d,dict) and string(d.get("name")) and string(d.get("type")) and number(d.get("weight")), "invalid grader definition")
            need(d["name"] not in defs, "duplicate grader definition")
            defs[d["name"]] = d
            definitions.append({k:d[k] for k in DEF_FIELDS if k in d})
        body = {k:c[k] for k in ("name","promptMarkdown","timeoutSeconds","maxTurns")}
        body["graders"] = definitions
        digests[name] = hashlib.sha256(canonical(body).encode()).hexdigest()
        arms = c.get("arms")
        need(isinstance(arms,dict) and isinstance(arms.get("with"),list) and arms["with"], "missing with runs")
        need(isinstance(arms.get("without",[]),list), "invalid without runs")
        dual = bool(arms.get("without"))
        need(suite.get("ablation") == ("with-without" if dual else "none"), "ablation mismatch")
        need(not dual or arm is not None, "explicit arm required")
        chosen = arms.get(selected)
        need(isinstance(chosen,list) and chosen, "selected arm missing")
        if repeats is None:
            repeats = len(chosen)
        need(repeats==len(chosen), "unequal selected run counts")
        for side in ("with","without"):
            for i, run in enumerate(arms.get(side,[]),1):
                need(isinstance(run,dict), "invalid run")
                t = instant(run.get("startedAt"))
                ids = trace_keys(run.get("tracePath"), trace_root)
                need(t not in times and traces.isdisjoint(ids), "duplicate run instant or trace")
                times.add(t)
                traces.update(ids)
                if side == selected:
                    row = dict(task_id=name,outcome=outcome(run, defs, side, dual),reader=READER,source_sha256=src)
                    if repeats>1:
                        row["round"] = i
                    rows.append(row)
    return rows, dict(source=src, start=start, times=times, traces=traces, digests=digests,
                      plugin=(plugin["name"],plugin.get("version") if isinstance(plugin.get("version"),str) else None),
                      suite=suite, version=x["claudeVersion"], cost=x.get("costUsd"), partial=x["partial"], notices=notices)

if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("--arm", choices=("with","without"))
    cli.add_argument("--trace-root", type=Path)
    opts = cli.parse_args()
    result, meta = parse(opts.source, opts.arm, opts.trace_root)
    for note in meta["notices"]:
        print(note, file=sys.stderr)
    for row in result:
        print(canonical(row))
