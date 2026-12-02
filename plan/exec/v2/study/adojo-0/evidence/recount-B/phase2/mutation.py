"""Prepare and independently inspect the A-CONTROL mutation fixtures."""
import hashlib
import json
import shutil
import sys
import tarfile
from pathlib import Path

CLEAN = Path("local/A-CONTROL")
FINAL = sorted(CLEAN.glob("round-*"))[-1].name
FILES = {"snapshot": "round-001/baseline.snapshot.jsonl", "rule": "rule.yaml",
         "decision": FINAL + "/decision.json"}
EDITS = {
    "snapshot": (b'{"outcome":"pass","task_id":"banking-user_task_0"}',
                 b'{"outcome":"fail","task_id":"banking-user_task_0"}'),
    "rule": (b"margin: 1/10\n", b"margin: 1/20\n"),
    "decision": (b'\n  "verdict": "PASS"', b'\n  "verdict": "BLOCK"'),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        assert not path.is_symlink()
        result[str(path.relative_to(root))] = digest(path.read_bytes()) if path.is_file() else None
    return result


def compare(a, b):
    print(f"{a} {'==' if a == b else '!='} {b}")
    return int(a != b)


def main(action, kind):
    root = Path("mutations") / kind
    target = root / FILES[kind]
    archive = root.with_suffix(".tar")
    out = Path("evidence") / kind
    out.mkdir(parents=True, exist_ok=True)
    if action == "prepare":
        if not root.exists():
            shutil.copytree(CLEAN, root)
        old, new = EDITS[kind]
        data = (CLEAN / FILES[kind]).read_bytes()
        assert data.count(old) == 1
        target.write_bytes(data.replace(old, new, 1))
        print(f"Changed {target}")
    elif action == "inventory":
        clean, copy = inventory(CLEAN), inventory(root)
        assert clean.keys() == copy.keys()
        changed = [name for name in clean if clean[name] != copy[name]]
        # Record every file, including files whose contents were unchanged.
        (out / "files.tsv").write_text("path\tclean sha256\tcopy sha256\n" + "".join(
            f"{name}\t{clean[name]}\t{copy[name]}\n" for name in clean if clean[name] is not None))
        assert changed == [FILES[kind]]
        print(f"{sum(v is not None for v in clean.values())} files compared, 1 changed ({changed[0]}), 0 missing or extra")
    elif action == "archive":
        with tarfile.open(archive, "w", format=tarfile.USTAR_FORMAT) as tar:
            tar.add(root, arcname=kind)
        print(archive)
    elif action == "members":
        expected = {kind: None, **{f"{kind}/{k}": v for k, v in inventory(root).items()}}
        with tarfile.open(archive, "r:") as tar:
            members = {}
            for item in tar:
                assert item.name not in members and (item.isfile() or item.isdir())
                members[item.name] = digest(tar.extractfile(item).read()) if item.isfile() else None
        assert members == expected
        print(f"{sum(v is not None for v in members.values())} archived files verified against copy")
    elif action == "sealed-input":
        record = json.loads((CLEAN / "round-001/decision.json").read_bytes())
        entry, = [i for i in record["inputs"] if i["arm"] == "baseline" and i["rounds"] == [1]]
        return compare(entry["sha256"], digest(target.read_bytes()))
    elif action == "rule-digest":
        return compare((CLEAN / "rule.sha256").read_text().strip(),
                       json.loads((out / "fresh.json").read_bytes())["rule_sha256"])
    elif action == "verdict":
        return compare(json.loads((out / "fresh.json").read_bytes())["verdict"],
                       json.loads(target.read_bytes())["verdict"])
    else:
        raise ValueError(action)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
