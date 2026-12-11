"""Keep the change examples, linked files and illustrated verdict in sync."""

from __future__ import annotations

import re
import shlex
import xml.etree.ElementTree as ET
from pathlib import Path
from textwrap import dedent
from urllib.parse import unquote, urlsplit

import pytest
import yaml

from arci.cli import main

ROOT = Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
REFERENCE = ROOT / "docs/REFERENCE.md"
NEIGHBOURS = ROOT / "docs/NEIGHBOURS.md"
RECIPES = ROOT / "docs/recipes"
PLUGIN = RECIPES / "claude-plugin-eval.md"
PLANNER = (
    "arci plan change --tasks 6 --baseline-rate 0.95 --candidate-rate 0.95 "
    "--margin 1/10 --max-rounds 20,67 --target-verdict PASS --target-probability 4/5"
)
FENCE = re.compile(r"^ *```([\w-]*) *\n(.*?)^ *``` *$", re.MULTILINE | re.DOTALL)


@pytest.mark.parametrize("path", (README, REFERENCE, NEIGHBOURS, PLUGIN))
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
    for section in (REFERENCE.read_text("utf-8").split("\n## ", 1)[0], real_runs()):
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


@pytest.mark.parametrize("path", (README, REFERENCE, NEIGHBOURS, PLUGIN, ROOT / "CHANGELOG.md"))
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

    # The short front page opens with the wordmark. Its accessible name matches
    # both the visible lettering and the SVG title in either colour scheme.
    name = f"wordmark-{mode}.svg"
    wordmark = ET.parse(ROOT / "docs/assets" / name).getroot()
    assert wordmark.tag == "{http://www.w3.org/2000/svg}svg"
    assert [node.text for node in wordmark.findall(".//{*}text")] == ["arci"]
    assert wordmark.findtext("{*}title") == "arci"
    screen = README.read_text("utf-8").split("\n## ", 1)[0]
    assert f"/main/docs/assets/{name}" in screen
    assert f'alt="{wordmark.findtext("{*}title")}"' in screen


def shown_in_order(shown: str, printed: str) -> None:
    """Every shown output line except '...' is a printed line, in the printed order."""
    lines = iter(printed.splitlines())
    for line in shown.splitlines():
        if line != "...":
            assert any(candidate == line for candidate in lines), line


def quickstart_blocks() -> tuple[str, list[tuple[str, str]]]:
    quickstart = README.read_text("utf-8").split("\n## Quickstart\n")[1].split("\n## ", 1)[0]
    blocks = FENCE.findall(quickstart)
    assert [kind for kind, _ in blocks] == ["console", "sh", "sh", "text", "sh", "text", "yaml"]
    return quickstart, blocks


def test_quickstart_outputs_are_printed_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, blocks = quickstart_blocks()
    command, *shown = blocks[0][1].splitlines()
    assert command == "$ uvx --from agent-reliability-ci arci check-change --example"
    assert "VERDICT: BLOCK (exit 1)" in shown
    capsys.readouterr()
    assert main(["check-change", "--example", "--out-dir", str(tmp_path / "example")]) == 1
    shown_in_order("\n".join(shown), capsys.readouterr().out)
    # Question 3: the flaky judge labels, as the README spells the command.
    (judge,) = blocks[4][1].strip().splitlines()
    program, subcommand, *files = shlex.split(judge)
    assert [program, subcommand] == ["arci", "check-judge"]
    assert files == [f"examples/judge_stability/flaky/run{n}.jsonl" for n in (1, 2, 3)]
    assert main([subcommand, *(str(ROOT / name) for name in files)]) == 1
    printed = capsys.readouterr().out
    assert blocks[5][1].startswith("arci check-judge: BLOCK\n")
    shown_in_order(blocks[5][1], printed)


def test_quickstart_commands_match_the_recipe() -> None:
    quickstart, blocks = quickstart_blocks()
    shell, workflow = blocks[1], blocks[-1]
    assert "`uvx --from agent-reliability-ci arci demo`" in quickstart
    install, compare = shell[1].replace("\\\n", "").strip().splitlines()
    assert shlex.split(install) == ["pip", "install", "agent-reliability-ci"]
    recipe = shell_blocks((RECIPES / "check-change.md").read_text("utf-8"))
    # The planner is one sentence away, spelled in full as the recipe that shows it runs it:
    # a bare `arci plan change` stops with "scenario mode requires --tasks".
    (planner,) = [
        span for span in re.findall(r"`([^`\n]+)`", quickstart) if span.startswith("arci plan ")
    ]
    assert "--tasks" in shlex.split(planner)
    assert shlex.split(planner) in [shlex.split(cmd) for cmd in recipe]
    assert "docs/recipes/check-change.md#a-pytest-example)" in quickstart
    assert shlex.split(compare) in [shlex.split(cmd) for cmd in recipe]
    # The CI example pins the documented release and passes the same inputs as the CLI.
    (step,) = yaml.safe_load(workflow[1])
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    release = re.search(r"^## (v\d+\.\d+\.\d+) \(", changelog, re.M)
    assert release is not None
    assert step["uses"] == f"ajaysurya1221/agent-reliability-ci@{release[1]}"
    command, subcommand, *args = shlex.split(compare)
    assert [command, subcommand] == ["arci", "check-change"]
    options = dict(zip(args[::2], args[1::2], strict=True))
    assert step["with"] == {
        "mode": "check-change",
        **{key.removeprefix("--"): value for key, value in options.items()},
    }
    assert "upload-evidence" not in step["with"]
    assert "docs/recipes/check-change.md#forks-and-secrets)" in quickstart


def test_v36_release_record_link() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    section = changelog.split("## v3.6.0 (2026-12-03)\n", 1)[1].split("\n## ", 1)[0]
    record = "docs/design/0028-v3.6.0-release.md"
    assert f"]({record})" in section
    assert (ROOT / record).is_file()
    assert "](docs/recipes/check-attacks.md)" in section


def test_check_attacks_install_example_matches_the_fixtures() -> None:
    recipe = (ROOT / "docs/recipes/check-attacks.md").read_text("utf-8")
    section = recipe.split("## Try it after installing\n", 1)[1].split("\n## ", 1)[0]
    fixtures = ROOT / "tests/unit/attacks/fixtures"
    for name in ("rule.yaml", "round-1.csv", "round-2.csv"):
        written = section.split(f"cat > {name} <<'EOF'\n", 1)[1].split("EOF\n", 1)[0]
        assert written == (fixtures / name).read_text("utf-8"), name
    assert "arci check-attacks rule.yaml" in section


def test_v35_release_record_link() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    section = changelog.split("## v3.5.0 (2026-12-02)\n", 1)[1].split("\n## ", 1)[0]
    record = "docs/design/0027-v3.5.0-release.md"
    assert f"]({record})" in section
    assert (ROOT / record).is_file()


def test_v37_release_record_link() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    section = changelog.split("## v3.7.0 (2026-12-09)\n", 1)[1].split("\n## ", 1)[0]
    record = "docs/design/0029-v3.7.0-release.md"
    assert f"]({record})" in section
    assert (ROOT / record).is_file()
    for recipe in ("check-judge", "harbor"):
        assert f"](docs/recipes/{recipe}.md)" in section


def test_v38_release_record_link() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text("utf-8")
    section = changelog.split("## v3.8.0 (2026-12-11)\n", 1)[1].split("\n## ", 1)[0]
    record = "docs/design/0034-v3.8.0-release.md"
    assert f"]({record})" in section
    assert (ROOT / record).is_file()
    for recipe in ("check-change", "plan-change", "inspect"):
        assert f"](docs/recipes/{recipe}.md" in section
