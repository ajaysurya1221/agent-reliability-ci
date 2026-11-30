"""Single-file G-CONTROL changes, byte inventories, verified tars and CLI challenges."""
import json
from pathlib import Path
import shlex
import shutil
import sys
import tarfile
from replay import BASE, dest, load, run, seal, sha, verdict_args

CLEAN = Path("local/G-CONTROL")
MUT = Path("mutations")
LOG = BASE / "mutations"
TARGETS = {"a": "round-001/baseline.snapshot.jsonl", "b": "rule.yaml", "c": "round-006/decision.json"}
def inventory(folder):
    return {p.relative_to(folder).as_posix():sha(p.read_bytes()) for p in folder.rglob("*") if p.is_file()}

def prepare(label):
    target = MUT/label
    name = TARGETS[label]
    edits = {"a":(b'"outcome":"pass"', b'"outcome":"fail"'), "b":(b"margin: 1/10\n",b"margin: 1/5\n"), "c":(b'\n  "verdict": "PASS",',b'\n  "verdict": "BLOCK",')}
    before,after = edits[label]
    content = (CLEAN/name).read_bytes()
    assert before in content
    if label!="a":
        assert content.count(before)==1
    altered = content.replace(before,after,1)
    if not target.exists():
        shutil.copytree(CLEAN,target)
        (target/name).write_bytes(altered)
    assert (target/name).read_bytes()==altered
    clean, changed = inventory(CLEAN),inventory(target)
    assert clean.keys()==changed.keys()
    assert [n for n in clean if clean[n]!=changed[n]]==[name]
    archive = MUT/(label+".tar")
    with tarfile.open(archive,"w") as t:
        t.add(target,arcname=label)
    with tarfile.open(archive,"r") as t:
        files = {str(Path(m.name).relative_to(label)):sha(t.extractfile(m).read()) for m in t if m.isfile()}
    assert files==changed
    Path(str(archive)+".sha256").write_text(sha(archive.read_bytes())+"  "+str(archive)+"\n")
    print(f"{len(changed)} files compared; 1 changed ({name}); {len(files)} archived file contents verified.")

def check(label):
    if label=="a":
        sealed=load(dest("G-CONTROL",1))["inputs"][0]["sha256"]
        changed=sha((MUT/label/TARGETS[label]).read_bytes())
        print(f"snapshot SHA-256: sealed {sealed}, altered {changed}")
        return sealed==changed
    if label=="b":
        a=load(dest("G-CONTROL",1))["rule_sha256"]
        b=load(LOG/"b-prefix-001.json")["rule_sha256"]
        print(f"rule SHA-256: clean {a}, altered {b}")
        return a==b
    fresh=load(LOG/"c-fresh.json")
    altered=load(MUT/label/TARGETS[label])
    print(f"verdict comparison: replay {fresh['verdict']}, altered {altered['verdict']}; seal valid: {altered['record_sha256']==seal(altered)}")
    return fresh["verdict"]==altered["verdict"] or altered["record_sha256"]==seal(altered)

def experiment():
    LOG.mkdir(parents=True,exist_ok=True)
    records={}
    for label in TARGETS:
        target=MUT/label
        steps=[]
        def step(args):
            p=run(args)
            lines=p.stdout.strip().splitlines()
            item=dict(command=shlex.join(args),exit=p.returncode,last=lines[-1] if lines else "",output=p.stdout)
            steps.append(item)
            return item
        setup=step(["./audit-python","mutations.py","prepare",label])
        if setup["exit"]:
            raise ValueError(setup)
        archive=step(["shasum","-a","256","-c",str(MUT/(label+".tar.sha256"))])
        assert archive["exit"]==0
        if label=="b":
            (LOG/"b-prefix-001.json").unlink(missing_ok=True)
            fresh=step(verdict_args(target,1,out=LOG/"b-prefix-001.json"))
            assert fresh["exit"] in (0,1,2)
        if label=="c":
            (LOG/"c-fresh.json").unlink(missing_ok=True)
            fresh=step(verdict_args(target,6,out=LOG/"c-fresh.json"))
        compare=step(["./audit-python","mutations.py","check",label])
        k,previous = (6,target/TARGETS[label]) if label=="c" else (2,dest("G-CONTROL",1))
        challenge=step(verdict_args(target,k,previous))
        rejected=compare["exit"]==1 and challenge["exit"]==3
        if label=="c":
            rejected=rejected and fresh["exit"]==0 and "replay PASS, altered BLOCK; seal valid: False" in compare["output"]
        records[label]=dict(steps=steps,rejected=rejected)
        print(label,rejected,challenge["exit"],challenge["last"],flush=True)
    (LOG/"checks.json").write_text(json.dumps(records,indent=2)+"\n")

if __name__=="__main__":
    if len(sys.argv)==1:
        experiment()
    elif sys.argv[1]=="prepare":
        prepare(sys.argv[2])
    elif sys.argv[1]=="check":
        sys.exit(0 if check(sys.argv[2]) else 1)
