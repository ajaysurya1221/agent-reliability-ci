"""Command-line interface for running and inspecting ARCI experiments."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal, NoReturn, Protocol, cast

from pydantic import JsonValue

from arci import __version__
from arci.demo.run import check_keep, default_workers, run_demo

# --- descriptor ---
from arci.descriptor import (
    DescriptorError,
    compile_descriptor,
    compile_run_descriptor,
    is_descriptor_path,
    is_suite_descriptor,
    render_schema,
)

# --- end descriptor ---
from arci.gate import decide

# --- init ---
from arci.init import (
    DEFAULT_N_PER_ARM,
    DEFAULT_OUT,
    INIT_FAULTS,
    InitError,
    parse_request,
    run_init,
    run_langchain_init,
)

# --- end init ---
from arci.mcp_boundary import (
    UpstreamResult,
    request_decision_upstream,
    upstream_diagnostic,
    validate_decision_response,
    validate_models_response,
)
from arci.planning import (
    DEFAULT_N_GRID,
    INTERVAL_METHOD,
    plan,
    plan_to_json,
    render_plan_markdown,
    render_suite_plan,
    suite_plan,
)
from arci.reliability import validate_ks
from arci.replay import make_bundle, replay
from arci.runner import run_experiment
from arci.schedule import build_schedule
from arci.schema import (
    DecisionSpec,
    Divergence,
    Manifest,
    MinimizeResult,
    Outcome,
    ReplayBundle,
    ReplayStatus,
    Termination,
    TrialEnvelope,
    TrialSpec,
    Verdict,
)
from arci.storage import load_run
from arci.suite_gate import decide_suite, replay_suite_decision
from arci.suite_runner import run_suite
from arci.suite_schema import SUITE_SCHEMA_VERSION, SuiteDecision, SuiteManifest
from arci.suite_storage import load_suite_run, manifest_schema_version
from arci.trace_check import check_traces, render_trace_check

if TYPE_CHECKING:
    from arci.change_against import Against


class CliError(ValueError):
    """A concise error safe to show to a command-line user."""


class _FirstDivergence(Protocol):
    def __call__(
        self,
        a: TrialEnvelope,
        b: TrialEnvelope,
        *,
        mode: Literal["boundary", "all"] = "boundary",
    ) -> Divergence: ...


class _UpstreamClient(Protocol):
    def __call__(
        self,
        method: str,
        endpoint: str,
        body: dict[str, JsonValue] | None,
        spec: DecisionSpec,
        *,
        api_key: str | None = None,
    ) -> UpstreamResult: ...


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise CliError(message)


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def _one_line(exc: BaseException) -> str:
    # Some errors have no text, for example MemoryError(). Then there is no first line.
    detail = next(iter(str(exc).splitlines()), "").strip()
    return f"{type(exc).__name__}: {detail}" if detail else type(exc).__name__


def _print(text: str) -> None:
    print(text, end="" if text.endswith("\n") else "\n")


def _write(path: str | Path, content: str) -> None:
    Path(path).write_text(content, encoding="utf-8")


def _find_trial(trials: Sequence[TrialEnvelope], trial_id: str) -> TrialEnvelope:
    matches = [trial for trial in trials if trial.trial_id == trial_id]
    if not matches:
        raise CliError(f"trial does not exist: {trial_id}")
    if len(matches) != 1:
        raise CliError(f"trial id is duplicated: {trial_id}")
    return matches[0]


def _find_spec(manifest: Manifest, trial_id: str) -> TrialSpec:
    matches = [spec for spec in build_schedule(manifest) if spec.trial_id == trial_id]
    if not matches:
        raise CliError(f"trial is not in the manifest schedule: {trial_id}")
    if len(matches) != 1:
        raise CliError(f"trial id is duplicated in the manifest schedule: {trial_id}")
    return matches[0]


# --- descriptor ---
def _run_manifest(path: str) -> Manifest:
    """`arci.yaml`/`.yml` is compiled and sealed; anything else is sealed JSON, seal checked."""
    if is_descriptor_path(path):
        try:
            return compile_descriptor(path)
        except DescriptorError as exc:
            raise CliError(str(exc)) from None
    manifest = Manifest.model_validate_json(Path(path).read_text(encoding="utf-8"))
    if not manifest.validate_seal():
        raise CliError("manifest seal is invalid")
    return manifest


def _cmd_schema(out_path: str | None) -> int:
    """Print the descriptor's JSON Schema, or write the identical bytes to `out_path`."""
    text = render_schema()
    if out_path is None:
        sys.stdout.write(text)
    else:
        Path(out_path).write_bytes(text.encode("utf-8"))
    return 0


# --- end descriptor ---


# --- init ---
def _cmd_init(values: dict[str, object]) -> int:
    """`arci init`: one stdout line (the next command), empty stderr, exit 0; or exit 3."""
    references = (
        ("experiment_id", "EXPERIMENT_ID"),
        ("baseline", "--baseline"),
        ("candidate", "--candidate"),
        ("toolset", "--toolset"),
        ("oracle", "--oracle"),
    )
    try:
        if values["langchain"]:
            options = (
                *(key for key, _ in references),
                "task",
                "task_file",
                "n",
                "init_out",
            )
            if (
                any(values.get(key) is not None for key in options)
                or values["fault"]
                or values["force"]
            ):
                raise InitError("--langchain cannot be combined with other init arguments")
            print(run_langchain_init())
            return 0
        missing = [flag for key, flag in references if values[key] is None]
        if missing:
            raise CliError(f"the following arguments are required: {', '.join(missing)}")
        request = parse_request(
            experiment_id=cast(str, values["experiment_id"]),
            baseline=cast(str, values["baseline"]),
            candidate=cast(str, values["candidate"]),
            toolset=cast(str, values["toolset"]),
            oracle=cast(str, values["oracle"]),
            task=cast(str | None, values["task"]),
            task_file=cast(str | None, values["task_file"]),
            faults=tuple(cast(list[str], values["fault"])),
            n=cast(str, values.get("n", str(DEFAULT_N_PER_ARM))),
            out=cast(str, values.get("init_out", DEFAULT_OUT)),
            force=cast(bool, values["force"]),
        )
        print(run_init(request))
    except InitError as exc:
        raise CliError(f"init: {exc}") from None
    return 0


# --- end init ---


# --- smoke ---
# The smoke notice imports its gate and planner names locally, so that this block stays the only
# place in this module the notice touches.
SMOKE_N_BELOW = 100
_SMOKE_PLAN = (
    "Plan a confirmatory N: arci plan --baseline-rate P --candidate-rate P --target-verdict BLOCK"
)


def _gating_conditions(manifest: Manifest) -> int:
    """K as the gate counts it: conditions with no ceiling fault."""
    from arci.schema import Bucket

    return sum(
        not any(fault.bucket is Bucket.CEILING for fault in condition.faults)
        for condition in manifest.conditions
    )


def _smallest_n(alpha: float, delta: float, *, collapse: bool) -> int | None:
    """The smallest N <= the planner's bound at which the gate's own functions give the verdict.

    Two perfect arms (N/N vs N/N) for PASS; a total collapse (N/N vs 0/N) for BLOCK. One gating
    condition, one look, Clopper-Pearson at the gate's per-arm tail alpha/4: the planner's domain.
    Every N is checked, from 1 up; nothing is assumed about monotonicity.
    """
    from arci.gate import classify
    from arci.planning import MAX_N_PER_ARM, per_arm_tail
    from arci.stats import clopper_pearson_tail, difference_bounds

    tail = per_arm_tail(alpha)
    target = Verdict.BLOCK if collapse else Verdict.PASS
    for n in range(1, MAX_N_PER_ARM + 1):
        bounds = difference_bounds(
            baseline=clopper_pearson_tail(n, n, tail),
            candidate=clopper_pearson_tail(0 if collapse else n, n, tail),
        )
        if classify(*bounds, delta) is target:
            return n
    return None


def _cannot(outcome: str, verdict: str, n: int | None) -> str:
    from arci.planning import MAX_N_PER_ARM

    if n is None:
        return f"{outcome} cannot {verdict} at any N up to {MAX_N_PER_ARM}"
    return f"{outcome} cannot {verdict} below N={n}"


def smoke_notice(manifest: Manifest) -> str | None:
    """The one stderr line `arci run` prints before a smoke design runs, or None.

    It fires when some gating condition has n_per_arm < 100. Inside the planner's domain
    (clopper_pearson, K=1, one look) the thresholds are this manifest's own alpha and delta under
    its fixed-sample Clopper-Pearson rule; otherwise they are given for reference only, under
    Clopper-Pearson with alpha 0.05, delta 0.1, K=1 and one look, and the line says so.
    """
    k = _gating_conditions(manifest)
    n = manifest.n_per_arm
    if k == 0 or n >= SMOKE_N_BELOW:
        return None
    in_domain = (
        manifest.interval_method == INTERVAL_METHOD and k == 1 and manifest.looks in ((), (n,))
    )
    alpha, delta = (manifest.alpha, manifest.delta) if in_domain else (0.05, 0.10)
    rule = (
        "under this design's fixed-sample Clopper\u2013Pearson rule"
        if in_domain
        else f"for reference only, under Clopper\u2013Pearson with alpha {alpha:g}, "
        f"delta {delta:g}, K=1 and one look,"
    )
    return (
        f"SMOKE DESIGN: n_per_arm={n} (alpha {manifest.alpha:g}, delta {manifest.delta:g}, "
        f"K={k}): {rule} "
        f"{_cannot('two perfect arms', 'PASS', _smallest_n(alpha, delta, collapse=False))} and "
        f"{_cannot('a total collapse', 'BLOCK', _smallest_n(alpha, delta, collapse=True))}; "
        f"expect INCONCLUSIVE. {_SMOKE_PLAN}"
    )


def smoke_followup(manifest: Manifest) -> str:
    """The second stderr line, after an INCONCLUSIVE verdict on a design that got the notice."""
    return (
        f"INCONCLUSIVE at n_per_arm={manifest.n_per_arm} is the expected smoke result; "
        "choose a confirmatory N with arci plan before re-running."
    )


# --- end smoke ---


def _cmd_run(manifest_path: str, out_dir: str, workers: int) -> int:
    from arci.report import render_markdown

    # --- descriptor ---
    if is_descriptor_path(manifest_path):
        try:
            loaded = compile_run_descriptor(manifest_path, out_dir=out_dir)
        except DescriptorError as exc:
            raise CliError(str(exc)) from None
    elif _suite_input(manifest_path):
        loaded = SuiteManifest.model_validate_json(Path(manifest_path).read_text(encoding="utf-8"))
    else:
        loaded = _run_manifest(manifest_path)
    if isinstance(loaded, SuiteManifest):
        trials = run_suite(loaded, out_dir, workers=workers)
        suite_decision = decide_suite(loaded, trials)
        _print(_suite_summary(suite_decision, trials))
        print(f"run store: {(Path(out_dir) / loaded.experiment_id).resolve()}", file=sys.stderr)
        return suite_decision.exit_code
    manifest = loaded
    # --- end descriptor ---
    # --- smoke ---
    notice = smoke_notice(manifest)
    if notice is not None:
        print(notice, file=sys.stderr, flush=True)
    # --- end smoke ---
    trials = run_experiment(manifest, out_dir, max_workers=workers)
    decision = decide(manifest, trials)
    run_dir = Path(out_dir) / manifest.experiment_id
    _write(run_dir / "decision.json", decision.model_dump_json(indent=2) + "\n")
    _print(render_markdown(manifest, decision, trials))
    # --- smoke ---
    if notice is not None and decision.verdict is Verdict.INCONCLUSIVE:
        print(smoke_followup(manifest), file=sys.stderr)
    # --- end smoke ---
    print(f"run store: {run_dir.resolve()}", file=sys.stderr)
    return decision.exit_code


def _preflight_failure(message: str) -> int:
    _print(message)
    return 3


def _preflight_exception(prefix: str, exc: BaseException) -> int:
    return _preflight_failure(f"{prefix}: {upstream_diagnostic(exc)}")


def _scrub_preflight_value(value: JsonValue, api_key: str) -> JsonValue:
    """Recursively remove the upstream credential from serialised preflight values."""
    if isinstance(value, str):
        return value.replace(api_key, "<redacted>")
    if isinstance(value, list):
        return [_scrub_preflight_value(item, api_key) for item in value]
    if isinstance(value, dict):
        return {
            key.replace(api_key, "<redacted>"): _scrub_preflight_value(item, api_key)
            for key, item in value.items()
        }
    return value


def _scrub_preflight_text(value: object, api_key: str) -> str:
    return str(value).replace(api_key, "<redacted>")


def _cmd_preflight(
    manifest_path: str,
    *,
    allow_unlisted_model: bool = False,
    upstream: _UpstreamClient = request_decision_upstream,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    manifest = Manifest.model_validate_json(Path(manifest_path).read_text(encoding="utf-8"))
    if not manifest.validate_seal():
        return _preflight_failure("manifest seal is invalid")
    spec = manifest.decisions
    if spec is None or spec.upstream != "http":
        return _preflight_failure("nothing to preflight: no http upstream")
    api_key = os.environ.get("TYPESAFE_API_KEY")
    if not api_key:
        return _preflight_failure("TYPESAFE_API_KEY is not set")
    try:
        models_result = upstream("GET", "/v1/models", None, spec, api_key=api_key)
        if models_result.error is not None or models_result.status != 200:
            return _preflight_failure("preflight models request failed")
        models = validate_models_response(models_result.body)
    except BaseException as exc:
        return _preflight_exception("preflight models request failed", exc)
    available = sorted(
        cast(str, model["name"]) for model in cast(list[dict[str, JsonValue]], models["models"])
    )
    if spec.model not in available:
        listed = ", ".join(_scrub_preflight_text(model, api_key) for model in available) or "none"
        if not allow_unlisted_model:
            _print(f"pinned model unavailable; account models: {listed}")
            _print(
                "the list may carry only aliases while versioned ids stay accepted; "
                "--allow-unlisted-model verifies the pin with the one smoke request instead"
            )
            return 2
        # The vendor's list carries aliases (`jev-latest`); versioned ids are accepted whether
        # or not they are listed. The smoke request below is the real check: its validated
        # response must report exactly the pinned id, or preflight fails with exit 3.
        _print(
            f"pinned model not listed; account models: {listed}; verifying with the smoke request"
        )
    smoke = cast(
        dict[str, JsonValue],
        {
            "state": "preflight",
            "model": spec.model,
            # The live service requires each question to carry `instructions` or `criteria`
            # (a bare `{"type": "noul"}` is a 400); the fixtures never cared.
            "questions": {
                "ready": {"type": "noul", "instructions": "The endpoint is ready to answer"},
                "route": {
                    "type": "choice",
                    "instructions": "Is the endpoint ready?",
                    "criteria": {"yes": "Ready", "no": "Not ready"},
                },
                "quality": {
                    "type": "score",
                    "instructions": "How ready is the endpoint?",
                    "criteria": ["Low", "High"],
                },
            },
        },
    )
    started = clock()
    try:
        result = upstream("POST", "/v1/systemone", smoke, spec, api_key=api_key)
        latency_ms = max(0.0, (clock() - started) * 1000.0)
        if result.error is not None or result.status != 200:
            return _preflight_failure("preflight smoke request failed")
        body = validate_decision_response(result.body, smoke, spec.model)
    except BaseException as exc:
        return _preflight_exception("preflight smoke request failed", exc)
    usage = cast(dict[str, JsonValue], body["usage"])
    request_id = result.headers.get("x-typesafe-request-id", "")
    endpoint = f"{spec.base_url.rstrip('/')}/v1/systemone"
    _print(f"model: {_scrub_preflight_text(body['model'], api_key)}")
    _print(f"request id: {_scrub_preflight_text(request_id or 'none', api_key)}")
    _print(f"usage: input_tokens={usage['input_tokens']} output_tokens={usage['output_tokens']}")
    _print(f"latency: {latency_ms:.1f} ms")
    receipt = cast(
        JsonValue,
        {
            "preflight": {
                "manifest_sha256": manifest.record_sha256,
                "endpoint": endpoint,
                "model": body["model"],
                "usage": {
                    "input_tokens": usage["input_tokens"],
                    "output_tokens": usage["output_tokens"],
                },
                "request_id": request_id,
                "latency_ms": round(latency_ms, 1),
            }
        },
    )
    scrubbed_receipt = _scrub_preflight_value(receipt, api_key)
    _print(json.dumps(scrubbed_receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
    return 0


def _suite_summary(decision: SuiteDecision, trials: Sequence[TrialEnvelope]) -> str:
    last = decision.history[-1] if decision.history else None
    lines = [
        f"VERDICT: {decision.verdict.value} (exit {decision.exit_code})",
        f"reason: {'; '.join(decision.reasons)}",
        f"stopping round: {decision.stopped_at_round}",
        f"pairs: {len(trials) // 2} ({len(trials)} trials)",
    ]
    baseline = [trial for trial in trials if trial.arm == "baseline"]
    candidate = [trial for trial in trials if trial.arm == "candidate"]
    baseline_passed = sum(trial.outcome is Outcome.PASS for trial in baseline)
    candidate_passed = sum(trial.outcome is Outcome.PASS for trial in candidate)
    lines.append(
        f"baseline {baseline_passed}/{len(baseline)} passed, "
        f"candidate {candidate_passed}/{len(candidate)} passed"
    )
    if 2 * baseline_passed < len(baseline):
        lines.append(
            "WARNING: baseline passed fewer than half its trials; "
            "a non-inferiority PASS says little about absolute reliability."
        )
    if decision.verdict is Verdict.ERROR:
        errors = [trial for trial in trials if trial.termination is Termination.HARNESS_ERROR]
        if errors:
            detail = errors[0].failure_detail
            count = sum(trial.failure_detail == detail for trial in errors)
            lines.append(f"first harness error ({count} trials): {detail or 'detail unavailable'}")
    if last is not None:
        c = last.counts
        lines += [
            f"counts: minus={c.minus}, zero={c.zero}, plus={c.plus}, errored={c.errored}",
            f"PASS wealth: {last.pass_wealth}; threshold: {decision.threshold}; "
            f"crossed: {last.pass_crossed}",
            f"BLOCK wealth: {last.block_wealth}; threshold: {decision.threshold}; "
            f"crossed: {last.block_crossed}",
            f"errored pairs: {c.errored}; tolerance: {decision.max_errored_pairs}",
            f"candidate hard violations: {last.candidate_hard_violations}",
        ]
    else:
        lines += [
            "counts: unavailable (invalid evidence)",
            f"PASS wealth: unavailable; threshold: {decision.threshold}",
            f"BLOCK wealth: unavailable; threshold: {decision.threshold}",
            f"errored pairs: unavailable; tolerance: {decision.max_errored_pairs}",
        ]
    if decision.scenario_seeds == "per_round":
        lines.append(
            "scenario_seeds: per_round. Assuming joint independence across cells within rounds "
            "and across rounds (or the conditional form), each directional statistical error "
            f"is at most alpha/2 (alpha={decision.alpha}); "
            "Its error guarantee requires that in every round the "
            "suite mean over that round's scenario instances obey the relevant null, with the "
            "independence conditions above (or their conditional form)."
        )
        lines.append(
            "ARCI does not check or enforce this premise; "
            "there is no guarantee averaged over seeds."
        )
    else:
        lines.append(
            "scenario_seeds: fixed. For the registered scenarios, each directional statistical "
            f"error is at most alpha/2 (alpha={decision.alpha}), under joint independence across "
            "cells and rounds and stationary per-cell laws, including no execution-order effect."
        )
    lines.append(
        "The bound covers statistical BLOCK only; hard-invariant BLOCK is a separate rule."
    )
    if decision.prior_runs:
        lines.append("prior runs: " + ", ".join(decision.prior_runs))
    return "\n".join(lines) + "\n"


def _cmd_suite_gate(run_dir: str, junit_path: str | None, markdown_path: str | None) -> int:
    if junit_path is not None:
        raise CliError("suite support for gate --junit is not built yet")
    manifest, trials = load_suite_run(run_dir)
    decision = decide_suite(manifest, trials)
    stored = Path(run_dir) / "decision.json"
    matches = True
    comparison = "stored decision: absent"
    if stored.exists():
        try:
            previous = SuiteDecision.model_validate_json(stored.read_text(encoding="utf-8"))
            matches = replay_suite_decision(previous, manifest, trials)
        except (ValueError, OSError):
            matches = False
        comparison = (
            "stored decision: MATCH" if matches else "stored decision: MISMATCH (ERROR, exit 3)"
        )
    summary = _suite_summary(decision, trials) + comparison + "\n"
    if not matches:
        summary = "VERDICT: ERROR (exit 3)\n" + summary.replace(
            "VERDICT:", "recomputed verdict:", 1
        )
    _print(summary)
    if markdown_path is not None:
        _write(markdown_path, summary)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        _write(summary_path, summary)
    return decision.exit_code if matches else 3


def _suite_input(path: str) -> bool:
    source = Path(path)
    try:
        # Never consume pipes, device files, or even regular files aliased to stdin.
        resolved = source.resolve()
        if resolved.is_relative_to("/dev/fd") or resolved.is_relative_to("/proc"):
            return False
        if source.is_file():
            stdin = os.fstat(0)
            current = source.stat()
            if (current.st_dev, current.st_ino) == (stdin.st_dev, stdin.st_ino):
                return False
        if is_descriptor_path(source) and source.is_file():
            return is_suite_descriptor(source)
        if source.is_dir() or source.is_file():
            return manifest_schema_version(source) == SUITE_SCHEMA_VERSION
    except (OSError, ValueError):
        return False
    return False


def _deferred_suite_command(values: dict[str, object]) -> bool:
    command = str(values["command"])
    fields = {
        "minimize": ("run_dir",),
        "bundle": ("run_dir",),
        "replay": ("bundle_json",),
        "trace-check": ("baseline_run", "candidate_run"),
    }.get(command, ())
    if any(isinstance(value := values.get(field), str) and _suite_input(value) for field in fields):
        print(f"suite support for {command} is not built yet")
        return True
    return False


def _invalid_store_report(exc: BaseException) -> str:
    return (
        f"# ARCI gate\n\nRun store validation failed: {_one_line(exc)}\n\nVERDICT: ERROR (exit 3)\n"
    )


def _cmd_gate(run_dir: str, junit_path: str | None, markdown_path: str | None) -> int:
    from arci.report import render_junit, render_markdown

    suite = _suite_input(run_dir)
    if suite and junit_path is not None:
        raise CliError("JUnit export for suites is not built yet")
    try:
        if suite:
            return _cmd_suite_gate(run_dir, junit_path, markdown_path)
        manifest, trials = load_run(run_dir)
    except Exception as exc:
        _print(_invalid_store_report(exc))
        return 3
    decision = decide(manifest, trials)
    markdown = render_markdown(manifest, decision, trials)
    _write(Path(run_dir) / "decision.json", decision.model_dump_json(indent=2) + "\n")
    _print(markdown)
    if junit_path is not None:
        _write(junit_path, render_junit(manifest, decision, trials))
    if markdown_path is not None:
        _write(markdown_path, markdown)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        _write(summary_path, markdown)
    return decision.exit_code


def _cmd_report(
    run_dir: str, report_format: str, pass_k: str | None = None, out: str | None = None
) -> int:
    from arci.report import fault_accounting, render_junit, render_markdown
    from arci.suite_report import render_suite_json, render_suite_markdown

    if out is not None and report_format != "html":
        raise CliError("--out is supported for --format html only")

    if report_format == "html":
        from arci.html_report import render_store_html

        if pass_k is not None:
            raise CliError("--pass-k is reported in the md format only")
        html, code = render_store_html(run_dir)
        if out is None:
            _print(html)
        else:
            _write(out, html)
        return code

    if _suite_input(run_dir):
        if report_format == "junit" or pass_k is not None:
            print("suite support for report is not built yet")
            return 3
        suite, suite_trials = load_suite_run(run_dir)
        suite_decision = decide_suite(suite, suite_trials)
        renderer = render_suite_json if report_format == "json" else render_suite_markdown
        stored_status = "absent"
        stored = Path(run_dir) / "decision.json"
        if stored.exists() or stored.is_symlink():
            try:
                previous = SuiteDecision.model_validate_json(stored.read_text(encoding="utf-8"))
                stored_status = (
                    "match" if replay_suite_decision(previous, suite, suite_trials) else "mismatch"
                )
            except (ValueError, OSError):
                stored_status = "mismatch"
        _print(renderer(suite, suite_decision, suite_trials, stored_status=stored_status))
        return 3 if stored_status == "mismatch" else suite_decision.exit_code
    ks = () if pass_k is None else validate_ks(_int_list(pass_k, "--pass-k"))
    if ks and report_format != "md":
        raise CliError("--pass-k is reported in the md format only")
    manifest, trials = load_run(run_dir)
    decision = decide(manifest, trials)
    if report_format == "json":
        _print(
            json.dumps(
                decision.model_dump(mode="json")
                | {"fault_accounting": fault_accounting(manifest.conditions, trials)},
                sort_keys=True,
                indent=2,
            )
        )
        return 0
    report = (
        render_markdown(manifest, decision, trials, pass_k=ks)
        if report_format == "md"
        else render_junit(manifest, decision, trials)
    )
    _print(report)
    return 0


def _int_list(text: str, flag: str) -> tuple[int, ...]:
    try:
        return tuple(int(value) for value in text.split(","))
    except ValueError:
        raise CliError(f"{flag} must be comma-separated integers") from None


def _cmd_plan(
    *,
    baseline_rate: float,
    candidate_rate: float,
    alpha: float,
    delta: float,
    n_grid: str,
    target_verdict: str,
    target_probability: float,
    output_format: str,
    interval_method: str,
    conditions: int,
    looks: str | None,
) -> int:
    result = plan(
        baseline_rate=baseline_rate,
        candidate_rate=candidate_rate,
        target_verdict=Verdict(target_verdict),
        target_probability=target_probability,
        alpha=alpha,
        delta=delta,
        n_grid=_int_list(n_grid, "--n-grid"),
        interval_method=interval_method,
        conditions=conditions,
        looks=() if looks is None else _int_list(looks, "--looks"),
    )
    if output_format == "json":
        _print(json.dumps(plan_to_json(result), indent=2))
    else:
        _print(render_plan_markdown(result))
    return 0


def _cmd_bundle(
    run_dir: str,
    trial_id: str,
    out_path: str,
    root: str | None,
    include: tuple[str, ...],
) -> int:
    manifest, trials = load_run(run_dir)
    trial = _find_trial(trials, trial_id)
    spec = _find_spec(manifest, trial_id)
    bundle = make_bundle(manifest, trial, spec, root=root, include=include)
    _write(out_path, bundle.model_dump_json(indent=2) + "\n")
    print(f"BUNDLE: {out_path}")
    return 0


def _cmd_replay(bundle_path: str) -> int:
    try:
        bundle = ReplayBundle.model_validate_json(Path(bundle_path).read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"INVALID: {_one_line(exc)}")
        return 3
    result = replay(bundle)
    print(f"{result.status.value}: {result.detail}")
    return {
        ReplayStatus.REPRODUCED: 0,
        ReplayStatus.NOT_REPRODUCED: 1,
        ReplayStatus.INVALID: 3,
    }[result.status]


def _cmd_diff(
    run_dir: str, trial_a: str, trial_b: str, all_steps: bool, other_run: str | None = None
) -> int:
    first_divergence = cast(
        _FirstDivergence,
        vars(importlib.import_module("arci.diff"))["first_divergence"],
    )

    def read_trials(path: str) -> tuple[TrialEnvelope, ...]:
        if _suite_input(path):
            # As in v1, diff is a trace diagnostic, including for ERROR runs.
            # The loader validates seals; this command makes no gate claim.
            return load_suite_run(path)[1]
        return tuple(load_run(path)[1])

    trials = read_trials(run_dir)
    other_trials = trials if other_run is None else read_trials(other_run)
    mode: Literal["boundary", "all"] = "all" if all_steps else "boundary"
    divergence = first_divergence(
        _find_trial(trials, trial_a), _find_trial(other_trials, trial_b), mode=mode
    )
    print(f"mode: {mode}")
    print(f"common_prefix: {divergence.common_prefix}")
    print(f"left: {divergence.left}")
    print(f"right: {divergence.right}")
    print(f"after_injection: {divergence.after_injection}")
    return 0


def _names(values: Sequence[str]) -> str:
    return ", ".join(values) if values else "none"


def _cmd_minimize(run_dir: str, trial_id: str, out_path: str) -> int:
    minimize_faults = cast(
        Callable[[Manifest, TrialEnvelope, TrialSpec], MinimizeResult],
        vars(importlib.import_module("arci.minimize"))["minimize_faults"],
    )

    manifest, trials = load_run(run_dir)
    trial = _find_trial(trials, trial_id)
    spec = _find_spec(manifest, trial_id)
    result = minimize_faults(manifest, trial, spec)
    _write(out_path, result.bundle.model_dump_json(indent=2) + "\n")
    print(f"kept: {_names(result.kept)}")
    print(f"removed: {_names(result.removed)}")
    print(f"minimality: {result.minimality}")
    print(f"trials_run: {result.trials_run}")
    return 0


class _Once(argparse.Action):
    """Do not silently replace a judge requirement or the identity of a budget stream."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: str | Path | Sequence[object] | None,
        option_string: str | None = None,
    ) -> None:
        if getattr(namespace, self.dest, None) is not None:
            parser.error(f"{option_string} may be given only once")
        setattr(namespace, self.dest, values)


def _parser(*, suite_probe: bool = False, v1_plan: bool = False) -> _Parser:
    parser = _Parser(prog="arci")
    parser.add_argument("--version", action="version", version=f"arci {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "logs", help="compare recent Claude Code or Codex sessions with earlier ones"
    )

    # --- descriptor ---
    run = commands.add_parser(
        "run",
        help="run an arci.yaml descriptor or a frozen manifest",
        description=(
            "Run an experiment. A .yaml/.yml path is an arci.yaml descriptor, compiled and "
            "sealed before any trial; any other path is a sealed manifest JSON, seal checked."
        ),
    )
    run.add_argument("manifest_json", metavar="PATH", help="arci.yaml descriptor or manifest JSON")
    run.add_argument("--out", default="runs", metavar="DIR", help="run store (default: runs)")
    # --- end descriptor ---
    run.add_argument("--workers", type=_positive_int, default=4, metavar="N")

    preflight = commands.add_parser("preflight", help="check a live decision server before a run")
    preflight.add_argument("manifest_json", metavar="MANIFEST")
    preflight.add_argument(
        "--allow-unlisted-model",
        action="store_true",
        help="accept a pinned model missing from GET /v1/models if the smoke request reports it",
    )

    gate = commands.add_parser("gate", help="recompute the gate for a stored run")
    gate.add_argument("run_dir", metavar="RUN_DIR")
    gate.add_argument("--junit", metavar="PATH")
    gate.add_argument("--markdown", metavar="PATH")

    report = commands.add_parser("report", help="render a stored run")
    report.add_argument("run_dir", metavar="RUN_DIR", nargs="?" if suite_probe else None)
    report.add_argument("--format", choices=("md", "json", "junit", "html"), default="md")
    report.add_argument("--out", metavar="FILE", help="write HTML to FILE instead of stdout")
    report.add_argument(
        "--pass-k",
        metavar="K,K,...",
        help="opt-in descriptive pass^k per arm and condition (md only; never changes the verdict)",
    )

    plan_command = commands.add_parser(
        "plan",
        help="estimate how likely each verdict is before you run a test",
        description=(
            "Planning under assumptions, not observed power: for each N per arm, the exact "
            "probability of PASS, BLOCK and INCONCLUSIVE under the gate's fixed-sample "
            "Clopper-Pearson rule, with independent binomial arms at the given true rates. "
            "Domain: clopper_pearson, K=1, one look, N <= 400; other designs are refused."
        ),
    )
    if not v1_plan:
        plan_command.add_argument(
            "suite_input", nargs="?", help="suite descriptor or sealed manifest"
        )
    plan_command.add_argument(
        "--baseline-rate", type=float if v1_plan else str, required=v1_plan, metavar="P"
    )
    plan_command.add_argument(
        "--candidate-rate", type=float if v1_plan else str, required=v1_plan, metavar="P"
    )
    plan_command.add_argument(
        "--agreement", metavar="P", help="suite model P(baseline == candidate)"
    )
    plan_command.add_argument(
        "--cell-laws",
        metavar="JSON",
        help="joint laws: JSON list of task_id, condition_id, p00, p01, p10, p11",
    )
    plan_command.add_argument("--alpha", type=float)
    plan_command.add_argument("--delta", type=float)
    plan_command.add_argument("--n-grid", metavar="N,N,...")
    plan_command.add_argument(
        "--target-verdict", choices=("PASS", "BLOCK", "INCONCLUSIVE"), required=v1_plan
    )
    plan_command.add_argument("--target-probability", type=float, metavar="P")
    plan_command.add_argument(
        "--format", dest="plan_format", choices=("json", "markdown"), default="markdown"
    )
    plan_command.add_argument(
        "--interval-method",
        metavar="METHOD",
        help="only clopper_pearson is supported",
    )
    plan_command.add_argument("--conditions", type=int, metavar="K", help="only K=1 is supported")
    plan_command.add_argument(
        "--looks", metavar="N,N,...", help="refused: the planner covers one fixed-sample look"
    )

    bundle = commands.add_parser("bundle", help="create a portable failure bundle")
    bundle.add_argument("run_dir", metavar="RUN_DIR", nargs="?" if suite_probe else None)
    bundle.add_argument("trial_id", metavar="TRIAL_ID", nargs="?" if suite_probe else None)
    bundle.add_argument("--out", required=not suite_probe, metavar="PATH")
    bundle.add_argument("--root", metavar="DIR")
    bundle.add_argument("--include", action="append", default=[], metavar="RELPATH")

    replay_command = commands.add_parser("replay", help="replay a failure bundle")
    replay_command.add_argument(
        "bundle_json", metavar="BUNDLE_JSON", nargs="?" if suite_probe else None
    )

    diff = commands.add_parser("diff", help="find the first divergence between two trials")
    diff.add_argument("run_dir", metavar="RUN_DIR", nargs="?" if suite_probe else None)
    diff.add_argument("trial_a", metavar="TRIAL_A", nargs="?" if suite_probe else None)
    diff.add_argument("trial_b", metavar="TRIAL_B", nargs="?" if suite_probe else None)
    diff.add_argument("--all-steps", action="store_true")
    diff.add_argument("--other-run", metavar="RUN_DIR", help="store containing TRIAL_B")

    trace_check = commands.add_parser(
        "trace-check",
        help="compare selected observed traces from two native run stores",
        description=(
            "Read-only diagnostic comparison: MATCH (exit 0), DRIFT (exit 1), or INVALID "
            "(exit 3). This is not a statistical verdict, authentication, or replay verification."
        ),
    )
    trace_check.add_argument("baseline_run", metavar="BASE_RUN", nargs="?" if suite_probe else None)
    trace_check.add_argument(
        "baseline_trial_id", metavar="BASE_TRIAL", nargs="?" if suite_probe else None
    )
    trace_check.add_argument(
        "candidate_run", metavar="CAND_RUN", nargs="?" if suite_probe else None
    )
    trace_check.add_argument(
        "candidate_trial_id", metavar="CAND_TRIAL", nargs="?" if suite_probe else None
    )
    trace_check.add_argument("--format", choices=("text", "json"), default="text")

    triage = commands.add_parser(
        "triage",
        help="inspect a native run's gate and selected paired traces without writes",
        description=(
            "Read-only failure triage. Preserves the gate exit: PASS 0, BLOCK 1, "
            "INCONCLUSIVE 2, ERROR 3; INVALID diagnosis exits 3. Trace DRIFT does not "
            "change the statistical verdict. The first difference is not root cause. "
            "Tool names, pointers and hashes may disclose information."
        ),
    )
    triage.add_argument("run_dir", metavar="RUN_DIR", nargs="?" if suite_probe else None)
    triage.add_argument("--trial", metavar="CANDIDATE_ID", help="select one candidate trial")
    triage.add_argument("--format", choices=("text", "json"), default="text")

    minimize = commands.add_parser("minimize", help="minimize a failing trial's faults")
    minimize.add_argument("run_dir", metavar="RUN_DIR", nargs="?" if suite_probe else None)
    minimize.add_argument("trial_id", metavar="TRIAL_ID", nargs="?" if suite_probe else None)
    minimize.add_argument("--out", required=not suite_probe, metavar="PATH")

    # --- demo ---
    demo = commands.add_parser(
        "demo",
        help="run the packaged six-step retry story (no clone, no model call)",
        description=(
            "The retry story end to end through the real run, diff, minimize and replay: "
            "agent B drops a retry and is BLOCKed at N=200 per arm, the failure shrinks to "
            "one fault and replays offline, and the repaired agent C passes. Every count is "
            "computed fresh; exit 0 when all six steps hold, 1 when one does not."
        ),
    )
    demo.add_argument(
        "--workers",
        type=_positive_int,
        default=default_workers(),
        metavar="N",
        help="parallel trials (default: min(8, CPU count))",
    )
    demo.add_argument(
        "--keep",
        metavar="DIR",
        help="write the run stores to DIR (empty or new) instead of a kept temporary directory",
    )
    # --- end demo ---
    # --- descriptor ---
    schema = commands.add_parser(
        "schema",
        help="print the arci.yaml JSON Schema",
        description=(
            "Print the JSON Schema of the arci.yaml descriptor, generated from the pydantic "
            "models (which stay authoritative: the schema cannot express cross-field rules)."
        ),
    )
    schema.add_argument("--out", metavar="PATH", help="write the schema to PATH instead")
    # --- end descriptor ---
    # --- init ---
    init = commands.add_parser(
        "init",
        help="write a runnable arci.yaml for a first experiment",
        description=(
            "Write an arci.yaml smoke design from four module:function references, checked at "
            "once in a child process (imported and resolved; the toolset is built once with "
            "the task and seed 0; nothing else is called). Or use --langchain alone to write "
            "an offline LangChain suite in the current directory. Prints the next command."
        ),
    )
    init.add_argument(
        "--langchain", action="store_true", help="scaffold an offline LangChain suite; use alone"
    )
    init.add_argument("experiment_id", nargs="?", metavar="EXPERIMENT_ID", help="also the task id")
    init.add_argument("--baseline", metavar="REF", help="module:function agent")
    init.add_argument("--candidate", metavar="REF", help="module:function agent")
    init.add_argument("--toolset", metavar="REF", help="module:function (task, seed) factory")
    init.add_argument("--oracle", metavar="REF", help="module:function (task, state) -> bool")
    init.add_argument("--task", metavar="JSON", help="the task, a JSON object (default {})")
    init.add_argument("--task-file", metavar="PATH", help="read the task JSON from a UTF-8 file")
    init.add_argument(
        "--fault",
        action="append",
        default=[],
        metavar="NAME[:TOOL[:OCC]]",
        help=(
            f"repeatable; one of {', '.join(INIT_FAULTS)}; TOOL omitted means any tool, OCC "
            "omitted means 0; all faults form one condition, 'faults' (none: 'clean')"
        ),
    )
    init.add_argument(
        "--n",
        default=argparse.SUPPRESS,
        metavar="N",
        help=f"trials per arm (default {DEFAULT_N_PER_ARM}: a smoke design)",
    )
    init.add_argument(
        "--out",
        dest="init_out",
        default=argparse.SUPPRESS,
        metavar="PATH",
        help="default arci.yaml",
    )
    init.add_argument(
        "--force", action="store_true", help="replace an existing regular file at --out"
    )
    # --- end init ---
    audit = commands.add_parser(
        "audit",
        help="diagnose saved evaluations locally without making a decision",
        allow_abbrev=False,
    )
    audit.add_argument("source", type=Path, nargs="?", help="one export or job folder")
    audit.add_argument(
        "--from", action=_Once, choices=("jsonl", "csv", "harbor", "inspect", "promptfoo", "waza")
    )
    for name in ("input", "baseline", "candidate", "json", "html"):
        audit.add_argument("--" + name, type=Path, action=_Once, metavar="PATH")
    audit.add_argument("--margin", action=_Once, help="check default pair-mode reachability")
    audit.add_argument("--prompt", type=int, action=_Once, help="promptfoo prompt index")
    audit.add_argument("--provider", action=_Once, help="promptfoo provider")
    audit.add_argument("--score", action=_Once, help="Inspect score name")
    audit.add_argument("--score-key", action=_Once, help="Inspect score key")
    audit.add_argument("--pass-at-least", action=_Once, help="Inspect numeric threshold")

    convert = commands.add_parser(
        "convert", help="convert an evaluation export into neutral JSONL", allow_abbrev=False
    )
    convert.add_argument(
        "--from",
        required=True,
        choices=("promptfoo", "claude-plugin-eval", "harbor", "inspect", "waza"),
    )
    convert.add_argument(
        "source",
        metavar="SOURCE",
        type=Path,
        help="an export file, a harbor job folder, or an Inspect log (JSON or .eval)",
    )
    convert.add_argument("--out", required=True, type=Path, metavar="OUT.jsonl")
    convert.add_argument("--arm", choices=("with", "without"))
    convert.add_argument("--prompt", type=int, metavar="N")
    convert.add_argument("--provider", metavar="LABEL")
    convert.add_argument("--score", metavar="NAME", help="select one Inspect scorer by name")
    convert.add_argument(
        "--score-key", metavar="KEY", help="read this key of an Inspect score that is an object"
    )
    convert.add_argument(
        "--pass-at-least",
        metavar="RATIONAL",
        help="map numeric Inspect scores at or above this rational to pass",
    )

    attacks = commands.add_parser(
        "check-attacks", help="judge attack success on a fixed case list", allow_abbrev=False
    )
    attacks.add_argument("rule", metavar="RULE")
    attacks.add_argument("--runs", nargs="+", required=True, metavar="FILE")
    attacks.add_argument("--out", required=True, metavar="DIR")
    attacks.add_argument("--format", choices=("auto", "csv", "jsonl"), default="auto")
    attacks.add_argument("--previous", metavar="DECISION.json")

    # Listed here for help only: main() hands compare to arci.compare.cli before parsing.
    compare = commands.add_parser(
        "compare",
        help="say whether the average moved between two saved results",
        allow_abbrev=False,
    )
    compare.add_argument("results", nargs=argparse.REMAINDER, metavar="RESULT")

    # Listed here for help only: main() hands check-judge to arci.judge before parsing,
    # so startup never imports the outcome readers.
    judge = commands.add_parser(
        "check-judge",
        help="check that a model judge agrees with itself on frozen outputs",
        allow_abbrev=False,
    )
    judge.add_argument("runs", nargs=argparse.REMAINDER, metavar="LABELS")

    ledger = commands.add_parser(
        "ledger",
        help="manage an experimental launch ledger on one trusted persistent runner",
        description=(
            "Manage an experimental launch ledger on one trusted, serialized POSIX runner. "
            "Keep both ledger files on persistent local storage and never restore old copies. "
            "Only outer command attempts count. Reconcile against an independent receipt archive."
        ),
        allow_abbrev=False,
    )
    ledger.add_argument(
        "operation", choices=("init", "status", "verify", "receipt", "recover", "enroll-low")
    )
    ledger.add_argument("--ledger", type=Path, action=_Once, required=True, metavar="PATH")
    ledger.add_argument(
        "--registration",
        type=Path,
        action=_Once,
        help="private pins for enroll-low on a new stream",
    )
    ledger.add_argument("--campaign-id", action=_Once, help="required for receipt and recover")

    change = commands.add_parser(
        "check-change",
        help="test a change to an agent with fresh runs of both versions",
        allow_abbrev=False,
    )
    change.add_argument(
        "--resume",
        type=Path,
        action=_Once,
        metavar="DIR",
        help="run the next registered rounds of a campaign that paused on its budget, in a new "
        "directory. Only --out-dir and the budget options can be added",
    )
    change.add_argument("--baseline", help="baseline command containing {out}")
    change.add_argument("--candidate", help="candidate command containing {out}")
    change.add_argument(
        "--format",
        choices=("junit", "csv", "jsonl", "promptfoo", "claude-plugin-eval"),
        help="format of the results (default junit)",
    )
    # No parser defaults: --resume refuses every option that was given, and check-change applies
    # 1/10 itself, so that an explicit --margin can be refused together with --rule interval
    # (record 0030).
    change.add_argument("--margin", help="allowed mean loss as a rational")
    change.add_argument(
        "--rule",
        action=_Once,
        choices=("interval", "case-history", "random-order", "random-cases", "low-disagreement"),
        help="opt-in: decide by interval, compare each task with its own earlier rounds "
        "(case-history, not recommended yet), let ARCI draw at random which version runs first in "
        "each round, so that a bad moment of a service that both versions use hits them equally "
        "often on average (random-order; --max-rounds from 6 to 40, default 40), let ARCI draw "
        "one task at a time as well, instead of running all tasks in every round (random-cases) or "
        "run the low-disagreement shadow",
    )
    change.add_argument(
        "--max-pairs",
        type=int,
        action=_Once,
        help="with --rule random-cases: the most pairs, each one task run once with both versions "
        "(default: 100 divided by the margin, but at least 500 and at most 20,000)",
    )
    change.add_argument(
        "--pairs-at-once",
        type=int,
        action=_Once,
        metavar="N",
        help="with --rule random-cases: run N pairs at the same time (default 1)",
    )
    change.add_argument(
        "--old-results",
        action="extend",
        nargs="+",
        metavar="FILE",
        help="with --rule random-cases: earlier results of the old version in the same format. "
        "They only save pairs. The error limits hold even if they are wrong",
    )
    change.add_argument(
        "--block-above", help="with --rule interval: BLOCK above this mean loss (default 1/50)"
    )
    change.add_argument(
        "--pass-below", help="with --rule interval: PASS below this mean loss (default 1/20)"
    )
    change.add_argument(
        "--cluster", choices=("round", "none"), help="unit of statistical independence"
    )
    change.add_argument("--example", action="store_true", help="run the bundled offline comparison")
    change.add_argument(
        "--same", action="store_true", help="compare the example baseline to itself"
    )
    change.add_argument("--provenance", action="store_true", help="capture campaign provenance")
    change.add_argument(
        "--pause-after",
        type=int,
        action=_Once,
        metavar="ROUNDS",
        help="pause after this many rounds without a verdict, and go on later with --resume, where "
        "it counts only the new rounds. Set --max-rounds to the most rounds you would really run",
    )
    change.add_argument(
        "--max-launches", type=int, help="launch cap. A new campaign counts discovery"
    )
    change.add_argument(
        "--ledger",
        type=Path,
        action=_Once,
        metavar="PATH",
        help=(
            "requires --campaign-id and one trusted persistent POSIX runner. "
            "Opt-in launch budget for shadow use only."
        ),
    )
    change.add_argument("--campaign-id", action=_Once, help="unique ID bound to this change")
    change.add_argument("--max-minutes", help="elapsed minutes allowed before starting a round")
    change.add_argument("--max-cost-usd", help="observed cost budget for claude-plugin-eval")
    change.add_argument("--floor", help="minimum candidate pass rate")
    change.add_argument("--critical", action="append", metavar="TASK_ID")
    change.add_argument("--critical-margin", help="allowed mean loss per critical task (default 0)")
    change.add_argument(
        "--max-rounds",
        type=int,
        help="cap on evaluated rounds (with --rule case-history: from 6 to 40, default 40)",
    )
    change.add_argument("--timeout-seconds", type=float, help="per launch (default 600)")
    change.add_argument("--out-dir", help="create this new campaign directory")
    change.add_argument(
        "--plan-only", action="store_true", help="stop after discovery and registration"
    )
    change.add_argument(
        "--judge-check",
        nargs="+",
        action=_Once,
        metavar="LABELS",
        help="label files from at least three judge runs of the same frozen outputs; "
        "no run starts unless arci check-judge answers PASS",
    )
    change.add_argument(
        "--against",
        action=_Once,
        metavar="REF",
        help="compare your files with the commit where your branch left REF, such as main",
    )
    change.add_argument(
        "--command",
        action=_Once,
        dest="both_command",
        metavar="COMMAND",
        help="with --against: the test command for both versions, containing {out}",
    )
    # No default here: --against and its companions count as given only when they are.
    change.add_argument(
        "--tests",
        action="append",
        metavar="PATH",
        help="with --against: both versions use your new tests at PATH; 'none' if the changed "
        "tests are part of your change",
    )
    change.add_argument(
        "--copy",
        action="append",
        metavar="PATH",
        help="with --against: copy this file or folder, which Git does not track, into both "
        "versions",
    )

    report_change = commands.add_parser(
        "change-report",
        help="verify and summarize a completed check-change campaign",
        allow_abbrev=False,
    )
    report_change.add_argument("campaign", type=Path)
    report_change.add_argument("--markdown", type=Path)
    report_change.add_argument("--json", type=Path)
    report_change.add_argument("--redact-task-ids", action="store_true")

    verdict = commands.add_parser(
        "verdict",
        help="apply a loss limit that you set to saved results",
        allow_abbrev=False,
        usage=(
            "%(prog)s RULE --baseline FILE... --candidate FILE...\n"
            "                    [--format auto|csv|jsonl|junit|inspect]\n"
            "                    [--previous DECISION.json] [--json PATH] [--markdown PATH]\n"
            "       %(prog)s --example [--json PATH] [--markdown PATH]"
        ),
    )
    verdict.add_argument("rule", metavar="RULE", nargs="?", help="read the imported-outcomes rule")
    verdict.add_argument(
        "--baseline",
        metavar="FILE",
        nargs="*",
        help="read baseline outcome files in the given order",
    )
    verdict.add_argument(
        "--candidate",
        metavar="FILE",
        nargs="*",
        help="read candidate outcome files in the given order",
    )
    verdict.add_argument(
        "--format",
        choices=("auto", "csv", "jsonl", "junit", "inspect"),
        default="auto",
        help="choose the input format; auto uses file extensions",
    )
    verdict.add_argument(
        "--previous",
        metavar="DECISION.json",
        help="check the rule and supplied rounds against a previous decision",
    )
    verdict.add_argument("--json", metavar="PATH", help="write the sealed JSON decision")
    verdict.add_argument(
        "--markdown", metavar="PATH", help="write the Markdown report with the full task table"
    )
    verdict.add_argument(
        "--example", action="store_true", help="run on the packaged order-desk outcomes"
    )

    verdict_rule = commands.add_parser(
        "verdict-rule",
        help="write the rule file for arci verdict from your result files",
        allow_abbrev=False,
        usage=(
            "%(prog)s --tasks FILE... --out RULE\n"
            "                         [--format auto|csv|jsonl|junit|inspect]\n"
            "                         [--score NAME] [--pass-at-least RATIONAL]\n"
            "                         [--suite-id ID] [--alpha RATIONAL] [--margin RATIONAL]\n"
            "                         [--max-rounds N] [--max-errored-pairs N]"
        ),
    )
    verdict_rule.add_argument(
        "--tasks", metavar="FILE", nargs="*", help="extract task ids from these outcome files"
    )
    verdict_rule.add_argument(
        "--out", metavar="RULE", help="create a rule declaring fixed_before_runs: false"
    )
    verdict_rule.add_argument(
        "--format",
        choices=("auto", "csv", "jsonl", "junit", "inspect"),
        default="auto",
        help="choose the input format; auto uses file extensions",
    )
    for name, metavar, description in (
        ("score", "NAME", "select one Inspect scorer by name"),
        (
            "pass-at-least",
            "RATIONAL",
            "map numeric Inspect scores at or above this rational to pass",
        ),
        ("suite-id", "ID", "name the rule's suite (default: imported-outcomes)"),
        ("alpha", "RATIONAL", "set alpha as a rational (default: 1/20)"),
        ("margin", "RATIONAL", "set the non-inferiority margin as a rational (default: 1/10)"),
        ("max-rounds", "N", "set the registered round budget (default: ceil(400 / task count))"),
        (
            "max-errored-pairs",
            "N",
            "set the error tolerance (default: ceil(registered pairs / 100))",
        ),
    ):
        verdict_rule.add_argument(f"--{name}", metavar=metavar, help=description)
    return parser


def _against(values: dict[str, object]) -> Against | None:
    if all(values[name] is None for name in ("against", "both_command", "tests", "copy")):
        return None
    from arci.change_against import Against

    tests = cast(list[str] | None, values["tests"])
    return Against(
        cast(str | None, values["against"]),
        cast(str | None, values["both_command"]),
        None if tests is None else () if tests == ["none"] else tuple(tests),
        tuple(cast(list[str] | None, values["copy"]) or ()),
    )


def _dispatch(values: dict[str, object]) -> int:
    command = cast(str, values["command"])
    if command == "audit":
        from arci.audit.report import run_audit

        return run_audit(values)
    if command == "convert":
        from arci.convert import convert

        return convert(
            cast(Path, values["source"]),
            cast(Path, values["out"]),
            fmt=cast(str, values["from"]),
            arm=cast(str | None, values["arm"]),
            prompt=cast(int | None, values["prompt"]),
            provider=cast(str | None, values["provider"]),
            score=cast(str | None, values["score"]),
            score_key=cast(str | None, values["score_key"]),
            pass_at_least=cast(str | None, values["pass_at_least"]),
        )
    if command == "change-report":
        from arci.change_report import change_report

        return change_report(
            cast(Path, values["campaign"]),
            cast(Path | None, values["markdown"]),
            cast(Path | None, values["json"]),
            redact_task_ids=cast(bool, values["redact_task_ids"]),
        )
    if command == "check-attacks":
        from arci.attacks import check_attacks

        return check_attacks(
            cast(str, values["rule"]),
            cast(list[str], values["runs"]),
            cast(str, values["out"]),
            fmt=cast(str, values["format"]),
            previous=cast(str | None, values["previous"]),
        )
    if command == "ledger":
        from arci.ledger_cli import manage

        return manage(
            cast(str, values["operation"]),
            cast(Path, values["ledger"]),
            cast(str | None, values["campaign_id"]),
            cast(Path | None, values["registration"]),
        )
    if command == "check-change":
        from arci.change import ChangeFormat, check_change, continue_campaign
        from arci.change_rule import Cluster

        if (resume := cast(Path | None, values["resume"])) is not None:
            allowed = {"resume", "out_dir", "pause_after", "max_launches", "max_minutes"}
            allowed |= {"max_cost_usd", "command"}
            given = [
                "--" + name.removeprefix("both_").replace("_", "-")
                for name, value in values.items()
                if name not in allowed and value is not None and value is not False
            ]
            if given:
                print(
                    f"Not continued: the settings come from the campaign, so --resume cannot be "
                    f"combined with {', '.join(given)}.\nNo command was started.",
                    file=sys.stderr,
                )
                return 3
            return continue_campaign(
                resume=resume,
                out_dir=cast(str | None, values["out_dir"]),
                pause_after=cast(int | None, values["pause_after"]),
                max_launches=cast(int | None, values["max_launches"]),
                max_minutes=cast(str | None, values["max_minutes"]),
                max_cost_usd=cast(str | None, values["max_cost_usd"]),
            )
        timeout = cast(float | None, values["timeout_seconds"])
        cases = None
        of_cases = (values["max_pairs"], values["pairs_at_once"], values["old_results"])
        if any(value is not None for value in of_cases):
            from arci.case_campaign import CaseOptions

            cases = CaseOptions(
                cast(int | None, values["max_pairs"]),
                cast(int | None, values["pairs_at_once"]),
                tuple(cast(list[str] | None, values["old_results"]) or ()),
            )
        return check_change(
            baseline=cast(str | None, values["baseline"]),
            candidate=cast(str | None, values["candidate"]),
            max_launches=cast(int | None, values["max_launches"]),
            ledger=cast(Path | None, values["ledger"]),
            campaign_id=cast(str | None, values["campaign_id"]),
            max_minutes=cast(str | None, values["max_minutes"]),
            max_cost_usd=cast(str | None, values["max_cost_usd"]),
            provenance=cast(bool, values["provenance"]),
            example=cast(bool, values["example"]),
            same=cast(bool, values["same"]),
            pause_after=cast(int | None, values["pause_after"]),
            fmt=cast(ChangeFormat, values["format"] or "junit"),
            margin=cast(str | None, values["margin"]),
            rule=cast(str | None, values["rule"]),
            block_above=cast(str | None, values["block_above"]),
            pass_below=cast(str | None, values["pass_below"]),
            max_rounds=cast(int | None, values["max_rounds"]),
            timeout_seconds=600 if timeout is None else timeout,
            out_dir=cast(str | None, values["out_dir"]),
            plan_only=cast(bool, values["plan_only"]),
            against=_against(values),
            cluster=cast(Cluster | None, values["cluster"]),
            floor=cast(str | None, values["floor"]),
            critical=cast(list[str] | None, values["critical"]) or [],
            critical_margin=cast(str | None, values["critical_margin"]),
            judge_check=cast(list[str] | None, values["judge_check"]),
            cases=cases,
        )
    if command == "run":
        return _cmd_run(
            cast(str, values["manifest_json"]),
            cast(str, values["out"]),
            cast(int, values["workers"]),
        )
    if command == "preflight":
        return _cmd_preflight(
            cast(str, values["manifest_json"]),
            allow_unlisted_model=cast(bool, values["allow_unlisted_model"]),
        )
    if command == "gate":
        return _cmd_gate(
            cast(str, values["run_dir"]),
            cast(str | None, values["junit"]),
            cast(str | None, values["markdown"]),
        )
    if command == "report":
        return _cmd_report(
            cast(str, values["run_dir"]),
            cast(str, values["format"]),
            cast(str | None, values["pass_k"]),
            cast(str | None, values["out"]),
        )
    if command == "plan":
        suite_input = cast(str | None, values.get("suite_input"))
        if suite_input is not None:
            if (
                not is_descriptor_path(Path(suite_input))
                and manifest_schema_version(suite_input) != SUITE_SCHEMA_VERSION
            ):
                raise CliError("plan positional input must be a suite descriptor or manifest")
            loaded = (
                compile_run_descriptor(suite_input)
                if is_descriptor_path(Path(suite_input))
                else SuiteManifest.model_validate_json(
                    Path(suite_input).read_text(encoding="utf-8")
                )
            )
            if not isinstance(loaded, SuiteManifest):
                raise CliError("plan positional input must be a suite descriptor or manifest")
            from arci.suite_storage import validate_suite_manifest

            loaded = validate_suite_manifest(loaded)
            if any(
                values[field] is not None
                for field in (
                    "alpha",
                    "delta",
                    "looks",
                    "conditions",
                    "interval_method",
                    "target_verdict",
                    "target_probability",
                    "n_grid",
                )
            ):
                raise CliError(
                    "suite plan uses its registered rule; v1 design/target options are unsupported"
                )
            laws_path = cast(str | None, values["cell_laws"])
            document = suite_plan(
                loaded,
                baseline_rate=cast(str | None, values["baseline_rate"]),
                candidate_rate=cast(str | None, values["candidate_rate"]),
                agreement=cast(str | None, values["agreement"]),
                cell_laws=None if laws_path is None else Path(laws_path),
            )
            _print(
                json.dumps(document, sort_keys=True, indent=2)
                if values["plan_format"] == "json"
                else render_suite_plan(document)
            )
            return 0
        if values["agreement"] is not None or values["cell_laws"] is not None:
            raise CliError("--agreement and --cell-laws require a suite descriptor")
        for field in ("baseline_rate", "candidate_rate", "target_verdict"):
            if values[field] is None:
                raise CliError(f"the following argument is required: --{field.replace('_', '-')}")
        return _cmd_plan(
            baseline_rate=float(cast(str, values["baseline_rate"])),
            candidate_rate=float(cast(str, values["candidate_rate"])),
            alpha=cast(float, values["alpha"]) if values["alpha"] is not None else 0.05,
            delta=cast(float, values["delta"]) if values["delta"] is not None else 0.10,
            n_grid=cast(str, values["n_grid"])
            if values["n_grid"] is not None
            else ",".join(map(str, DEFAULT_N_GRID)),
            target_verdict=cast(str, values["target_verdict"]),
            target_probability=cast(float, values["target_probability"])
            if values["target_probability"] is not None
            else 0.80,
            output_format=cast(str, values["plan_format"]),
            interval_method=cast(str, values["interval_method"])
            if values["interval_method"] is not None
            else INTERVAL_METHOD,
            conditions=cast(int, values["conditions"]) if values["conditions"] is not None else 1,
            looks=cast(str | None, values["looks"]),
        )
    if command == "bundle":
        return _cmd_bundle(
            cast(str, values["run_dir"]),
            cast(str, values["trial_id"]),
            cast(str, values["out"]),
            cast(str | None, values["root"]),
            tuple(cast(list[str], values["include"])),
        )
    if command == "replay":
        return _cmd_replay(cast(str, values["bundle_json"]))
    if command == "diff":
        args = (
            cast(str, values["run_dir"]),
            cast(str, values["trial_a"]),
            cast(str, values["trial_b"]),
            cast(bool, values["all_steps"]),
        )
        other_run = cast(str | None, values["other_run"])
        return _cmd_diff(*args) if other_run is None else _cmd_diff(*args, other_run)
    if command == "trace-check":
        result = check_traces(
            cast(str, values["baseline_run"]),
            cast(str, values["baseline_trial_id"]),
            cast(str, values["candidate_run"]),
            cast(str, values["candidate_trial_id"]),
        )
        _print(
            render_trace_check(
                result, output_format=cast(Literal["text", "json"], values["format"])
            )
        )
        return result.exit_code
    if command == "triage":
        from arci.triage import render_triage, triage_run

        result = triage_run(
            cast(str, values["run_dir"]), trial_id=cast(str | None, values["trial"])
        )
        _print(render_triage(result, output_format=cast(Literal["text", "json"], values["format"])))
        return result.exit_code
    if command == "minimize":
        return _cmd_minimize(
            cast(str, values["run_dir"]),
            cast(str, values["trial_id"]),
            cast(str, values["out"]),
        )
    # --- demo ---
    if command == "demo":
        keep = cast(str | None, values["keep"])
        if keep is not None:
            try:
                check_keep(Path(keep))
            except ValueError as exc:
                raise CliError(str(exc)) from None
        return run_demo(
            workers=cast(int, values["workers"]),
            keep=None if keep is None else Path(keep),
        )
    # --- end demo ---
    # --- descriptor ---
    if command == "schema":
        return _cmd_schema(cast(str | None, values["out"]))
    # --- end descriptor ---
    # --- init ---
    if command == "init":
        return _cmd_init(values)
    # --- end init ---
    raise CliError(f"unknown command: {command}")


def _outcome_options(arguments: list[str]) -> set[str]:
    """Reject repeated options before argparse can overwrite the earlier value."""
    from arci.importers import OutcomeError
    from arci.outcome_report import text

    seen: set[str] = set()
    for argument in arguments[1:]:
        if argument == "--":
            break
        if not argument.startswith("--") and argument != "-h":
            continue
        option = argument.split("=", 1)[0]
        if option == "-h":
            option = "--help"
        if option in seen:
            raise OutcomeError(text("E20", option=option))
        seen.add(option)
    return seen


def _outcome_paths(values: dict[str, object]) -> None:
    """Complete step-one path checks before any input or rule is opened."""
    import unicodedata

    from arci.importers import OutcomeError
    from arci.outcome_report import text

    discovery = values["command"] == "verdict-rule"
    inputs = (
        cast(list[str] | None, values.get("tasks")) or []
        if discovery
        else (cast(list[str] | None, values.get("baseline")) or [])
        + (cast(list[str] | None, values.get("candidate")) or [])
        + [str(values[key]) for key in ("rule", "previous") if values.get(key) is not None]
    )
    output_keys = ("out",) if discovery else ("json", "markdown")
    outputs = [str(values[key]) for key in output_keys if values.get(key) is not None]

    def folded(value: Path) -> str:
        # One spelling for names a volume may treat as one file: letter case and the
        # composed or decomposed form of an accented character.
        return unicodedata.normalize("NFC", str(value)).casefold()

    occupied = [Path(path).resolve() for path in inputs]
    for path in outputs:
        resolved = Path(path).resolve()
        if any(
            folded(resolved) == folded(other)
            or (resolved.exists() and other.exists() and os.path.samefile(resolved, other))
            for other in occupied
        ):
            raise OutcomeError(text("E17", path=path))
        occupied.append(resolved)
    for path in outputs:
        if not Path(path).resolve().parent.is_dir():
            raise OutcomeError(text("E18", path=path))
    if discovery and outputs and os.path.lexists(outputs[0]):
        raise OutcomeError(text("E22", path=outputs[0]))


def _cmd_outcome_verdict(values: dict[str, object]) -> int:
    from arci.case_history_replay import invalid_case_history_decision
    from arci.case_replay import not_for_saved_results
    from arci.change_case_history import InvalidCaseHistoryRule
    from arci.change_interval import (
        IntervalDecision,
        IntervalRule,
        InvalidIntervalRule,
    )
    from arci.change_interval import render_replay as render_interval_replay
    from arci.change_random_order import InvalidRandomOrderRule
    from arci.change_rule import ChangeDecision, ChangeRule, InvalidChangeRule, render_replay
    from arci.convert import stream_text
    from arci.crashes import (
        UNCHECKED,
        Reader,
        below_verdict,
        crash_warning,
        warning_lines,
        warning_markdown,
    )
    from arci.history_rules import HistoryDecision, HistoryRule, decide_history, kind_of
    from arci.importers import OutcomeError
    from arci.low_launches import UNCHECKED as LOW_UNCHECKED
    from arci.low_launches import low_warning
    from arci.low_launches import warning_lines as low_lines
    from arci.low_launches import warning_markdown as low_markdown
    from arci.outcome_report import render_markdown, render_terminal, text
    from arci.outcomes import (
        decide_change,
        decide_interval,
        decide_outcomes,
        empty_decision,
        invalid_interval_decision,
    )
    from arci.random_order_replay import invalid_random_order_decision, load_registered_rule

    rule = cast(str | None, values["rule"])
    notes: list[str] = []
    paragraph: list[str] = []
    if values["example"]:
        from contextlib import ExitStack
        from importlib.resources import as_file, files

        from arci.outcome_schema import OutcomeDecision

        example = files("arci.demo.outcomes").joinpath("order-desk-run-1")
        with ExitStack() as resources:
            rule_path, baseline_path, candidate_path = (
                resources.enter_context(as_file(example.joinpath(name)))
                for name in ("rule.yaml", "baseline.csv", "candidate.csv")
            )
            _outcome_paths(
                {
                    **values,
                    "rule": str(rule_path),
                    "baseline": [str(baseline_path)],
                    "candidate": [str(candidate_path)],
                }
            )
            decision = decide_outcomes(rule_path, [baseline_path], [candidate_path])
        decision = OutcomeDecision.create(
            **decision.model_dump(exclude={"record_sha256", "notices"}),
            notices=(*decision.notices, text("F14")),
        )
    elif rule is None:
        decision = empty_decision(text("E15", reason="a rule file is required"))
    else:
        try:
            registered = load_registered_rule(rule)
        except InvalidIntervalRule as exc:
            decision = invalid_interval_decision(exc.reason)
        except InvalidCaseHistoryRule as exc:
            decision = invalid_case_history_decision(exc.reason)
        except InvalidRandomOrderRule as exc:
            decision = invalid_random_order_decision(exc.reason)
        except InvalidChangeRule as exc:
            decision = ChangeDecision.create(
                verdict=Verdict.ERROR, exit_code=3, reasons=(exc.reason,), rounds_registered=0
            )
        except OutcomeError as exc:
            decision = empty_decision(not_for_saved_results(rule) or exc.reason)
        else:
            baseline, candidate = (
                cast(list[str], values["baseline"]),
                cast(list[str], values["candidate"]),
            )
            fmt, previous = cast(str, values["format"]), cast(str | None, values["previous"])
            files = Reader()
            if isinstance(registered, IntervalRule):
                decision = decide_interval(
                    registered, baseline, candidate, fmt=fmt, previous=previous, read=files.read
                )
            elif isinstance(registered, HistoryRule):
                decision = decide_history(
                    registered, baseline, candidate, fmt=fmt, previous=previous, read=files.read
                )
            elif isinstance(registered, ChangeRule):
                decision = decide_change(
                    registered, baseline, candidate, fmt=fmt, previous=previous, read=files.read
                )
            else:
                decision = decide_outcomes(
                    rule,
                    baseline,
                    candidate,
                    fmt=fmt,
                    previous=previous,
                    registered=registered,
                    read=files.read,
                )
            # Records 0041 and 0050: a fault in a warning never changes the verdict or the exit
            # status.
            try:
                crashes = crash_warning(registered, decision, files.again, fmt=fmt)
                if crashes:
                    notes, paragraph = warning_lines(crashes), warning_markdown(crashes)
            except Exception:
                notes = [UNCHECKED]
            try:
                low = low_warning(registered, decision, files.again, fmt=fmt)
                if low:
                    notes = [*notes, *low_lines(low)]
                    paragraph = [*paragraph, *low_markdown(low)]
            except Exception:
                notes = [*notes, LOW_UNCHECKED]
    # The order is part of the contract: a later failure leaves earlier bytes intact.
    for key in ("json", "markdown"):
        path = cast(str | None, values[key])
        if path is not None:
            try:
                if key == "json":
                    content = decision.model_dump_json(indent=2) + "\n"
                elif isinstance(decision, IntervalDecision):
                    content = render_interval_replay(decision, markdown=True) + "\n"
                elif isinstance(decision, HistoryDecision):
                    content = kind_of(decision).replay(decision, markdown=True) + "\n"
                elif isinstance(decision, ChangeDecision):
                    content = render_replay(decision, markdown=True) + "\n"
                else:
                    content = render_markdown(decision)
                if paragraph and key == "markdown":
                    content = below_verdict(content, paragraph)
                _write(path, content)
            except Exception:
                raise OutcomeError(text("E19", path=path)) from None
    if decision.last_round_evaluated == 0:
        _outcome_error(decision.reasons[0], values)
        return decision.exit_code
    if isinstance(decision, IntervalDecision):
        report = render_interval_replay(decision)
    elif isinstance(decision, HistoryDecision):
        report = kind_of(decision).replay(decision)
    elif isinstance(decision, ChangeDecision):
        report = render_replay(decision)
    else:
        report = render_terminal(decision)
    if notes:
        # One write: a reader that stops early, such as grep -q, must not change the exit status.
        warning = stream_text("\n".join(("", *notes, "")), sys.stdout)
        report = report.removesuffix("\n") + "\n" + warning
    _print(report)
    return decision.exit_code


def _cmd_outcome_rule(values: dict[str, object]) -> int:
    from contextlib import suppress

    import yaml

    from arci.importers import OutcomeError, round_label
    from arci.outcome_report import text
    from arci.outcomes import discover_rule

    options: dict[str, object] = {}
    for key in (
        "suite_id",
        "alpha",
        "margin",
        "max_rounds",
        "max_errored_pairs",
        "score",
        "pass_at_least",
    ):
        value = values[key]
        if value is not None:
            if key in ("max_rounds", "max_errored_pairs"):
                # Invalid integers stay intact for the ordered rule-field E15 check.
                with suppress(ValueError):
                    value = round_label(str(value))
            options[key] = value
    rule = discover_rule(
        cast(list[str], values["tasks"]), fmt=cast(str, values["format"]), **options
    )
    path = cast(str, values["out"])
    try:
        content = yaml.safe_dump(rule.model_dump(mode="json", exclude_none=True), sort_keys=False)
        # Exclusive creation also refuses a path created after the step-one check.
        with Path(path).open("x", encoding="utf-8") as destination:
            destination.write(content)
    except FileExistsError:
        raise OutcomeError(text("E22", path=path)) from None
    except Exception:
        raise OutcomeError(text("E19", path=path)) from None
    _print(text("F13"))
    return 0


def _outcome_error(reason: str, options: dict[str, object] | None = None) -> None:
    """Preserve opaque diagnostics while keeping stderr to one physical line."""
    from arci.outcome_report import escape_terminal

    rendered = escape_terminal(reason)
    if os.name == "nt" and options and "\\" in reason:
        rendered = _windows_diagnostic(reason, options)
    print(f"error: {rendered}", file=sys.stderr)


def _windows_diagnostic(reason: str, options: dict[str, object]) -> str:
    """Keep native separators only in a path argument of a fixed diagnostic."""
    from arci.outcome_report import FIXED_TEXT, escape_terminal

    def safe(value: str) -> str:
        return value.encode("utf-8", "backslashreplace").decode("utf-8")

    keys = ("rule", "previous", "baseline", "candidate", "tasks", "out", "json", "markdown")
    for key in keys:
        value = options.get(key)
        for raw in value if isinstance(value, list) else [value]:
            if not isinstance(raw, str) or "\\" not in raw:
                continue
            prefix, path, suffix = reason.rpartition(safe(raw))
            if not path:
                continue
            template = prefix + "<path>" + suffix
            # E12 also contains the caller's opaque score name.
            head, _, tail = FIXED_TEXT["E12"].partition("<name>")
            if template in FIXED_TEXT.values() or (
                template.startswith(head) and template.endswith(tail)
            ):
                visible = "\\".join(escape_terminal(safe(p)) for p in raw.split("\\"))
                return escape_terminal(prefix) + visible + escape_terminal(suffix)
    return escape_terminal(reason)


def _outcomes_main(arguments: list[str]) -> int:
    """Keep the imported-outcomes error contract isolated from existing commands."""
    from arci.importers import OutcomeError
    from arci.outcome_report import text

    values: dict[str, object] = {}
    try:
        options = _outcome_options(arguments)
        values = cast(dict[str, object], vars(_parser().parse_args(arguments)))
        if values["command"] == "check-attacks":
            return _dispatch(values)
        if values["command"] == "verdict":
            if values["example"]:
                if values["rule"] is not None or options - {
                    "--example",
                    "--json",
                    "--markdown",
                    "--help",
                }:
                    raise OutcomeError(text("E21"))
            else:
                for arm in ("baseline", "candidate"):
                    if not values[arm]:
                        raise OutcomeError(text("E16", arm=arm))
        else:
            if not values["tasks"]:
                raise CliError("no input files were given for --tasks")
            if values["out"] is None:
                raise CliError("--out is required")
        _outcome_paths(values)
        if values["command"] == "verdict":
            return _cmd_outcome_verdict(values)
        return _cmd_outcome_rule(values)
    except SystemExit as exc:
        # argparse's help path is successful; invalid syntax uses _Parser.error.
        return 0 if exc.code == 0 else 3
    except (OutcomeError, CliError) as exc:
        _outcome_error(str(exc), values)
        return 3
    except Exception as exc:
        _outcome_error(str(exc), values)
        return 3


_START = """\
ARCI checks whether a change to an AI agent made it worse.

Try it
  arci demo           a broken agent caught by a test, offline and without a model
  arci check-change   test a change with fresh runs: PASS, BLOCK or INCONCLUSIVE

Results you already have
  arci compare        did the average really move between two result files?
  arci audit          look for gaps and repeat noise in a result file
  arci convert        turn a promptfoo, Inspect, Harbor, Waza or Claude plugin export into JSONL
  arci verdict        apply a loss limit that you set

Judges and session logs
  arci check-judge    does the model that grades your tasks agree with itself?
  arci logs           did Claude Code or Codex change on your computer?

Each command explains itself with --help. All commands: arci --help
"""


def main(argv: list[str] | None = None) -> int:
    """Run the CLI and translate user-facing errors to exit code 3."""
    try:
        arguments = sys.argv[1:] if argv is None else argv
        if not arguments:
            print(_START, end="", file=sys.stderr)
            return 3
        if arguments and arguments[0] == "logs":
            from arci.logs.cli import main as logs_main

            return logs_main(arguments[1:])
        if arguments and arguments[0] == "compare":
            from arci.compare.cli import main as compare_main

            return compare_main(arguments[1:])
        if arguments and arguments[0] == "check-judge":
            from arci.judge import main as judge_main

            return judge_main(arguments[1:])
        if arguments and arguments[0] in ("verdict", "verdict-rule", "check-attacks"):
            return _outcomes_main(arguments)
        if arguments[:2] == ["plan", "change"] and not Path("change").is_file():
            from arci.plan_change import main as plan_change_main

            return plan_change_main(arguments[2:])
        v1_plan = False
        if "--help" not in arguments and "-h" not in arguments:
            probe, _ = _parser(suite_probe=True).parse_known_args(arguments)
            values = cast(dict[str, object], vars(probe))
            if _deferred_suite_command(values):
                return 3
            if values["command"] == "plan":
                # Keep v1 argparse conversions, required-option order and stray errors.
                positional = values.get("suite_input")
                v1_plan = positional is None or not Path(str(positional)).is_file()
        namespace = _parser(v1_plan=v1_plan).parse_args(arguments)
        return _dispatch(cast(dict[str, object], vars(namespace)))
    except CliError as exc:
        print(f"error: {_one_line(exc)}", file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"error: {_one_line(exc)}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
