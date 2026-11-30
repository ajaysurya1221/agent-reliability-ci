# Bench-1 comparison

Registered run.

Rates are proportions. Brackets give one-sided 97.5% Clopper-Pearson limits. Outside its directional null the wrong-verdict rate is zero by definition. A dash marks an empty decision set. P90 uses nearest rank. Decision rounds average decisive campaigns only.

The Bayesian working model pools tasks and ignores pairing and heterogeneity. In validity cells all methods share the first fifth of the campaigns and both ARCI methods continue on the remaining campaigns.

R4 truth averages the finite 100-round incident law from an inactive start. When both reading criteria hold, controlled takes precedence in registration order. The paired bootstrap uses linearly interpolated percentiles (type 7).

![Wrong-verdict rates by regime](wrong-verdicts.svg)

## R1/theta=0.00

Seed `77121108848976497175816667855819980507355837230445843160580647812691719403454` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00000 | 1.00000 | 17.850 | 31 | 8.425 |
| ARCI round | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.01680 | 0.98320 | 163.592 | 185 | 80.977 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00100 [0.00012, 0.00361] controlled | 0.00000 | 1.00000 | 9.676 | 19 | 4.338 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 55.260 | 81 | 27.130 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.02250 | 0.02050 | 0.95700 | 0.04300 | 201.000 | 201 | 100.000 |

## R1/theta=-0.03

Seed `8874663931182152720878076199958590691890742814084352825953651314089730955863` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 35.628 | 67 | 17.314 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.86400 | 0.13600 | 199.388 | 201 | 94.074 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00250 [0.00081, 0.00582] controlled | 0.00000 | 1.00000 | 17.692 | 37 | 8.346 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 78.460 | 121 | 38.730 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.85500 | 0.14500 | 0.85500 | 201.000 | 201 | 100.000 |

## R1/theta=-0.05

Seed `48947240278725869992948044381256386101271574428706104342458174351313645204303` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.06350 | 0.93650 | 75.225 | 165 | 32.848 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00450 | 0.99550 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00400 | 0.99600 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00400 [0.00173, 0.00787] controlled | 0.00200 | 0.99800 | 32.678 | 69 | 15.670 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00450 | 0.99550 | 105.880 | 161 | 52.225 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R1/theta=-0.10

Seed `75966467188207948905461413920406588055566979234997772361812348142685492585675` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.01420 [0.01197, 0.01672] controlled | 0.01640 [0.01400, 0.01908] controlled | 0.96940 | 0.03060 | 196.070 | 201 | 19.441 |
| ARCI round | 10000 | 0.00000 [0.00000, 0.00037] controlled | 0.00000 [0.00000, 0.00037] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.02550 [0.01904, 0.03339] controlled | 0.02750 [0.02078, 0.03565] indeterminate | 0.94700 | 0.05300 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.02750 [0.02078, 0.03565] indeterminate | 0.02700 [0.02035, 0.03508] indeterminate | 0.94550 | 0.05450 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.17600 [0.15954, 0.19341] violated | 0.15800 [0.14228, 0.17473] violated | 0.66600 | 0.33400 | 149.468 | 201 | 22.856 |
| O'Brien-Fleming | 2000 | 0.03050 [0.02341, 0.03901] indeterminate | 0.03050 [0.02341, 0.03901] indeterminate | 0.93900 | 0.06100 | 198.740 | 201 | 81.475 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R1/theta=-0.20

Seed `5185938261067398473158459233739820368815326902584517428481797239800519936883` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 25.973 | 47 | 12.486 |
| ARCI round | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.44050 | 0.55950 | 191.378 | 201 | 91.401 |
| Tango | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00300 [0.00110, 0.00652] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 14.432 | 29 | 6.716 |
| O'Brien-Fleming | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 70.240 | 81 | 34.620 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R2a/theta=0.00

Seed `55232674884540511077312698604871279067651033350713596928760184058756068089072` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00000 | 1.00000 | 17.353 | 29 | 8.177 |
| ARCI round | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.01450 | 0.98550 | 163.573 | 185 | 81.011 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00050 [0.00001, 0.00278] controlled | 0.00000 | 1.00000 | 11.239 | 21 | 5.120 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 53.580 | 81 | 26.290 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.02000 | 0.02350 | 0.95650 | 0.04350 | 201.000 | 201 | 100.000 |

## R2a/theta=-0.03

Seed `77858435975614715758400782936234481629041394830668236574608631656016543483142` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00100 | 0.99900 | 34.009 | 61 | 16.421 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.87350 | 0.12650 | 199.689 | 201 | 94.818 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00100 [0.00012, 0.00361] controlled | 0.00000 | 1.00000 | 20.138 | 41 | 9.569 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 77.320 | 81 | 38.160 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.88650 | 0.11350 | 0.88650 | 201.000 | 201 | 100.000 |

## R2a/theta=-0.05

Seed `84441633144039120388174609102652999676077261683549787360676553129844026483604` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.04450 | 0.95550 | 71.139 | 149 | 32.046 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.99900 | 0.00100 | 200.996 | 201 | 98.000 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00250 | 0.99750 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00250 | 0.99750 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00450 [0.00206, 0.00853] controlled | 0.00200 | 0.99800 | 39.255 | 85 | 18.965 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00200 | 0.99800 | 103.900 | 161 | 51.353 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.99900 | 0.00100 | 0.99900 | 201.000 | 201 | 100.000 |

## R2a/theta=-0.10

Seed `101457802630117399280373502617042635432974094551877812822537539092710811232310` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.01890 [0.01632, 0.02176] controlled | 0.01980 [0.01716, 0.02272] controlled | 0.96130 | 0.03870 | 194.836 | 201 | 20.357 |
| ARCI round | 10000 | 0.00000 [0.00000, 0.00037] controlled | 0.00000 [0.00000, 0.00037] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.03250 [0.02517, 0.04124] violated | 0.02900 [0.02209, 0.03733] indeterminate | 0.93850 | 0.06150 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.02700 [0.02035, 0.03508] indeterminate | 0.02850 [0.02166, 0.03677] indeterminate | 0.94450 | 0.05550 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.12950 [0.11509, 0.14501] violated | 0.13400 [0.11937, 0.14972] violated | 0.73650 | 0.26350 | 159.561 | 201 | 21.368 |
| O'Brien-Fleming | 2000 | 0.03150 [0.02429, 0.04012] indeterminate | 0.03050 [0.02341, 0.03901] indeterminate | 0.93800 | 0.06200 | 199.060 | 201 | 84.355 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R2a/theta=-0.20

Seed `56568175846248259595455085099145797490546995594124036061854317286301160848524` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 25.162 | 47 | 12.081 |
| ARCI round | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.44550 | 0.55450 | 190.788 | 201 | 90.792 |
| Tango | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00700 [0.00383, 0.01172] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 14.773 | 31 | 6.886 |
| O'Brien-Fleming | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 73.480 | 81 | 36.240 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R2b/theta=0.00

Seed `73007780315062825007553999364772623632135756056037110913079595066574999469393` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.00000 (outside null) | 0.05750 [0.05302, 0.06224] violated | 0.00010 | 0.99990 | 18.769 | 37 | 8.875 |
| ARCI round | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.32100 | 0.67900 | 171.634 | 201 | 78.375 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.01550 | 0.98450 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.08250 [0.07081, 0.09543] violated | 0.00000 | 1.00000 | 9.071 | 17 | 4.035 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.01100 | 0.98900 | 101.300 | 161 | 49.596 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.18550 | 0.17200 | 0.64250 | 0.35750 | 201.000 | 201 | 100.000 |

## R2b/theta=-0.03

Seed `110451354096326429387700994286857529770779605289875556252350225858709289092333` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.07300 [0.06198, 0.08529] violated | 0.01050 | 0.98950 | 34.564 | 77 | 15.899 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.79850 | 0.20150 | 194.715 | 201 | 84.404 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.01000 | 0.99000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.12300 | 0.87700 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.10800 [0.09473, 0.12243] violated | 0.00000 | 1.00000 | 15.597 | 31 | 7.298 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.11200 | 0.88800 | 135.160 | 201 | 62.928 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.01300 | 0.67500 | 0.31200 | 0.68800 | 201.000 | 201 | 100.000 |

## R2b/theta=-0.05

Seed `66876742050085368106710520516345454579923232030593840533863277127352190861308` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.09800 [0.08532, 0.11188] violated | 0.10650 | 0.89350 | 61.771 | 201 | 22.088 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.96450 | 0.03550 | 200.133 | 201 | 87.789 |
| Tango | 2000 | 0.00000 (outside null) | 0.00200 [0.00055, 0.00511] controlled | 0.09450 | 0.90550 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.38450 | 0.61550 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.13650 [0.12174, 0.15233] violated | 0.00900 | 0.99100 | 27.141 | 61 | 12.281 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.36000 | 0.64000 | 166.280 | 201 | 72.875 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.90900 | 0.09100 | 0.90900 | 201.000 | 201 | 100.000 |

## R2b/theta=-0.10

Seed `5888670294361026438025389264090808906221545463959274010782345479718800869647` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.22910 [0.22089, 0.23747] violated | 0.26770 [0.25904, 0.27649] violated | 0.50320 | 0.49680 | 119.465 | 201 | 17.940 |
| ARCI round | 10000 | 0.00010 [0.00000, 0.00056] controlled | 0.00000 [0.00000, 0.00037] controlled | 0.99990 | 0.00010 | 200.991 | 201 | 57.000 |
| Tango | 2000 | 0.14700 [0.13176, 0.16329] violated | 0.14350 [0.12842, 0.15964] violated | 0.70950 | 0.29050 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.02950 [0.02253, 0.03789] indeterminate | 0.03650 [0.02872, 0.04568] violated | 0.93400 | 0.06600 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.43350 [0.41164, 0.45555] violated | 0.41600 [0.39428, 0.43796] violated | 0.15050 | 0.84950 | 61.019 | 201 | 17.610 |
| O'Brien-Fleming | 2000 | 0.02050 [0.01475, 0.02771] controlled | 0.03250 [0.02517, 0.04124] violated | 0.94700 | 0.05300 | 199.700 | 201 | 87.736 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R2b/theta=-0.20

Seed `72220831258569386662330519769748654034364596819466476749899147622419123735075` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.04750 [0.03860, 0.05776] violated | 0.00000 (outside null) | 0.00150 | 0.99850 | 27.326 | 57 | 13.033 |
| ARCI round | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.58500 | 0.41500 | 189.473 | 201 | 86.112 |
| Tango | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.01700 | 0.98300 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.08200 [0.07035, 0.09490] violated | 0.00000 (outside null) | 0.00000 | 1.00000 | 13.156 | 25 | 6.078 |
| O'Brien-Fleming | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.01600 | 0.98400 | 106.140 | 161 | 51.799 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.25/theta=0.00

Seed `98992630279770157733213088277242147846639455065767203372033612677829862899785` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00000 | 1.00000 | 16.245 | 27 | 7.622 |
| ARCI round | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00890 | 0.99110 | 163.130 | 183 | 80.895 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 9.117 | 17 | 4.059 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 51.560 | 81 | 25.280 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.02000 | 0.01800 | 0.96200 | 0.03800 | 201.000 | 201 | 100.000 |

## R3-0.25/theta=-0.03

Seed `92564414475727259885667663368447526406540972420236160310455397459298882583967` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 31.760 | 59 | 15.380 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.86350 | 0.13650 | 199.387 | 201 | 94.092 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00350 [0.00141, 0.00720] controlled | 0.00000 | 1.00000 | 16.348 | 35 | 7.674 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 74.760 | 81 | 36.880 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.89200 | 0.10800 | 0.89200 | 201.000 | 201 | 100.000 |

## R3-0.25/theta=-0.05

Seed `49955569740653946286413584326505357511170932918793725118819550551212866358952` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.03900 | 0.96100 | 64.781 | 141 | 29.126 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.99950 | 0.00050 | 200.996 | 201 | 96.000 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00100 | 0.99900 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00200 | 0.99800 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00850 [0.00496, 0.01357] controlled | 0.00100 | 0.99900 | 29.843 | 67 | 14.336 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00250 | 0.99750 | 103.660 | 161 | 51.208 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.25/theta=-0.10

Seed `17918572015114762823206193144657696804599755106993374547702085459161180378610` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.04940 [0.04523, 0.05383] violated | 0.04150 [0.03768, 0.04559] violated | 0.90910 | 0.09090 | 186.773 | 201 | 21.745 |
| ARCI round | 10000 | 0.00000 [0.00000, 0.00037] controlled | 0.00000 [0.00000, 0.00037] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.05150 [0.04223, 0.06211] violated | 0.03850 [0.03050, 0.04789] violated | 0.91000 | 0.09000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.03550 [0.02783, 0.04457] violated | 0.02050 [0.01475, 0.02771] controlled | 0.94400 | 0.05600 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.27450 [0.25503, 0.29463] violated | 0.16250 [0.14659, 0.17941] violated | 0.56300 | 0.43700 | 130.891 | 201 | 19.784 |
| O'Brien-Fleming | 2000 | 0.04200 [0.03364, 0.05174] violated | 0.01850 [0.01306, 0.02541] controlled | 0.93950 | 0.06050 | 198.940 | 201 | 82.975 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.25/theta=-0.20

Seed `28419559662441199970276127889556073336972060207355902920791959046957113640238` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00050 [0.00001, 0.00278] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 24.364 | 47 | 11.682 |
| ARCI round | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.51450 | 0.48550 | 191.070 | 201 | 89.773 |
| Tango | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.01300 [0.00851, 0.01899] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 14.585 | 29 | 6.793 |
| O'Brien-Fleming | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 81.600 | 121 | 40.300 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.6/theta=0.00

Seed `45115609598644083432137403467433627347983378831824254935154332556752561707479` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00000 | 1.00000 | 14.184 | 23 | 6.592 |
| ARCI round | 10000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00037] controlled | 0.00300 | 0.99700 | 162.317 | 179 | 80.600 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 8.864 | 17 | 3.932 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 47.100 | 81 | 23.050 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.02350 | 0.01700 | 0.95950 | 0.04050 | 201.000 | 201 | 100.000 |

## R3-0.6/theta=-0.03

Seed `49172276926701363757628599068233811019778916641939352678155877461677066831686` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 25.408 | 49 | 12.204 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.88850 | 0.11150 | 199.920 | 201 | 95.157 |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00350 [0.00141, 0.00720] controlled | 0.00000 | 1.00000 | 15.318 | 35 | 7.159 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00000 | 1.00000 | 69.600 | 81 | 34.300 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.96100 | 0.03900 | 0.96100 | 201.000 | 201 | 100.000 |

## R3-0.6/theta=-0.05

Seed `58354555849549952597912678816055683547838242426749440596149105844577325861206` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.00050 [0.00001, 0.00278] controlled | 0.01300 | 0.98700 | 47.509 | 101 | 22.244 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00150 | 0.99850 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00550 | 0.99450 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.00900 [0.00534, 0.01419] controlled | 0.00150 | 0.99850 | 26.068 | 65 | 12.403 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00000 [0.00000, 0.00184] controlled | 0.00450 | 0.99550 | 99.980 | 161 | 49.262 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.6/theta=-0.10

Seed `34077770623196229427392435486820723163809468260570494330131455359307209579596` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 10000 | 0.17580 [0.16838, 0.18340] violated | 0.10810 [0.10208, 0.11435] violated | 0.71610 | 0.28390 | 157.368 | 201 | 23.156 |
| ARCI round | 10000 | 0.00000 [0.00000, 0.00037] controlled | 0.00000 [0.00000, 0.00037] controlled | 1.00000 | 0.00000 | 201.000 | 201 | — |
| Tango | 2000 | 0.09300 [0.08063, 0.10658] violated | 0.08100 [0.06941, 0.09383] violated | 0.82600 | 0.17400 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.03400 [0.02650, 0.04291] violated | 0.01850 [0.01306, 0.02541] controlled | 0.94750 | 0.05250 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.40900 [0.38735, 0.43092] violated | 0.20700 [0.18943, 0.22543] violated | 0.38400 | 0.61600 | 96.882 | 201 | 15.489 |
| O'Brien-Fleming | 2000 | 0.05200 [0.04268, 0.06266] violated | 0.01700 [0.01180, 0.02368] controlled | 0.93100 | 0.06900 | 197.500 | 201 | 74.638 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R3-0.6/theta=-0.20

Seed `22096425154997804758390879392011283709310921663804166954939553861189301642311` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00650 [0.00347, 0.01109] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 21.570 | 43 | 10.285 |
| ARCI round | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.56350 | 0.43650 | 190.661 | 201 | 88.157 |
| Tango | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.08450 [0.07268, 0.09756] violated | 0.00000 (outside null) | 0.00000 | 1.00000 | 13.441 | 29 | 6.221 |
| O'Brien-Fleming | 2000 | 0.00000 [0.00000, 0.00184] controlled | 0.00000 (outside null) | 0.00000 | 1.00000 | 97.880 | 121 | 48.440 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 1.00000 | 0.00000 | 1.00000 | 201.000 | 201 | 100.000 |

## R4/theta=0.00

Seed `50347281483452492685800495230074885048009615595811852786971730387684347005105` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.15400 [0.13845, 0.17057] descriptive | 0.00050 | 0.99950 | 14.781 | 27 | 6.844 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00050 [0.00001, 0.00278] descriptive | 0.47000 | 0.53000 | 161.723 | 201 | 62.946 |
| Tango | 2000 | 0.00000 (outside null) | 0.01650 [0.01138, 0.02309] descriptive | 0.06950 | 0.93050 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00200 [0.00055, 0.00511] descriptive | 0.27800 | 0.72200 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.09650 [0.08391, 0.11029] descriptive | 0.00000 | 1.00000 | 8.573 | 17 | 3.787 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00300 [0.00110, 0.00652] descriptive | 0.19950 | 0.80050 | 119.220 | 201 | 48.919 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.33850 | 0.35900 | 0.30250 | 0.69750 | 201.000 | 201 | 100.000 |

## R4/theta=-0.03

Seed `72027231617160017847712955769909576498866493518460562278966165870414195615100` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.24900 [0.23018, 0.26856] descriptive | 0.00400 | 0.99600 | 25.979 | 51 | 12.138 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00150 [0.00031, 0.00438] descriptive | 0.65100 | 0.34900 | 177.327 | 201 | 66.085 |
| Tango | 2000 | 0.00000 (outside null) | 0.04600 [0.03724, 0.05612] descriptive | 0.15000 | 0.85000 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.00600 [0.00310, 0.01046] descriptive | 0.44200 | 0.55800 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.16950 [0.15330, 0.18667] descriptive | 0.00000 | 1.00000 | 14.412 | 29 | 6.706 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.00700 [0.00383, 0.01172] descriptive | 0.35700 | 0.64300 | 148.100 | 201 | 58.865 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.17050 | 0.54350 | 0.28600 | 0.71400 | 201.000 | 201 | 100.000 |

## R4/theta=-0.05

Seed `41676181000298216681114921133340914747912442069535943693308180780104199936194` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.00000 (outside null) | 0.34050 [0.31973, 0.36174] descriptive | 0.02150 | 0.97850 | 37.340 | 79 | 16.372 |
| ARCI round | 2000 | 0.00000 (outside null) | 0.00200 [0.00055, 0.00511] descriptive | 0.77800 | 0.22200 | 186.398 | 201 | 67.113 |
| Tango | 2000 | 0.00000 (outside null) | 0.09950 [0.08673, 0.11346] descriptive | 0.23550 | 0.76450 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00000 (outside null) | 0.02400 [0.01775, 0.03170] descriptive | 0.57700 | 0.42300 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.00000 (outside null) | 0.25600 [0.23699, 0.27573] descriptive | 0.00100 | 0.99900 | 20.584 | 45 | 9.702 |
| O'Brien-Fleming | 2000 | 0.00000 (outside null) | 0.03350 [0.02605, 0.04235] descriptive | 0.49200 | 0.50800 | 165.700 | 201 | 65.256 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.09400 | 0.68550 | 0.22050 | 0.77950 | 201.000 | 201 | 100.000 |

## R4/theta=-0.10

Seed `48541575453054184754900869992219811944325283109640242283682797575306801132683` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.44350 [0.42157, 0.46559] descriptive | 0.50100 [0.47885, 0.52315] descriptive | 0.05550 | 0.94450 | 48.440 | 125 | 19.238 |
| ARCI round | 2000 | 0.05600 [0.04633, 0.06700] descriptive | 0.02950 [0.02253, 0.03789] descriptive | 0.91450 | 0.08550 | 195.679 | 201 | 68.883 |
| Tango | 2000 | 0.32750 [0.30695, 0.34856] descriptive | 0.33700 [0.31629, 0.35819] descriptive | 0.33550 | 0.66450 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.12600 [0.11176, 0.14134] descriptive | 0.15400 [0.13845, 0.17057] descriptive | 0.72000 | 0.28000 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.47550 [0.45341, 0.49766] descriptive | 0.51500 [0.49284, 0.53712] descriptive | 0.00950 | 0.99050 | 35.316 | 81 | 16.363 |
| O'Brien-Fleming | 2000 | 0.14500 [0.12985, 0.16120] descriptive | 0.19450 [0.17736, 0.21254] descriptive | 0.66050 | 0.33950 | 182.060 | 201 | 72.106 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.01400 | 0.90500 | 0.08100 | 0.91900 | 201.000 | 201 | 100.000 |

## R4/theta=-0.20

Seed `26279403364400123339525316585051843899846807270967554158024407925245065373661` · redraws 0

| Method | n | Wrong PASS | Wrong BLOCK | INCONCLUSIVE | Decisive | Mean launches | P90 launches | Mean decision round |
|---|---:|---|---|---:|---:|---:|---:|---:|
| ARCI default | 2000 | 0.15300 [0.13749, 0.16953] descriptive | 0.00000 (outside null) | 0.00300 | 0.99700 | 18.377 | 31 | 8.414 |
| ARCI round | 2000 | 0.00050 [0.00001, 0.00278] descriptive | 0.00000 (outside null) | 0.55300 | 0.44700 | 175.246 | 201 | 71.192 |
| Tango | 2000 | 0.01200 [0.00770, 0.01780] descriptive | 0.00000 (outside null) | 0.07050 | 0.92950 | 201.000 | 201 | 100.000 |
| Paired round bootstrap | 2000 | 0.00100 [0.00012, 0.00361] descriptive | 0.00000 (outside null) | 0.24550 | 0.75450 | 201.000 | 201 | 100.000 |
| Bayesian sequential (working model) | 2000 | 0.11350 [0.09992, 0.12822] descriptive | 0.00000 (outside null) | 0.00000 | 1.00000 | 10.193 | 19 | 4.596 |
| O'Brien-Fleming | 2000 | 0.00200 [0.00055, 0.00511] descriptive | 0.00000 (outside null) | 0.17600 | 0.82400 | 122.680 | 201 | 52.476 |

**McNemar, no-difference null**

| n | Better | Worse | No difference shown | Decisive | Mean launches | P90 launches | Mean decision round |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 0.00000 | 0.99750 | 0.00250 | 0.99750 | 201.000 | 201 | 100.000 |

## Registered expectations

- E1, both R1 readings controlled for each ARCI method: True.
- E2, all eight round readings controlled: True. Default violated in at least one shock regime after Holm: True.
- E3, R4 is descriptive only.
- E4, R1 at zero, paired mean launches (round minus default): 145.743 (paired normal 95% interval [145.433, 146.052]).

Holm at 0.05 over the two shock regimes. Within each regime the smaller one-sided exact binomial p-value is Bonferroni-adjusted for the two directions. A violation also requires the corresponding registered reading.

| Regime | Wrong BLOCK at zero p | Wrong PASS at margin p | Regime p | Holm p | Violated |
|---|---:|---:|---:|---:|---|
| R2a | 1 | 0.99998 | 1 | 1 | False |
| R2b | 1.74941e-71 | 0 | 0 | 0 | True |
