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
ARCHIVE_LINK = re.compile(r"^/ajaysurya1221/agent-reliability-ci/(?:blob|tree)/([^/]+)(?:/|$)")
# Note-0 ran after the archive commit, so its raw files are pinned at its result commit.
NOTE0_PIN = "3a63511"
NOTE0_FILES = re.compile(r"^/[^/]+/[^/]+/(?:blob|tree)/3a63511/plan/exec/v2/study/note-0(?:/|$)")


def destinations(page: Path) -> Iterator[str]:
    for match in DESTINATION.finditer(page.read_text(encoding="utf-8")):
        yield match["angle"] or match["bare"]


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(ROOT)))
def test_page_links(page: Path) -> None:
    for link in destinations(page):
        url = urlsplit(link)
        if url.hostname == "github.com" and (match := ARCHIVE_LINK.match(url.path)):
            if match[1] == NOTE0_PIN:
                assert NOTE0_FILES.match(url.path), f"{page.name}: {link}"
            else:
                assert match[1] == "4618a26", f"{page.name}: {link}"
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
