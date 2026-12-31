"""Offline checks for the front page on GitHub and PyPI, and its full reference."""

from __future__ import annotations

import csv
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from plan.exec.scripts.first_screen_words import count_words, first_screen

ROOT = Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
REFERENCE = ROOT / "docs/REFERENCE.md"
ASSETS = ROOT / "docs/assets"
REPO = "/ajaysurya1221/agent-reliability-ci/"
CONTACT = "mailto:ajaysuryasenthilrajan@gmail.com"
COVERAGE = "https://arcievals.com/case-studies/evaluation-coverage/"
STUDY = "https://github.com" + REPO + "blob/main/docs/results/order-desk-study.md"
MAIN_PATHS = {"github.com": REPO + "blob/main/", "raw.githubusercontent.com": REPO + "main/"}


class PageHTML(HTMLParser):
    """Collect HTML URLs and keep the children of each picture together."""

    def __init__(self, prose: str) -> None:
        super().__init__()
        self.urls: list[str] = []
        self.pictures: list[list[tuple[str, dict[str, str]]]] = []
        self.in_picture = False
        self.feed(prose)
        self.close()
        assert not self.in_picture, "unclosed picture"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or "" for key, value in attrs}
        if tag == "picture":
            assert not self.in_picture, "nested picture"
            self.pictures.append([])
            self.in_picture = True
        elif self.in_picture:
            self.pictures[-1].append((tag, attributes))
        for key in ("href", "src"):
            if key in attributes:
                self.urls.append(attributes[key])
        if "srcset" in attributes:
            for candidate in attributes["srcset"].split(","):
                words = candidate.split()
                assert words, "empty srcset candidate"
                self.urls.append(words[0])

    def handle_endtag(self, tag: str) -> None:
        if tag == "picture":
            assert self.in_picture, "unexpected closing picture"
            self.in_picture = False


def prose_of(path: Path) -> str:
    return re.sub(
        r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$",
        "",
        path.read_text("utf-8"),
        flags=re.M | re.S,
    )


def urls(prose: str) -> list[str]:
    # Starting at ]( finds both destinations in a linked image, including badges.
    links = re.findall(r"""\]\(\s*(?:<([^>]*)>|([^\s)]*))""", prose)
    definitions = re.findall(r"^ {0,3}\[[^\]]+\]:\s*(?:<([^>]+)>|(\S+))", prose, re.M)
    autolinks = re.findall(r"<([a-zA-Z][\w+.-]*:[^\s<>]+)>", prose)
    # GitHub also turns bare HTTP(S) addresses in prose into links.
    plain = re.sub(r"<[^>]+>|\]\([^)]*\)|`[^`\n]*`", " ", prose)
    autolinks.extend(
        match.rstrip(".,;:!?)") for match in re.findall(r"https?://[^\s<>\]]+", plain, re.I)
    )
    return [angle or bare for angle, bare in links + definitions] + autolinks + PageHTML(prose).urls


def main_target(url: str) -> Path | None:
    parsed = urlsplit(url)
    prefix = MAIN_PATHS.get(parsed.netloc)
    if prefix is None or not parsed.path.startswith(prefix):
        return None
    return (ROOT / unquote(parsed.path.removeprefix(prefix))).resolve()


def check_destination(path: Path, url: str) -> None:
    assert path.is_relative_to(ROOT) and path.exists(), url
    fragment = unquote(urlsplit(url).fragment)
    if fragment:
        assert path.is_file(), url
        anchors: set[str] = set()
        for title in re.findall(r"^ {0,3}#{1,6}\s+([^\n]+)", prose_of(path), flags=re.M):
            title = re.sub(r"\s+#+\s*$", "", title.strip())
            base = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            slug = base
            index = 0
            while slug in anchors:
                index += 1
                slug = f"{base}-{index}"
            anchors.add(slug)
        assert fragment in anchors, (url, path)


def test_front_page_links_and_images() -> None:
    for url in urls(prose_of(README)):
        if url.startswith("#"):
            assert len(url) > 1
            check_destination(README, url)
        elif url == CONTACT:
            assert url in urls(first_screen(prose_of(README)))
        else:
            assert url.startswith("https://") and urlsplit(url).hostname, url
            target = main_target(url)
            if target is not None:
                check_destination(target, url)


def test_no_page_waits_for_a_number() -> None:
    """A text is written before its measurement is done. The gaps must not reach a reader."""
    pages = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"), *ROOT.glob("bench/**/*.md")]
    assert len(pages) > 100
    assert [str(page) for page in pages if "{{NUMBER" in page.read_text(encoding="utf-8")] == []


def test_reference_relative_links() -> None:
    for url in urls(prose_of(REFERENCE)):
        parsed = urlsplit(url)
        if not parsed.scheme and not parsed.netloc:
            assert url
            target = REFERENCE.parent / unquote(parsed.path) if parsed.path else REFERENCE
            check_destination(target.resolve(), url)


def test_first_screen_fits_200_words() -> None:
    screen = first_screen(README.read_text("utf-8"))
    assert count_words(screen) <= 200
    assert "Know if your AI agent got worse before you ship it" in screen
    assert "both versions on the same tasks" in screen
    assert "ship, stop or can\u2019t tell yet" in screen
    assert {
        CONTACT,
        "https://www.linkedin.com/in/ajay-surya-senthilrajan/",
        "https://arcievals.com/compare/",
        STUDY,
        "https://raw.githubusercontent.com" + REPO + "main/docs/assets/front-light.svg",
    } <= set(urls(screen))


def test_the_picture_says_what_the_saved_runs_say() -> None:
    folder = ROOT / "examples/outcomes/order-desk"
    passed: list[int] = []
    for run, checks in (("run-1", 96), ("run-2", 480)):
        for name in ("baseline.csv", "candidate.csv"):
            with (folder / run / name).open(encoding="utf-8", newline="") as f:
                outcomes = [row["outcome"] for row in csv.DictReader(f)]
            assert len(outcomes) == checks
            passed.append(outcomes.count("pass"))
    assert passed == [96, 70, 480, 428]
    front = README.read_text("utf-8")
    (alt,) = re.findall(r'front-light\.svg" alt="([^"]+)"', front)
    assert f"passed all {passed[0]} task runs" in alt and f"passed {passed[1]}" in alt
    assert "ARCI says stop" in alt
    assert f"passed all {passed[0]} checks and the 4B model {passed[1]}" in front
    assert f"passed {passed[3]} of {passed[2]} checks and the 12B model all {passed[2]}" in front
    assert "made-up orders" in front and "the answer was INCONCLUSIVE" in front
    # The lettering in the picture is outlines, so its title carries the same numbers.
    for mode in ("light", "dark"):
        picture = (ASSETS / f"front-{mode}.svg").read_text("utf-8")
        (title,) = re.findall(r"<title[^>]*>([^<]+)</title>", picture)
        assert f"{passed[0]} of {passed[0]}, the new one {passed[1]} of {passed[0]}" in title
        assert not re.search(r"<script|href=|url\((?!#)", picture), "It asks for nothing"


def test_first_command_and_routes() -> None:
    text = README.read_text("utf-8")
    before, example = text.split("```", 1)
    assert count_words(before) <= 80
    assert "deliberately" in before and "**BLOCK (exit 1)**" in before
    assert example.startswith("sh\npip install agent-reliability-ci\narci check-change --example\n")
    intro = example.split("\n## Three possible answers\n", 1)[0]
    assert "Before testing, choose the largest drop in average pass rate" in intro
    assert "both versions on the same tasks in fresh paired rounds" in intro
    assert "**PASS**, **BLOCK** or **INCONCLUSIVE**" in intro
    assert "suite can PASS even with a smaller regression or a broken task" in intro
    assert {
        "https://arcievals.com/compare/",
        "https://arcievals.com/guides/compare-deepeval-results/",
        "#check-every-pull-request",
    } <= set(urls(intro))
    recipes = "https://github.com" + REPO + "blob/main/docs/recipes/"
    assert {
        recipes + target
        for target in (
            "verdict.md#inspect-ai",
            "verdict.md#pytest-junit-xml",
            "promptfoo.md",
            "audit.md#compare-two-recorded-evaluations",
            "plan-change.md#how-many-runs-do-i-need",
        )
    } <= set(urls(intro))


def test_coverage_example_keeps_its_denominators_and_limitations() -> None:
    saved = prose_of(README).split("## Compare saved results\n", 1)[1].split("\n### ", 1)[0]
    assert "371 of 500 issues" in saved and "408 in" in saved
    assert "452 issues had submissions in both runs" in saved
    assert "Each run resolved 371" in saved and "gained 18 and lost 18" in saved
    assert "48 had no April submission" in saved and "resolved 37 of them" in saved
    assert "dates and agent versions differed" in saved
    assert "cannot isolate a cause or support a release verdict" in saved
    prefix = "https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/"
    assert {
        COVERAGE + "coverage.csv",
        prefix + "24583721908/output.report.json",
        prefix + "26818006424/output.report.json",
    } <= set(urls(saved))

    with (ROOT / "compare/fixture/coverage.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len({row["task_id"] for row in rows}) == len(rows) == 500
    assert Counter((row["april"], row["june"]) for row in rows) == {
        ("resolved", "resolved"): 353,
        ("unresolved", "unresolved"): 63,
        ("resolved", "unresolved"): 18,
        ("unresolved", "resolved"): 18,
        ("unsubmitted", "resolved"): 37,
        ("unsubmitted", "unresolved"): 11,
    }


def test_saved_results_and_fresh_checks_have_distinct_routes() -> None:
    prose = prose_of(README)
    saved = prose.split("## Compare saved results\n", 1)[1].split("\n## ", 1)[0]
    assert "Open your results" in saved
    assert "reads your files locally: JSONL, CSV, SWE-bench, skill-creator" in saved
    assert "after either run, the verdict is **descriptive** and carries no error bound" in saved
    routes = prose.split("## Works with what you have\n", 1)[1].split("\n## ", 1)[0]
    recipes = "https://github.com" + REPO + "blob/main/docs/recipes/"
    assert {
        recipes + route
        for route in (
            "deepeval.md",
            "check-change.md#a-pytest-example",
            "inspect.md",
            "promptfoo.md",
            "verdict.md#pytest-junit-xml",
        )
    } <= set(urls(routes))


def test_no_exclusivity_claims() -> None:
    text = " ".join(README.read_text("utf-8").casefold().split())
    for phrase in ("first tool", "only tool", "unique", "lacks statistics", "arci catches"):
        assert phrase not in text, phrase
    assert re.search(r"\bonly\b", text) is None


def test_pictures_pair_dark_and_light_assets() -> None:
    pictures = PageHTML(prose_of(README)).pictures
    assert pictures
    for children in pictures:
        (dark,) = [
            attrs
            for tag, attrs in children
            if tag == "source" and attrs.get("media") == "(prefers-color-scheme: dark)"
        ]
        (light,) = [attrs for tag, attrs in children if tag == "img"]
        assert light.get("alt", "").strip()
        light_path = main_target(light["src"])
        assert light_path is not None and light_path.parent == ASSETS and light_path.is_file()
        assert light_path.name.endswith("-light.svg")
        dark_path = main_target(dark["srcset"])
        assert dark_path is not None and dark_path.is_file()
        assert dark_path == ASSETS / light_path.name.replace("-light.svg", "-dark.svg")
