"""Keep the 3.0 change examples, linked files and illustrated verdict in sync."""

from __future__ import annotations

import re
import shlex
import xml.etree.ElementTree as ET
from pathlib import Path
from textwrap import dedent
from urllib.parse import unquote, urlsplit

import pytest

from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
NEIGHBOURS = ROOT / "docs/NEIGHBOURS.md"
RECIPES = ROOT / "docs/recipes"
PLUGIN = RECIPES / "claude-plugin-eval.md"
PLANNER = (
    "arci plan change --tasks 6 --baseline-rate 0.95 --candidate-rate 0.95 "
    "--margin 1/10 --max-rounds 20,67 --target-verdict PASS --target-probability 4/5"
)
FENCE = re.compile(r"^ *```([\w-]*) *\n(.*?)^ *``` *$", re.MULTILINE | re.DOTALL)


@pytest.mark.parametrize("path", (README, NEIGHBOURS, PLUGIN))
def test_relative_links(path: Path) -> None:
    prose = FENCE.sub("", path.read_text("utf-8"))
    targets = re.findall(r'\]\(<?([^\s)>]+)>?(?:\s+"[^"]*")?\)', prose)
    targets += re.findall(r"^\[[^\]]+\]:\s*<?([^\s>]+)", prose, re.MULTILINE)
    targets += re.findall(r'\b(?:src|srcset|href)="([^"]+)"', prose)
    for target in targets:
        url = urlsplit(target)
        if url.scheme or url.netloc:
            continue
        relative = unquote(url.path)
        dest = (path.parent / relative) if relative else path
        assert dest.exists(), (path.name, target)
        if url.fragment and dest.suffix == ".md":
            headings = re.findall(r"^#{1,6} (.+)$", FENCE.sub("", dest.read_text("utf-8")), re.M)
            anchors = {
                re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in headings
            }
            assert unquote(url.fragment) in anchors, (dest, target)


def real_runs() -> str:
    recipe = PLUGIN.read_text("utf-8")
    start = recipe.index("\n## Real runs\n") + len("\n## Real runs\n")
    # The pasted planner output also contains Markdown headings, inside a text fence.
    prose = FENCE.sub(lambda m: " " * len(m[0]), recipe[start:])
    end = re.search(r"^## ", prose, re.M)
    return recipe[start : start + end.start()] if end else recipe[start:]


def shell_blocks(text: str) -> list[str]:
    return [
        dedent(m[2]).replace("\\\n", "").strip()
        for m in FENCE.finditer(text)
        if m[1] in ("bash", "sh", "shell", "")
    ]


def test_commands_have_a_recipe() -> None:
    plugin = PLUGIN.read_text("utf-8").split("\n## Real runs\n", 1)[0]
    examples = shell_blocks(plugin) + shell_blocks((RECIPES / "logs.md").read_text("utf-8"))
    examples.append(PLANNER)
    # Match whole argument lists, including the quoted baseline and candidate templates.
    reference = [shlex.split(example) for example in examples]
    for section in (README.read_text("utf-8").split("\n## ", 1)[0], real_runs()):
        blocks = shell_blocks(section)
        assert blocks
        for cmd in blocks:
            assert shlex.split(cmd) in reference, cmd
        for span in re.findall(r"`([^`\n]+)`", FENCE.sub("", section)):
            if span in ("examples/plugin_eval/", "haiku"):
                continue
            if span == "arci plan change":  # Inline command name links to its recipe.
                assert any(args[:3] == shlex.split(span) for args in reference)
            else:
                assert shlex.split(span) in reference, span


def test_real_runs_show_actual_planner_output(capsys: pytest.CaptureFixture[str]) -> None:
    section = real_runs()
    assert [shlex.split(cmd) for cmd in shell_blocks(section)] == [shlex.split(PLANNER)]
    assert main(shlex.split(PLANNER)[1:]) == 0
    assert [m[2] for m in FENCE.finditer(section) if m[1] == "text"] == [capsys.readouterr().out]


@pytest.mark.parametrize("path", (README, NEIGHBOURS, PLUGIN, ROOT / "CHANGELOG.md"))
def test_bounded_claims(path: Path) -> None:
    text = " ".join(path.read_text("utf-8").casefold().split())
    for phrase in (
        "only tool",
        "first tool",
        "unique",
        "lacks statistics",
        "catches such changes",
        "catches harness",
    ):
        assert phrase not in text, (path, phrase)


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_change_banner(mode: str) -> None:
    name = f"change-{mode}.svg"
    svg = ET.parse(ROOT / "docs/assets" / name).getroot()
    assert svg.tag == "{http://www.w3.org/2000/svg}svg"
    labels = ["".join(node.itertext()) for node in svg.findall(".//{*}text")]
    assert {"PASS", "BLOCK", "INCONCLUSIVE"} <= set(labels)
    assert len(" ".join(labels).split()) <= 11
    screen = README.read_text("utf-8").split("\n## ", 1)[0]
    assert f"/main/docs/assets/{name}" in screen
    assert f'alt="{svg.findtext("{*}desc")}"' in screen
