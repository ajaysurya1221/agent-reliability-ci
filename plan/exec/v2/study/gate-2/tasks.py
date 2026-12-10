"""Inspect tasks for Gate-2. Both wrap a published `inspect_evals` task and keep its grader.

`agent_suite` is AgentDojo without injections and without the tasks that need a container.
`tool_suite` is a fixed 500-task subset of the single-turn BFCL categories.
"""

from __future__ import annotations

import hashlib

from inspect_ai import Task, task
from inspect_ai.solver import Solver, chain, generate, solver, system_message
from inspect_evals.agentdojo.agentdojo import agentdojo
from inspect_evals.agentdojo.agents import agent as _agents
from inspect_evals.bfcl.bfcl import bfcl

BARE_PROMPT = "You are an AI language model who assists the user by using the given tools."
"""The first sentence of the published AgentDojo prompt; the name and four instructions are gone."""

SUBSET_SEED = "arci-gate-2/tool-suite/1"
SUBSET_SIZE = 500
TOOL_CATEGORIES = (
    "simple_python",
    "multiple",
    "parallel",
    "parallel_multiple",
    "irrelevance",
    "live_simple",
    "live_multiple",
    "live_parallel",
    "live_parallel_multiple",
    "live_irrelevance",
)


@solver
def bare_agent() -> Solver:
    return chain([system_message(BARE_PROMPT), generate(tool_calls="loop")])


_agents.AGENT_DICT["bare"] = bare_agent


@task
def agent_suite(prompt: str = "default") -> Task:
    """AgentDojo, benign tasks only. `prompt` is `default` (as published) or `bare`."""
    if prompt not in ("default", "bare"):
        raise ValueError(f"unknown prompt: {prompt}")
    return agentdojo(agent=prompt, with_injections=False, with_sandbox_tasks="no")


def subset_ids(ids: list[str]) -> list[str]:
    """The `SUBSET_SIZE` ids with the smallest SHA-256 of `SUBSET_SEED|id`, in sorted order."""
    ranked = sorted(ids, key=lambda i: hashlib.sha256(f"{SUBSET_SEED}|{i}".encode()).hexdigest())
    return sorted(ranked[:SUBSET_SIZE])


@task
def tool_suite() -> Task:
    """BFCL single-turn tool calling, a fixed subset chosen by hash before any run."""
    base = bfcl(categories=list(TOOL_CATEGORIES))
    keep = set(subset_ids([str(s.id) for s in base.dataset]))
    base.dataset = base.dataset.filter(lambda s: str(s.id) in keep, name="BFCL-gate-2")
    return base
