"""Record 0033: the pages about the interval rule after the Gate-2 study.

They no longer call the rule experimental. In its place they say what was checked and what
was not. They still carry the earlier results, misses included.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from arci.change_interval import build_rule, rule_line

ROOT = Path(__file__).resolve().parents[3]
GATE_2 = (
    "https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/"
    "plan/exec/v2/study/RESULT-gate-2.md"
)
RECORD = ROOT / "docs/design/0033-interval-rule-after-gate-2.md"
# Words that would claim more about live behaviour than one study on one day can carry.
TOO_STRONG = re.compile(r"\b(proven|validated|guaranteed|safe)\b", re.IGNORECASE)


def flat(text: str) -> str:
    return " ".join(text.split())


def section(path: str, heading: str) -> str:
    """The text from a `## ` heading to the next one outside a code block."""
    lines = (ROOT / path).read_text().splitlines()
    start = lines.index(heading)
    kept = [heading]
    fenced = False
    for line in lines[start + 1 :]:
        if line.startswith("```"):
            fenced = not fenced
        elif line.startswith("## ") and not fenced:
            break
        kept.append(line)
    return flat("\n".join(kept))


def readme() -> str:
    text = (ROOT / "README.md").read_text()
    start = text.index("\nOpt-in, and never the default:\n")
    return flat(text[start : text.index("\n## ", start)])


def changelog() -> str:
    text = (ROOT / "CHANGELOG.md").read_text()
    start = text.index("\n## Unreleased\n")
    return flat(text[start : text.index("\n## ", start + 1)])


def pages() -> dict[str, str]:
    return {
        "readme": readme(),
        "reference": section("docs/REFERENCE.md", "## The check-change interval rule"),
        "recipe": section("docs/recipes/check-change.md", "## Interval rule"),
        "contract": flat((ROOT / "docs/STATISTICS_INTERVAL.md").read_text()),
        "planner": section("docs/recipes/plan-change.md", "## Plan for the interval rule"),
        "record": flat(RECORD.read_text()),
    }


PAGES = pages()
EVIDENCE = ("readme", "reference", "recipe", "contract")


@pytest.mark.parametrize("name", ["readme", "reference", "recipe", "contract", "planner"])
def test_no_page_calls_the_rule_experimental(name: str) -> None:
    assert "experimental" not in PAGES[name].lower()
    assert "opt-in" in PAGES[name].lower()


def test_the_action_and_the_workflow_carry_no_label() -> None:
    description = yaml.safe_load((ROOT / "action.yml").read_text())["inputs"]["rule"]["description"]
    assert "xperimental" not in description and "opt-in" in description
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "xperimental" not in workflow
    # The workflow looks for the rule sentence in the report of a default interval rule.
    wanted = re.findall(r"grep -F '(Interval rule [^']+)'", workflow)
    assert len(wanted) == 1
    assert rule_line(build_rule("suite", [f"t{n}" for n in range(20)], 5)).startswith(wanted[0])


AVOIDED = '"proven", "validated", "safe" and "guaranteed"'


@pytest.mark.parametrize("name", sorted(PAGES))
def test_no_page_overclaims(name: str) -> None:
    page = PAGES[name]
    if name == "record":
        # The record names the words it avoids once, in quotation marks.
        assert page.count(AVOIDED) == 1
        page = page.replace(AVOIDED, "")
    assert TOO_STRONG.findall(page) == []


@pytest.mark.parametrize("name", EVIDENCE)
def test_each_page_says_what_was_checked_and_what_was_not(name: str) -> None:
    page = PAGES[name]
    assert GATE_2 in page
    # What was checked: the count on an unchanged agent against the bound.
    assert "0 of 400" in page and "2.5%" in page
    # What was not: anything beyond this collection.
    assert re.search(r"other models, (other )?suites or (other )?days", page)
    # The earlier miss stays on the page (record 0030).
    assert re.search(r"missed (the|its own|that) bar", page)


@pytest.mark.parametrize("name", ["reference", "recipe", "contract"])
def test_the_condition_of_the_proof_and_the_weak_reading_stay(name: str) -> None:
    page = PAGES[name]
    assert "tasks that vary independently within a round" in page
    assert "does not show much by itself" in page
    assert "four hosted models" in page and "32 of" in page and "about 16 hours" in page
    assert "two of the four models" in page
    assert re.search(r"[Nn]o(ne)? (registered check )?(flagged|raised a flag)", page)


def test_the_recipe_gives_the_sizing_numbers_of_gate_2() -> None:
    recipe = PAGES["recipe"]
    assert "### How large a suite, and why this rule" in recipe
    for figure in (
        "| Unchanged agent ends PASS | 84.5% and 78.5% | 100% and 100% (400 of 400 draws) |",
        "| Unchanged agent ends INCONCLUSIVE | 15.5% and 21.5% | 0% and 0% |",
        "| Planted 5-point loss ends BLOCK | 22.5% and 18.5% | 100% and 96.0% (392 of 400 draws) |",
        "| Planted 5-point loss ends INCONCLUSIVE | 77.5% and 81.5% | 0% and 4.0% |",
        "| Planted 10-point loss ends BLOCK | 100% and 99.5% | 100% and 100% |",
        "56.0% to 60.5%",
        "6.5% and 9.5%",
        "0 of 800 draws",
        "52.5% and 53.0%",
        "in at most 2.5% of draws",
        "400 of 400 planted 5-point losses and the interval rule 392",
    ):
        assert figure in recipe, figure
    # The limit is said plainly.
    assert "the interval rule is the more cautious of the two" in recipe
    assert "Planted losses are not real regressions." in recipe


def test_the_planner_page_sets_its_projection_beside_the_measurement() -> None:
    planner = PAGES["planner"]
    assert GATE_2 in planner
    assert "22.5% and 18.5%" in planner and "77.5% and 81.5%" in planner
    assert "check-change.md#how-large-a-suite-and-why-this-rule" in planner
    assert "not a guarantee" in planner
    # The study did not run this planner; its numbers are no check of the projection.
    assert "The study did not run this planner" in planner
    assert "does not show that forecasts are close" in planner
    assert "the same case" not in planner and "are close but" not in planner


def test_the_counts_say_that_the_campaigns_share_rounds() -> None:
    assert "0 of 400 five-round campaigns drawn from the same 32 rounds" in PAGES["readme"]
    assert "The bound is 2.5% on each side." in PAGES["readme"]
    assert "The campaigns reuse the same 32 rounds." in changelog()
    assert "The campaigns reuse the same 32 rounds." in PAGES["reference"]
    for name in ("recipe", "contract", "record"):
        assert re.search(r"[Dd]raws (reuse|share) (the same 32 )?rounds", PAGES[name]), name
    # The rule that blocks on a 2-point drop: the size is given with the share.
    assert "6.5% and 9.5% at 96 tasks and in none at 500" in changelog()


def test_no_page_says_that_every_small_suite_is_undecided() -> None:
    # At 96 tasks an unchanged agent passed in about 4 of 5 campaigns of five rounds.
    assert "Small suites mostly end INCONCLUSIVE" not in PAGES["readme"]
    assert "On small suites a 5-point loss mostly ends INCONCLUSIVE." in PAGES["readme"]
    recipe = PAGES["recipe"]
    assert "decide most of the time only on 500 tasks" not in recipe
    assert "expect INCONCLUSIVE most of the time for a 5-point loss" in recipe
    assert "it passed an unchanged agent in 84.5% and 78.5% of campaigns" in recipe
    assert "no study measured that" not in recipe


def test_the_recipe_explains_its_terms_and_both_wrong_verdicts_of_the_paired_test() -> None:
    recipe = PAGES["recipe"]
    assert "A **series** is" in recipe
    assert "wrong statement, on either side" not in recipe
    assert "claimed a larger loss than the true one and 0 of 400 a smaller one" in recipe
    assert "blocked a planted 2-point loss, which is a wrong verdict, in at most 2.5%" in recipe
    assert "it also passed a planted 5-point loss in 0.5% of draws" in recipe
    assert "The interval rule did neither." in recipe


@pytest.mark.parametrize("name", ["recipe", "contract", "record"])
def test_the_shift_limit_covers_both_sizes(name: str) -> None:
    page = PAGES[name]
    assert "not excluded in 1 of 8 series" in page
    assert "At 96 tasks the study could not exclude a shift of 1 point at all." in page


def test_the_record_names_wrong_statements_outside_the_five_round_draws() -> None:
    record = PAGES["record"]
    assert "With three and with ten rounds" in record
    assert "at most 4 of 200 in one provider and suite" in record
    assert "1 of 6 did so for a planted 10-point loss" in record
    # An old campaign's Markdown report shows the new sentence; only the JSON is the same.
    assert "keeps its digest and its report" not in record
    assert "Its JSON report is the same." in record
    assert "it shows the new sentence while the stored transcript keeps the old one" in record


def test_the_record_exists_and_is_linked() -> None:
    record = PAGES["record"]
    assert GATE_2 in record and "opt-in" in record
    assert "0030" in record and "0031" in record and "supersedes" in record
    assert "/home/" not in record and "@" not in record
    for name in ("reference", "recipe", "contract"):
        assert "0033-interval-rule-after-gate-2.md" in PAGES[name]
    unreleased = changelog()
    assert "docs/design/0033-interval-rule-after-gate-2.md" in unreleased
    assert GATE_2 in unreleased
    assert "xperimental and opt-in" not in unreleased
    assert "no longer called experimental" in unreleased
    assert "missed the bar" in unreleased
    assert TOO_STRONG.findall(unreleased.replace("not a guarantee", "")) == []


def test_the_earlier_records_are_left_as_they_were() -> None:
    for name in ("0030-interval-rule.md", "0031-interval-planner.md"):
        assert "**experimental and opt-in**" in flat((ROOT / "docs/design" / name).read_text())


def test_no_link_points_at_a_renamed_heading() -> None:
    old = ("#experimental-interval-rule", "#experimental-the-check-change-interval-rule")
    for path in [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted((ROOT / "docs").rglob("*.md"))]:
        text = path.read_text()
        for anchor in old:
            assert anchor not in text, (path, anchor)
    recipe = (ROOT / "docs/recipes/check-change.md").read_text()
    for heading in (
        "\n## Interval rule\n",
        "\n### What the evidence allows\n",
        "\n### How large a suite, and why this rule\n",
    ):
        assert heading in recipe
    assert "\n## The check-change interval rule\n" in (ROOT / "docs/REFERENCE.md").read_text()
