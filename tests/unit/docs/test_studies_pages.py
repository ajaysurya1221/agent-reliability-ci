"""Check the published study archive and the dated research without network access."""

import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "plan/exec/v2"
INDEX = ROOT / "docs/STUDIES.md"
RESEARCH = ROOT / "docs/research/2026-11-29-harness-change-needs.md"
PAGES = sorted({INDEX, RESEARCH, *RESEARCH.parent.glob("*.md"), *ARCHIVE.rglob("*.md")})
PUBLIC_TEXT = sorted({*PAGES, *ARCHIVE.rglob("*.txt")})
# The archive uses both inline links and reference definitions. Reference uses
# share the destination at the definition (including shortcut references).
DESTINATION = re.compile(
    r"(?:\]\([ \t]*|^ {0,3}\[[^\]\n]+\]:[ \t]*)"
    r"(?:<(?P<angle>[^>\n]+)>|(?P<bare>(?:[^\s()]+|\([^()\s]*\))+))",
    re.MULTILINE,
)
PRIVATE = re.compile(
    r"/Users/|/home/|~/\.(?:claude|codex)|[\w.%+-]+@[\w.-]+\.[a-z]{2,}|\b(?:lakh|salary|INR)\b",
    re.IGNORECASE,
)
ARCHIVE_LINK = re.compile(r"^/ajaysurya1221/agent-reliability-ci/(blob|tree)/([^/]+)(?:/|$)")
# Note-0 ran after the archive commit, so its raw files are pinned at its result commit.
NOTE0_PIN = "3a63511"
NOTE0_FILES = re.compile(r"^/[^/]+/[^/]+/(?:blob|tree)/3a63511/plan/exec/v2/study/note-0(?:/|$)")
STUDY_FILES = {
    "5c65fab": {"same-1/RESULT.md", "same-1/SPEC.md"},
    "9b4f9a0": {
        "RESULT-gate-2.md",
        "PREREGISTRATION-gate-2.md",
        "PREREGISTRATION-gate-2-part-2.md",
    },
    "c9d0135": {"RESULT-gate-1.md", "PREREGISTRATION-gate-1.md"},
    "2d55b8e": {"RESULT-gate-0.md", "PREREGISTRATION-gate-0.md"},
    "1b569bc": {"RESULT-inject-1.md", "PREREGISTRATION-inject-1.md"},
    "aa7b484": {"RESULT-inject-0.md", "PREREGISTRATION-inject-0.md"},
    "5ba2ca8": {"RESULT-adojo-3.md", "PREREGISTRATION-adojo-3.md"},
    "87db53f": {
        "RESULT-adojo-0.md",
        "PREREGISTRATION-adojo-0.md",
        "RESULT-adojo-1.md",
        "PREREGISTRATION-adojo-1.md",
        "RESULT-adojo-2.md",
        "PREREGISTRATION-adojo-2.md",
        "sidebyside-0/RESULT.md",
        "sidebyside-0/SPEC.md",
        "stakes-0/RESULT.md",
        "stakes-0/SPEC.md",
    },
    "ce4fd6a": {"RESULT-live-3.md", "PREREGISTRATION-live-3.md"},
    "4ff5281": {
        "RESULT-live-2.md",
        "PREREGISTRATION-live-2.md",
        "RESULT-shortcut-0.md",
        "PREREGISTRATION-shortcut-0.md",
    },
    "64c5a9b": {"RESULT-live-1.md", "PREREGISTRATION-live-1.md"},
}


def allowed_archive_path(path: str) -> bool:
    match = ARCHIVE_LINK.match(path)
    if not match or match[2] == "4618a26":
        return True
    if match[2] == NOTE0_PIN:
        return NOTE0_FILES.match(path) is not None
    study = path[match.end() :]
    prefix = "plan/exec/v2/study/"
    return (
        match[1] == "blob"
        and study.startswith(prefix)
        and study[len(prefix) :] in STUDY_FILES.get(match[2], set())
    )


@pytest.mark.parametrize("pin", ["deadbee", "ce4fd6a"])
def test_reject_unlisted_study_link(pin: str) -> None:
    path = f"/ajaysurya1221/agent-reliability-ci/blob/{pin}/plan/exec/v2/study/RESULT-live-2.md"
    assert not allowed_archive_path(path)


def test_study_index_links_are_exact() -> None:
    expected = {
        f"https://github.com/ajaysurya1221/agent-reliability-ci/blob/{pin}/plan/exec/v2/study/{name}"
        for pin, names in STUDY_FILES.items()
        for name in names
    }
    found = {link for link in destinations(INDEX) if any(f"/{pin}/" in link for pin in STUDY_FILES)}
    assert found == expected


def destinations(page: Path) -> Iterator[str]:
    for match in DESTINATION.finditer(page.read_text(encoding="utf-8")):
        yield match["angle"] or match["bare"]


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT)))
def test_page_links(page: Path) -> None:
    for link in destinations(page):
        url = urlsplit(link)
        if url.hostname == "github.com":
            assert allowed_archive_path(url.path), f"{page.name}: {link}"
        if url.scheme or url.netloc or not url.path:
            continue
        path = unquote(url.path)
        target = ((ROOT if path.startswith("/") else page.parent) / path.lstrip("/")).resolve()
        assert target.is_relative_to(ROOT) and target.exists(), f"{page.name}: {link}"


@pytest.mark.parametrize("page", PUBLIC_TEXT, ids=lambda page: str(page.relative_to(ROOT)))
def test_no_private_details(page: Path) -> None:
    assert not PRIVATE.search(page.read_text(encoding="utf-8")), page


def test_research_wording() -> None:
    forbidden = r"\b(?:only\s+tool|first\s+tool|unique|lacks?\s+statistics)\b"
    assert not re.search(forbidden, RESEARCH.read_text(encoding="utf-8"), re.IGNORECASE)
