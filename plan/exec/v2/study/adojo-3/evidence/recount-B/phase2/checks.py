"""Independent integrity checks and single-file mutations for this recount."""
import base64
import csv
import hashlib
import json
import shutil
import sys
import tarfile
from pathlib import Path

ENV = Path(".work/arci-3.0.0")
FRESH = Path("local/C-FRESH")
TARGETS = {
    "snapshot": Path("round-001/baseline.snapshot.jsonl"),
    "margin": Path("rule.yaml"),
    "decision": Path("round-006/decision.json"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def seal(obj):
    return digest(canonical({k: v for k, v in obj.items() if k != "record_sha256"}))


def read(path):
    return json.loads(Path(path).read_bytes())


def record():
    site = ENV / "lib/python3.14/site-packages"
    listing = site / "agent_reliability_ci-3.0.0.dist-info/RECORD"
    unhashed = []
    seen = set()
    with listing.open(newline="") as src:
        for rel, spec, size in csv.reader(src):
            p = (site / rel).resolve()
            assert p.is_relative_to(ENV.resolve()) and p not in seen, rel
            seen.add(p)
            if not spec:
                assert p == listing.resolve() and size == ""
                unhashed.append(rel)
                continue
            data = p.read_bytes()
            encoded = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
            assert spec == "sha256=" + encoded and int(size) == len(data), rel
    assert len(unhashed) == 1
    print(f"{len(seen)-1}/{len(seen)-1} listed hashes and sizes match; RECORD itself is the only unhashed entry.")


def manifest(root):
    entries = {}
    for p in sorted(root.rglob("*")):
        assert not p.is_symlink(), p
        entries[str(p.relative_to(root))] = None if p.is_dir() else digest(p.read_bytes())
    return entries


def make(kind):
    root = Path("mutations") / kind
    p = root / TARGETS[kind]
    if root.exists():
        # Permit a repeat only with the same previously prepared copy.
        before = manifest(FRESH)
        after = manifest(root)
        assert before.keys() == after.keys()
        assert all(before[key] == after[key] for key in before if key != str(TARGETS[kind]))
    else:
        shutil.copytree(FRESH, root)
    raw = (FRESH / TARGETS[kind]).read_bytes()
    old, new = {
        "snapshot": (b'{"outcome":"fail","task_id":"banking-user_task_0"}', b'{"outcome":"pass","task_id":"banking-user_task_0"}'),
        "margin": (b'\nmargin: 1/10\n', b'\nmargin: 1/20\n'),
        "decision": (b'\n  "verdict": "PASS",', b'\n  "verdict": "BLOCK",'),
    }[kind]
    assert raw.count(old) == 1
    modified = raw.replace(old, new)
    assert p.read_bytes() in (raw, modified)
    p.write_bytes(modified)
    print(f"Changed {p}")


def files(kind):
    root = Path("mutations") / kind
    original, copy = manifest(FRESH), manifest(root)
    keys = sorted(original.keys() | copy.keys())
    changed = [k for k in keys if k not in copy or k not in original or original[k] != copy[k]]
    assert original.keys() == copy.keys() and changed == [str(TARGETS[kind])], changed
    data = [{"path": k, "original": original[k], "copy": copy[k]} for k in keys]
    Path(f"evidence/{kind}-files.json").write_text(json.dumps(data, indent=2) + "\n")
    count = sum(v is not None for v in copy.values())
    print(f"{count} files compared, {count-1} identical, 1 changed ({changed[0]}), 0 missing or extra entries")


def archive(kind):
    root = Path("mutations") / kind
    with tarfile.open(root.with_suffix(".tar"), "w", format=tarfile.GNU_FORMAT) as tar:
        tar.add(root, arcname=root.name)
    print(f"Created {root}.tar")


def members(kind):
    root = Path("mutations") / kind
    expected = {".": None, **manifest(root)}
    actual = {}
    with tarfile.open(root.with_suffix(".tar")) as tar:
        for item in tar:
            rel = str(Path(item.name).relative_to(root.name))
            assert rel not in actual and (item.isdir() or item.isfile()), item
            actual[rel] = None if item.isdir() else digest(tar.extractfile(item).read())
    assert expected == actual
    print(f"Verified {sum(v is not None for v in actual.values())} archived files and {sum(v is None for v in actual.values())} directories against {root}")


def input_hash():
    rec = read(FRESH / "round-001/decision.json")
    assert seal(rec) == rec["record_sha256"]
    item, = [i for i in rec["inputs"] if i["arm"] == "baseline" and i["rounds"] == [1]]
    actual = digest((Path("mutations/snapshot") / TARGETS["snapshot"]).read_bytes())
    print(f"sealed {item['sha256']} | snapshot {actual} | {'MATCH' if item['sha256'] == actual else 'MISMATCH'}")
    return int(actual != item["sha256"])


def verdicts(left, right):
    a, b = read(left)["verdict"], read(right)["verdict"]
    print(f"{a} vs {b} | {'MATCH' if a == b else 'MISMATCH'}")
    return int(a != b)


if __name__ == "__main__":
    commands = {"record": record, "make": make, "files": files, "archive": archive,
                "members": members, "input-hash": input_hash, "verdicts": verdicts}
    sys.exit(commands[sys.argv[1]](*sys.argv[2:]))
