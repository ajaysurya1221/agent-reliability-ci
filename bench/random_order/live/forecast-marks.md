<!-- Made by `python -m bench.random_order.live.forecast marks`. -->

| Conditions | Random order, wrong | Case history, wrong | Standard, wrong | Random order, right | Case history, right | Standard, right |
|---|---:|---:|---:|---:|---:|---:|
| same | 0.2% / 0.2% | 0.9% / 0.9% | 0.0% / 0.1% | 99.9% (16.3) | 100.0% (12.3) | 99.8% (12.8) |
| second | 0.3% / 0.2% | 3.0% / 3.0% | 27.3% / 29.3% | 98.0% (23.6) | 27.1% (35.2) | 82.9% (15.9) |
| turns | 1.5% / 1.5% | 3.3% / 3.2% | 35.3% / 36.6% | 56.8% (28.7) | 20.3% (36.2) | 82.0% (15.1) |
| stretches | 0.3% / 0.1% | 3.4% / 3.4% | 0.4% / 1.1% | 97.0% (13.1) | 100.0% (7.0) | 100.0% (7.5) |
| by chance | 1.7% / 1.5% | 0.7% / 0.7% | 18.8% / 24.4% | 65.7% (31.2) | 54.7% (32.2) | 95.8% (12.5) |
| all | 0.8% / 0.7% | 2.3% / 2.2% | 16.4% / 18.3% | 83.5% (22.6) | 60.4% (24.6) | 92.1% (12.8) |

| Mark | What is counted | Limit | Forecast |
|---|---|---|---:|
| Safe | wrong PASS, margin at the loss | at most 2.5% | 0.79% (0.62% to 0.99%) |
| Safe | wrong BLOCK, margin at the loss | at most 2.5% | 0.70% (0.57% to 0.86%) |
| Safe | wrong verdicts, other two readings | at most 0.5% | 0.09% (0.05% to 0.15%) |
| Safe | control: the standard rule is wrong | at least 10% | 34.64% (32.19% to 37.04%) |
| Helpful | right verdicts, other two readings | at least 70% | 83.51% (80.03% to 86.94%) |
| Launches | rounds on average, other two readings | at most 28 | 22.6 (21.4 to 23.7) |

| Rule | Wrong PASS / BLOCK | Right verdicts | Rounds | Mark 1: yes / open / no | Whole test: yes / open / no |
|---|---:|---:|---:|---:|---:|
| Random order | 0.8% / 0.7% | 84% | 22.6 | 100.0 / 0.0 / 0.0 | 99.5 / 0.0 / 0.5 |
| Case history | 2.3% / 2.2% | 60% | 24.6 | 1.8 / 41.1 / 57.1 | 0.0 / 0.0 / 100.0 |
| Standard | 16.4% / 18.3% | 92% | 12.8 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| every win counts twice | 17.0% / 14.3% | 98% | 12.3 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| always told that the old version ran first | 6.8% / 2.0% | 66% | 27.3 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| told the order of the next round | 0.8% / 0.7% | 64% | 27.1 | 100.0 / 0.0 / 0.0 | 0.0 / 0.0 / 100.0 |
| verdict at a balance of 10, not 40 | 4.5% / 4.0% | 92% | 15.5 | 0.0 / 0.0 / 100.0 | 0.0 / 0.0 / 100.0 |
| verdict at a balance of 20, not 40 | 1.9% / 1.7% | 88% | 19.1 | 100.0 / 0.0 / 0.0 | 99.2 / 0.0 / 0.8 |
