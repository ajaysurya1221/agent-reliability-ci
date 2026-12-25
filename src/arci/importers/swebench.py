"""Read a SWE-bench run report: lists of instance ids, one attempt per instance.

The harness writes ``resolved_ids`` and ``unresolved_ids`` for the instances it graded. It lists
the rest by reason: ``empty_patch_ids`` (nothing to test, which the harness counts as not
resolved), ``error_ids`` (no report) and ``incomplete_ids`` (no prediction). Together they are the
planned instances. OpenHands writes the same lists, sometimes without a ``schema_version``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

from arci.importers import OutcomeValue, loads_json

READER = "swebench/2"
SCHEMA_VERSION = 2
_LISTS = (
    "submitted",
    "completed",
    "incomplete",
    "empty_patch",
    "resolved",
    "unresolved",
    "error",
)


class SwebenchError(ValueError):
    """A fixed reason for refusing a report."""


@dataclass(frozen=True)
class SwebenchReport:
    # None: the instance was submitted, but no list says what became of it.
    outcomes: tuple[tuple[str, OutcomeValue | None], ...]
    absent: tuple[str, ...]
    # The planned instances, when the lists add up to total_instances.
    planned: frozenset[str] | None
    total: int | None
    # Fails that the harness marks as possible trouble with its own setup.
    suspected: int


def _ids(doc: dict[str, Any], key: str) -> frozenset[str] | None:
    value = doc.get(f"{key}_ids")
    count = doc.get(f"{key}_instances")
    if count is not None and type(count) is not int:
        raise SwebenchError(f"{key}_instances must be a whole number")
    if value is None:
        if count and key not in ("submitted", "completed"):
            raise SwebenchError(f"the report counts {key}_instances and does not name them")
        return None
    if not isinstance(value, list):
        raise SwebenchError(f"{key}_ids must be a list")
    items = cast("list[object]", value)
    if not all(isinstance(item, str) and item for item in items):
        raise SwebenchError(f"{key}_ids must hold non-empty strings")
    ids = frozenset(cast("list[str]", items))
    if len(ids) != len(items):
        raise SwebenchError(f"{key}_ids names an instance twice")
    if count is not None and count != len(ids):
        raise SwebenchError(f"{key}_instances differs from the length of {key}_ids")
    return ids


def read(source: bytes) -> SwebenchReport:
    try:
        doc: object = loads_json(source.decode("utf-8-sig"))
    except RecursionError as exc:
        raise SwebenchError("JSON nesting is too deep") from exc
    except ValueError as exc:
        raise SwebenchError("input is not valid UTF-8 JSON") from exc
    if not isinstance(doc, dict):
        raise SwebenchError("a SWE-bench report must be a JSON object")
    report = cast("dict[str, Any]", doc)
    version = report.get("schema_version")
    if version is not None and (type(version) is not int or version != SCHEMA_VERSION):
        raise SwebenchError("only schema_version 2 is read")
    found = {key: _ids(report, key) for key in _LISTS}
    resolved, unresolved = found["resolved"], found["unresolved"]
    if resolved is None or unresolved is None:
        raise SwebenchError(
            "the report needs resolved_ids and unresolved_ids; totals are not enough"
        )
    empty, error = found["empty_patch"] or frozenset(), found["error"] or frozenset()
    absent = found["incomplete"] or frozenset()
    groups = (resolved, unresolved, empty, error, absent)
    named = frozenset[str]().union(*groups)
    if sum(map(len, groups)) != len(named):
        raise SwebenchError("an instance is in two lists that exclude each other")
    completed, submitted = found["completed"], found["submitted"]
    if completed is not None and completed != resolved | unresolved:
        raise SwebenchError("completed_ids differs from resolved_ids plus unresolved_ids")
    unknown = frozenset[str]()
    if submitted is not None:
        if submitted & absent or not (resolved | unresolved | empty | error) <= submitted:
            raise SwebenchError("submitted_ids contradicts the other lists")
        unknown = submitted - named
    # A count without its list must fit the lists that are there.
    for key, ids, names in (
        ("completed", completed, resolved | unresolved),
        ("submitted", submitted, resolved | unresolved | empty | error),
    ):
        if ids is None and report.get(f"{key}_instances") not in (None, len(names)):
            raise SwebenchError(f"{key}_instances differs from the instances named")
    total = report.get("total_instances")
    if total is not None and (type(total) is not int or total < len(named | unknown)):
        raise SwebenchError("total_instances is smaller than the instances named")
    outcomes: dict[str, OutcomeValue | None] = dict.fromkeys(resolved, "pass")
    outcomes.update(dict.fromkeys(unresolved | empty, "fail"))
    outcomes.update(dict.fromkeys(error, "error"))
    outcomes.update(dict.fromkeys(unknown, None))
    if not outcomes and not absent:
        raise SwebenchError("the report names no instance")
    # The harness marks some of these as its own trouble. They stay in the lists above.
    suspected = _ids(report, "infra_failure") or frozenset()
    if not suspected <= unresolved | error:
        raise SwebenchError("infra_failure_ids names an instance that did not fail")
    return SwebenchReport(
        outcomes=tuple(sorted(outcomes.items())),
        absent=tuple(sorted(absent)),
        planned=named | unknown if total == len(named | unknown) else None,
        total=total,
        suspected=len(suspected & unresolved),
    )
