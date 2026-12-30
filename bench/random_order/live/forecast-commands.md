<!-- Made by `python -m bench.random_order.live.forecast commands`. -->

| Run | Recorded difference | Right verdict | Wrong verdict | Rounds |
|---|---:|---:|---:|---:|
| better | +12.0 points | 100.00% | 0.00% | 7.6 |
| worse | -28.2 points | 100.00% | 0.00% | 7.0 |
| no-change | +0.0 points | 99.70% | 0.18% | 20.2 |
| with-fails | -20.0 points | 99.90% | 0.10% | 16.5 |

| Texts of the tools | Launch | New input | Kept input | Output | 1,000 calls | If the service does not keep the texts |
|---|---|---:|---:|---:|---:|---:|
| `fc3baa8` | easy | 302 | 20,090 | 30 | $0.25 | $2.56, 10.4 times as much |
| `fc3baa8` | hard | 182 | 20,090 | 265 | $0.35 | $2.66, 7.6 times as much |
| `7f5dc25` | hard | 182 | 16,633 | 255 | $0.31 | $2.22, 7.1 times as much |
| `1aa8b05` | hard | 182 | 17,772 | 242 | $0.32 | $2.36, 7.4 times as much |
| `d806f12` | hard | 182 | 8,716 | 197 | $0.20 | $1.21, 5.9 times as much |
| `3d33e09` | hard | 182 | 17,757 | 267 | $0.33 | $2.37, 7.2 times as much |

| | Calls | Expected cost | If every run takes all 40 rounds |
|---|---:|---:|---:|
| Part 1, four runs of the command | 2,756, at most 9,720 | $0.81 | $2.85 |
| Part 2, 10 tracks | 12,000 | $3.70 | $3.70 |
| Both | 14,756, at most 21,720 | $4.51 | $6.55 |
