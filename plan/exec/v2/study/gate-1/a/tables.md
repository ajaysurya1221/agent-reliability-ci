# Gate-1 tables

## Criteria

Part K, 5 runs per side, pooled. The registered criteria are those of `scaled_1`; the other rows are secondary.

| Stakes | G1: largest of four shares | G1 | G2: largest of twelve shares | G2 | G3: blocks a 5-point loss, 500 tasks | G3 | G4: blocks a 10-point loss, 50 tasks | shipped blocks | G4 |
|---|---|---|---|---|---|---|---|---|---|
| shipped | 13 of 2400 (0.54%) | met | 125 of 24000 (0.52%) | met | 1522 of 2400 (63.42%) | NOT met | 9530 of 18800 (50.69%) | 9530 of 18800 (50.69%) | met |
| wide | 9 of 2400 (0.38%) | met | 9 of 1800 (0.50%) | met | 1704 of 2400 (71.00%) | NOT met | 7884 of 18800 (41.94%) | 9530 of 18800 (50.69%) | NOT met |
| scaled_1 | 141 of 24000 (0.59%) | met | 18 of 1800 (1.00%) | met | 1914 of 2400 (79.75%) | NOT met | 10525 of 18800 (55.98%) | 9530 of 18800 (50.69%) | met |
| scaled_2 | 21 of 2400 (0.88%) | met | 18 of 1800 (1.00%) | met | 1922 of 2400 (80.08%) | NOT met | 10286 of 18800 (54.71%) | 9530 of 18800 (50.69%) | met |
| scaled_3 | 16 of 2400 (0.67%) | met | 17 of 1800 (0.94%) | met | 1868 of 2400 (77.83%) | NOT met | 10051 of 18800 (53.46%) | 9530 of 18800 (50.69%) | met |

Bars: G1 and G2 at most 2.5% each; G3 at least 1,935 of 2,400; G4 at least the shipped share minus 3 points.

## Part K: gates

B = BLOCK, P = PASS, U = undecided.

### 500 tasks, 1 run per side

Comparisons: no loss 1080, 2-point 1080, 5-point 1080, 10-point 810.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 43.61% / 56.39% | 0.09% / 10.56% / 89.35% | 10.37% / 0.19% / 89.44% | 81.48% / 0.00% / 18.52% |
| ARCI, wide stakes | 0.00% / 37.69% / 62.31% | 0.09% / 8.06% / 91.85% | 8.43% / 0.09% / 91.48% | 77.65% / 0.00% / 22.35% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 51.39% / 48.61% | 0.19% / 15.28% / 84.54% | 13.33% / 0.46% / 86.20% | 86.54% / 0.00% / 13.46% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 48.98% / 51.02% | 0.19% / 13.52% / 86.30% | 13.33% / 0.28% / 86.39% | 83.95% / 0.00% / 16.05% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 48.98% / 51.02% | 0.09% / 13.24% / 86.67% | 11.67% / 0.28% / 88.06% | 83.46% / 0.00% / 16.54% |
| Two-margin paired test, one look | 0.09% / 77.59% / 22.31% | 3.61% / 38.15% / 58.24% | 38.33% / 3.15% / 58.52% | 96.91% / 0.00% / 3.09% |
| Two-margin paired test after every round, corrected for the looks | 0.09% / 77.59% / 22.31% | 3.61% / 38.15% / 58.24% | 38.33% / 3.15% / 58.52% | 96.91% / 0.00% / 3.09% |
| Two-margin t test on run scores, one look | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |

### 500 tasks, 2 runs per side

Comparisons: no loss 2400, 2-point 2400, 5-point 2400, 10-point 1800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 80.88% / 19.12% | 0.33% / 29.79% / 69.88% | 27.08% / 0.25% / 72.67% | 98.72% / 0.00% / 1.28% |
| ARCI, wide stakes | 0.00% / 79.33% / 20.67% | 0.29% / 26.67% / 73.04% | 22.96% / 0.25% / 76.79% | 98.61% / 0.00% / 1.39% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 86.00% / 14.00% | 0.54% / 38.46% / 61.00% | 33.38% / 0.50% / 66.12% | 99.67% / 0.00% / 0.33% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 85.17% / 14.83% | 0.58% / 36.71% / 62.71% | 34.00% / 0.46% / 65.54% | 99.50% / 0.00% / 0.50% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 84.29% / 15.71% | 0.46% / 35.46% / 64.08% | 31.54% / 0.38% / 68.08% | 99.39% / 0.00% / 0.61% |
| Two-margin paired test, one look | 0.00% / 95.96% / 4.04% | 2.96% / 65.42% / 31.62% | 57.62% / 2.29% / 40.08% | 99.94% / 0.00% / 0.06% |
| Two-margin paired test after every round, corrected for the looks | 0.04% / 93.62% / 6.33% | 2.75% / 58.67% / 38.58% | 52.25% / 2.12% / 45.62% | 99.89% / 0.00% / 0.11% |
| Two-margin t test on run scores, one look | 0.04% / 50.08% / 49.88% | 2.17% / 24.58% / 73.25% | 23.42% / 1.12% / 75.46% | 75.39% / 0.00% / 24.61% |

### 500 tasks, 3 runs per side

Comparisons: no loss 2400, 2-point 2400, 5-point 2400, 10-point 1800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 90.67% / 9.33% | 0.50% / 43.25% / 56.25% | 45.54% / 0.38% / 54.08% | 100.00% / 0.00% / 0.00% |
| ARCI, wide stakes | 0.00% / 92.00% / 8.00% | 0.29% / 43.75% / 55.96% | 44.21% / 0.38% / 55.42% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 96.21% / 3.79% | 0.71% / 55.38% / 43.92% | 55.38% / 0.75% / 43.88% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 95.33% / 4.67% | 0.79% / 54.29% / 44.92% | 55.12% / 0.83% / 44.04% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 95.33% / 4.67% | 0.71% / 53.00% / 46.29% | 53.42% / 0.75% / 45.83% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test, one look | 0.00% / 99.29% / 0.71% | 2.96% / 76.46% / 20.58% | 77.12% / 2.96% / 19.92% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test after every round, corrected for the looks | 0.08% / 98.17% / 1.75% | 2.17% / 68.12% / 29.71% | 67.42% / 2.29% / 30.29% | 100.00% / 0.00% / 0.00% |
| Two-margin t test on run scores, one look | 0.00% / 90.00% / 10.00% | 2.42% / 50.08% / 47.50% | 51.00% / 1.83% / 47.17% | 99.78% / 0.00% / 0.22% |

### 500 tasks, 5 runs per side

Comparisons: no loss 2400, 2-point 2400, 5-point 2400, 10-point 1800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 97.50% / 2.50% | 0.42% / 60.88% / 38.71% | 63.42% / 0.33% / 36.25% | 100.00% / 0.00% / 0.00% |
| ARCI, wide stakes | 0.00% / 99.67% / 0.33% | 0.33% / 70.92% / 28.75% | 71.00% / 0.33% / 28.67% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 99.92% / 0.08% | 0.42% / 81.04% / 18.54% | 79.75% / 0.79% / 19.46% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 99.83% / 0.17% | 0.54% / 79.62% / 19.83% | 80.08% / 0.96% / 18.96% | 100.00% / 0.00% / 0.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 99.83% / 0.17% | 0.42% / 78.54% / 21.04% | 77.83% / 0.83% / 21.33% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test, one look | 0.00% / 100.00% / 0.00% | 2.88% / 92.46% / 4.67% | 92.00% / 2.88% / 5.12% | 100.00% / 0.00% / 0.00% |
| Two-margin paired test after every round, corrected for the looks | 0.00% / 99.96% / 0.04% | 1.71% / 84.67% / 13.62% | 83.46% / 1.71% / 14.83% | 100.00% / 0.00% / 0.00% |
| Two-margin t test on run scores, one look | 0.00% / 100.00% / 0.00% | 2.42% / 82.75% / 14.83% | 83.62% / 1.83% / 14.54% | 100.00% / 0.00% / 0.00% |

### 50 tasks, 1 run per side

Comparisons: no loss 10800, 2-point 10800, 5-point 10800, 10-point 8460.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.33% / 99.67% | 0.02% / 0.10% / 99.88% | 0.13% / 0.03% / 99.84% | 0.92% / 0.00% / 99.08% |
| ARCI, wide stakes | 0.00% / 0.09% / 99.91% | 0.02% / 0.06% / 99.93% | 0.02% / 0.01% / 99.97% | 0.19% / 0.00% / 99.81% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 1.05% / 98.95% | 0.07% / 0.47% / 99.45% | 0.26% / 0.10% / 99.64% | 2.29% / 0.00% / 97.71% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 1.05% / 98.95% | 0.07% / 0.47% / 99.45% | 0.26% / 0.10% / 99.64% | 2.29% / 0.00% / 97.71% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 1.05% / 98.95% | 0.07% / 0.47% / 99.45% | 0.26% / 0.10% / 99.64% | 2.29% / 0.00% / 97.71% |
| Two-margin paired test, one look | 0.96% / 15.79% / 83.25% | 2.36% / 8.43% / 89.21% | 6.73% / 3.03% / 90.24% | 22.81% / 0.30% / 76.89% |
| Two-margin paired test after every round, corrected for the looks | 0.96% / 15.79% / 83.25% | 2.36% / 8.43% / 89.21% | 6.73% / 3.03% / 90.24% | 22.81% / 0.30% / 76.89% |
| Two-margin t test on run scores, one look | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |

### 50 tasks, 2 runs per side

Comparisons: no loss 24000, 2-point 24000, 5-point 24000, 10-point 18800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.03% / 3.79% / 96.18% | 0.14% / 1.18% / 98.68% | 0.95% / 0.17% / 98.88% | 10.66% / 0.01% / 89.32% |
| ARCI, wide stakes | 0.02% / 1.71% / 98.28% | 0.05% / 0.43% / 99.52% | 0.33% / 0.06% / 99.62% | 5.23% / 0.00% / 94.77% |
| ARCI, scaled stake (c = 1), the headline rule | 0.06% / 6.52% / 93.42% | 0.27% / 2.25% / 97.48% | 1.59% / 0.33% / 98.09% | 15.01% / 0.02% / 84.97% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.06% / 6.52% / 93.42% | 0.27% / 2.25% / 97.48% | 1.59% / 0.33% / 98.09% | 15.01% / 0.02% / 84.97% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.04% / 5.85% / 94.10% | 0.25% / 1.97% / 97.78% | 1.38% / 0.28% / 98.35% | 13.63% / 0.02% / 86.36% |
| Two-margin paired test, one look | 0.58% / 25.51% / 73.90% | 2.12% / 12.05% / 85.83% | 8.65% / 2.69% / 88.67% | 36.70% / 0.11% / 63.20% |
| Two-margin paired test after every round, corrected for the looks | 0.68% / 21.30% / 78.03% | 1.88% / 10.10% / 88.02% | 6.62% / 2.52% / 90.86% | 30.65% / 0.16% / 69.18% |
| Two-margin t test on run scores, one look | 1.01% / 11.69% / 87.30% | 2.33% / 6.55% / 91.12% | 6.44% / 2.11% / 91.45% | 18.21% / 0.23% / 81.55% |

### 50 tasks, 3 runs per side

Comparisons: no loss 24000, 2-point 24000, 5-point 24000, 10-point 18800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.03% / 9.70% / 90.27% | 0.24% / 2.83% / 96.93% | 2.33% / 0.29% / 97.38% | 25.99% / 0.00% / 74.01% |
| ARCI, wide stakes | 0.00% / 5.45% / 94.55% | 0.08% / 1.40% / 98.52% | 1.06% / 0.14% / 98.80% | 17.71% / 0.00% / 82.29% |
| ARCI, scaled stake (c = 1), the headline rule | 0.07% / 13.13% / 86.80% | 0.43% / 4.26% / 95.31% | 3.62% / 0.51% / 95.87% | 31.30% / 0.02% / 68.69% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.07% / 13.70% / 86.23% | 0.43% / 4.45% / 95.12% | 3.63% / 0.51% / 95.86% | 31.30% / 0.02% / 68.68% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.04% / 11.91% / 88.05% | 0.36% / 3.75% / 95.89% | 3.12% / 0.43% / 96.45% | 29.67% / 0.00% / 70.33% |
| Two-margin paired test, one look | 0.40% / 34.58% / 65.01% | 2.13% / 15.33% / 82.53% | 11.88% / 2.71% / 85.41% | 53.50% / 0.05% / 46.45% |
| Two-margin paired test after every round, corrected for the looks | 0.32% / 27.06% / 72.62% | 1.37% / 12.00% / 86.63% | 7.30% / 2.38% / 90.33% | 39.19% / 0.15% / 60.66% |
| Two-margin t test on run scores, one look | 0.55% / 22.17% / 77.28% | 2.27% / 10.70% / 87.04% | 9.90% / 2.20% / 87.90% | 38.03% / 0.10% / 61.87% |

### 50 tasks, 5 runs per side

Comparisons: no loss 24000, 2-point 24000, 5-point 24000, 10-point 18800.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.07% / 23.58% / 76.35% | 0.41% / 6.69% / 92.90% | 6.30% / 0.45% / 93.25% | 50.69% / 0.01% / 49.30% |
| ARCI, wide stakes | 0.02% / 17.14% / 82.84% | 0.17% / 4.15% / 95.68% | 3.60% / 0.24% / 96.16% | 41.94% / 0.00% / 58.06% |
| ARCI, scaled stake (c = 1), the headline rule | 0.09% / 27.12% / 72.80% | 0.47% / 8.21% / 91.32% | 7.06% / 0.58% / 92.35% | 55.98% / 0.01% / 44.01% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.09% / 27.09% / 72.82% | 0.57% / 8.18% / 91.25% | 7.75% / 0.68% / 91.58% | 54.71% / 0.01% / 45.28% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.07% / 25.04% / 74.89% | 0.44% / 7.30% / 92.26% | 6.67% / 0.52% / 92.81% | 53.46% / 0.01% / 46.53% |
| Two-margin paired test, one look | 0.30% / 51.53% / 48.17% | 2.10% / 22.35% / 75.55% | 15.81% / 2.46% / 81.73% | 72.14% / 0.02% / 27.84% |
| Two-margin paired test after every round, corrected for the looks | 0.20% / 37.10% / 62.70% | 1.00% / 14.82% / 84.18% | 7.42% / 2.00% / 90.58% | 49.82% / 0.06% / 50.12% |
| Two-margin t test on run scores, one look | 0.41% / 42.29% / 57.30% | 2.54% / 18.08% / 79.38% | 17.74% / 2.52% / 79.74% | 68.13% / 0.03% / 31.84% |

## Part K: wrong interval statements, 5 runs per side

| Tasks | Planted loss | Stakes | Claims more than the truth | Claims less than the truth |
|---|---|---|---|---|
| 500 | none | shipped | 4 of 2400 (0.17%) | 13 of 2400 (0.54%) |
| 500 | none | wide | 4 of 2400 (0.17%) | 9 of 2400 (0.38%) |
| 500 | none | scaled_1 | 8 of 2400 (0.33%) | 9 of 2400 (0.38%) |
| 500 | none | scaled_2 | 13 of 2400 (0.54%) | 21 of 2400 (0.88%) |
| 500 | none | scaled_3 | 9 of 2400 (0.38%) | 16 of 2400 (0.67%) |
| 500 | 2 | shipped | 10 of 2400 (0.42%) | 12 of 2400 (0.50%) |
| 500 | 2 | wide | 8 of 2400 (0.33%) | 8 of 2400 (0.33%) |
| 500 | 2 | scaled_1 | 10 of 2400 (0.42%) | 14 of 2400 (0.58%) |
| 500 | 2 | scaled_2 | 13 of 2400 (0.54%) | 23 of 2400 (0.96%) |
| 500 | 2 | scaled_3 | 10 of 2400 (0.42%) | 15 of 2400 (0.62%) |
| 500 | 5 | shipped | 12 of 2400 (0.50%) | 8 of 2400 (0.33%) |
| 500 | 5 | wide | 10 of 2400 (0.42%) | 8 of 2400 (0.33%) |
| 500 | 5 | scaled_1 | 13 of 2400 (0.54%) | 19 of 2400 (0.79%) |
| 500 | 5 | scaled_2 | 16 of 2400 (0.67%) | 23 of 2400 (0.96%) |
| 500 | 5 | scaled_3 | 12 of 2400 (0.50%) | 20 of 2400 (0.83%) |
| 500 | 10 | shipped | 5 of 1800 (0.28%) | 6 of 1800 (0.33%) |
| 500 | 10 | wide | 5 of 1800 (0.28%) | 9 of 1800 (0.50%) |
| 500 | 10 | scaled_1 | 7 of 1800 (0.39%) | 18 of 1800 (1.00%) |
| 500 | 10 | scaled_2 | 9 of 1800 (0.50%) | 18 of 1800 (1.00%) |
| 500 | 10 | scaled_3 | 7 of 1800 (0.39%) | 17 of 1800 (0.94%) |
| 50 | none | shipped | 94 of 24000 (0.39%) | 103 of 24000 (0.43%) |
| 50 | none | wide | 48 of 24000 (0.20%) | 49 of 24000 (0.20%) |
| 50 | none | scaled_1 | 141 of 24000 (0.59%) | 132 of 24000 (0.55%) |
| 50 | none | scaled_2 | 167 of 24000 (0.70%) | 161 of 24000 (0.67%) |
| 50 | none | scaled_3 | 124 of 24000 (0.52%) | 121 of 24000 (0.50%) |
| 50 | 2 | shipped | 99 of 24000 (0.41%) | 125 of 24000 (0.52%) |
| 50 | 2 | wide | 41 of 24000 (0.17%) | 51 of 24000 (0.21%) |
| 50 | 2 | scaled_1 | 112 of 24000 (0.47%) | 143 of 24000 (0.60%) |
| 50 | 2 | scaled_2 | 137 of 24000 (0.57%) | 171 of 24000 (0.71%) |
| 50 | 2 | scaled_3 | 105 of 24000 (0.44%) | 131 of 24000 (0.55%) |
| 50 | 5 | shipped | 102 of 24000 (0.42%) | 108 of 24000 (0.45%) |
| 50 | 5 | wide | 50 of 24000 (0.21%) | 57 of 24000 (0.24%) |
| 50 | 5 | scaled_1 | 122 of 24000 (0.51%) | 140 of 24000 (0.58%) |
| 50 | 5 | scaled_2 | 146 of 24000 (0.61%) | 162 of 24000 (0.68%) |
| 50 | 5 | scaled_3 | 108 of 24000 (0.45%) | 125 of 24000 (0.52%) |
| 50 | 10 | shipped | 53 of 18800 (0.28%) | 81 of 18800 (0.43%) |
| 50 | 10 | wide | 23 of 18800 (0.12%) | 35 of 18800 (0.19%) |
| 50 | 10 | scaled_1 | 72 of 18800 (0.38%) | 118 of 18800 (0.63%) |
| 50 | 10 | scaled_2 | 87 of 18800 (0.46%) | 115 of 18800 (0.61%) |
| 50 | 10 | scaled_3 | 56 of 18800 (0.30%) | 95 of 18800 (0.51%) |

## Part K: per setup, 5 runs per side

Stakes: `scaled_1`. On an agent against itself, claims more means the interval says the new side is worse.

| Setup | 500 tasks: claims more / claims less | 50 tasks: claims more / claims less | Blocks a 5-point loss (500 tasks) |
|---|---|---|---|
| nano-agent-Qwen_Qwen3-32B | 0 / 0 of 200 | 1 / 2 of 2000 | 188 of 200 (94.00%) |
| nano-agent-Qwen_Qwen3-32B-temp0 | 0 / 1 of 200 | 1 / 0 of 2000 | 175 of 200 (87.50%) |
| nano-agent-agentica-org_DeepSWE-Preview | 0 / 0 of 200 | 23 / 24 of 2000 | 154 of 200 (77.00%) |
| nano-agent-agentica-org_DeepSWE-Preview__temp0 | 0 / 0 of 200 | 16 / 16 of 2000 | 173 of 200 (86.50%) |
| nano-agent-mistral_devstral-2512 | 0 / 0 of 200 | 3 / 1 of 2000 | 170 of 200 (85.00%) |
| nano-agent-mistral_devstral-2512__temp0 | 4 / 3 of 200 | 10 / 8 of 2000 | 159 of 200 (79.50%) |
| r2e-gym-Qwen_Qwen3-32B | 0 / 0 of 200 | 17 / 14 of 2000 | 162 of 200 (81.00%) |
| r2e-gym-Qwen_Qwen3-32B__temp0 | 2 / 3 of 200 | 14 / 13 of 2000 | 161 of 200 (80.50%) |
| r2e-gym-agentica-org__DeepSWE-preview | 0 / 0 of 200 | 26 / 19 of 2000 | 143 of 200 (71.50%) |
| r2e-gym-agentica-org__DeepSWE-preview__temp0 | 2 / 2 of 200 | 14 / 15 of 2000 | 170 of 200 (85.00%) |
| r2e-gym-mistral_devstral-2512 | 0 / 0 of 200 | 8 / 13 of 2000 | 130 of 200 (65.00%) |
| r2e-gym-mistral_devstral-2512__temp0 | 0 / 0 of 200 | 8 / 7 of 2000 | 129 of 200 (64.50%) |

Setups whose own share is above 2.5%: n500|claims_more: 0, n500|claims_less: 0, n50|claims_more: 0, n50|claims_less: 0; on any of the four: 0.

## Part T: tau-bench reruns

Pooled over the setups, each at its largest budget:

| Stakes | Planted loss | Claims more than the truth | Claims less than the truth |
|---|---|---|---|
| scaled_1 | none | 8 of 800 (1.00%) | 5 of 800 (0.62%) |
| scaled_1 | 2 | 6 of 800 (0.75%) | 8 of 800 (1.00%) |
| scaled_1 | 5 | 4 of 800 (0.50%) | 4 of 800 (0.50%) |
| scaled_1 | 10 | 5 of 800 (0.62%) | 5 of 800 (0.62%) |
| shipped | none | 4 of 800 (0.50%) | 6 of 800 (0.75%) |
| shipped | 2 | 5 of 800 (0.62%) | 6 of 800 (0.75%) |
| shipped | 5 | 4 of 800 (0.50%) | 1 of 800 (0.12%) |
| shipped | 10 | 5 of 800 (0.62%) | 5 of 800 (0.62%) |

Larger pooled share of `scaled_1` on an agent against itself: 8 of 800 (1.00%). Registered reading: no sign of a problem.

### gpt-4o-airline: 50 tasks, 1 run per side

Passes of each run: 21, 22, 20, 21.

Comparisons: no loss 12, 2-point 12, 5-point 12, 10-point 12.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| wide | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_1 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_2 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_3 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |

### gpt-4o-airline: 50 tasks, 2 runs per side

Passes of each run: 21, 22, 20, 21.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.00% / 0.00% / 99.00% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.50% / 0.00% / 98.50% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.50% / 0.00% / 98.50% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.50% / 0.00% / 98.50% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| wide | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_1 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_2 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_3 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |

### gpt-4o-retail: 115 tasks, 1 run per side

Passes of each run: 71, 71, 69, 67.

Comparisons: no loss 12, 2-point 12, 5-point 12, 10-point 12.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 8.33% / 0.00% / 91.67% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 8.33% / 0.00% / 91.67% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 8.33% / 0.00% / 91.67% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 8.33% / 0.00% / 91.67% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 8.33% / 0.00% / 91.67% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| wide | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_1 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_2 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |
| scaled_3 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 | 0 / 0 of 12 |

### gpt-4o-retail: 115 tasks, 2 runs per side

Passes of each run: 71, 71, 69, 67.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 18.00% / 0.00% / 82.00% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 11.00% / 0.00% / 89.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 26.00% / 0.00% / 74.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 19.50% / 0.00% / 80.50% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 22.00% / 0.00% / 78.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| wide | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_1 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_2 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_3 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |

### sonnet-35-new-airline: 50 tasks, 1 run per side

Passes of each run: 25, 20, 22, 24, 23, 23, 21, 26.

Comparisons: no loss 56, 2-point 56, 5-point 56, 10-point 56.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.79% / 0.00% / 98.21% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.79% / 0.00% / 98.21% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 1.79% / 0.00% / 98.21% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |
| wide | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |
| scaled_1 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |
| scaled_2 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |
| scaled_3 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |

### sonnet-35-new-airline: 50 tasks, 2 runs per side

Passes of each run: 25, 20, 22, 24, 23, 23, 21, 26.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 5.00% / 0.00% / 95.00% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 2.00% / 0.00% / 98.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 8.00% / 0.00% / 92.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 8.00% / 0.00% / 92.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 7.00% / 0.00% / 93.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| wide | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_1 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_2 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_3 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |

### sonnet-35-new-airline: 50 tasks, 3 runs per side

Passes of each run: 25, 20, 22, 24, 23, 23, 21, 26.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 10.50% / 0.00% / 89.50% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 6.50% / 0.00% / 93.50% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 1.50% / 98.50% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 13.50% / 0.00% / 86.50% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 1.50% / 98.50% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 13.50% / 0.00% / 86.50% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 1.00% / 99.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 13.00% / 0.00% / 87.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| wide | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_1 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_2 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_3 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |

### sonnet-35-new-airline: 50 tasks, 4 runs per side

Passes of each run: 25, 20, 22, 24, 23, 23, 21, 26.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 0.50% / 99.50% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 19.50% / 0.00% / 80.50% |
| ARCI, wide stakes | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 0.00% / 0.00% / 100.00% | 16.50% / 0.00% / 83.50% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 4.50% / 95.50% | 0.00% / 0.00% / 100.00% | 1.00% / 0.00% / 99.00% | 24.50% / 0.00% / 75.50% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 2.50% / 97.50% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 22.00% / 0.00% / 78.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 3.00% / 97.00% | 0.00% / 0.00% / 100.00% | 0.50% / 0.00% / 99.50% | 21.00% / 0.00% / 79.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| wide | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_1 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_2 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |
| scaled_3 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 | 0 / 0 of 200 |

### sonnet-35-new-retail: 115 tasks, 1 run per side

Passes of each run: 84, 81, 81, 79, 81, 70, 86, 75.

Comparisons: no loss 56, 2-point 56, 5-point 56, 10-point 56.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 10.71% / 89.29% | 0.00% / 3.57% / 96.43% | 5.36% / 1.79% / 92.86% | 16.07% / 0.00% / 83.93% |
| ARCI, wide stakes | 0.00% / 7.14% / 92.86% | 0.00% / 3.57% / 96.43% | 5.36% / 0.00% / 94.64% | 10.71% / 0.00% / 89.29% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 12.50% / 87.50% | 3.57% / 3.57% / 92.86% | 5.36% / 1.79% / 92.86% | 17.86% / 0.00% / 82.14% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 12.50% / 87.50% | 3.57% / 3.57% / 92.86% | 5.36% / 1.79% / 92.86% | 17.86% / 0.00% / 82.14% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 12.50% / 87.50% | 1.79% / 3.57% / 94.64% | 5.36% / 1.79% / 92.86% | 17.86% / 0.00% / 82.14% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 2 / 2 of 56 | 0 / 1 of 56 | 0 / 1 of 56 | 0 / 0 of 56 |
| wide | 0 / 0 of 56 | 0 / 1 of 56 | 0 / 0 of 56 | 0 / 0 of 56 |
| scaled_1 | 2 / 2 of 56 | 2 / 2 of 56 | 0 / 1 of 56 | 0 / 1 of 56 |
| scaled_2 | 2 / 2 of 56 | 2 / 2 of 56 | 0 / 1 of 56 | 0 / 1 of 56 |
| scaled_3 | 2 / 2 of 56 | 1 / 2 of 56 | 0 / 1 of 56 | 0 / 1 of 56 |

### sonnet-35-new-retail: 115 tasks, 2 runs per side

Passes of each run: 84, 81, 81, 79, 81, 70, 86, 75.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 27.00% / 73.00% | 3.00% / 13.50% / 83.50% | 7.50% / 2.00% / 90.50% | 25.50% / 0.00% / 74.50% |
| ARCI, wide stakes | 0.00% / 21.00% / 79.00% | 1.00% / 10.00% / 89.00% | 5.50% / 1.50% / 93.00% | 20.00% / 0.00% / 80.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 32.00% / 68.00% | 4.50% / 15.00% / 80.50% | 8.50% / 4.00% / 87.50% | 31.00% / 0.00% / 69.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 30.50% / 69.50% | 5.00% / 14.00% / 81.00% | 8.00% / 3.50% / 88.50% | 29.00% / 0.00% / 71.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 30.50% / 69.50% | 4.50% / 13.50% / 82.00% | 8.00% / 3.50% / 88.50% | 28.50% / 0.00% / 71.50% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 9 / 11 of 200 | 6 / 9 of 200 | 4 / 4 of 200 | 2 / 3 of 200 |
| wide | 0 / 1 of 200 | 2 / 6 of 200 | 1 / 3 of 200 | 2 / 1 of 200 |
| scaled_1 | 12 / 14 of 200 | 9 / 13 of 200 | 5 / 8 of 200 | 3 / 5 of 200 |
| scaled_2 | 12 / 14 of 200 | 10 / 12 of 200 | 6 / 7 of 200 | 3 / 4 of 200 |
| scaled_3 | 12 / 14 of 200 | 9 / 11 of 200 | 4 / 7 of 200 | 3 / 3 of 200 |

### sonnet-35-new-retail: 115 tasks, 3 runs per side

Passes of each run: 84, 81, 81, 79, 81, 70, 86, 75.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.50% / 36.50% / 63.00% | 1.50% / 16.50% / 82.00% | 10.00% / 1.00% / 89.00% | 45.00% / 0.00% / 55.00% |
| ARCI, wide stakes | 0.00% / 31.50% / 68.50% | 0.50% / 11.00% / 88.50% | 6.50% / 0.50% / 93.00% | 43.00% / 0.00% / 57.00% |
| ARCI, scaled stake (c = 1), the headline rule | 0.50% / 43.00% / 56.50% | 2.00% / 19.00% / 79.00% | 14.50% / 1.00% / 84.50% | 54.00% / 0.00% / 46.00% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.50% / 39.50% / 60.00% | 1.50% / 17.50% / 81.00% | 13.50% / 1.00% / 85.50% | 51.00% / 0.00% / 49.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.50% / 39.00% / 60.50% | 1.50% / 17.00% / 81.50% | 13.50% / 1.00% / 85.50% | 51.00% / 0.00% / 49.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 5 / 6 of 200 | 3 / 3 of 200 | 3 / 2 of 200 | 2 / 4 of 200 |
| wide | 1 / 1 of 200 | 1 / 1 of 200 | 1 / 1 of 200 | 1 / 2 of 200 |
| scaled_1 | 7 / 5 of 200 | 4 / 4 of 200 | 3 / 2 of 200 | 2 / 5 of 200 |
| scaled_2 | 7 / 7 of 200 | 3 / 3 of 200 | 5 / 2 of 200 | 4 / 4 of 200 |
| scaled_3 | 5 / 3 of 200 | 3 / 3 of 200 | 4 / 2 of 200 | 3 / 4 of 200 |

### sonnet-35-new-retail: 115 tasks, 4 runs per side

Passes of each run: 84, 81, 81, 79, 81, 70, 86, 75.

Comparisons: no loss 200, 2-point 200, 5-point 200, 10-point 200.

| Gate | Its own rerun: B / P / U | 2-point loss: B / P / U | 5-point loss: B / P / U | 10-point loss: B / P / U |
|---|---|---|---|---|
| ARCI, shipped stakes (1/4, 1/2) | 0.00% / 35.00% / 65.00% | 2.50% / 18.50% / 79.00% | 14.00% / 0.50% / 85.50% | 66.00% / 0.00% / 34.00% |
| ARCI, wide stakes | 0.00% / 31.00% / 69.00% | 1.50% / 13.50% / 85.00% | 10.00% / 0.00% / 90.00% | 58.50% / 0.00% / 41.50% |
| ARCI, scaled stake (c = 1), the headline rule | 0.00% / 40.00% / 60.00% | 3.00% / 21.50% / 75.50% | 20.50% / 2.00% / 77.50% | 70.50% / 0.00% / 29.50% |
| ARCI, scaled stakes (c = 1/2, 1) | 0.00% / 39.50% / 60.50% | 4.00% / 20.50% / 75.50% | 19.00% / 2.00% / 79.00% | 68.00% / 0.00% / 32.00% |
| ARCI, scaled stakes (c = 1/2, 1, 2) | 0.00% / 37.00% / 63.00% | 2.50% / 19.50% / 78.00% | 18.00% / 1.00% / 81.00% | 67.00% / 0.00% / 33.00% |

| Stakes | Its own rerun: claims more / claims less | 2-point loss: claims more / claims less | 5-point loss: claims more / claims less | 10-point loss: claims more / claims less |
|---|---|---|---|---|
| shipped | 4 / 6 of 200 | 5 / 6 of 200 | 4 / 1 of 200 | 5 / 5 of 200 |
| wide | 0 / 0 of 200 | 3 / 1 of 200 | 2 / 0 of 200 | 1 / 3 of 200 |
| scaled_1 | 8 / 5 of 200 | 6 / 8 of 200 | 4 / 4 of 200 | 5 / 5 of 200 |
| scaled_2 | 5 / 6 of 200 | 8 / 8 of 200 | 5 / 4 of 200 | 5 / 6 of 200 |
| scaled_3 | 4 / 3 of 200 | 5 / 6 of 200 | 4 / 2 of 200 | 5 / 4 of 200 |

## The stakes each rule used

Each stake is a/64; the table gives a.

| Tasks | Runs per side | shipped | wide | scaled_1 | scaled_2 | scaled_3 |
|---|---|---|---|---|---|---|
| 50 | 1 | 16, 32 | 4, 8, 16, 32 | 32 | 32 | 32 |
| 50 | 2 | 16, 32 | 4, 8, 16, 32 | 32 | 32 | 27, 32 |
| 50 | 3 | 16, 32 | 4, 8, 16, 32 | 31 | 31, 32 | 22, 31, 32 |
| 50 | 4 | 16, 32 | 4, 8, 16, 32 | 27 | 27, 32 | 19, 27, 32 |
| 50 | 5 | 16, 32 | 4, 8, 16, 32 | 24 | 24, 32 | 17, 24, 32 |
| 115 | 1 | 16, 32 | 4, 8, 16, 32 | 32 | 32 | 25, 32 |
| 115 | 2 | 16, 32 | 4, 8, 16, 32 | 25 | 25, 32 | 18, 25, 32 |
| 115 | 3 | 16, 32 | 4, 8, 16, 32 | 20 | 20, 29 | 14, 20, 29 |
| 115 | 4 | 16, 32 | 4, 8, 16, 32 | 18 | 18, 25 | 12, 18, 25 |
| 500 | 1 | 16, 32 | 4, 8, 16, 32 | 17 | 17, 24 | 12, 17, 24 |
| 500 | 2 | 16, 32 | 4, 8, 16, 32 | 12 | 12, 17 | 8, 12, 17 |
| 500 | 3 | 16, 32 | 4, 8, 16, 32 | 10 | 10, 14 | 7, 10, 14 |
| 500 | 5 | 16, 32 | 4, 8, 16, 32 | 7 | 7, 11 | 5, 7, 11 |
