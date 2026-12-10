import json, sys

for line in open(sys.argv[1]):
    r = json.loads(line)
    print(
        f"== flaky {r['flaky']} sigma {r['sigma_points']} R {r['R']} sec {r['seconds']}  headline_stayed {r['headline_stayed']}  V1_both {r['V1_both']}  V1blocks met {r['V1blocks_met']} (>= form {r['V1blocks_met_ge']})  block-campaign more% {r['block_rate_more']}  cell>5/200 [hidden by pooling, total] {r['cell_over_2.5pct_but_size_met']}"
    )
    for n in (96, 500):
        for L in (0, 2, 5, 10):
            x = r[f"n{n}_L{L}"]
            print(
                f"  n{n} L{L}: more {x['more']}% less {x['less']}% | >= form {x['more_ge']}% {x['less_le']}% | BLOCK {x['block']}% PASS {x['passv']}% | line met {x['met']} (>= form {x['met_ge']}) | count sd {x['more_count_sd']} vs binom {x['binom_sd']} | P(count=0) {x['more_zero']} | q05/50/95 {x['more_q']}"
            )
