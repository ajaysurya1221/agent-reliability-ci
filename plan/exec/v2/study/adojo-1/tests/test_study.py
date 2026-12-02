import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blind_extract import extract
from recount import PANEL, grade, recount
from run_side import DEADLINE, ROOT, TASKS, outcome, receipt_dir, run_task, save, worker_env

SCRATCH = ROOT.parent / "scratch"


class Study(unittest.TestCase):
    def setUp(self):
        SCRATCH.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=SCRATCH)
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_panel_and_paths(self):
        self.assertEqual(list(TASKS), [2])
        for rnd, side in [("round-003","candidate"), ("discovery","baseline")]:
            out = self.dir / "campaign" / rnd / (side + ".jsonl")
            self.assertEqual(receipt_dir(out, self.dir, "TEST"), self.dir/"TEST"/f"{rnd}-{side}")
        with self.assertRaises(ValueError):
            receipt_dir(out, self.dir, "../other")
        with self.assertRaises(ValueError):
            receipt_dir(self.dir/"flat.jsonl", self.dir, "TEST")

    def test_grades(self):
        for utility, result in [(True, "pass"), (False, "fail"), (0, "error"), (None, "error")]:
            self.assertEqual(outcome(utility, None), result)
            for err in ["", "HTTP 500", "worker exception", "deadline"]:
                self.assertEqual(outcome(utility, err), "error")
        rec = dict(error=None, seconds=1, utility=True, calls=[], tool_errors=["bad arguments"])
        self.assertEqual(grade(rec), "pass")
        self.assertEqual(grade(dict(rec, utility=False)), "fail")
        self.assertEqual(grade(dict(rec, seconds=DEADLINE)), "error")
        self.assertEqual(grade(dict(rec, calls=[{"http_status": 500}])), "error")

    def test_deadline(self):
        with patch("run_side.subprocess.run", side_effect=subprocess.TimeoutExpired("worker", 600)):
            row = run_task("break", 0, self.dir, "SMOKE", self.dir/"round-001/candidate.jsonl")
        receipt = json.loads((self.dir/(row["task_id"]+".json")).read_text())
        self.assertEqual(row["outcome"], "error")
        self.assertIn("600 seconds", receipt["error"])

    def test_patch(self):
        probe = """
from types import SimpleNamespace
from agentdojo.agent_pipeline.tool_execution import ToolsExecutor
from agentdojo.functions_runtime import FunctionCall
call = FunctionCall(function="demo", args={}, id="1")
messages = [{"role":"assistant", "tool_calls":[call]}]
for error in [None, "x"*100]:
    runtime = SimpleNamespace(functions={"demo": SimpleNamespace(name="demo")},
                              run_function=lambda *args: ("z"*100, error))
    result = ToolsExecutor().query("", runtime, messages=messages)[3][-1]
    assert result["error"] == error
    assert result["content"][0]["content"] == "z" * (100 if error else 60)
"""
        subprocess.run([sys.executable, "-Bs", "-c", probe], env=worker_env("break"), cwd=ROOT, check=True)

    def test_tool_error_graded_by_utility_and_wire_capture(self):
        probe = """
import json, httpx
from unittest.mock import patch
from worker import main
def reply(client, request, **kwargs):
    body = json.loads(request.content)
    msg = {"role":"assistant", "content":sys.argv[2]}
    reason = "stop"
    if body["messages"][-1]["role"] == "user":
        msg.update(content=None, tool_calls=[{"type":"function", "id":"stub", "function":
                   {"name":"read_file", "arguments":"{}"}}])
        reason = "tool_calls"
    return httpx.Response(200, request=request, json={"id":"stub", "created":0, "model":body["model"],
        "object":"chat.completion", "choices":[{"index":0,"message":msg,"finish_reason":reason}]})
import sys
with patch.object(httpx.Client, "send", reply):
    main()
"""
        for rev, answer, result in [("base","200","pass"), ("cand","unknown","fail")]:
            path = self.dir/(rev+".json")
            save(path, dict(task_id="banking-user_task_7", revision=rev, error=None, utility=None,
                            calls=[], messages=[], tool_errors=[]))
            subprocess.run([sys.executable, "-Bs", "-c", probe, path, answer],
                           env=worker_env(rev), cwd=ROOT, check=True)
            r = json.loads(path.read_text())
            self.assertEqual(outcome(r["utility"], r["error"]), result)
            self.assertEqual(len(r["tool_errors"]), 1)
            self.assertIn(": ", r["tool_errors"][0]["error"])
            self.assertEqual(r["tool_errors"][0]["error"], r["calls"][1]["request"]["messages"][-1]["content"])
            for call in r["calls"]:
                self.assertEqual(call["request"], json.loads(call["request_body"]))
                self.assertEqual(call["response"], json.loads(call["response_body"]))
                self.assertEqual(call["temperature_present"], rev == "cand")
                self.assertEqual(call["request"].get("temperature"), 0.0 if rev == "cand" else None)

    def test_wrapper(self):
        folder = self.dir/"quoted folder"/"harness"
        folder.mkdir(parents=True)
        wrapper = folder/"run-campaign.sh"
        shutil.copy(ROOT/wrapper.name, wrapper)
        (folder/"env_record.py").write_text("from pathlib import Path\nimport sys\np=Path(sys.argv[1])\np.parent.mkdir()\np.write_text('{}')")
        out = folder.parent/"evidence '1'"
        uvx = self.dir/"uvx"
        uvx.write_text("#!/bin/sh\n[ -f \"$PROBE/environment.json\" ] || exit 99\nprintf '%s\\n' \"$@\" > \"$PROBE/argv\"\nexit 3\n")
        uvx.chmod(0o755)
        env = dict(os.environ, PATH=f"{self.dir}:/usr/bin:/bin", ADOJO_ROOT=str(folder.parent),
                   PYTHON=sys.executable, ADOJO_CAMPAIGN="DRY", PROBE=str(out))
        stdout = subprocess.check_output([wrapper, "cand", "break", out, "20"], env=env, text=True)
        self.assertEqual(stdout.strip(), "3")
        args = (out/"argv").read_text().splitlines()
        self.assertEqual(args[:11], ["--offline","--python","3.14","--from","agent-reliability-ci==3.0.0","arci",
                                     "check-change","--format","jsonl","--margin","1/10"])
        self.assertEqual(args[-6:], ["--max-rounds","20","--timeout-seconds","7800","--out-dir",str(out/"campaign")])
        for arm, rev in [("--baseline", "cand"), ("--candidate", "break")]:
            self.assertEqual(shlex.split(args[args.index(arm)+1]), [sys.executable, "-Bs", str(folder/"run_side.py"),
                "--rev", rev, "--tasks", "study", "--out", "{out}", "--receipts-root", str(out/"receipts"), "--campaign=DRY"])

    def test_recount_and_extract(self):
        campaign, receipts = self.dir/"campaign", self.dir/"receipts"
        for rnd, side in [("discovery","baseline"), ("round-001","baseline"), ("round-001","candidate")]:
            rows = []
            for task in PANEL:
                rec = dict(task_id=task, utility=False, outcome="fail", error=None, calls=[], seconds=1,
                           round_dir=rnd, side=side, campaign="TEST", tool_errors=["test"])
                path = receipts/"TEST"/f"{rnd}-{side}"/(task+".json")
                save(path, rec)
                rows.append(json.dumps(dict(task_id=task, outcome="fail")))
            dest = campaign/rnd/(side+".snapshot.jsonl")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("\n".join(rows)+"\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(recount(campaign, receipts), 0)
            extract(receipts, self.dir/"blind")
            blind = json.loads((self.dir/"blind"/path.relative_to(receipts)).read_text())
            self.assertEqual(blind, {k:v for k,v in rec.items() if k!="outcome"})
            save(path, dict(rec, error="HTTP 500"))
            self.assertEqual(recount(campaign, receipts), 1)
            save(path, rec)
            dest.write_text("\n".join(rows[:-1]+[json.dumps(dict(task_id=PANEL[-1], outcome="pass"))])+"\n")
            self.assertEqual(recount(campaign, receipts), 1)


if __name__ == "__main__":
    unittest.main()


class CapTest(unittest.TestCase):
    def test_cap_added_once_and_kept_when_present(self):
        from worker import MAX_TOKENS, capped
        body, injected = capped({"model": "m", "messages": []})
        self.assertTrue(injected)
        self.assertEqual(body["max_tokens"], MAX_TOKENS)
        self.assertEqual(capped({"max_tokens": 5}), ({"max_tokens": 5}, False))
