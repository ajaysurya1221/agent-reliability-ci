"""Compare the keyed multisets, including discovery and each plan's expected task IDs."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from replay import CAMPAIGNS, SIDES, load, sha

def audit():
    p = Path("grades-B.jsonl")
    digest = sha(p.read_bytes())
    assert Path("grades-B.sha256").read_text().split()==[digest,str(p)]
    grades, snapshots = defaultdict(list),defaultdict(list)
    expected = set()
    for line in p.read_text().splitlines():
        g = json.loads(line)
        grades[g["campaign"],g["round"],g["side"],g["task_id"]].append(g["grade"])
    for name,root in CAMPAIGNS.items():
        if name=="Claude":
            continue
        tasks=load(root/"plan.json")["tasks"]
        for d in [root/"discovery",*sorted(root.glob("round-*"))]:
            r="discovery" if d.name=="discovery" else int(d.name.removeprefix("round-"))
            for side in (("baseline",) if r=="discovery" else SIDES):
                expected.update((name,r,side,t) for t in tasks)
            for file in d.glob("*.snapshot.jsonl"):
                side=file.name.removesuffix(".snapshot.jsonl")
                for line in file.read_text().splitlines():
                    x=json.loads(line)
                    snapshots[name,r,side,x["task_id"]].append(x["outcome"])
    issues=[]
    groups=defaultdict(Counter)
    order=lambda k:(k[0],-1 if k[1]=="discovery" else k[1],k[2],k[3])
    for key in sorted(expected | grades.keys() | snapshots.keys(),key=order):
        a,b=grades[key],snapshots[key]
        row=groups[key[:3]]
        row.update(a)
        row["grades"]+=len(a)
        row["snapshots"]+=len(b)
        ok=len(a)==len(b)==1 and a==b and key in expected
        row["matches"]+=int(ok)
        if not ok:
            issues.append(dict(key=key, registered=key in expected, grades=a, snapshot=b))
    return dict(digest=digest,issues=issues,groups=[dict(campaign=k[0],round=k[1],side=k[2],**v) for k,v in groups.items()])

if __name__=="__main__":
    x=audit()
    Path("grades-check.json").write_text(json.dumps(x,indent=2)+"\n")
    print(sum(g["matches"] for g in x["groups"]), "matched;",len(x["issues"]), "discrepant keys.")
