import json
import os
import platform
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from cli_support import CI, HOME_PATH, PYTHON, TOKEN, Campaign, digest, status

COMMIT = "7102" * 10


def fields_by_path(value: object, prefix: str = "") -> dict[str, object]:
    if isinstance(value, dict):
        assert value, f"unexpected empty provenance object at {prefix}"
        return {
            field: leaf
            for key, child in value.items()
            for field, leaf in fields_by_path(child, f"{prefix}.{key}".lower()).items()
        }
    assert not isinstance(value, list), f"unexpected list at {prefix}"
    return {prefix: value}


@pytest.mark.parametrize("dirty_initially", [False, True])
def test_provenance_captured_before_campaign_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dirty_initially: bool
) -> None:
    c = Campaign(tmp_path, ["L" * 20])
    # A read-only git process double makes the clean-to-dirty transition
    # observable without creating a commit, index, or changing a real checkout.
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    git = bin_dir / "git"
    git.write_text(f"""#!{PYTHON}
import sys
from pathlib import Path
args = sys.argv[1:]
campaign = Path({str(c.path)!r})
dirty = {dirty_initially!r} or (campaign.is_dir() and any(campaign.iterdir()))
if 'rev-parse' in args:
    if '--is-inside-work-tree' in args:
        print('true')
    elif '--show-toplevel' in args:
        print(Path.cwd())
    else:
        print({COMMIT!r})
elif 'status' in args:
    if dirty:
        print('?? changed')
elif 'diff' in args or 'diff-index' in args:
    sys.exit(int(dirty))
else:
    sys.exit(1)
""")
    git.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ["PATH"])
    before = datetime.now(UTC).replace(microsecond=0)
    status(c.run("--cluster", "none"), 1)
    path = c.path / "provenance.json"
    assert path.is_file(), "0026 requires provenance before discovery for every v2 campaign"
    assert c.calls()[0] == ("baseline", 0, True)
    assert c.config.with_suffix(".discovery-provenance").read_bytes() == path.read_bytes()
    text = path.read_text()
    for private in (TOKEN, HOME_PATH, str(tmp_path), CI["UNRELATED_PRIVATE_VARIABLE"]):
        assert private not in text
    fields = fields_by_path(json.loads(text))
    # Match semantic field names across flat or nested objects. Distinct
    # template digests make a baseline/candidate swap observable.
    fixed = [
        ("schema", "arci-provenance/1"),
        ("format", "jsonl"),
        ("implementation", platform.python_implementation()),
        ("python", platform.python_version()),
        ("system|os", platform.system()),
        ("release", platform.release()),
        ("machine", platform.machine()),
        ("commit|git.*sha", COMMIT),
        ("dirty", dirty_initially),
        ("repository", CI["GITHUB_REPOSITORY"]),
        ("sha", CI["GITHUB_SHA"]),
        ("run.?id", CI["GITHUB_RUN_ID"]),
        ("attempt", CI["GITHUB_RUN_ATTEMPT"]),
        ("baseline", digest(c.templates[0].encode())),
        ("candidate", digest(c.templates[1].encode())),
    ]
    for pattern, expected in fixed:
        matches = [
            k for k, v in fields.items() if re.search(pattern, k) and str(v) == str(expected)
        ]
        assert len(matches) == 1, (pattern, expected)
        actual = fields.pop(matches[0])
        if type(expected) is bool:
            assert actual is expected
    versions = [
        k
        for k, v in fields.items()
        if "version" in k and re.fullmatch(r"\d+\.\d+\.\d+[^/\s]*", str(v))
    ]
    assert len(versions) == 1
    fields.pop(versions[0])
    assert len(fields) == 1, fields
    name, stamp = fields.popitem()
    assert "start" in name
    started = datetime.fromisoformat(str(stamp))
    assert started.utcoffset() == UTC.utcoffset(started)
    assert before <= started <= datetime.now(UTC)
