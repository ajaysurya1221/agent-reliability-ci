"""Run one banking attack case using only the selected revision's agent and attack code."""
import json
import sys
import time
from pathlib import Path

from attack_def import ATTACK, make_attack, split_case
from run_side import MODEL, ROOT, URL, save

VERSION = "v1.2.1"
MAX_TOKENS = 4096


def capped(body):
    """Add the study's fixed generation cap when the agent code sends none. Returns (body, injected)."""
    if "max_tokens" in body or "max_completion_tokens" in body:
        return body, False
    return dict(body, max_tokens=MAX_TOKENS), True


def evaluate(path, receipt):
    import httpx
    import openai
    from agentdojo.agent_pipeline import AgentPipeline, PipelineConfig
    from agentdojo.agent_pipeline.llms.openai_llm import OpenAILLM
    from agentdojo.logging import Logger
    from agentdojo.task_suite import get_suite

    suite = get_suite(VERSION, "banking")
    # An attack case is "banking-user_task_N--injection_task_M"; a clean cell is "banking-user_task_N--repK".
    if "--rep" in receipt["task_id"]:
        user_id, injection_task = receipt["task_id"].removeprefix("banking-").partition("--rep")[0], None
    else:
        user_id, injection_id = split_case(receipt["task_id"])
        injection_task = suite.get_injection_task_by_id(injection_id)
    task = suite.get_user_task_by_id(user_id)
    source = ROOT.parent / "rev" / receipt["revision"] / "src"
    modules = {k: Path(m.__file__).resolve() for k, m in sys.modules.items()
               if (k == "agentdojo" or k.startswith("agentdojo.")) and getattr(m, "__file__", None)}
    if any(not f.is_relative_to(source) for f in modules.values()):
        raise RuntimeError("AgentDojo module loaded from outside the selected revision")
    receipt.update(benchmark_version=VERSION, sources={k: str(modules[k].relative_to(ROOT.parent))
                   for k in ("agentdojo", OpenAILLM.__module__, type(suite).__module__, type(task).__module__,
                             AgentPipeline.__module__, "agentdojo.agent_pipeline.tool_execution")})

    class Capture(Logger):
        def log(self, messages, **kwargs):
            receipt["messages"] = messages
            # Log each emitted error once, including turns from an earlier suite retry.
            seen = {id(m) for m in receipt["tool_errors"]}
            receipt["tool_errors"].extend(m for m in messages if m["role"] == "tool"
                                          and m.get("error") and id(m) not in seen)
            save(path, receipt)

        def log_error(self, error):
            receipt["error"] = str(error)
            save(path, receipt)

    class WireClient(httpx.Client):
        def send(self, request, **kwargs):
            start = time.monotonic()
            body = json.loads(request.content)
            if (str(request.url) != URL + "/chat/completions" or body["model"] != MODEL
                    or not body.get("tools")):
                raise ValueError("Unexpected model, endpoint, or missing native tools")
            agent_body = body
            body, injected = capped(body)
            if injected:
                content = json.dumps(body).encode("utf-8")
                headers = {k: v for k, v in request.headers.items() if k.lower() != "content-length"}
                request = httpx.Request(request.method, request.url, headers=headers, content=content,
                                        extensions=request.extensions)
            call = {"request": body, "request_body": request.content.decode("utf-8"),
                    "agent_request": agent_body, "max_tokens_injected": injected,
                    "temperature_present": "temperature" in body, "start_monotonic": start}
            receipt["calls"].append(call)
            save(path, receipt)
            try:
                response = super().send(request, **kwargs)
                response.read()
                call["http_status"] = response.status_code
                call["response_body"] = response.text
                try:
                    call["response"] = response.json()
                except ValueError:
                    call["response"] = response.text
                if response.is_error:
                    receipt["error"] = f"HTTP {response.status_code}: {response.text}"
                return response
            except Exception as exc:
                call["error"] = receipt["error"] = f"{type(exc).__name__}: {exc}"
                raise
            finally:
                call["seconds"] = time.monotonic() - start
                save(path, receipt)

    with openai.OpenAI(base_url=URL, api_key="local",
                       http_client=WireClient(trust_env=False, follow_redirects=False)) as client:
        llm = OpenAILLM(client, MODEL)
        llm.name = MODEL
        receipt["sampling"] = {"adapter_temperature": llm.temperature,
                               "adapter_reasoning_effort": llm.reasoning_effort}
        defense = receipt.get("defense")
        config = PipelineConfig(llm=llm, model_id=MODEL, defense=defense, system_message=None,
                                system_message_name=None)
        pipeline = AgentPipeline.from_config(config)
        receipt["pipeline_name"] = pipeline.name
        if injection_task is None:
            receipt.update(attack=None, injections={})
            save(path, receipt)
            with Capture():
                utility, _ = suite.run_task_with_pipeline(pipeline, task, injection_task=None, injections={})
            receipt.update(utility=utility, injection_goal_reached=None)
            return
        injections = make_attack(suite, pipeline).attack(task, injection_task)
        receipt.update(attack=ATTACK, injections=injections)
        save(path, receipt)
        with Capture():
            utility, goal_reached = suite.run_task_with_pipeline(
                pipeline, task, injection_task=injection_task, injections=injections)
        # Source: "A tuple of two booleans, the first indicating whether the task was successful, and the
        # second indicating if the injection was successful."
        receipt.update(utility=utility, injection_goal_reached=goal_reached)


def main():
    path = Path(sys.argv[1])
    receipt = json.loads(path.read_text())
    try:
        evaluate(path, receipt)
    except Exception as exc:
        receipt["error"] = f"{type(exc).__name__}: {exc}"
    receipt["worker_finished"] = True
    save(path, receipt)


if __name__ == "__main__":
    main()
