"""Loads a random-cases rule file (record 0054)."""

from __future__ import annotations

from typing import Any, cast

import yaml

from arci.change_random_cases import (
    RULE_SCHEMA,
    InvalidRandomCasesRule,
    RandomCasesRule,
    invalid_rule_text,
)
from arci.outcomes import RuleLoader


def not_for_saved_results(path: str) -> str | None:
    """Why arci verdict and arci plan change take no rule file of this kind, or None for others."""
    try:
        with open(path, "rb") as file:
            raw = yaml.load(file.read().decode("utf-8-sig"), Loader=RuleLoader)
    except Exception:
        return None  # the loader of the other rules words the refusal
    if not isinstance(raw, dict) or cast(dict[str, Any], raw).get("schema_version") != RULE_SCHEMA:
        return None
    return (
        f"{RULE_SCHEMA} is the rule of `arci check-change --rule random-cases`, where ARCI draws "
        "the tasks itself. It cannot judge saved results. `arci change-report DIR` verifies such a "
        "campaign"
    )


def load_random_cases(data: bytes) -> RandomCasesRule | None:
    """The rule if this file declares arci-change/11, or None. Refuses a rule that is not valid."""
    declared = False
    try:
        raw = yaml.load(data.decode("utf-8-sig"), Loader=RuleLoader)
        declared = isinstance(raw, dict) and raw.get("schema_version") == RULE_SCHEMA
        if not declared:
            return None
        rule = RandomCasesRule.from_mapping(cast(dict[str, Any], raw))
        rule.check_plan()  # as for the other rules: check-change registers no other plan
        return rule
    except Exception as exc:
        if not declared:
            return None  # the other loader words the refusal
        reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        raise InvalidRandomCasesRule(invalid_rule_text(reason)) from None
