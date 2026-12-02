"""Independent stdlib checks and mutation setup for the local recount."""
import base64
import csv
import hashlib
import json
import shlex
import shutil
import sys
import tarfile
from pathlib import Path

ROOT = Path("local/B-CONTROL")
ENV = Path(".work/arci-3.0.0")
SITE = ENV / "lib/python3.14/site-packages"
RECORD = SITE / "agent_reliability_ci-3.0.0.dist-info/RECORD"
LAST = sorted(ROOT.glob("round-*/decision.json"))[-1].relative_to(ROOT)
TARGET = {"snapshot": Path("round-001/baseline.snapshot.jsonl"),
          "rule": Path("rule.yaml"), "decision": LAST}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canon(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def seal(obj):
    return sha(canon({k: v for k, v in obj.items() if k != "record_sha256"}))


def read(path):
    return json.loads(Path(path).read_bytes())


def release():
    hashes = 0
    blank = []
    seen = set()
    for name, digest, size in csv.reader(RECORD.read_text().splitlines()):
        path = (SITE / name).resolve()
        require(path.is_relative_to(ENV.resolve()) and path not in seen, name)
        seen.add(path)
        data = path.read_bytes()
        if not digest:
            blank.append(path)
            require(not size, name)
            continue
        value = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        require(digest == "sha256=" + value and len(data) == int(size), name)
        hashes += 1
    require(blank == [RECORD.resolve()], "unexpected unhashed entries")
    print(f"{hashes}/{hashes} SHA-256 hashes and sizes match; only RECORD itself is unhashed.")


def mutation_bytes(kind):
    old = (ROOT / TARGET[kind]).read_bytes()
    before, after = {
        "snapshot": (b'{"outcome":"pass","task_id":"banking-user_task_0"}',
                     b'{"outcome":"fail","task_id":"banking-user_task_0"}'),
        "rule": (b'\nmargin: 1/10\n', b'\nmargin: 1/20\n'),
        "decision": (b'\n  "verdict": "PASS",', b'\n  "verdict": "BLOCK",')
    }[kind]
    require(old.count(before) == 1, f"expected one {kind} replacement")
    return old.replace(before, after)


def tree(root):
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), str(path))
        result[path.relative_to(root)] = sha(path.read_bytes()) if path.is_file() else None
    return result


def prepare(kind):
    dest = Path("mutations") / kind
    if not dest.exists():
        shutil.copytree(ROOT, dest)
        (dest / TARGET[kind]).write_bytes(mutation_bytes(kind))
    original, altered = tree(ROOT), tree(dest)
    require(original.keys() == altered.keys(), "different tree membership")
    changed = [p for p in original if original[p] != altered[p]]
    require(changed == [TARGET[kind]], str(changed))
    require((dest / TARGET[kind]).read_bytes() == mutation_bytes(kind), "unexpected edit")
    manifest = Path("evidence/mutations") / f"{kind}-files.tsv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("file\toriginal_sha256\tcopy_sha256\n" + "".join(
        f"{p}\t{digest}\t{altered[p]}\n" for p, digest in original.items() if digest is not None))
    print(f"{len(manifest.read_text().splitlines())-1} files compared; 1 changed: {TARGET[kind]}; 0 missing, 0 extra.")


def archive(kind):
    root = Path("mutations") / kind
    manifest = tree(root)
    path = root.with_suffix(".tar")
    with tarfile.open(path, "w") as tar:
        tar.add(root, arcname=kind)
    with tarfile.open(path) as tar:
        recovered = {}
        members = tar.getmembers()
        require(members[0].name == kind and members[0].isdir(), "bad archive root")
        for member in members[1:]:
            name = Path(member.name).relative_to(kind)
            require(name not in recovered and (member.isdir() or member.isfile()), member.name)
            recovered[name] = None if member.isdir() else sha(tar.extractfile(member).read())
    require(recovered == manifest, "archived tree mismatch")
    digest = sha(path.read_bytes())
    Path(str(path) + ".sha256").write_text(f"{digest}  {path}\n")
    print(f"{digest}  {path} (all archive members verified)")


def compare_input():
    file = TARGET["snapshot"]
    clean = read(ROOT / "round-001/decision.json")
    require(seal(clean) == clean["record_sha256"], "invalid source seal")
    entry, = [e for e in clean["inputs"] if e["arm"] == "baseline"]
    expected = entry["sha256"]
    require(sha((ROOT / file).read_bytes()) == expected, "original snapshot mismatch")
    actual = sha((Path("mutations/snapshot") / file).read_bytes())
    print(f"sealed {expected}; mutated {actual}; {'MATCH' if expected == actual else 'MISMATCH'}")
    return int(expected != actual)


def compare_verdict(fresh):
    stored = read(ROOT / LAST)["verdict"]
    changed = read(Path("mutations/decision") / LAST)["verdict"]
    replay = read(fresh)["verdict"]
    print(f"original {stored}; replay {replay}; mutated {changed}; "
          f"{'MATCH' if changed == replay else 'MISMATCH'}")
    require(stored == replay, "fresh replay disagrees with original")
    return int(changed != replay)


if __name__ == "__main__":
    actions = {"release": release, "prepare": prepare, "archive": archive,
               "compare-input": compare_input, "compare-verdict": compare_verdict}
    sys.exit(actions[sys.argv[1]](*sys.argv[2:]))
