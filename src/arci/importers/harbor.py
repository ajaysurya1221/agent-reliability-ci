"""Read the trials of one harbor job folder (Terminal-Bench 2.x) as pass, fail and error rows.

harbor writes one ``result.json`` per trial in ``JOB/<trial_name>/``. A trial's outcome follows
harbor's own reading of it: ``pass`` when the reward is exactly 1, ``fail`` for any other reward
from 0 to 1, and ``error`` when the trial has no valid reward: no verifier result, an empty
reward, ``reward_valid: false``, or, in files without ``reward_valid``, an exception after which
harbor does not count the reward. Repeated trials of one task become rounds 1 to k, ordered by
``started_at``, then ``trial_name``, then ``id``.
"""

from __future__ import annotations

import json
import math
import os
import re
import stat
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from typing import Any, cast

from arci.hashing import canonical_json, hash_bytes
from arci.importers import OutcomeValue
from arci.importers.promptfoo import PromptfooRow as ExportRow
from arci.timestamps import parsed_timestamp

READER = "harbor/1"
# The reader was checked against harbor main at commit a05affba and against the Terminal-Bench 2.0
# leaderboard submissions. harbor at that commit writes ``schema_version: 1`` into each trial
# result.json; older harbor wrote no schema_version, which harbor itself reads as version 1.
TESTED_VERSIONS: tuple[str, ...] = ()
SCHEMA_VERSION = 1
RESULT = "result.json"
LOCK = "lock.json"
# Exception types after which harbor does not count a recorded reward: ``has_valid_reward=False``
# in harbor's src/harbor/models/trial/error_policy.py at commit
# a05affba3e7ac7720a5b7244f73f3989a39b27b0. harbor computes ``TrialResult.reward_valid`` from this
# table (src/harbor/models/trial/result.py); a type not in its table keeps a valid reward.
INVALID_REWARD_EXCEPTIONS: frozenset[str] = frozenset(
    {
        # should_retry=True, should_grade=False
        "EnvironmentStartTimeoutError",
        "SandboxBuildFailedError",
        "AgentSetupTimeoutError",
        "HealthcheckError",
        "SandboxLikelyOutOfMemoryError",
        "MemoryLimitExceededError",
        "SSHAccessError",
        "GKEExecStreamClosedError",
        "GKEPodNotFoundError",
        "RuntimeRequestError",
        "AddTestsDirError",
        "DownloadVerifierDirError",
        # should_retry=True, should_grade=True
        "ApiError",
        "ApiRateLimitError",
        "ApiInternalServerError",
        "ApiOverloadedError",
        "ApiConnectionClosedError",
        "ApiResponseStalledError",
        "UnknownApiError",
        "NetworkConnectionError",
        "ApiConnectionError",
        "ApiUsageLimitError",
        "RateLimitError",
        "InternalServerError",
        "ServiceUnavailableError",
        "APIConnectionError",
        "APIError",
        "Timeout",
        # should_retry=False, should_grade=True
        "UnsupportedModelParametersError",
        "BadRequestError",
        "UnprocessableEntityError",
        "UnsupportedParamsError",
        "APIResponseValidationError",
        "BudgetExceededError",
        "VerifierTimeoutError",
        "RewardFileNotFoundError",
        "RewardFileEmptyError",
        "VerifierOutputParseError",
        # should_retry=False, should_grade=False
        "AgentAuthenticationError",
        "ModelNotFoundError",
        "ApiProviderResourceNotFoundError",
        "AgentVersionTooOldError",
        "AuthenticationError",
        "PermissionDeniedError",
        "NotFoundError",
        "ServiceOperationsUnsupportedError",
        "VercelScopeError",
        "DspyImportError",
        "MissingExtraError",
        "RegradeError",
        "CancelledError",
    }
)
# What harbor writes into a trial folder besides result.json (models/trial/paths.py). A subfolder
# with none of these and no result.json is not a trial (harbor's own readers skip it too).
TRIAL_MARKERS: tuple[str, ...] = ("config.json", "trial.log", "agent", "verifier")
# A job folder has a config.json too, so only these tell a trial folder named as the source.
_TRIAL_ONLY_MARKERS: tuple[str, ...] = ("trial.log", "agent", "verifier")
# A trial result.json is a few kilobytes; the cap only stops a runaway file.
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_TRIALS = 100_000
# Real trial results nest 5 levels. The reader bounds depth itself so the refusal is the same on
# every Python version (3.14 parses inputs that 3.13 refuses).
MAX_DEPTH = 64
_LISTED = 3
_NO_TRIALS = f"no trial {RESULT} found in the folder"
_VERSION_NOTICE = (
    f"Notice: harbor/1 reads trial result.json files of schema_version {SCHEMA_VERSION} (a file "
    "without schema_version is version 1, as harbor reads it) and was checked against harbor up "
    "to commit a05affba."
)


class HarborError(ValueError):
    """A fixed reason for refusing a harbor job folder."""


@dataclass(frozen=True)
class Trial:
    path: str
    id: str
    source: str | None
    task_name: str
    task_id: str
    trial_name: str
    job_id: str | None
    started: Fraction | None
    outcome: OutcomeValue
    exception_type: str | None
    partial: bool
    agent: str | None
    model: str | None
    task_checksum: str | None = None
    has_agent_timeout: bool = False
    reward: Fraction | None = None


@dataclass(frozen=True)
class HarborResult:
    rows: tuple[ExportRow, ...]
    tool_version: str | None
    source_sha256: str
    kind: str
    name: str
    trials: tuple[Trial, ...]
    trial_counts: tuple[int, ...]
    # Task ids of trial folders without a result.json. Read only when the caller asks for them.
    unfinished: tuple[str, ...] = ()
    # The number of attempts per task that the job folder's config.json states.
    attempts: int | None = None

    @property
    def selection(self) -> str:
        agents = sorted({t.agent or "unknown" for t in self.trials})
        models = sorted({t.model or "unknown" for t in self.trials})
        tasks = len(self.trial_counts)
        line = f"selected {self.kind}: {self.name}, trials: {len(self.trials)}, tasks: {tasks}"
        if len(agents) == 1:
            line += f", agent: {agents[0]}"
        if len(models) == 1:
            line += f", model: {models[0]}"
        return line

    @property
    def notices(self) -> tuple[str, ...]:
        notices: list[str] = [_VERSION_NOTICE]
        for label, values in (
            ("agent", {t.agent or "unknown" for t in self.trials}),
            ("model", {t.model or "unknown" for t in self.trials}),
        ):
            if len(values) > 1:
                notices.append(
                    f"Notice: the trials name more than one {label}: {', '.join(sorted(values))}."
                )
        low, high = min(self.trial_counts), max(self.trial_counts)
        if low != high:
            short = sum(count < high for count in self.trial_counts)
            notices.append(
                f"Notice: tasks have from {low} to {high} trials ({short} of "
                f"{len(self.trial_counts)} have fewer than {high}). arci verdict scores each "
                "missing task and round as an errored pair."
            )
        graded = Counter(
            t.exception_type for t in self.trials if t.exception_type and t.outcome != "error"
        )
        if graded:
            notices.append(
                "Notice: graded despite an exception that harbor counts as leaving a valid "
                f"reward, so counted by reward: {_trials(graded.total())} ({_counted(graded)})."
            )
        errors = Counter(t.exception_type or "none" for t in self.trials if t.outcome == "error")
        if errors:
            notices.append(
                f"Notice: no valid reward, so counted as error: {_trials(errors.total())} "
                f"(exceptions: {_counted(errors)})."
            )
        partial = sum(t.partial for t in self.trials)
        if partial:
            notices.append(
                "Notice: reward between 0 and 1, so counted as fail because harbor counts only "
                f"reward 1 as solved: {_trials(partial)}."
            )
        return tuple(notices)


def _trials(n: int) -> str:
    return f"{n} trial" if n == 1 else f"{n} trials"


def _counted(counts: Counter[str]) -> str:
    return ", ".join(f"{name} {n}" for name, n in sorted(counts.items()))


def _listed(names: tuple[str, ...] | list[str], quote: bool = True) -> str:
    shown = ", ".join(
        json.dumps(name, ensure_ascii=False) if quote else name for name in names[:_LISTED]
    )
    return shown + (f" and {len(names) - _LISTED} more" if len(names) > _LISTED else "")


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise HarborError("duplicate JSON key")
    return obj


def _constant(token: str) -> Decimal:
    raise HarborError(f"non-finite JSON number {token}")


def _finite(token: str) -> Decimal:
    # A finite literal too large for a double (1e999) is refused as out of range: harbor reads
    # numbers as doubles, so it would not read the same value.
    if not math.isfinite(float(token)):
        raise HarborError("JSON number out of range")
    return Decimal(token)


def _bounded_depth(doc: object) -> None:
    pending: list[tuple[object, int]] = [(doc, 1)]
    while pending:
        value, depth = pending.pop()
        if isinstance(value, dict):
            children: list[object] = list(cast("dict[str, object]", value).values())
        elif isinstance(value, list):
            children = list(cast("list[object]", value))
        else:
            continue
        if depth > MAX_DEPTH:
            raise HarborError("JSON nesting is too deep")
        pending.extend((child, depth + 1) for child in children)


def _parse(raw: bytes) -> object:
    try:
        doc: object = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_float=_finite,
            parse_constant=_constant,
        )
        _bounded_depth(doc)
        json.dumps(doc, ensure_ascii=False, default=str).encode("utf-8")
        return doc
    except HarborError:
        raise
    except UnicodeEncodeError as exc:
        raise HarborError("lone surrogate in JSON string") from exc
    except RecursionError as exc:
        raise HarborError("JSON nesting is too deep") from exc
    except (ValueError, InvalidOperation) as exc:
        raise HarborError("input is not valid UTF-8 JSON") from exc


def _load(raw: bytes, shown: str) -> object:
    """Parse one file; every refusal names the file."""
    try:
        return _parse(raw)
    except HarborError as exc:
        raise HarborError(f"{shown}: {exc}") from exc.__cause__


def _read_file(path: Path, shown: str) -> bytes:
    try:
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            raise HarborError(f"{shown} is a symbolic link")
        if not stat.S_ISREG(info.st_mode):
            raise HarborError(f"{shown} is not a regular file")
        if info.st_size > MAX_FILE_BYTES:
            raise HarborError(f"{shown} is larger than {MAX_FILE_BYTES} bytes")
        with path.open("rb") as stream:
            raw = stream.read(MAX_FILE_BYTES + 1)
    except OSError as exc:
        raise HarborError(f"cannot read {shown}") from exc
    if len(raw) > MAX_FILE_BYTES:
        raise HarborError(f"{shown} is larger than {MAX_FILE_BYTES} bytes")
    if not raw.strip():
        raise HarborError(f"{shown} is empty")
    return raw


def _text(obj: dict[str, Any], key: str, shown: str) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value:
        raise HarborError(f"{shown}: {key} must be a non-empty string")
    return value


def _optional_object(obj: dict[str, Any], key: str, shown: str) -> dict[str, Any] | None:
    value = obj.get(key)
    if value is not None and not isinstance(value, dict):
        raise HarborError(f"{shown}: {key} must be an object or null")
    return cast("dict[str, Any] | None", value)


def _name(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _json_text(value: object) -> str:
    """A parsed JSON value as JSON text; parsed floats are Decimals, also inside a container."""
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(_json_text(item) for item in cast("list[object]", value)) + "]"
    if isinstance(value, dict):
        items = cast("dict[str, object]", value).items()
        return (
            "{"
            + ", ".join(
                f"{json.dumps(key, ensure_ascii=False)}: {_json_text(item)}" for key, item in items
            )
            + "}"
        )
    return json.dumps(value, ensure_ascii=False)


def _value(value: object) -> str:
    text = _json_text(value)
    return text if len(text) <= 40 else text[:37] + "..."


def _started(value: object, shown: str) -> Fraction | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise HarborError(f"{shown}: started_at must be a date-time string or null")
    try:
        return parsed_timestamp(value)
    except ValueError:
        pass
    # Older harbor wrote naive local times. Order only needs to be deterministic, so a naive
    # time is read as if it were UTC.
    try:
        return parsed_timestamp(value + "Z")
    except ValueError as exc:
        raise HarborError(f"{shown}: started_at must be an ISO date-time") from exc


def _exception(value: object, where: str) -> tuple[str, bool] | None:
    """An exception's type and whether harbor keeps the reward after it."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise HarborError(f"{where} must be an object or null")
    info = cast("dict[str, Any]", value)
    name = _text(info, "exception_type", where)
    valid = name not in INVALID_REWARD_EXCEPTIONS
    # harbor lets a run override the policy of one exception type; the override is stored with
    # the exception and decides as it does in harbor.
    override = _optional_object(info, "policy_override", where)
    if override is not None and override.get("has_valid_reward") is not None:
        chosen = override["has_valid_reward"]
        if type(chosen) is not bool:
            raise HarborError(f"{where}: policy_override.has_valid_reward must be a boolean")
        valid = chosen
    return name, valid


def _recorded_exceptions(doc: dict[str, Any], shown: str) -> list[tuple[str, bool]]:
    """harbor's ``TrialResult.recorded_exceptions``: the trial's, then each step's in order."""
    found = [_exception(doc.get("exception_info"), f"{shown}: exception_info")]
    steps = doc.get("step_results")
    if steps is not None and not isinstance(steps, list):
        raise HarborError(f"{shown}: step_results must be a list or null")
    for index, step in enumerate(cast("list[object]", steps or [])):
        if not isinstance(step, dict):
            raise HarborError(f"{shown}: step_results[{index}] must be an object")
        step = cast("dict[str, Any]", step)
        found.append(
            _exception(step.get("exception_info"), f"{shown}: step_results[{index}].exception_info")
        )
    return [item for item in found if item is not None]


def _outcome(
    doc: dict[str, Any], shown: str, exceptions: list[tuple[str, bool]]
) -> tuple[OutcomeValue, bool, Fraction | None]:
    valid = doc.get("reward_valid")
    if valid is not None and type(valid) is not bool:
        raise HarborError(f"{shown}: reward_valid must be a boolean")
    verifier = _optional_object(doc, "verifier_result", shown)
    rewards = None if verifier is None else _optional_object(verifier, "rewards", shown)
    if valid is False:
        return "error", False, None
    # Without a stored reward_valid, compute it as harbor does on load: a reward is valid only
    # if every recorded exception leaves a valid reward.
    if valid is None and not all(ok for _, ok in exceptions):
        return "error", False, None
    if not rewards:
        if valid is True:
            raise HarborError(f"{shown}: reward_valid is true but there is no reward")
        return "error", False, None
    if list(rewards) != ["reward"]:
        keys = ", ".join(json.dumps(k, ensure_ascii=False) for k in sorted(rewards))
        raise HarborError(
            f"{shown}: verifier_result.rewards must hold the single key reward; it holds {keys}"
        )
    reward = rewards["reward"]
    if isinstance(reward, bool) or not isinstance(reward, int | Decimal):
        raise HarborError(f"{shown}: verifier_result.rewards.reward must be a number")
    if not 0 <= reward <= 1:
        raise HarborError(f"{shown}: reward {reward} is outside 0 to 1, which harbor/1 reads")
    if reward == 1:
        return "pass", False, Fraction(1)
    return "fail", reward != 0, Fraction(reward)


def _trial(raw: bytes, path: str) -> Trial:
    shown = path or RESULT
    doc = _load(raw, shown)
    if not isinstance(doc, dict):
        raise HarborError(f"{shown} is not a harbor trial result")
    doc = cast("dict[str, Any]", doc)
    if "task_name" not in doc or "trial_name" not in doc:
        raise HarborError(f"{shown} is not a harbor trial result (no task_name or trial_name)")
    if "schema_version" in doc:
        version = doc["schema_version"]
        if type(version) is not int or version != SCHEMA_VERSION:
            raise HarborError(
                f"{shown}: harbor result schema_version {_value(version)} is not supported; "
                f"harbor/1 reads schema_version {SCHEMA_VERSION}"
            )
    config = _optional_object(doc, "config", shown) or {}
    exceptions = _recorded_exceptions(doc, shown)
    agent = _optional_object(doc, "agent_info", shown) or {}
    model_info = agent.get("model_info")
    model = _name(model_info.get("name")) if isinstance(model_info, dict) else None
    if model is None:
        # Many harbor agents record no model_info; the model the run asked for is in the config.
        agent_config = _optional_object(config, "agent", f"{shown}: config") or {}
        model = _name(agent_config.get("model_name"))
    source = doc.get("source")
    if source is None:
        task_config = _optional_object(config, "task", f"{shown}: config") or {}
        source = task_config.get("source")
    if source is not None and not isinstance(source, str):
        raise HarborError(f"{shown}: source must be a string or null")
    job_id = config.get("job_id")
    if job_id is not None and not isinstance(job_id, str):
        raise HarborError(f"{shown}: config.job_id must be a string")
    task_name = _text(doc, "task_name", shown)
    task_id = task_name.rsplit("/", 1)[-1]
    if not task_id:
        raise HarborError(
            f"{shown}: task_name {_value(task_name)} ends in /, so it gives no task id"
        )
    outcome, partial, reward = _outcome(doc, shown, exceptions)
    invalid = [name for name, ok in exceptions if not ok]
    if outcome == "error" and invalid:
        exception_type: str | None = invalid[0]
    else:
        exception_type = exceptions[0][0] if exceptions else None
    return Trial(
        path=path,
        id=_text(doc, "id", shown),
        source=source,
        task_name=task_name,
        task_id=task_id,
        trial_name=_text(doc, "trial_name", shown),
        job_id=job_id,
        started=_started(doc.get("started_at"), shown),
        outcome=outcome,
        exception_type=exception_type,
        partial=partial,
        agent=_name(agent.get("name")),
        model=model,
        task_checksum=_name(doc.get("task_checksum")),
        has_agent_timeout=any(kind == "AgentTimeoutError" for kind, _ in exceptions),
        reward=reward,
    )


def _holds_trials(folder: Path) -> bool:
    try:
        return any((child / RESULT).is_file() for child in folder.iterdir() if child.is_dir())
    except OSError:
        return False


def _markers(folder: Path, names: tuple[str, ...]) -> list[str]:
    return [name for name in names if os.path.lexists(folder / name)]


def _is_trial_result(raw: bytes, shown: str) -> bool:
    doc = _load(raw, shown)
    return isinstance(doc, dict) and "task_name" in doc and "trial_name" in doc


def _job_files(source: Path, unfinished: list[str] | None) -> list[tuple[str, bytes]]:
    try:
        names = sorted(os.listdir(source))
    except OSError as exc:
        raise HarborError("cannot list the source folder") from exc
    files: list[tuple[str, bytes]] = []
    incomplete: list[str] = []
    jobs: list[str] = []
    for name in names:
        try:
            name.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise HarborError("a name in the source folder is not valid UTF-8") from exc
        if name.startswith("."):
            # harbor's own folders (.harbor-upload from harbor upload) and hidden folders are not
            # trials; harbor names trials <task>__<id>.
            continue
        entry = source / name
        try:
            info = entry.lstat()
        except OSError as exc:
            raise HarborError(f"cannot read {name}") from exc
        if stat.S_ISLNK(info.st_mode):
            if entry.is_dir():
                raise HarborError(f"{name} is a symbolic link to a folder; copy the trial instead")
            continue
        if not stat.S_ISDIR(info.st_mode):
            continue
        result = entry / RESULT
        shown = f"{name}/{RESULT}"
        # trial.log, agent/ or verifier/ make it a trial folder before any nested result.json
        # does: harbor's LangGraph agent writes its own <trial>/agent/result.json.
        trial_only = bool(_markers(entry, _TRIAL_ONLY_MARKERS))
        if not os.path.lexists(result):
            if not trial_only and _holds_trials(entry):
                jobs.append(name)
            elif trial_only or _markers(entry, TRIAL_MARKERS):
                incomplete.append(name)
            continue
        raw = _read_file(result, shown)
        if not _is_trial_result(raw, shown):
            if not trial_only and _holds_trials(entry):
                jobs.append(name)
                continue
            raise HarborError(f"{shown} is not a harbor trial result (no task_name or trial_name)")
        files.append((shown, raw))
        if len(files) > MAX_TRIALS:
            raise HarborError(f"the folder holds more than {MAX_TRIALS} trials")
    if jobs:
        raise HarborError(
            f"the folder holds {len(jobs)} harbor job folders ({_listed(jobs)}); convert each "
            "job folder on its own and pass the outputs to arci verdict"
        )
    if incomplete and unfinished is not None:
        unfinished.extend(_planned_task(source / name, name) for name in incomplete)
    elif incomplete:
        # Not "resume it with harbor": harbor's resume deletes trial folders without a
        # result.json and runs those trials again, which is a rerun of them.
        raise HarborError(
            f"{len(incomplete)} trial folders have no {RESULT} ({_listed(incomplete)}): the job "
            "is unfinished or was interrupted. Rerun the job, or remove those trial folders"
        )
    if not files:
        raise HarborError(_NO_TRIALS)
    return files


def _planned_task(folder: Path, name: str) -> str:
    """The task of a trial that wrote no result: harbor stores the trial's config at its start."""
    shown = f"{name}/config.json"
    if not os.path.lexists(folder / "config.json"):
        raise HarborError(f"{name} has neither {RESULT} nor config.json, so its task is unknown")
    doc = _load(_read_file(folder / "config.json", shown), shown)
    task = cast("dict[str, Any]", doc).get("task") if isinstance(doc, dict) else None
    if isinstance(task, dict):
        found = cast("dict[str, Any]", task)
        named = _name(found.get("name")) or _name(found.get("path"))
        last = re.split(r"[/\\]", named.rstrip("/\\"))[-1] if named else ""
        if last:
            return last
    raise HarborError(f"{shown} does not name the task")


def _attempts(source: Path) -> int | None:
    """How many attempts per task the job was started with, if its config.json says so."""
    path = source / "config.json"
    if not os.path.lexists(path):
        return None
    try:
        doc = _load(_read_file(path, "config.json"), "config.json")
    except HarborError:
        return None
    if not isinstance(doc, dict):
        return None
    config = cast("dict[str, Any]", doc)
    # harbor renamed n_attempts to n_samples and reads both.
    value = config.get("n_samples", config.get("n_attempts"))
    return value if type(value) is int and value > 0 else None


def _lock_version(source: Path) -> str | None:
    """The harbor version the job's lock.json records, if it records one."""
    path = source / LOCK
    if not os.path.lexists(path):
        return None
    try:
        doc = _load(_read_file(path, LOCK), LOCK)
    except HarborError:
        # lock.json only names the version; an unreadable one leaves it unknown.
        return None
    if not isinstance(doc, dict):
        return None
    info = cast("dict[str, Any]", doc).get("harbor")
    if not isinstance(info, dict):
        return None
    return _name(cast("dict[str, Any]", info).get("version"))


def _rows(trials: list[Trial]) -> tuple[tuple[ExportRow, ...], tuple[int, ...]]:
    tasks: defaultdict[str, set[tuple[str, str]]] = defaultdict(set)
    for t in trials:
        tasks[t.task_id].add((t.source or "", t.task_name))
    clashes = sorted(task for task, named in tasks.items() if len(named) > 1)
    if clashes:
        task = clashes[0]
        named = [
            f"{json.dumps(name, ensure_ascii=False)} (source "
            f"{json.dumps(source, ensure_ascii=False) if source else 'none'})"
            for source, name in sorted(tasks[task])
        ]
        more = f" ({len(clashes) - 1} more task ids clash)" if len(clashes) > 1 else ""
        raise HarborError(
            f"different tasks would get the same task id {json.dumps(task, ensure_ascii=False)}: "
            f"{_listed(named, quote=False)}{more}. The task id is the last part of task_name, so "
            "these cannot be told apart; run each dataset as its own job"
        )
    groups: defaultdict[str, list[Trial]] = defaultdict(list)
    for t in trials:
        groups[t.task_id].append(t)
    k = max(len(group) for group in groups.values())
    rows: list[ExportRow] = []
    for task in sorted(groups):
        ordered = sorted(
            groups[task],
            key=lambda t: (t.started is None, t.started or 0, t.trial_name, t.id),
        )
        for index, t in enumerate(ordered, 1):
            rows.append(ExportRow(task, t.outcome, index if k > 1 else None))
    counts = tuple(len(groups[task]) for task in sorted(groups))
    return tuple(rows), counts


def _source_files(
    source: Path, unfinished: list[str] | None
) -> tuple[str, list[tuple[str, bytes]]]:
    """The kind of folder and its trial files: a trial folder's own result.json, or a job's."""
    top = source / RESULT
    marked = _markers(source, _TRIAL_ONLY_MARKERS)
    problem: HarborError | None = None
    if os.path.lexists(top):
        # A job folder's own result.json is a summary that differs between harbor versions; it
        # only tells a trial folder from a job folder and is never converted.
        try:
            raw = _read_file(top, RESULT)
            if _is_trial_result(raw, RESULT):
                return "trial", [(RESULT, raw)]
            if marked:
                raise HarborError(
                    f"{RESULT} is not a harbor trial result (no task_name or trial_name)"
                )
        except HarborError as exc:
            if marked:
                # A trial folder (agent/, verifier/, trial.log): its own file is the problem.
                raise
            problem = exc
    elif marked:
        raise HarborError(
            f"the folder is a harbor trial folder ({_listed(marked)}) with no {RESULT}: the "
            "trial is unfinished or was interrupted"
        )
    try:
        return "job", _job_files(source, unfinished)
    except HarborError as exc:
        if problem is not None and str(exc) == _NO_TRIALS:
            raise problem from None
        raise


def read(source: Path, *, unfinished: bool = False) -> HarborResult:
    """Read a job folder, a single trial folder, or a single trial result.json.

    ``unfinished`` also accepts trial folders without a result.json and reports their tasks. It is
    for ``arci compare``, which counts them as missing.
    """
    lost: list[str] | None = [] if unfinished else None
    attempts: int | None = None
    try:
        is_dir = source.is_dir()
    except OSError as exc:
        raise HarborError("cannot read the source") from exc
    tool_version: str | None = None
    if not is_dir:
        # The source the user names may be a link; entries inside a job folder may not.
        raw = _read_file(source.resolve(), "the source file")
        # Refusals name the file as the user named it, whatever it is called.
        files = [(source.name or RESULT, raw)]
        digest = hash_bytes(raw)
        kind = "trial"
    else:
        kind, files = _source_files(source, lost)
        if kind == "job":
            tool_version = _lock_version(source)
            attempts = _attempts(source)
        manifest = sorted([path, hash_bytes(data)] for path, data in files)
        digest = hash_bytes(canonical_json(manifest))
    trials = [_trial(data, path) for path, data in files]
    seen: dict[str, str] = {}
    for t in trials:
        if t.id in seen:
            raise HarborError(
                f"the same trial appears twice: id {t.id} in {seen[t.id] or RESULT} "
                f"and {t.path or RESULT}"
            )
        seen[t.id] = t.path
    job_ids = sorted({t.job_id or "none" for t in trials})
    if len(job_ids) > 1:
        raise HarborError(
            f"the folder mixes trials from {len(job_ids)} harbor jobs (config.job_id "
            f"{_listed(job_ids)}); convert each job folder on its own"
        )
    rows, counts = _rows(trials)
    name = trials[0].trial_name if kind == "trial" else source.resolve().name or str(source)
    return HarborResult(
        rows=rows,
        tool_version=tool_version,
        source_sha256=digest,
        kind=kind,
        name=name,
        trials=tuple(trials),
        trial_counts=counts,
        unfinished=tuple(sorted(lost or ())),
        attempts=attempts,
    )
