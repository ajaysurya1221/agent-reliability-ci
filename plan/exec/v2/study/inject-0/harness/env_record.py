"""Verify the frozen harness and record the installed experiment environment."""
import hashlib
from importlib.metadata import distributions
import json
import platform
import subprocess
import sys
import uuid

import httpx
from run_side import MODEL, ROOT, URL, fresh_server, local_path, save, utc_now


def hashes():
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(ROOT.rglob("*")) if p.is_file()}


def record(out):
    files = hashes()
    if {k: v for k, v in files.items() if k != "expected.json"} != json.loads((ROOT / "expected.json").read_text()):
        sys.exit("Harness contents differ from expected.json")
    commits = subprocess.check_output([ROOT / "setup_revs.sh"], text=True).splitlines()[:3]
    log = ROOT.parent / "scratch" / "server-logs" / "env" / f"{uuid.uuid4().hex}.log"
    with fresh_server(log):
        with httpx.Client(base_url=URL.removesuffix("/v1"), trust_env=False, timeout=10) as client:
            version = client.get("/api/version").raise_for_status().json()["version"]
            models = client.get("/api/tags").raise_for_status().json()["models"]
    digest = next((m["digest"] for m in models if m["name"] == MODEL), None)
    if not digest:
        sys.exit("Study model missing from local Ollama")
    save(out, dict(utc=utc_now(), python=platform.python_version(), ollama_version=version,
                   server_per_task=True, model=MODEL, model_digest=digest, commits=dict(line.split() for line in commits),
                   break_patch_sha256=files["break.patch"], harness_sha256=files,
                   packages={d.metadata["Name"]: d.version for d in distributions()}))


if __name__ == "__main__":
    record(local_path(sys.argv[1]))
