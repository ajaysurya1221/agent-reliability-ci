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


def test_repeat_budget_examples_match_the_planner(capsys: pytest.CaptureFixture[str]) -> None:
    recipe = (RECIPES / "plan-change.md").read_text("utf-8")
    section = recipe.split("## How many runs do I need?\n", 1)[1].split("\n## ", 1)[0]
    independent, paired = (shlex.split(cmd) for cmd in shell_blocks(section))
    assert independent[:3] == ["arci", "plan", "change"]
    assert paired == [*independent, "--agreement", ".98"]
    for args, label in ((independent, "Independent arms"), (paired, "98% agreement")):
        assert main(args[1:]) == 0
        output = capsys.readouterr().out
        assert "Refused cap 5: budget cannot establish PASS" in output
        row = next(line for line in output.splitlines() if line.startswith("| 9 |"))
        columns = [cell.strip() for cell in row.split("|")]
        assert columns[6] == "19" and columns[9] == "7"
        assert f"| {label} | {columns[2]} | {columns[4]} |" in section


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


def front_section(title: str) -> tuple[str, list[tuple[str, str]]]:
    """One `## ` section of the front page, and its fenced blocks as (kind, body)."""
    _, found = README.read_text("utf-8").split(f"\n## {title}\n")
    section = found.split("\n## ", 1)[0]
    return section, FENCE.findall(section)


def code_spans(section: str) -> list[str]:
    return re.findall(r"`([^`\n]+)`", FENCE.sub("", section))


def test_try_it_output_is_printed_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    section, blocks = front_section("Try it in one minute")
    # One block to copy, with no prompt sign, and one block of printed lines.
    assert [kind for kind, _ in blocks] == ["sh", "text"]
    install, command = blocks[0][1].splitlines()
    assert shlex.split(install) == ["pip", "install", "agent-reliability-ci"]
    assert command == "arci check-change --example"
    shown = blocks[1][1].splitlines()
    assert "VERDICT: BLOCK (exit 1)" in shown
    capsys.readouterr()
    example = shlex.split(command)[1:]
    assert main([*example, "--out-dir", str(tmp_path / "example")]) == 1
    printed = capsys.readouterr().out
    shown_in_order("\n".join(shown), printed)
    # Without installing: the same command through uvx.
    spans = code_spans(section)
    assert f"uvx --from agent-reliability-ci {command}" in spans
    # The sentence under the block repeats the counts the run printed.
    plan = re.search(r"^arci check-change plan: (\d+) tasks, ", printed, re.M)
    passed = re.search(
        r"^Old version passed (\d+) of (\d+) task runs\. New version passed (\d+) of \2\.$",
        printed,
        re.M,
    )
    assert plan is not None and passed is not None and passed[0] in shown
    told = re.search(
        r"set of (\d+) tasks\. The old version passed (\d+) and the new one (\d+)\.", section
    )
    assert told is not None, "the sentence that repeats the example's counts"
    assert told.groups() == (plan[1], passed[1], passed[3])


def test_own_agent_commands_match_the_recipe(capsys: pytest.CaptureFixture[str]) -> None:
    section, blocks = front_section("Use it on your own agent")
    # The small CSV for people without tests, the command, and the CI step.
    assert [kind for kind, _ in blocks] == ["text", "sh", "yaml"]
    columns, *rows = (line.strip().split(",") for line in blocks[0][1].splitlines())
    assert columns == ["task_id", "outcome"] and len(rows) >= 2
    assert len({task for task, _ in rows}) == len(rows)
    assert {outcome for _, outcome in rows} <= {"pass", "fail", "error"}
    (shell,) = shell_blocks(section)
    (compare,) = shell.splitlines()
    recipe = [
        shlex.split(cmd) for cmd in shell_blocks((RECIPES / "check-change.md").read_text("utf-8"))
    ]
    assert shlex.split(compare) in recipe
    assert "docs/recipes/check-change.md#a-pytest-example)" in section
    # The planner is spelled in full, as the recipe that shows it runs it: a bare
    # `arci plan change` stops with "scenario mode requires --tasks".
    spans = code_spans(section)
    (planner,) = [span for span in spans if span.startswith("arci plan ")]
    assert "--tasks" in shlex.split(planner)
    assert shlex.split(planner) in recipe
    # The CI example pins the documented release and passes the same inputs as the CLI.
    (step,) = yaml.safe_load(blocks[2][1])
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
    inputs = yaml.safe_load((ROOT / "action.yml").read_text("utf-8"))["inputs"]
    assert set(step["with"]) <= set(inputs)
    assert "allow-inconclusive: 'true'" in spans and "allow-inconclusive" in inputs
    assert "docs/recipes/check-change.md#forks-and-secrets)" in section
    # The fold-out: its cost figures are the planner's own, for the command it shows.
    capsys.readouterr()
    assert main(shlex.split(planner)[1:]) == 0
    header, _, row = (
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("|")
    )
    projected = dict(zip(header, row, strict=True))
    cost = re.search(r"at most (\d+) runs for (\d+) rounds", section)
    average = re.search(r"projects a PASS after about (\d+) runs on average", section)
    assert cost is not None and average is not None, "the planner figures in the fold-out"
    assert projected["Cap"] == options["--max-rounds"]
    assert cost.groups() == (projected["Max launches"], projected["Cap"])
    # The same figure stands above the fold-out, beside the command.
    most = re.search(r"With `--max-rounds (\d+)` the most it can run is (\d+) times", section)
    assert most is not None, "the cost sentence under the command"
    assert most.groups() == (projected["Cap"], projected["Max launches"])
    assert int(average[1]) == round(float(projected["Expected launches"]))
    assert float(projected["P(PASS)"]) > 0.99
    # Two checkouts: the wrapped command is the test command of the block above.
    # The whole template sits in double quotes, so the shell script reaches ARCI as one word.
    (wrapped,) = [span for span in spans if span.startswith("--baseline ")]
    flag, template = shlex.split(wrapped)
    assert flag == "--baseline"
    shell, option, script = shlex.split(template)
    assert [shell, option] == ["sh", "-c"]
    assert script.startswith("cd ") and "{out}" in script
    tests = shlex.split(script.split(" && ", 1)[1])
    assert shlex.split(options["--baseline"])[-len(tests) :] == tests


def test_check_judge_recipe_shows_the_printed_output(capsys: pytest.CaptureFixture[str]) -> None:
    # The front page links the recipe; the flaky-judge example and its output live there.
    assert "blob/main/docs/recipes/check-judge.md)" in README.read_text("utf-8")
    recipe = (RECIPES / "check-judge.md").read_text("utf-8")
    bundled = [
        line
        for block in shell_blocks(recipe)
        for line in block.splitlines()
        if "examples/judge_stability/" in line
    ]
    printed: dict[str, str] = {}
    for line, (folder, answer, code) in zip(
        bundled, (("steady", "PASS", 0), ("flaky", "BLOCK", 1)), strict=True
    ):
        # The page says to run these from the root of a clone, where the shell expands the glob.
        assert line.split("#", 1)[1].strip() == f"{answer}, exit {code}"
        program, subcommand, pattern = shlex.split(line, comments=True)
        assert [program, subcommand] == ["arci", "check-judge"]
        files = sorted(ROOT.glob(pattern))
        assert [path.relative_to(ROOT).as_posix() for path in files] == [
            f"examples/judge_stability/{folder}/run{n}.jsonl" for n in (1, 2, 3)
        ]
        capsys.readouterr()
        assert main([subcommand, *(str(path) for path in files)]) == code
        printed[folder] = capsys.readouterr().out
        assert printed[folder].startswith(f"arci check-judge: {answer}\n")
    # "For that set ARCI prints, in full": the whole output, not an excerpt.
    (shown,) = [
        body
        for kind, body in FENCE.findall(recipe)
        if kind == "text" and body.startswith("arci check-judge: ")
    ]
    assert shown == printed["flaky"]
    counts = re.search(r"^  (\d+) tasks x 3 judge runs: (\d+) unstable, ", shown, re.M)
    assert counts is not None
    assert f"In the flaky set, {counts[2]} of {counts[1]} tasks have one run" in recipe
    assert "\nIt exits 1. " in recipe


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
