import json, sys

for f in sys.argv[1:]:
    for line in open(f):
        r = json.loads(line)
        print(
            {
                k: v
                for k, v in r.items()
                if not (
                    k.startswith("D1_a")
                    or k.startswith("D1_o")
                    or k.startswith("D2_a")
                    or k.startswith("D2_o")
                )
            }
        )
        for k, v in r.items():
            if k[:4] in ("D1_a", "D1_o", "D2_a", "D2_o"):
                print("   ", k, v)
