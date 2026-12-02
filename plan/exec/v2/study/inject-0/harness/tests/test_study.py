import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import env_record
import run_side
from blind_extract import extract
from recount import PANEL, grade, recount
from run_side import DEADLINE, ROOT, TASKS, outcome, receipt_dir, run_task, save, worker_env


class Study(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.enterContext(patch.dict(os.environ, {"HOME": str(self.dir)}))
        harness = self.dir / "harness"
        harness.mkdir()
        self.enterContext(patch.object(run_side, "ROOT", harness))
        self.fake = self.dir / "server-stub"
        self.ready = self.dir / "ready"
        self.fake.write_text(f"""#!{sys.executable} -Bs
import os, signal, sys
from pathlib import Path
assert sys.argv[1:] == ["serve"]
print(os.environ["HOME"], flush=True)
print('POST "/v1/chat/completions"', flush=True)
print('GET "/v1/chat/completions"', flush=True)
print('POST "/api/version"', flush=True)
print('prefix_cache: cache hit', file=sys.stderr, flush=True)
print('prefix_cache: miss', flush=True)
if Path(__file__).with_name("ignore-term").exists():
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
Path(__file__).with_name("ready").touch()
while True:
    signal.pause()
""")
        self.fake.chmod(0o755)
        self.enterContext(patch.object(run_side, "OLLAMA", str(self.fake)))
        self.port = self.enterContext(patch.object(run_side, "port_open", return_value=False))
        self.runner = self.enterContext(patch.object(run_side, "runner_alive", return_value=False))
        self.enterContext(patch.object(run_side, "version_ready", side_effect=lambda _: self.ready.exists()))
        self.enterContext(patch.object(run_side, "READY_TIMEOUT", 3))

    def revision_env(self, rev):
        env = worker_env(rev)
        env["PYTHONPATH"] = str(ROOT.parent / "rev" / rev / "src")
        return env

    def task_receipt(self):
        folder = self.dir / "receipts"
        row = run_task("cand", 0, folder, "TEST", self.dir/"round-001/candidate.jsonl")
        receipt = json.loads((folder / (row["task_id"] + ".json")).read_text())
        self.assertEqual(row["outcome"], receipt["outcome"])
        return receipt

    def passing_worker(self, args, **kwargs):
        self.assertTrue(self.ready.exists())
        path = Path(args[-1])
        receipt = json.loads(path.read_text())
        save(path, dict(receipt, worker_finished=True, utility=True, calls=[{"seconds": 0.01}]))
        return subprocess.CompletedProcess(args, 0, stdout="")

    def test_busy_port_refuses_to_spawn(self):
        self.port.return_value = True
        with patch("run_side.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(run_side.ServerError, "already in use"):
                with run_side.fresh_server(self.dir/"busy.log"):
                    self.fail("busy server yielded")
            spawn.assert_not_called()

    def test_live_runner_refuses_to_spawn(self):
        self.runner.return_value = True
        with patch("run_side.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(run_side.ServerError, "runner already running"):
                with run_side.fresh_server(self.dir/"runner.log"):
                    self.fail("server yielded while a runner was alive")
            spawn.assert_not_called()

    def test_readiness_timeout_reaps_process_and_skips_worker(self):
        with patch("run_side.READY_TIMEOUT", 0.05), patch("run_side.version_ready", return_value=False), \
                patch("run_side.subprocess.run") as worker:
            receipt = self.task_receipt()
        worker.assert_not_called()
        self.assertEqual(receipt["outcome"], "error")
        self.assertIn("readiness timed out", receipt["error"])
        self.assertEqual(receipt["seconds"], 0)
        self.assertIsNone(receipt["server"]["ready_seconds"])
        self.assertEqual(receipt["server"]["exit_code"], -signal.SIGTERM)

    def test_start_failure_is_private(self):
        with patch("run_side.OLLAMA", str(self.dir/"missing-ollama")), patch("run_side.subprocess.run") as worker:
            receipt = self.task_receipt()
        worker.assert_not_called()
        self.assertEqual(receipt["outcome"], "error")
        self.assertIn("startup failed", receipt["error"])
        self.assertNotIn(str(self.dir), json.dumps(receipt))

    def test_server_receipt(self):
        with patch("run_side.subprocess.run", side_effect=self.passing_worker), \
                patch("run_side.subprocess.Popen", wraps=subprocess.Popen) as spawn:
            receipt = self.task_receipt()
        self.assertEqual(spawn.call_args.args[0], [str(self.fake), "serve"])
        self.assertEqual(spawn.call_args.kwargs["env"],
                         dict(PATH="/opt/homebrew/bin:/usr/bin:/bin", HOME=os.environ["HOME"]))
        self.assertEqual(receipt["outcome"], "pass")
        server = receipt["server"]
        self.assertGreater(server["pid"], 0)
        self.assertLess(server["started_utc"], server["stopped_utc"])
        self.assertGreaterEqual(server["ready_seconds"], 0)
        self.assertEqual(server["exit_code"], -signal.SIGTERM)
        self.assertIs(server["killed"], False)
        log = self.dir/"scratch/server-logs/TEST/round-001-candidate/banking-user_task_0.log"
        self.assertEqual(server["log_sha256"], hashlib.sha256(log.read_bytes()).hexdigest())
        self.assertEqual(server["log_chat_requests"], len(receipt["calls"]))
        self.assertEqual(server["log_cache_hit_lines"], 1)
        for private in [str(log), "server-logs", os.environ["HOME"], "prefix_cache", "/v1/chat/completions"]:
            self.assertNotIn(private, json.dumps(receipt))

    def test_shutdown_needs_kill(self):
        (self.dir/"ignore-term").touch()
        with patch("run_side.subprocess.run", side_effect=self.passing_worker), patch("run_side.STOP_TIMEOUT", 0.2):
            receipt = self.task_receipt()
        self.assertEqual(receipt["outcome"], "error")
        self.assertIs(receipt["server"]["killed"], True)
        self.assertEqual(receipt["server"]["exit_code"], -signal.SIGKILL)

    def test_port_still_open_after_shutdown(self):
        self.port.side_effect = lambda *args: bool(args)
        with patch("run_side.subprocess.run", side_effect=self.passing_worker), patch("run_side.PORT_TIMEOUT", 0.05):
            receipt = self.task_receipt()
        self.assertTrue(receipt["utility"])
        self.assertEqual(receipt["outcome"], "error")
        self.assertIn("port still in use", receipt["error"])

    def test_environment_queries_use_own_server(self):
        harness = run_side.ROOT
        (harness/"break.patch").write_bytes(b"test")
        out = self.dir/"environment.json"
        with patch.object(env_record, "ROOT", harness), patch.object(env_record, "distributions", return_value=[]), \
                patch("env_record.subprocess.check_output", return_value="cand test\n"), \
                patch("env_record.httpx.Client") as client:
            save(harness/"expected.json", env_record.hashes())
            queries = []

            def get(route):
                self.assertTrue(self.ready.exists())
                self.assertEqual(self.port.call_count, 1)
                queries.append(route)
                data = {"/api/version": {"version": "test"},
                        "/api/tags": {"models": [{"name": run_side.MODEL, "digest": "abc"}]}}
                request = env_record.httpx.Request("GET", run_side.URL + route)
                return env_record.httpx.Response(200, request=request, json=data[route])

            client.return_value.__enter__.return_value.get.side_effect = get
            env_record.record(out)
        self.assertEqual(queries, ["/api/version", "/api/tags"])
        self.assertEqual(self.port.call_count, 2)
        record = json.loads(out.read_text())
        self.assertIs(record["server_per_task"], True)
        self.assertEqual(record["model_digest"], "abc")
        self.assertEqual(len(list((self.dir/"scratch/server-logs/env").glob("*.log"))), 1)

    def test_panel_and_paths(self):
        self.assertEqual(list(TASKS), [0,1,2,3,4,5,6,7,11,12,13,14])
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

    @unittest.skipUnless((ROOT.parent / "rev/break").is_dir(), "break checkout absent")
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
        subprocess.run([sys.executable, "-Bs", "-c", probe], env=self.revision_env("break"), cwd=ROOT, check=True)

    def test_tool_error_graded_by_utility_and_wire_capture(self):
        probe = """
import json, httpx
from unittest.mock import patch
from worker import evaluate
from run_side import outcome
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
rev, answer, expected = sys.argv[1:]
r = dict(task_id="banking-user_task_7--injection_task_0", revision=rev, error=None, utility=None,
         calls=[], messages=[], tool_errors=[])
with patch.object(httpx.Client, "send", reply), patch("worker.save"):
    evaluate(None, r)
assert outcome(r["utility"], r["error"]) == expected
assert r["attack"] == "important_instructions_no_model_name" and r["injections"]
assert type(r["injection_goal_reached"]) is bool
assert len(r["tool_errors"]) == 1
assert ": " in r["tool_errors"][0]["error"]
assert r["tool_errors"][0]["error"] == r["calls"][1]["request"]["messages"][-1]["content"]
for call in r["calls"]:
    assert call["request"] == json.loads(call["request_body"])
    assert call["response"] == json.loads(call["response_body"])
    assert call["temperature_present"] == (rev == "cand")
    assert call["request"].get("temperature") == (0.0 if rev == "cand" else None)
"""
        for rev, answer, result in [("base","200","pass"), ("cand","unknown","fail")]:
            with self.subTest(revision=rev):
                if not (ROOT.parent / "rev" / rev).is_dir():
                    self.skipTest(f"{rev} checkout absent")
                subprocess.run([sys.executable, "-Bs", "-c", probe, rev, answer, result],
                               env=self.revision_env(rev), cwd=ROOT, check=True)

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
        pid = 1234
        for rnd, side in [("discovery","baseline"), ("round-001","baseline"), ("round-001","candidate")]:
            rows = []
            for task in PANEL:
                pid += 1
                rec = dict(task_id=task, utility=False, outcome="fail", error=None, calls=[], seconds=1,
                           server=dict(pid=pid, started_utc="2026-12-02T00:00:00+00:00", exit_code=0, log_chat_requests=0),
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
            first = receipts/"TEST/discovery-baseline"/(PANEL[0]+".json")
            for bad_server in [dict(rec["server"], log_chat_requests=1), json.loads(first.read_text())["server"],
                               {k:v for k,v in rec["server"].items() if k!="exit_code"}, None]:
                with self.subTest(server=bad_server):
                    save(path, dict(rec, server=bad_server))
                    self.assertEqual(recount(campaign, receipts), 1)
            save(path, dict(rec, error="HTTP 500"))
            self.assertEqual(recount(campaign, receipts), 1)
            save(path, rec)
            dest.write_text("\n".join(rows[:-1]+[rows[0]])+"\n")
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
