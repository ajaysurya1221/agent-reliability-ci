- evidence: True; settings 1084; draws 99,600,000
- registration `37176f1fe73d0be1d44c9e179370b883982e639adcdf1bd63bc17b9ac3cff9d2`, round 6734337, seed `fde4d6a9de72cd71d09df8325eae9baef7344936a6e0ae9f1d78b40f5aaaa25e`
- scored pack `2f5bf179f116c927bb769b4bc94cceaa5ccaba5d6ce5349c9251165e6790e606`
- selected: {"100:2": "plus(3,5)", "100:3": "plus(6,-12)", "200:2": "plus(2,-3)", "200:3": "plus(8,-6)"}
- selection passes all: True; first failure: None
- scalar checks: {"K10": 49800, "K10_copy": 49800, "K10_full": 4, "apex": 49959, "apex_unit": 22321, "slack_stop": 49958}

#### Selected map against K10

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 432 | 24.92% | 20.62% | +4.31 | +4.27 | 18.00 | 0.039% | 0.084% |
| No swaps | 216 | 26.95% | 29.05% | −2.10 | −2.15 | 18.00 | 0.052% | 0.145% |
| With swaps | 216 | 22.90% | 12.18% | +10.71 | +10.66 | 18.00 | 0.025% | 0.023% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| loss/margin 0.5, all | 144 | 49.26% | 41.29% | +7.96 | +7.89 | 18.88 | 0.002% | 0.006% |
| loss/margin 0.5, no swaps | 72 | 52.03% | 54.95% | −2.91 | −3.01 | 18.82 | 0.003% | 0.010% |
| loss/margin 0.5, with swaps | 72 | 46.48% | 27.64% | +18.84 | +18.72 | 18.93 | 0.001% | 0.001% |
| loss/margin 0.75, all | 144 | 12.67% | 11.71% | +0.96 | +0.91 | 16.70 | 0.046% | 0.086% |
| loss/margin 0.75, no swaps | 72 | 14.32% | 18.71% | −4.40 | −4.48 | 16.91 | 0.064% | 0.149% |
| loss/margin 0.75, with swaps | 72 | 11.03% | 4.71% | +6.32 | +6.25 | 16.48 | 0.029% | 0.024% |
| loss/margin 1.25, all | 144 | 12.84% | 8.85% | +3.99 | +3.94 | 18.42 | 0.067% | 0.160% |
| loss/margin 1.25, no swaps | 72 | 14.51% | 13.50% | +1.01 | +0.93 | 18.26 | 0.090% | 0.275% |
| loss/margin 1.25, with swaps | 72 | 11.18% | 4.20% | +6.98 | +6.91 | 18.59 | 0.044% | 0.044% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| design 100:2, all | 126 | 14.58% | 11.49% | +3.09 | +3.03 | 17.70 | 0.074% | 0.154% |
| design 100:2, no swaps | 63 | 16.20% | 17.69% | −1.49 | −1.57 | 17.64 | 0.104% | 0.261% |
| design 100:2, with swaps | 63 | 12.96% | 5.29% | +7.67 | +7.59 | 17.75 | 0.045% | 0.048% |
| design 100:3, all | 126 | 25.11% | 18.94% | +6.17 | +6.11 | 17.88 | 0.032% | 0.068% |
| design 100:3, no swaps | 63 | 27.27% | 28.35% | −1.07 | −1.16 | 17.88 | 0.043% | 0.122% |
| design 100:3, with swaps | 63 | 22.94% | 9.52% | +13.42 | +13.32 | 17.87 | 0.020% | 0.013% |
| design 200:2, all | 90 | 24.00% | 21.72% | +2.28 | +2.20 | 18.11 | 0.030% | 0.070% |
| design 200:2, no swaps | 45 | 25.88% | 29.98% | −4.10 | −4.21 | 18.11 | 0.037% | 0.119% |
| design 200:2, with swaps | 45 | 22.12% | 13.46% | +8.66 | +8.55 | 18.12 | 0.022% | 0.022% |
| design 200:3, all | 90 | 40.08% | 34.65% | +5.43 | +5.35 | 18.48 | 0.007% | 0.022% |
| design 200:3, no swaps | 45 | 42.64% | 45.03% | −2.39 | −2.50 | 18.55 | 0.009% | 0.039% |
| design 200:3, with swaps | 45 | 37.52% | 24.27% | +13.25 | +13.12 | 18.42 | 0.004% | 0.004% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tasks 100, all | 252 | 19.84% | 15.21% | +4.63 | +4.59 | 17.79 | 0.053% | 0.111% |
| tasks 100, no swaps | 126 | 21.73% | 23.02% | −1.28 | −1.34 | 17.76 | 0.073% | 0.191% |
| tasks 100, with swaps | 126 | 17.95% | 7.41% | +10.54 | +10.48 | 17.81 | 0.033% | 0.031% |
| tasks 200, all | 180 | 32.04% | 28.19% | +3.85 | +3.80 | 18.30 | 0.018% | 0.046% |
| tasks 200, no swaps | 90 | 34.26% | 37.50% | −3.25 | −3.32 | 18.33 | 0.023% | 0.079% |
| tasks 200, with swaps | 90 | 29.82% | 18.87% | +10.95 | +10.87 | 18.27 | 0.013% | 0.013% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mixture50 | 144 | 24.93% | 20.62% | +4.31 | +4.25 | 18.01 | 0.038% | 0.083% |
| taskwise | 144 | 24.91% | 20.64% | +4.27 | +4.21 | 18.03 | 0.041% | 0.086% |
| whole_round | 144 | 24.94% | 20.59% | +4.35 | +4.29 | 17.96 | 0.037% | 0.082% |

| Group | Settings | Selected | Previous | Gap (points) | Lower bound | Selected launches | Previous launches |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 432 | 24.92% | 24.09% | +0.83 | +0.82 | 18.00 | 17.33 |
| No swaps | 216 | 26.95% | 26.06% | +0.89 | +0.87 | 18.00 | 17.40 |
| With swaps | 216 | 22.90% | 22.12% | +0.77 | +0.75 | 18.00 | 17.26 |
| loss/margin 0.5, all | 144 | 49.26% | 47.85% | +1.41 | +1.38 | 18.88 | 18.30 |
| loss/margin 0.5, no swaps | 72 | 52.03% | 50.54% | +1.49 | +1.45 | 18.82 | 18.25 |
| loss/margin 0.5, with swaps | 72 | 46.48% | 45.15% | +1.33 | +1.29 | 18.93 | 18.35 |
| loss/margin 0.75, all | 144 | 12.67% | 12.13% | +0.54 | +0.52 | 16.70 | 16.01 |
| loss/margin 0.75, no swaps | 72 | 14.32% | 13.72% | +0.60 | +0.57 | 16.91 | 16.30 |
| loss/margin 0.75, with swaps | 72 | 11.03% | 10.55% | +0.48 | +0.46 | 16.48 | 15.73 |
| loss/margin 1.25, all | 144 | 12.84% | 12.30% | +0.54 | +0.53 | 18.42 | 17.67 |
| loss/margin 1.25, no swaps | 72 | 14.51% | 13.92% | +0.58 | +0.56 | 18.26 | 17.64 |
| loss/margin 1.25, with swaps | 72 | 11.18% | 10.68% | +0.50 | +0.48 | 18.59 | 17.71 |
| design 100:2, all | 126 | 14.58% | 13.92% | +0.66 | +0.64 | 17.70 | 17.08 |
| design 100:2, no swaps | 63 | 16.20% | 15.50% | +0.69 | +0.67 | 17.64 | 16.92 |
| design 100:2, with swaps | 63 | 12.96% | 12.34% | +0.62 | +0.59 | 17.75 | 17.23 |
| design 100:3, all | 126 | 25.11% | 24.17% | +0.94 | +0.91 | 17.88 | 17.09 |
| design 100:3, no swaps | 63 | 27.27% | 26.29% | +0.98 | +0.94 | 17.88 | 17.33 |
| design 100:3, with swaps | 63 | 22.94% | 22.05% | +0.89 | +0.86 | 17.87 | 16.86 |
| design 200:2, all | 90 | 24.00% | 23.20% | +0.80 | +0.77 | 18.11 | 17.24 |
| design 200:2, no swaps | 45 | 25.88% | 24.97% | +0.91 | +0.87 | 18.11 | 17.33 |
| design 200:2, with swaps | 45 | 22.12% | 21.43% | +0.68 | +0.65 | 18.12 | 17.15 |
| design 200:3, all | 90 | 40.08% | 39.12% | +0.96 | +0.93 | 18.48 | 18.10 |
| design 200:3, no swaps | 45 | 42.64% | 41.62% | +1.02 | +0.97 | 18.55 | 18.21 |
| design 200:3, with swaps | 45 | 37.52% | 36.61% | +0.91 | +0.87 | 18.42 | 17.99 |

#### Previous policy against K10, same draws

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 432 | 24.09% | 20.62% | +3.48 | +3.44 | 17.33 | 0.037% | 0.084% |
| No swaps | 216 | 26.06% | 29.05% | −2.99 | −3.04 | 17.40 | 0.051% | 0.145% |
| With swaps | 216 | 22.12% | 12.18% | +9.94 | +9.89 | 17.26 | 0.024% | 0.023% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| loss/margin 0.5, all | 144 | 47.85% | 41.29% | +6.55 | +6.48 | 18.30 | 0.002% | 0.006% |
| loss/margin 0.5, no swaps | 72 | 50.54% | 54.95% | −4.40 | −4.50 | 18.25 | 0.003% | 0.010% |
| loss/margin 0.5, with swaps | 72 | 45.15% | 27.64% | +17.51 | +17.40 | 18.35 | 0.001% | 0.001% |
| loss/margin 0.75, all | 144 | 12.13% | 11.71% | +0.42 | +0.37 | 16.01 | 0.045% | 0.086% |
| loss/margin 0.75, no swaps | 72 | 13.72% | 18.71% | −4.99 | −5.07 | 16.30 | 0.062% | 0.149% |
| loss/margin 0.75, with swaps | 72 | 10.55% | 4.71% | +5.84 | +5.77 | 15.73 | 0.028% | 0.024% |
| loss/margin 1.25, all | 144 | 12.30% | 8.85% | +3.45 | +3.40 | 17.67 | 0.065% | 0.160% |
| loss/margin 1.25, no swaps | 72 | 13.92% | 13.50% | +0.42 | +0.35 | 17.64 | 0.088% | 0.275% |
| loss/margin 1.25, with swaps | 72 | 10.68% | 4.20% | +6.48 | +6.41 | 17.71 | 0.042% | 0.044% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| design 100:2, all | 126 | 13.92% | 11.49% | +2.43 | +2.38 | 17.08 | 0.072% | 0.154% |
| design 100:2, no swaps | 63 | 15.50% | 17.69% | −2.19 | −2.26 | 16.92 | 0.101% | 0.261% |
| design 100:2, with swaps | 63 | 12.34% | 5.29% | +7.05 | +6.97 | 17.23 | 0.043% | 0.048% |
| design 100:3, all | 126 | 24.17% | 18.94% | +5.24 | +5.17 | 17.09 | 0.031% | 0.068% |
| design 100:3, no swaps | 63 | 26.29% | 28.35% | −2.05 | −2.15 | 17.33 | 0.042% | 0.122% |
| design 100:3, with swaps | 63 | 22.05% | 9.52% | +12.53 | +12.43 | 16.86 | 0.019% | 0.013% |
| design 200:2, all | 90 | 23.20% | 21.72% | +1.48 | +1.40 | 17.24 | 0.029% | 0.070% |
| design 200:2, no swaps | 45 | 24.97% | 29.98% | −5.01 | −5.12 | 17.33 | 0.036% | 0.119% |
| design 200:2, with swaps | 45 | 21.43% | 13.46% | +7.97 | +7.87 | 17.15 | 0.021% | 0.022% |
| design 200:3, all | 90 | 39.12% | 34.65% | +4.47 | +4.38 | 18.10 | 0.006% | 0.022% |
| design 200:3, no swaps | 45 | 41.62% | 45.03% | −3.41 | −3.52 | 18.21 | 0.009% | 0.039% |
| design 200:3, with swaps | 45 | 36.61% | 24.27% | +12.34 | +12.22 | 17.99 | 0.004% | 0.004% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tasks 100, all | 252 | 19.05% | 15.21% | +3.83 | +3.79 | 17.08 | 0.051% | 0.111% |
| tasks 100, no swaps | 126 | 20.90% | 23.02% | −2.12 | −2.18 | 17.13 | 0.071% | 0.191% |
| tasks 100, with swaps | 126 | 17.20% | 7.41% | +9.79 | +9.73 | 17.04 | 0.031% | 0.031% |
| tasks 200, all | 180 | 31.16% | 28.19% | +2.97 | +2.92 | 17.67 | 0.018% | 0.046% |
| tasks 200, no swaps | 90 | 33.29% | 37.50% | −4.21 | −4.29 | 17.77 | 0.023% | 0.079% |
| tasks 200, with swaps | 90 | 29.02% | 18.87% | +10.16 | +10.08 | 17.57 | 0.013% | 0.013% |

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| mixture50 | 144 | 24.09% | 20.62% | +3.47 | +3.41 | 17.33 | 0.037% | 0.083% |
| taskwise | 144 | 24.08% | 20.64% | +3.44 | +3.38 | 17.36 | 0.040% | 0.086% |
| whole_round | 144 | 24.11% | 20.59% | +3.52 | +3.46 | 17.29 | 0.036% | 0.082% |

#### Swap share

- selected: break-even 16.40%, with lower bound 16.77%
- previous: break-even 23.13%, with lower bound 23.50%

| Swap share | Selected gap | Lower | Previous gap | Lower |
|---:|---:|---:|---:|---:|
| 0% | −2.10 | −2.15 | −2.99 | −3.04 |
| 10% | −0.82 | −0.87 | −1.70 | −1.75 |
| 20% | +0.46 | +0.41 | −0.40 | −0.45 |
| 30% | +1.74 | +1.69 | +0.89 | +0.84 |
| 40% | +3.02 | +2.98 | +2.18 | +2.13 |
| 50% | +4.31 | +4.26 | +3.48 | +3.43 |
| 60% | +5.59 | +5.54 | +4.77 | +4.72 |
| 70% | +6.87 | +6.82 | +6.06 | +6.01 |
| 80% | +8.15 | +8.10 | +7.36 | +7.31 |
| 90% | +9.43 | +9.38 | +8.65 | +8.60 |
| 100% | +10.71 | +10.66 | +9.94 | +9.89 |

- selected cost: {"max_launches": 41, "mean_over_20": 0, "peak_mean": 19.563486666666666, "peak_mean_setting": "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "peak_upper": 19.761842945242, "peak_upper_setting": "transfer/an-tool-from401/100/3/swap_near_above/whole_round", "upper_over_20": 0}
- previous cost: {"max_launches": 41, "mean_over_20": 0, "peak_mean": 19.317466666666668, "peak_mean_setting": "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "peak_upper": 19.3993422750938, "peak_upper_setting": "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "upper_over_20": 0}

#### Historical settings, selected map

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All 144 | 144 | 93.15% | 89.28% | +3.88 | +3.86 | 15.15 | 0.000% | 0.000% |
| 100:2 | 40 | 80.20% | 73.27% | +6.94 | +6.88 | 17.84 | 0.000% | 0.000% |
| 100:3 | 40 | 97.23% | 93.26% | +3.98 | +3.94 | 15.59 | 0.000% | 0.000% |
| 200:2 | 32 | 97.59% | 93.92% | +3.67 | +3.63 | 15.34 | 0.000% | 0.000% |
| 200:3 | 32 | 99.81% | 99.67% | +0.14 | +0.13 | 11.05 | 0.000% | 0.000% |
| challenge/endpoint/swap50 | 8 | 90.79% | 88.62% | +2.17 | +2.09 | 16.45 | 0.000% | 0.000% |
| challenge/endpoint/swap75 | 8 | 91.58% | 87.83% | +3.75 | +3.66 | 16.32 | 0.000% | 0.000% |
| challenge/endpoint/swap90 | 8 | 93.00% | 88.49% | +4.51 | +4.43 | 15.43 | 0.000% | 0.000% |
| challenge/endpoint/swap95 | 8 | 93.63% | 88.94% | +4.70 | +4.61 | 14.89 | 0.000% | 0.000% |
| primary/endpoint/conc_det_2m | 8 | 95.26% | 92.48% | +2.77 | +2.70 | 13.63 | 0.000% | 0.000% |
| primary/endpoint/identical | 8 | 95.84% | 94.92% | +0.92 | +0.86 | 13.32 | 0.000% | 0.000% |
| primary/endpoint/swap_zero | 8 | 94.51% | 89.46% | +5.05 | +4.96 | 14.16 | 0.000% | 0.000% |
| primary/endpoint/uniform_2m | 8 | 89.46% | 85.64% | +3.82 | +3.73 | 16.13 | 0.000% | 0.000% |
| transfer/endpoint/conc_det_2m | 16 | 94.74% | 91.51% | +3.22 | +3.17 | 14.99 | 0.000% | 0.000% |
| transfer/endpoint/identical | 16 | 96.19% | 94.94% | +1.25 | +1.21 | 14.69 | 0.000% | 0.000% |
| transfer/endpoint/swap_zero | 16 | 94.03% | 86.67% | +7.37 | +7.30 | 15.60 | 0.000% | 0.000% |
| transfer/endpoint/uniform_2m | 16 | 86.35% | 81.45% | +4.90 | +4.83 | 17.08 | 0.000% | 0.001% |

- Historical settings below the guard: 0
- Endpoints missed: []
- Cost bound misses: 0; cap misses: 0
- Directional checks: 648, misses 0; worst {"direction": "PASS", "limit": 0.013888888888888888, "ratio": 0.8127889088211654, "setting": "synthetic/noise70/200/3/loss4/independent", "upper": 0.011288734844738408}
- Overview: {"cost_upper_over20": 0, "max_launches": 41, "max_mean": 19.563486666666666, "max_upper": 19.761842945242, "mean_over20": 0, "panel_noninferiority_misses": {"K10": 0}, "supported_overruns": 0, "wrong_upper_failures": 0}
- primary_simulation_pass: True
- historical_simulation_pass: True

| Setting | Draws | ARCI | K10 | Gap | Lower bound | Mean launches | Selected minus previous |
|---|---:|---:|---:|---:|---:|---:|---:|
| `primary/oa-tool/200/3/identical/whole_round_bootstrap` | 300000 | 99.64% | 99.94% | −0.291 | −0.366 | 10.67 | +0.235 |
| `transfer/an-tool-from401/100/3/identical/whole_round_bootstrap` | 300000 | 99.73% | 100.00% | −0.264 | −0.331 | 12.76 | +0.100 |
| `transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap` | 300000 | 99.75% | 99.99% | −0.241 | −0.306 | 11.04 | +0.188 |
| `transfer/oa-tool-from201/200/3/swap_zero/whole_round_bootstrap` | 300000 | 99.75% | 99.81% | −0.068 | −0.144 | 12.30 | +0.024 |
| `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` | 300000 | 73.99% | 73.76% | +0.230 | −0.115 | 19.56 | +1.090 |
| `primary/an-tool/200/3/uniform_2m/whole_round_bootstrap` | 300000 | 99.89% | 99.94% | −0.052 | −0.108 | 10.85 | +0.066 |
| `transfer/clinc/200/3/identical/whole_round_bootstrap` | 300000 | 99.96% | 100.00% | −0.041 | −0.080 | 10.09 | +0.016 |
| `transfer/oa-tool-from201/200/3/conc_det_2m/whole_round_bootstrap` | 300000 | 99.93% | 99.95% | −0.024 | −0.071 | 11.59 | −0.049 |
| `transfer/clinc/200/3/conc_det_2m/whole_round_bootstrap` | 300000 | 99.97% | 100.00% | −0.028 | −0.066 | 10.51 | −0.005 |
| `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` | 300000 | 99.96% | 99.98% | −0.024 | −0.065 | 11.53 | +0.040 |
| `transfer/clinc/200/3/swap_zero/whole_round_bootstrap` | 300000 | 99.95% | 99.96% | −0.011 | −0.056 | 11.15 | +0.018 |
| `challenge/an-tool/200/3/swap50/whole_round_bootstrap` | 300000 | 99.98% | 100.00% | −0.017 | −0.049 | 11.47 | +0.004 |

#### Historical settings, previous policy

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All 144 | 144 | 92.81% | 89.28% | +3.54 | +3.52 | 15.07 | 0.000% | 0.000% |
| 100:2 | 40 | 79.45% | 73.27% | +6.18 | +6.12 | 17.65 | 0.000% | 0.000% |
| 100:3 | 40 | 96.93% | 93.26% | +3.68 | +3.64 | 15.52 | 0.000% | 0.000% |
| 200:2 | 32 | 97.37% | 93.92% | +3.45 | +3.42 | 15.30 | 0.000% | 0.000% |
| 200:3 | 32 | 99.80% | 99.67% | +0.14 | +0.12 | 11.05 | 0.000% | 0.000% |
| challenge/endpoint/swap50 | 8 | 90.30% | 88.62% | +1.69 | +1.60 | 16.30 | 0.000% | 0.000% |
| challenge/endpoint/swap75 | 8 | 91.04% | 87.83% | +3.21 | +3.12 | 16.17 | 0.000% | 0.000% |
| challenge/endpoint/swap90 | 8 | 92.68% | 88.49% | +4.20 | +4.11 | 15.33 | 0.000% | 0.000% |
| challenge/endpoint/swap95 | 8 | 93.34% | 88.94% | +4.41 | +4.32 | 14.81 | 0.000% | 0.000% |
| primary/endpoint/conc_det_2m | 8 | 95.14% | 92.48% | +2.66 | +2.58 | 13.60 | 0.000% | 0.000% |
| primary/endpoint/identical | 8 | 95.62% | 94.92% | +0.70 | +0.64 | 13.28 | 0.000% | 0.000% |
| primary/endpoint/swap_zero | 8 | 94.22% | 89.46% | +4.75 | +4.67 | 14.09 | 0.000% | 0.000% |
| primary/endpoint/uniform_2m | 8 | 88.87% | 85.64% | +3.23 | +3.14 | 16.01 | 0.000% | 0.000% |
| transfer/endpoint/conc_det_2m | 16 | 94.47% | 91.51% | +2.96 | +2.90 | 14.94 | 0.000% | 0.000% |
| transfer/endpoint/identical | 16 | 96.00% | 94.94% | +1.06 | +1.02 | 14.67 | 0.000% | 0.000% |
| transfer/endpoint/swap_zero | 16 | 93.60% | 86.67% | +6.93 | +6.86 | 15.51 | 0.000% | 0.000% |
| transfer/endpoint/uniform_2m | 16 | 85.74% | 81.45% | +4.29 | +4.22 | 16.95 | 0.000% | 0.001% |

- Historical settings below the guard: 1
  - `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap`
- Endpoints missed: []
- Cost bound misses: 0; cap misses: 0
- Directional checks: 648, misses 0; worst {"direction": "PASS", "limit": 0.013888888888888888, "ratio": 0.7905600686112122, "setting": "synthetic/noise70/200/3/loss4/independent", "upper": 0.010980000952933501}
- Overview: {"cost_upper_over20": 0, "max_launches": 41, "max_mean": 19.317466666666668, "max_upper": 19.3993422750938, "mean_over20": 0, "panel_noninferiority_misses": {"K10": 1}, "supported_overruns": 0, "wrong_upper_failures": 0}
- primary_simulation_pass: True
- historical_simulation_pass: False

| Setting | Draws | ARCI | K10 | Gap | Lower bound | Mean launches | Selected minus previous |
|---|---:|---:|---:|---:|---:|---:|---:|
| `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` | 300000 | 72.90% | 73.76% | −0.860 | −1.209 | 19.32 | +1.090 |
| `primary/oa-tool/200/3/identical/whole_round_bootstrap` | 300000 | 99.41% | 99.94% | −0.526 | −0.617 | 10.65 | +0.235 |
| `transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap` | 300000 | 99.56% | 99.99% | −0.429 | −0.509 | 11.02 | +0.188 |
| `transfer/an-tool-from401/100/3/identical/whole_round_bootstrap` | 300000 | 99.63% | 100.00% | −0.364 | −0.439 | 12.75 | +0.100 |
| `primary/an-tool/200/3/uniform_2m/whole_round_bootstrap` | 300000 | 99.82% | 99.94% | −0.118 | −0.181 | 10.85 | +0.066 |
| `transfer/oa-tool-from201/200/3/swap_zero/whole_round_bootstrap` | 300000 | 99.72% | 99.81% | −0.093 | −0.171 | 12.29 | +0.024 |
| `challenge/oa-tool/100/2/swap50/whole_round_bootstrap` | 300000 | 51.71% | 51.44% | +0.276 | −0.133 | 18.84 | +0.984 |
| `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` | 300000 | 99.92% | 99.98% | −0.064 | −0.112 | 11.53 | +0.040 |
| `primary/oa-tool/200/3/swap_zero/whole_round_bootstrap` | 300000 | 99.67% | 99.69% | −0.020 | −0.108 | 11.83 | +0.074 |
| `transfer/clinc/200/3/identical/whole_round_bootstrap` | 300000 | 99.94% | 100.00% | −0.058 | −0.100 | 10.09 | +0.016 |
| `transfer/clinc/200/3/swap_zero/whole_round_bootstrap` | 300000 | 99.93% | 99.96% | −0.029 | −0.077 | 11.15 | +0.018 |
| `transfer/clinc/200/3/conc_det_2m/whole_round_bootstrap` | 300000 | 99.97% | 100.00% | −0.023 | −0.059 | 10.51 | −0.005 |

#### Exact-margin error rates, selected map

| Layout | Bound guaranteed | Worst rate | Bound | Ratio | Settings above |
|---|---:|---:|---:|---:|---:|
| independent, 100 tasks, false PASS | yes | 1.552% | 2.500% | 0.62 | 0 |
| independent, 100 tasks, false BLOCK | yes | 1.557% | 2.500% | 0.62 | 0 |
| independent, 200 tasks, false PASS | yes | 0.947% | 1.389% | 0.68 | 0 |
| independent, 200 tasks, false BLOCK | yes | 1.328% | 2.000% | 0.66 | 0 |
| mixture50, 100 tasks, false PASS | no | 1.865% | 2.500% | 0.75 | 0 |
| mixture50, 100 tasks, false BLOCK | no | 1.778% | 2.500% | 0.71 | 0 |
| mixture50, 200 tasks, false PASS | no | 1.195% | 1.389% | 0.86 | 0 |
| mixture50, 200 tasks, false BLOCK | no | 1.818% | 2.000% | 0.91 | 0 |
| taskwise, 100 tasks, false PASS | yes | 1.622% | 2.500% | 0.65 | 0 |
| taskwise, 100 tasks, false BLOCK | yes | 1.572% | 2.500% | 0.63 | 0 |
| taskwise, 200 tasks, false PASS | yes | 0.937% | 1.389% | 0.67 | 0 |
| taskwise, 200 tasks, false BLOCK | yes | 1.348% | 2.000% | 0.67 | 0 |
| whole_round, 100 tasks, false PASS | no | 2.185% | 2.500% | 0.87 | 0 |
| whole_round, 100 tasks, false BLOCK | no | 2.208% | 2.500% | 0.88 | 0 |
| whole_round, 200 tasks, false PASS | no | 1.478% | 1.389% | 1.06 | 3 |
| whole_round, 200 tasks, false BLOCK | no | 2.262% | 2.000% | 1.13 | 2 |

Above bound: [{"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.014483333333333334, "ratio": 1.0428000000000002, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.014783333333333334, "ratio": 1.0644, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.01395, "ratio": 1.0044000000000002, "setting": "primary/oa-tool/200/3/uniform_m/whole_round", "tasks": 200}, {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.022616666666666667, "ratio": 1.1308333333333334, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.020016666666666665, "ratio": 1.0008333333333332, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}]

#### Exact-margin error rates, previous policy

| Layout | Bound guaranteed | Worst rate | Bound | Ratio | Settings above |
|---|---:|---:|---:|---:|---:|
| independent, 100 tasks, false PASS | yes | 1.478% | 2.500% | 0.59 | 0 |
| independent, 100 tasks, false BLOCK | yes | 1.505% | 2.500% | 0.60 | 0 |
| independent, 200 tasks, false PASS | yes | 0.918% | 1.389% | 0.66 | 0 |
| independent, 200 tasks, false BLOCK | yes | 1.257% | 2.000% | 0.63 | 0 |
| mixture50, 100 tasks, false PASS | no | 1.815% | 2.500% | 0.73 | 0 |
| mixture50, 100 tasks, false BLOCK | no | 1.718% | 2.500% | 0.69 | 0 |
| mixture50, 200 tasks, false PASS | no | 1.153% | 1.389% | 0.83 | 0 |
| mixture50, 200 tasks, false BLOCK | no | 1.735% | 2.000% | 0.87 | 0 |
| taskwise, 100 tasks, false PASS | yes | 1.547% | 2.500% | 0.62 | 0 |
| taskwise, 100 tasks, false BLOCK | yes | 1.537% | 2.500% | 0.61 | 0 |
| taskwise, 200 tasks, false PASS | yes | 0.917% | 1.389% | 0.66 | 0 |
| taskwise, 200 tasks, false BLOCK | yes | 1.302% | 2.000% | 0.65 | 0 |
| whole_round, 100 tasks, false PASS | no | 2.118% | 2.500% | 0.85 | 0 |
| whole_round, 100 tasks, false BLOCK | no | 2.152% | 2.500% | 0.86 | 0 |
| whole_round, 200 tasks, false PASS | no | 1.428% | 1.389% | 1.03 | 2 |
| whole_round, 200 tasks, false BLOCK | no | 2.168% | 2.000% | 1.08 | 1 |

Above bound: [{"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.013983333333333334, "ratio": 1.0068000000000001, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.014283333333333334, "ratio": 1.0284, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.021683333333333332, "ratio": 1.0841666666666665, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}]

#### Supplements (missing: [])

Critical values: {"100:2": {"K10@contract": 2.103}, "100:3": {"K10@contract": 2.088}, "200:2": {"K10@2.5%": 2.026, "K10@contract": 2.287}, "200:3": {"K10@2.5%": 2.021, "K10@contract": 2.295}}

**K10@2.5%** boundary: {"200:2": {"bound": 0.025, "cells": 21, "false_block": 0.01945, "false_pass": 0.02505, "plain_false_pass": 0.028366666666666665}, "200:3": {"bound": 0.025, "cells": 21, "false_block": 0.0195, "false_pass": 0.024183333333333334, "plain_false_pass": 0.0275}}

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| no_swap, 200 tasks, previous | 90 | 33.29% | 35.71% | −2.41 | −2.49 | 17.77 | 0.023% | 0.065% |
| no_swap, 200 tasks, selected | 90 | 34.26% | 35.71% | −1.45 | −1.53 | 18.33 | 0.023% | 0.065% |
| no_swap, 200 tasks, selected_against_plain_K10 | 90 | 34.26% | 37.50% | −3.25 | −3.32 | 18.33 | 0.023% | 0.079% |
| no_swap, all tasks, previous | 90 | 33.29% | 35.71% | −2.41 | −2.49 | 17.77 | 0.023% | 0.065% |
| no_swap, all tasks, selected | 90 | 34.26% | 35.71% | −1.45 | −1.53 | 18.33 | 0.023% | 0.065% |
| no_swap, all tasks, selected_against_plain_K10 | 90 | 34.26% | 37.50% | −3.25 | −3.32 | 18.33 | 0.023% | 0.079% |
| taskwise_no_swap, 200 tasks, previous | 30 | 33.04% | 36.02% | −2.98 | −3.11 | 17.83 | 0.017% | 0.058% |
| taskwise_no_swap, 200 tasks, selected | 30 | 34.01% | 36.02% | −2.01 | −2.14 | 18.40 | 0.018% | 0.058% |
| taskwise_no_swap, 200 tasks, selected_against_plain_K10 | 30 | 34.01% | 37.81% | −3.80 | −3.94 | 18.40 | 0.018% | 0.071% |
| taskwise_no_swap, all tasks, previous | 30 | 33.04% | 36.02% | −2.98 | −3.11 | 17.83 | 0.017% | 0.058% |
| taskwise_no_swap, all tasks, selected | 30 | 34.01% | 36.02% | −2.01 | −2.14 | 18.40 | 0.018% | 0.058% |
| taskwise_no_swap, all tasks, selected_against_plain_K10 | 30 | 34.01% | 37.81% | −3.80 | −3.94 | 18.40 | 0.018% | 0.071% |

**K10@contract** boundary: {"100:2": {"bound": 0.025, "cells": 25, "false_block": 0.015933333333333334, "false_pass": 0.02475, "plain_false_pass": 0.032466666666666665}, "100:3": {"bound": 0.025, "cells": 25, "false_block": 0.01625, "false_pass": 0.02385, "plain_false_pass": 0.030166666666666668}, "200:2": {"bound": 0.013888888888888888, "cells": 21, "false_block": 0.009716666666666667, "false_pass": 0.01395, "plain_false_pass": 0.028366666666666665}, "200:3": {"bound": 0.013888888888888888, "cells": 21, "false_block": 0.0095, "false_pass": 0.0132, "plain_false_pass": 0.0275}}

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| no_swap, 100 tasks, previous | 126 | 20.90% | 19.86% | +1.04 | +0.98 | 17.13 | 0.071% | 0.126% |
| no_swap, 100 tasks, selected | 126 | 21.73% | 19.86% | +1.88 | +1.82 | 17.76 | 0.073% | 0.126% |
| no_swap, 100 tasks, selected_against_plain_K10 | 126 | 21.73% | 23.02% | −1.28 | −1.34 | 17.76 | 0.073% | 0.191% |
| no_swap, 200 tasks, previous | 90 | 33.29% | 28.72% | +4.58 | +4.50 | 17.77 | 0.023% | 0.027% |
| no_swap, 200 tasks, selected | 90 | 34.26% | 28.72% | +5.54 | +5.46 | 18.33 | 0.023% | 0.027% |
| no_swap, 200 tasks, selected_against_plain_K10 | 90 | 34.26% | 37.50% | −3.25 | −3.32 | 18.33 | 0.023% | 0.079% |
| no_swap, all tasks, previous | 216 | 26.06% | 23.55% | +2.51 | +2.47 | 17.40 | 0.051% | 0.085% |
| no_swap, all tasks, selected | 216 | 26.95% | 23.55% | +3.40 | +3.36 | 18.00 | 0.052% | 0.085% |
| no_swap, all tasks, selected_against_plain_K10 | 216 | 26.95% | 29.05% | −2.10 | −2.15 | 18.00 | 0.052% | 0.145% |
| taskwise_no_swap, 100 tasks, previous | 42 | 21.06% | 19.88% | +1.18 | +1.08 | 17.14 | 0.081% | 0.132% |
| taskwise_no_swap, 100 tasks, selected | 42 | 21.90% | 19.88% | +2.02 | +1.92 | 17.77 | 0.083% | 0.132% |
| taskwise_no_swap, 100 tasks, selected_against_plain_K10 | 42 | 21.90% | 23.03% | −1.13 | −1.23 | 17.77 | 0.083% | 0.202% |
| taskwise_no_swap, 200 tasks, previous | 30 | 33.04% | 29.00% | +4.04 | +3.91 | 17.83 | 0.017% | 0.024% |
| taskwise_no_swap, 200 tasks, selected | 30 | 34.01% | 29.00% | +5.01 | +4.87 | 18.40 | 0.018% | 0.024% |
| taskwise_no_swap, 200 tasks, selected_against_plain_K10 | 30 | 34.01% | 37.81% | −3.80 | −3.94 | 18.40 | 0.018% | 0.071% |
| taskwise_no_swap, all tasks, previous | 72 | 26.05% | 23.68% | +2.37 | +2.29 | 17.43 | 0.054% | 0.087% |
| taskwise_no_swap, all tasks, selected | 72 | 26.95% | 23.68% | +3.26 | +3.18 | 18.03 | 0.056% | 0.087% |
| taskwise_no_swap, all tasks, selected_against_plain_K10 | 72 | 26.95% | 29.19% | −2.24 | −2.32 | 18.03 | 0.056% | 0.147% |

**Committed coin, expected credit**

| Group | Settings | Credit | Minus K10 | se | Minus deterministic | se |
|---|---:|---:|---:|---:|---:|---:|
| all | 432 | 25.79% | +5.17 | 0.006 | +0.86 | 0.001 |
| no_swap | 216 | 27.75% | −1.30 | 0.009 | +0.80 | 0.001 |
| with_swap | 216 | 23.82% | +11.64 | 0.009 | +0.93 | 0.001 |
| 100:2, all | 126 | 15.47% | +3.98 | 0.010 | +0.90 | 0.002 |
| 100:2, no_swap | 63 | 16.82% | −0.87 | 0.015 | +0.63 | 0.002 |
| 100:2, with_swap | 63 | 14.12% | +8.83 | 0.014 | +1.17 | 0.003 |
| 100:3, all | 126 | 26.15% | +7.21 | 0.013 | +1.04 | 0.002 |
| 100:3, no_swap | 63 | 28.34% | −0.01 | 0.018 | +1.07 | 0.003 |
| 100:3, with_swap | 63 | 23.96% | +14.43 | 0.018 | +1.01 | 0.003 |
| 200:2, all | 90 | 24.46% | +2.74 | 0.014 | +0.47 | 0.001 |
| 200:2, no_swap | 45 | 26.29% | −3.69 | 0.021 | +0.42 | 0.002 |
| 200:2, with_swap | 45 | 22.64% | +9.18 | 0.020 | +0.52 | 0.002 |
| 200:3, all | 90 | 41.05% | +6.40 | 0.016 | +0.97 | 0.003 |
| 200:3, no_swap | 45 | 43.69% | −1.34 | 0.021 | +1.05 | 0.004 |
| 200:3, with_swap | 45 | 38.41% | +14.14 | 0.023 | +0.89 | 0.004 |
| 100, all | 252 | 20.81% | +5.60 | 0.008 | +0.97 | 0.001 |
| 100, no_swap | 126 | 22.58% | −0.44 | 0.012 | +0.85 | 0.002 |
| 100, with_swap | 126 | 19.04% | +11.63 | 0.011 | +1.09 | 0.002 |
| 200, all | 180 | 32.76% | +4.57 | 0.011 | +0.72 | 0.002 |
| 200, no_swap | 90 | 34.99% | −2.51 | 0.015 | +0.73 | 0.002 |
| 200, with_swap | 90 | 30.52% | +11.66 | 0.015 | +0.70 | 0.002 |

Historical: {"cells": 144, "credit": 0.9330106872328654, "draws": 43200000, "minus_K10": {"delta": 0.04025302519582838, "se": 3.733368226841813e-05}, "minus_policy": {"delta": 0.0014711501958283772, "se": 3.5892170058007884e-06}, "raw_credit": 0.9330136707564098}

#### Coin exact-margin rates

| Layout | Bound guaranteed | Worst rate | Bound | Ratio | Settings above |
|---|---:|---:|---:|---:|---:|
| independent, 100 tasks, false PASS | yes | 2.151% | 2.500% | 0.86 | 0 |
| independent, 100 tasks, false BLOCK | yes | 2.014% | 2.500% | 0.81 | 0 |
| independent, 200 tasks, false PASS | yes | 1.089% | 1.389% | 0.78 | 0 |
| independent, 200 tasks, false BLOCK | yes | 1.696% | 2.000% | 0.85 | 0 |
| mixture50, 100 tasks, false PASS | no | 2.260% | 2.500% | 0.90 | 0 |
| mixture50, 100 tasks, false BLOCK | no | 2.223% | 2.500% | 0.89 | 0 |
| mixture50, 200 tasks, false PASS | no | 1.414% | 1.389% | 1.02 | 1 |
| mixture50, 200 tasks, false BLOCK | no | 1.941% | 2.000% | 0.97 | 0 |
| taskwise, 100 tasks, false PASS | yes | 2.078% | 2.500% | 0.83 | 0 |
| taskwise, 100 tasks, false BLOCK | yes | 2.030% | 2.500% | 0.81 | 0 |
| taskwise, 200 tasks, false PASS | yes | 1.175% | 1.389% | 0.85 | 0 |
| taskwise, 200 tasks, false BLOCK | yes | 1.670% | 2.000% | 0.84 | 0 |
| whole_round, 100 tasks, false PASS | no | 2.584% | 2.500% | 1.03 | 1 |
| whole_round, 100 tasks, false BLOCK | no | 2.552% | 2.500% | 1.02 | 2 |
| whole_round, 200 tasks, false PASS | no | 1.666% | 1.389% | 1.20 | 4 |
| whole_round, 200 tasks, false BLOCK | no | 2.379% | 2.000% | 1.19 | 4 |

Coin settings above bound: 12
  - {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "mixture50", "rate": 0.014137649820607508, "ratio": 1.0179107870837407, "setting": "primary/oa-tool/200/3/uniform_m/mixture50", "tasks": 200}
  - {"bound": 0.025, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.025840575324447664, "ratio": 1.0336230129779065, "setting": "transfer/clinc/100/3/uniform_m/whole_round", "tasks": 100}
  - {"bound": 0.025, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.02511515723322926, "ratio": 1.0046062893291703, "setting": "transfer/clinc/100/2/uniform_m/whole_round", "tasks": 100}
  - {"bound": 0.025, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.02551757660025066, "ratio": 1.0207030640100263, "setting": "transfer/clinc/100/3/uniform_m/whole_round", "tasks": 100}
  - {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.015794503445347864, "ratio": 1.1372042480650464, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.016660513480749383, "ratio": 1.1995569706139557, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.01629290248613119, "ratio": 1.1730889790014456, "setting": "primary/oa-tool/200/3/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.013888888888888888, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.016663075515516674, "ratio": 1.1997414371172006, "setting": "transfer/an-tool-from201/200/3/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.02378873097421275, "ratio": 1.1894365487106375, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.02357492846970743, "ratio": 1.1787464234853715, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.0229283822428259, "ratio": 1.146419112141295, "setting": "primary/oa-tool/200/3/uniform_m/whole_round", "tasks": 200}
  - {"bound": 0.02, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.02233090494218788, "ratio": 1.116545247109394, "setting": "transfer/an-tool-from201/200/3/uniform_m/whole_round", "tasks": 200}

**1/40 at 200 tasks**

| Group | Settings | ARCI correct | K10 correct | Gap (points) | Lower bound | Mean launches | ARCI wrong | K10 wrong |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All, 1/40 | 180 | 38.18% | 28.19% | +9.99 | +9.93 | 19.51 | 0.035% | 0.046% |
| All, registered capitals | 180 | 32.04% | 28.19% | +3.85 | +3.80 | 18.30 | 0.018% | 0.046% |
| No swaps, 1/40 | 90 | 40.23% | 37.50% | +2.72 | +2.65 | 19.31 | 0.045% | 0.079% |
| No swaps, registered capitals | 90 | 34.26% | 37.50% | −3.25 | −3.32 | 18.33 | 0.023% | 0.079% |
| With swaps, 1/40 | 90 | 36.12% | 18.87% | +17.26 | +17.16 | 19.70 | 0.024% | 0.013% |
| With swaps, registered capitals | 90 | 29.82% | 18.87% | +10.95 | +10.87 | 18.27 | 0.013% | 0.013% |

Cost: {"max_launches": 41, "peak_mean": 21.291966666666667, "peak_upper": 21.522465219049902, "peak_upper_setting": "transfer/an-tool-from201/200/2/swap_near_above/taskwise", "upper_over_20": 94}
Directional checks 304, misses 0, worst {"direction": "PASS", "ratio": 0.805481472972462, "setting": "synthetic/noise70/200/3/loss4/independent", "upper": 0.02013703682431155}

#### 1/40 exact-margin rates

| Layout | Bound guaranteed | Worst rate | Bound | Ratio | Settings above |
|---|---:|---:|---:|---:|---:|
| independent, 200 tasks, false PASS | yes | 1.770% | 2.500% | 0.71 | 0 |
| independent, 200 tasks, false BLOCK | yes | 1.692% | 2.500% | 0.68 | 0 |
| mixture50, 200 tasks, false PASS | no | 2.213% | 2.500% | 0.89 | 0 |
| mixture50, 200 tasks, false BLOCK | no | 2.263% | 2.500% | 0.91 | 0 |
| taskwise, 200 tasks, false PASS | yes | 1.737% | 2.500% | 0.69 | 0 |
| taskwise, 200 tasks, false BLOCK | yes | 1.690% | 2.500% | 0.68 | 0 |
| whole_round, 200 tasks, false PASS | no | 2.818% | 2.500% | 1.13 | 3 |
| whole_round, 200 tasks, false BLOCK | no | 2.740% | 2.500% | 1.10 | 2 |

Above bound: [{"bound": 0.025, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.026033333333333332, "ratio": 1.0413333333333332, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.025, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.028183333333333335, "ratio": 1.1273333333333333, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.025, "bound_guaranteed": false, "direction": "PASS", "layout": "whole_round", "rate": 0.025116666666666666, "ratio": 1.0046666666666666, "setting": "primary/oa-tool/200/3/uniform_m/whole_round", "tasks": 200}, {"bound": 0.025, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.0274, "ratio": 1.0959999999999999, "setting": "primary/oa-tool/200/2/uniform_m/whole_round", "tasks": 200}, {"bound": 0.025, "bound_guaranteed": false, "direction": "BLOCK", "layout": "whole_round", "rate": 0.025916666666666668, "ratio": 1.0366666666666666, "setting": "transfer/an-tool-from201/200/2/uniform_m/whole_round", "tasks": 200}]

**Precision run** (['transfer/an-tool-from401/100/3/identical/whole_round_bootstrap', 'primary/oa-tool/200/3/identical/whole_round_bootstrap', 'transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap'])

| Setting | Leg | Draws | Gap | se | Lower bound | Clears the guard |
|---|---|---:|---:|---:|---:|---:|
| `transfer/an-tool-from401/100/3/identical/whole_round_bootstrap` | selected | 3,000,000 | −0.274 | 0.003 | −0.291 | True |
| `transfer/an-tool-from401/100/3/identical/whole_round_bootstrap` | previous | 3,000,000 | −0.378 | 0.004 | −0.398 | True |
| `primary/oa-tool/200/3/identical/whole_round_bootstrap` | selected | 3,000,000 | −0.296 | 0.004 | −0.316 | True |
| `primary/oa-tool/200/3/identical/whole_round_bootstrap` | previous | 3,000,000 | −0.528 | 0.005 | −0.553 | True |
| `transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap` | selected | 3,000,000 | −0.247 | 0.003 | −0.263 | True |
| `transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap` | previous | 3,000,000 | −0.427 | 0.004 | −0.448 | True |

**Out-of-family suite** (apex-oof/1, 4,720,000 draws, evidence True)

Equal family weight: {"K10": {"correct": 0.4425366390306122, "mean_launches": 20.0}, "apex": {"correct": 0.43171530612244896, "mean_launches": 16.089507321428574}, "slack_stop": {"correct": 0.42349441964285717, "mean_launches": 15.619954665178572}}

| Family | Leg | Cells | Correct | Wrong | Mean launches | Peak mean | Worst false PASS | Worst false BLOCK |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| concentrated | K10 | 20 | 70.08% | 0.004% | 20.00 | 20.00 |  |  |
| concentrated | apex | 20 | 75.65% | 0.001% | 18.91 | 31.01 |  |  |
| concentrated | slack_stop | 20 | 75.41% | 0.001% | 18.82 | 30.76 |  |  |
| concentrated | gaps |  | apex minus K10 +5.57 | slack minus K10 +5.34 | apex minus slack +0.24 |  |  |  |
| intermittent | K10 | 8 | 30.89% | 0.010% | 20.00 | 20.00 |  |  |
| intermittent | apex | 8 | 28.49% | 0.004% | 18.94 | 22.53 |  |  |
| intermittent | slack_stop | 8 | 27.15% | 0.004% | 18.37 | 22.54 |  |  |
| intermittent | gaps |  | apex minus K10 −2.40 | slack minus K10 −3.74 | apex minus slack +1.34 |  |  |  |
| loss_curve | K10 | 128 | 54.82% | 0.080% | 20.00 | 20.00 | 3.80% | 2.33% |
| loss_curve | apex | 128 | 50.95% | 0.028% | 16.02 | 23.67 | 1.65% | 1.53% |
| loss_curve | slack_stop | 128 | 49.72% | 0.026% | 15.51 | 22.24 | 1.60% | 1.50% |
| loss_curve | gaps |  | apex minus K10 −3.87 | slack minus K10 −5.09 | apex minus slack +1.22 |  |  |  |
| missing | K10 | 16 | 44.55% | 0.021% | 20.00 | 20.00 |  |  |
| missing | apex | 16 | 0.09% | 0.000% | 7.38 | 8.89 |  |  |
| missing | slack_stop | 16 | 0.09% | 0.000% | 6.95 | 8.42 |  |  |
| missing | gaps |  | apex minus K10 −44.46 | slack minus K10 −44.46 | apex minus slack +0.00 |  |  |  |
| shared | K10 | 16 | 6.68% | 0.005% | 20.00 | 20.00 |  |  |
| shared | apex | 16 | 29.53% | 0.031% | 17.15 | 19.86 |  |  |
| shared | slack_stop | 16 | 28.21% | 0.030% | 16.59 | 19.36 |  |  |
| shared | gaps |  | apex minus K10 +22.85 | slack minus K10 +21.53 | apex minus slack +1.32 |  |  |  |
| swap_size | K10 | 32 | 15.81% | 0.034% | 20.00 | 20.00 |  |  |
| swap_size | apex | 32 | 22.97% | 0.020% | 17.47 | 23.40 |  |  |
| swap_size | slack_stop | 32 | 21.48% | 0.018% | 16.33 | 22.50 |  |  |
| swap_size | gaps |  | apex minus K10 +7.16 | slack minus K10 +5.67 | apex minus slack +1.49 |  |  |  |
| unbalanced | K10 | 16 | 86.95% | 0.000% | 20.00 | 20.00 | 0.88% | 0.80% |
| unbalanced | apex | 16 | 94.52% | 0.000% | 16.77 | 21.76 | 0.92% | 0.90% |
| unbalanced | slack_stop | 16 | 94.38% | 0.000% | 16.76 | 22.98 | 0.90% | 0.88% |
| unbalanced | gaps |  | apex minus K10 +7.57 | slack minus K10 +7.43 | apex minus slack +0.14 |  |  |  |

Cells with selected mean above 20 launches: 29 of 236
  - `concentrated/A/200/2/6/lose6` selected 31.01, previous 30.76
  - `concentrated/B/100/2/6/lose3` selected 28.53, previous 29.20
  - `concentrated/B/100/2/2/lose1` selected 26.32, previous 25.55
  - `concentrated/A/200/2/2/lose2` selected 24.21, previous 23.31
  - `loss_curve/D/100/2/6` selected 23.67, previous 22.24
  - `swap_size/B/200/2/5/swap4` selected 23.40, previous 22.50
  - `swap_size/B/200/2/2/swap4` selected 23.32, previous 22.41
  - `concentrated/B/200/2/2/lose2` selected 23.04, previous 22.86
  - `swap_size/B/100/2/2/swap2` selected 22.91, previous 22.21
  - `intermittent/B/200/2/2/swap8` selected 22.53, previous 22.54

#### Selection

- maps ranked: 7200; passes all: True
- criteria of the selected map: {"first_failure": null, "guard": -0.004383422973973549, "guard_setting": "transfer/an-tool-from201/200/3/uniform_2m/whole_round_bootstrap", "historical": 0.03864513888888889, "no_swap": -0.020830555555555557, "passes": [true, true, true, true], "peak": 19.5819, "peak_setting": "transfer/an-tool-from401/100/3/swap_near_above/whole_round", "rank": 1, "selected": {"100:2": "plus(3,5)", "100:3": "plus(6,-12)", "200:2": "plus(2,-3)", "200:3": "plus(8,-6)"}, "stress": 0.043172453703703706, "violations": [0.0, 0.0, 0.0, 0.0], "weakest_endpoint": 0.00954375, "weakest_endpoint_name": "primary/endpoint/identical", "with_swap": 0.10717546296296296}
- previous policy's map: {"first_failure": 3, "guard": -0.010302284809719493, "guard_setting": "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "historical": 0.03528229166666667, "no_swap": -0.029838194444444445, "passes": [true, true, false, true], "peak": 19.3194, "peak_setting": "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "rank": 7200, "selected": {"100:2": "slack_stop", "100:3": "slack_stop", "200:2": "slack_stop", "200:3": "slack_stop"}, "stress": 0.03484837962962963, "violations": [0.0, 0.0, 0.005802284809719493, 0.0], "weakest_endpoint": 0.007325, "weakest_endpoint_name": "primary/endpoint/identical", "with_swap": 0.0995349537037037}
- second stage: {"contention": {"100:2": ["slack_stop", "plus(0,0)", "shift(2,0)", "shift(2,6)", "plus(5,-12)", "plus(4,-2)", "plus(3,5)", "shift(2,2)"], "100:3": ["slack_stop", "plus(0,0)", "shift(4,-1)", "shift(3,12)", "shift(4,14)", "shift(5,14)", "plus(2,-11)", "plus(4,-10)", "plus(6,-12)", "shift(5,5)"], "200:2": ["slack_stop", "plus(0,0)", "shift(2,11)", "shift(3,16)", "shift(5,13)", "shift(6,16)", "plus(-3,-4)", "plus(-1,-2)", "plus(2,-3)", "shift(6,6)"], "200:3": ["slack_stop", "plus(0,0)", "shift(3,-2)", "shift(6,-3)", "shift(11,-8)", "plus(-2,8)", "plus(2,2)", "plus(8,-6)", "shift(3,3)"]}, "draws": 12920000, "only_by_estimate": ["transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap"], "settings": ["challenge/oa-tool/100/2/swap50/whole_round_bootstrap", "transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap", "transfer/oa-tool-from201/100/2/uniform_2m/whole_round_bootstrap", "transfer/an-tool-from401/100/2/identical/whole_round_bootstrap", "primary/an-tool/100/3/uniform_2m/whole_round_bootstrap", "transfer/oa-tool-from401/100/3/identical/whole_round_bootstrap", "transfer/an-tool-from401/100/3/identical/whole_round_bootstrap", "challenge/oa-tool/200/2/swap50/whole_round_bootstrap", "challenge/an-tool/200/2/swap50/whole_round_bootstrap", "transfer/an-tool-from201/200/2/identical/whole_round_bootstrap", "primary/oa-tool/200/3/identical/whole_round_bootstrap", "primary/oa-tool/200/3/swap_zero/whole_round_bootstrap", "challenge/oa-tool/200/3/mixed1/whole_round_bootstra
- deep: ['transfer/an-tool-from401/100/3/identical/whole_round_bootstrap', 'primary/oa-tool/200/3/identical/whole_round_bootstrap', 'transfer/oa-tool-from201/200/3/identical/whole_round_bootstrap']

100:2

| Candidate | Peak cost | 432 gap | No-swap gap | Worst guard bound | Setting |
|---|---:|---:|---:|---:|---:|
| plus(0,0) | 19.432 | +2.86 | −1.63 | −0.387 | `transfer/an-tool-from401/100/2/identical/whole_round_bootstrap` |
| plus(3,5) | 19.557 | +3.09 | −1.44 | −0.316 | `primary/an-tool/100/2/conc_det_2m/whole_round_bootstrap` |
| plus(4,-2) | 19.494 | +3.02 | −1.50 | −0.320 | `transfer/an-tool-from401/100/2/identical/whole_round_bootstrap` |
| plus(5,-12) | 19.379 | +2.85 | −1.64 | −0.665 | `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` |
| shift(2,0) | 19.406 | +2.54 | −2.04 | −0.816 | `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` |
| shift(2,2) | 19.438 | +2.59 | −2.00 | −0.697 | `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` |
| shift(2,6) | 19.515 | +2.68 | −1.92 | −0.471 | `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` |
| slack_stop | 19.319 | +2.44 | −2.14 | −1.030 | `transfer/oa-tool-from201/100/2/identical/whole_round_bootstrap` |


100:3

| Candidate | Peak cost | 432 gap | No-swap gap | Worst guard bound | Setting |
|---|---:|---:|---:|---:|---:|
| plus(0,0) | 19.444 | +5.97 | −1.34 | −0.346 | `transfer/an-tool-from401/100/3/identical/whole_round_bootstrap` |
| plus(2,-11) | 19.324 | +5.85 | −1.43 | −0.340 | `challenge/an-tool/100/3/swap90/whole_round_bootstrap` |
| plus(4,-10) | 19.495 | +6.06 | −1.21 | −0.443 | `transfer/oa-tool-from401/100/3/identical/whole_round_bootstrap` |
| plus(6,-12) | 19.582 | +6.18 | −1.09 | −0.419 | `transfer/oa-tool-from401/100/3/identical/whole_round_bootstrap` |
| shift(3,12) | 19.350 | +5.92 | −1.38 | −0.375 | `challenge/an-tool/100/3/swap95/whole_round_bootstrap` |
| shift(4,-1) | 19.245 | +5.64 | −1.68 | −0.378 | `primary/an-tool/100/3/uniform_2m/whole_round_bootstrap` |
| shift(4,14) | 19.481 | +6.08 | −1.22 | −0.375 | `challenge/an-tool/100/3/swap95/whole_round_bootstrap` |
| shift(5,14) | 19.572 | +6.19 | −1.11 | −0.366 | `challenge/an-tool/100/3/swap95/whole_round_bootstrap` |
| shift(5,5) | 19.429 | +5.93 | −1.38 | −0.366 | `challenge/an-tool/100/3/swap95/whole_round_bootstrap` |
| slack_stop | 19.187 | +5.24 | −2.08 | −0.430 | `transfer/oa-tool-from401/100/3/identical/whole_round_bootstrap` |


200:2

| Candidate | Peak cost | 432 gap | No-swap gap | Worst guard bound | Setting |
|---|---:|---:|---:|---:|---:|
| plus(-1,-2) | 19.398 | +2.13 | −4.24 | −0.432 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| plus(-3,-4) | 19.303 | +1.95 | −4.40 | −0.432 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| plus(0,0) | 19.500 | +2.24 | −4.14 | −0.436 | `challenge/oa-tool/200/2/swap50/whole_round_bootstrap` |
| plus(2,-3) | 19.507 | +2.30 | −4.08 | −0.400 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| shift(2,11) | 19.352 | +1.94 | −4.61 | −0.440 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| shift(3,16) | 19.415 | +2.13 | −4.44 | −0.440 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| shift(5,13) | 19.454 | +2.22 | −4.33 | −0.440 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| shift(6,16) | 19.567 | +2.37 | −4.20 | −0.440 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| shift(6,6) | 19.427 | +2.13 | −4.41 | −0.440 | `transfer/an-tool-from201/200/2/identical/whole_round_bootstrap` |
| slack_stop | 19.205 | +1.49 | −5.02 | −0.376 | `challenge/an-tool/200/2/swap75/whole_round_bootstrap` |


200:3

| Candidate | Peak cost | 432 gap | No-swap gap | Worst guard bound | Setting |
|---|---:|---:|---:|---:|---:|
| plus(-2,8) | 19.319 | +5.19 | −2.62 | −0.434 | `transfer/clinc/200/3/swap_zero/whole_round_bootstrap` |
| plus(0,0) | 19.334 | +5.16 | −2.65 | −0.442 | `challenge/oa-tool/200/3/swap95/whole_round_bootstrap` |
| plus(2,2) | 19.404 | +5.32 | −2.50 | −0.443 | `transfer/clinc/200/3/conc_det_2m/whole_round_bootstrap` |
| plus(8,-6) | 19.502 | +5.45 | −2.37 | −0.438 | `transfer/an-tool-from201/200/3/uniform_2m/whole_round_bootstrap` |
| shift(11,-8) | 19.445 | +4.89 | −2.97 | −0.425 | `transfer/clinc/200/3/conc_det_2m/whole_round_bootstrap` |
| shift(3,-2) | 19.251 | +4.63 | −3.24 | −0.507 | `primary/oa-tool/200/3/identical/whole_round_bootstrap` |
| shift(3,3) | 19.391 | +4.81 | −3.07 | −0.504 | `primary/oa-tool/200/3/identical/whole_round_bootstrap` |
| shift(6,-3) | 19.349 | +4.80 | −3.07 | −0.449 | `primary/oa-tool/200/3/swap_zero/whole_round_bootstrap` |
| slack_stop | 19.152 | +4.49 | −3.39 | −0.591 | `primary/oa-tool/200/3/identical/whole_round_bootstrap` |

