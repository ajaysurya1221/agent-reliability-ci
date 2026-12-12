"""Keep the model-server state recipe, the example probe and the changelog entry in sync."""

from __future__ import annotations

import re
import shlex
from pathlib import Path
from urllib.parse import unquote, urlsplit

from tests.unit.docs.test_v3_docs import FENCE, shell_blocks

ROOT = Path(__file__).resolve().parents[3]
RECIPE = ROOT / "docs/recipes/check-change.md"
EXAMPLE = ROOT / "examples/model_server_state"
HEADING = "## Record the model server's state next to each round"
ANCHOR = "#record-the-model-servers-state-next-to-each-round"


def section(text: str, heading: str) -> str:
    # Pasted planner output has Markdown headings too, inside a text fence.
    prose = FENCE.sub(lambda m: " " * len(m[0]), text)
    start = prose.index(f"\n{heading}\n") + 1
    end = prose.find("\n## ", start)
    return text[start : end if end >= 0 else len(text)]


def options(command: str) -> dict[str, str]:
    """The ``--name value`` pairs of an ``arci check-change`` command; a bare flag gets ""."""
    words = shlex.split(command)
    assert words[:2] == ["arci", "check-change"]
    found: dict[str, str] = {}
    rest = words[2:]
    while rest:
        name, *rest = rest
        assert name.startswith("--"), name
        found[name] = rest.pop(0) if rest and not rest[0].startswith("--") else ""
    return found


def test_the_section_follows_commands_results_and_errors() -> None:
    headings = re.findall(r"^## .+$", FENCE.sub("", RECIPE.read_text("utf-8")), re.M)
    index = headings.index(HEADING)
    assert headings[index - 1 : index + 2] == [
        "## Commands, results and errors",
        HEADING,
        "## Using promptfoo",
    ]


def test_the_recipe_wraps_the_pytest_example() -> None:
    recipe = RECIPE.read_text("utf-8")
    (command,) = shell_blocks(section(recipe, HEADING))
    plain = next(
        block
        for block in shell_blocks(section(recipe, "## A pytest example"))
        if block.startswith("arci check-change")
    )
    wrapped, original = options(command), options(plain)
    sides = ("--baseline", "--candidate")
    assert {k: v for k, v in wrapped.items() if k not in sides} == {
        **{k: v for k, v in original.items() if k not in sides},
        "--provenance": "",
    }
    for side in sides:
        probe, words = shlex.split(wrapped[side]), shlex.split(original[side])
        # The probe and its --, then the example's own command word for word.
        assert probe[:3] == ["python3", "ollama_state.py", "--"]
        assert probe[3:] == words and any("{out}" in word for word in words)
    # The example's README shows the same command.
    readme = (EXAMPLE / "README.md").read_text("utf-8")
    assert shell_blocks(readme) == [command]


def links(path: Path, text: str) -> list[str]:
    return re.findall(r"\]\(<?([^\s)>]+)>?\)", FENCE.sub("", text))


def resolve(path: Path, target: str) -> None:
    url = urlsplit(target)
    dest = (path.parent / unquote(url.path)) if url.path else path
    assert dest.exists(), (path, target)
    if url.fragment and dest.suffix == ".md":
        headings = re.findall(r"^#{1,6} (.+)$", FENCE.sub("", dest.read_text("utf-8")), re.M)
        anchors = {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in headings}
        assert url.fragment in anchors, (path, target)


def test_links_reach_the_probe_and_back() -> None:
    recipe = RECIPE.read_text("utf-8")
    found = links(RECIPE, section(recipe, HEADING))
    assert "../../examples/model_server_state/ollama_state.py" in found
    assert "../../examples/model_server_state/README.md" in found
    readme = EXAMPLE / "README.md"
    back = links(readme, readme.read_text("utf-8"))
    assert "../../docs/recipes/check-change.md" + ANCHOR in back
    for path, targets in ((RECIPE, found), (readme, back)):
        for target in targets:
            resolve(path, target)


def test_what_it_cannot_see_names_the_shared_server() -> None:
    text = " ".join(section(RECIPE.read_text("utf-8"), "## What it cannot see").split())
    assert (
        "A model server shared across launches can carry state from one launch to the next, "
        "such as a warm cache; ARCI cannot see it, its bound assumes the rounds are independent, "
        f"and [recording the server's state]({ANCHOR}) lets you check afterwards."
    ) in text


def test_the_section_says_what_the_line_is_and_is_not() -> None:
    text = " ".join(section(RECIPE.read_text("utf-8"), HEADING).split())
    for claim in (
        "The line is the first line of `discovery/baseline.stdout`, and of `baseline.stdout` "
        "and `candidate.stdout` in each `round-NNN/` folder.",
        "Ollama shows no cache contents, so these are stand-ins.",
        "If the probe cannot reach the server, the line says so and your command still runs.",
        "The line changes no verdict.",
        "`manifest.json` hashes these files as launch output.",
        "`arci change-report` never prints launch output.",
        "The Action uploads it only with `include-launch-output: 'true'`.",
    ):
        assert claim in text, claim


def test_readme_names_the_stand_ins_and_llama_server() -> None:
    text = " ".join((EXAMPLE / "README.md").read_text("utf-8").split())
    for phrase in (
        "Ollama shows no cache contents.",
        "A new runner `pid` means a fresh cache.",
        "only when you start `ollama serve` yourself with its log sent to a file you own",
        "The pattern may change between Ollama versions.",
        "`GET /slots`",
        "`GET /metrics`, when the server was started with `--metrics`",
        '`"cache_prompt": false`',
    ):
        assert phrase in text, phrase


def test_changelog_entry_is_docs_and_example_only() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    # The entry sits in the newest section, next to other entries of the same release.
    first = re.search(r"^## .+$", changelog, re.M)
    assert first is not None
    bullets = re.split(r"\n(?=- )", section(changelog, first[0]))
    found = [b for b in bullets if f"(docs/recipes/check-change.md{ANCHOR})" in b]
    assert len(found) == 1
    entry = " ".join(found[0].split())
    assert entry.startswith("- Docs and an example only.")
    assert "`examples/model_server_state/`" in entry
    assert "The line changes no verdict." in entry
    assert entry.endswith("No change to code, command, output or file format.")
    assert not re.search(r"\d", entry.replace(ANCHOR, ""))
