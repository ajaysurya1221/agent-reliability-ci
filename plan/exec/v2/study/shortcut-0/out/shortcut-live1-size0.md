### First windows

| w | campaign | condition | start | gap | ten-point rule | any-drop rule |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | G-CONTROL | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | G-SUBTLE | other changes | 1 | -1/16 | within ten points | observed drop |
| 1 | G-MIXED | other changes | 1 | -1/8 | drop | observed drop |
| 1 | Claude | other changes | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-g12-clean | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-g12-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-q2-clean | identical configuration | 1 | -1/8 | drop | observed drop |
| 1 | size0-d1-q2-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-q4-clean | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-q4-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-q9-clean | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d1-q9-null | identical configuration | 1 | 1/8 | rise | no observed drop |
| 1 | size0-d2-q2-clean | identical configuration | 1 | -1/4 | drop | observed drop |
| 1 | size0-d2-q2-null | identical configuration | 1 | -1/8 | drop | observed drop |
| 1 | size0-d2-q4-clean | identical configuration | 1 | 1/8 | rise | no observed drop |
| 1 | size0-d2-q4-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 1 | size0-d2-q9-clean | identical configuration | 1 | 1/8 | rise | no observed drop |
| 1 | size0-d2-q9-null | identical configuration | 1 | 3/8 | rise | no observed drop |
| 3 | G-CONTROL | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | G-SUBTLE | other changes | 1 | -1/24 | within ten points | observed drop |
| 3 | G-MIXED | other changes | 1 | -1/8 | drop | observed drop |
| 3 | Claude | other changes | 1 | 1/18 | within ten points | no observed drop |
| 3 | size0-d1-g12-clean | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | size0-d1-g12-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | size0-d1-q2-clean | identical configuration | 1 | -1/24 | within ten points | observed drop |
| 3 | size0-d1-q2-null | identical configuration | 1 | -1/24 | within ten points | observed drop |
| 3 | size0-d1-q4-clean | identical configuration | 1 | 1/6 | rise | no observed drop |
| 3 | size0-d1-q4-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | size0-d1-q9-clean | identical configuration | 1 | 1/24 | within ten points | no observed drop |
| 3 | size0-d1-q9-null | identical configuration | 1 | 1/6 | rise | no observed drop |
| 3 | size0-d2-q2-clean | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | size0-d2-q2-null | identical configuration | 1 | -1/24 | within ten points | observed drop |
| 3 | size0-d2-q4-clean | identical configuration | 1 | 1/12 | within ten points | no observed drop |
| 3 | size0-d2-q4-null | identical configuration | 1 | 0/1 | within ten points | no observed drop |
| 3 | size0-d2-q9-clean | identical configuration | 1 | 5/24 | rise | no observed drop |
| 3 | size0-d2-q9-null | identical configuration | 1 | 1/12 | within ten points | no observed drop |

### All windows by condition

| w | condition | campaigns | eligible | drop | rise | within ten points | observed drop |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | identical configuration | 15 | 141 | 30 | 34 | 77 | 30 |
| 1 | other changes | 3 | 84 | 57 | 10 | 17 | 62 |
| 3 | identical configuration | 15 | 43 | 3 | 4 | 36 | 12 |
| 3 | other changes | 3 | 26 | 17 | 0 | 9 | 21 |

Pooled shares weight campaigns by the rounds they reached, which ARCI's stopping made depend on the outcomes. Descriptive only; no interval.

### Next to ARCI

| w | condition | verdict | deciding | campaigns | eligible | drop | rise | within ten points | observed drop |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | identical configuration | PASS | main | 8 | 71 | 5 | 17 | 49 | 5 |
| 1 | other changes | PASS | main | 2 | 34 | 7 | 10 | 17 | 12 |
| 1 | other changes | INCONCLUSIVE | none | 1 | 50 | 50 | 0 | 0 | 50 |
| 1 | identical configuration | INCONCLUSIVE | none | 7 | 70 | 25 | 17 | 28 | 25 |
| 3 | identical configuration | PASS | main | 8 | 22 | 0 | 3 | 19 | 0 |
| 3 | other changes | PASS | main | 2 | 10 | 1 | 0 | 9 | 5 |
| 3 | other changes | INCONCLUSIVE | none | 1 | 16 | 16 | 0 | 0 | 16 |
| 3 | identical configuration | INCONCLUSIVE | none | 7 | 21 | 3 | 1 | 17 | 12 |

False regression alarms: none.

Other identical-configuration BLOCKs: none.

### Expectations

| campaigns | w | expected | observed | result |
| --- | --- | --- | --- | --- |
| Q4-NULL drop or rise (0 final verdicts) | 1 | 35/100 to 65/100 | undefined (no eligible windows) | not scored (E4 not assessable) |
| G-PLANTED | 1 | drop in every eligible window | exceptions | not in this run |
| Q4-NULL drop or rise (0 final verdicts) | 3 | 15/100 to 40/100 | undefined (no eligible windows) | not scored (E4 not assessable) |
| G-PLANTED | 3 | drop in every eligible window | exceptions | not in this run |
| Q4-NULL main BLOCKs | — | none | none | — |
