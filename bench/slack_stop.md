# Distance-to-go controller

This offline challenger studies losses close to a two- or three-point noninferiority
margin on 100 or 200 paired tasks. Both [state and batch APIs](slack_stop.py)
load the same [locked integer coefficients](slack_stop_lock.json). No CI policy,
provider integration or deployment recommendation is registered.

## Decision rule

Every round costs two launches. One prior discovery launch counts toward the
budget. The rule may stop after any crossing and otherwise retires at a subset
of the completed looks 2, 3, 4, 5, 7, 9, 12 and 16. It always stops by 20
completed rounds, or 41 launches. An early retirement is inconclusive. The
20-launch mean is an empirical study criterion. Individual paths can exceed it.

- [Forecasting](slack_stop_model.py) separates frequent reversals from persistent
  changes using past paired discordance and the two arms' variation. A sustained
  loss and a gain interrupted by occasional failures can coexist. A beta prior
  centered at 32/33 predicts the latter on a task where all baseline trials
  failed. The adjustment for variance has opposite signs for PASS and BLOCK.
- Stakes depend on the remaining rounds, estimated paired variance, direction,
  completed shift pattern and integer log-distance to 40. The main term scales
  with the square root of distance divided by remaining variance. A common
  stake applies to every task within one side. Opposite directions may differ.
- [Retirement](slack_stop_fit.py) estimates the value of continuing by backward
  induction on full development paths. At each look it trades eventual correct
  decisions against an estimated price per additional launch. Prices adapt to
  average cost per simulated condition. A smooth survival-probability fit then
  adjusts thresholds using the [completed-prefix features](edge_stop_features.py).
  Scores use integer cutoffs and adjustments in sixteenths. All outcome labels,
  source identities and simulation targets stay out of the runtime inputs.

## Evidence and assumptions

Let `D = new - old`, `m` be the fractional margin and `s` be 1 for PASS
or −1 for BLOCK. Given the prior completed rounds, the [exact state](slack_stop_state.py)
selects a common integer `a` for that side and projected task offsets `u_i`.
The per-task factor is

```
1 + s a (D_i + m - u_i) / [64 (1 - s m)].
```

The [projection](next_predict.py) makes the offsets sum to zero exactly and
caps each signed offset at `(1 - s m)((64 - 1)/a - 1)`. Even the least
favorable binary completion gives a factor of at least 1/64. Under the
directional null the conditional mean of the expected factors across tasks
is at most one. Conditional task independence and AM–GM then bound the
conditional expectation of the round product by one. Completing a missing
arm adversely only reduces that side's evidence. Freezing at retirement
preserves the bound.

Crossings use exact integer arithmetic at 40. Initial PASS/BLOCK wealth is
1 and 1 at 100 tasks, or 5/9 and 4/5 at 200. Ville's inequality therefore
gives 1/40 and 1/40 at 100, or 1/72 and 1/50 at 200. The [inherited
monitors](next_stop_model.py) keep the error and baseline vetoes.
Shared-round and mixed resampling can violate conditional independence.
Those results measure sensitivity. Repeated historical panels cannot
establish performance on fresh tasks.

The [accelerator](slack_stop_paths.py) removes terminated rows, uses grouped
log returns for the remaining tasks and replays ambiguous floating comparisons
with the scalar rule. Development fitting separately replays ambiguous
uncensored paths before learning any cutoffs.

## Development choices and reproduction

The [draw helper](slack_stop_draw.py) derives each development seed from the
experiment domain, phase, design, source, stage, intervention and layout.
It uses the existing 508 main conditions and 576 stress conditions. Only
432 stress conditions have a correct direction. Exact-boundary conditions
still count toward the design's cost objective.

The [sizing survey](slack_stop_search.py) ranks schedules by interpolating
log returns on a three-unit grid and separately pricing each development
condition. That calculation is optimistic. Its cutoffs never reach the
scorer. A second exploratory survey for 100 tasks at two points emphasized
the weakest unchanged and intermittent cases. The resulting fixed sizing
inputs are in `screen` in [the fit script](slack_stop_train.py). The fit
places extra weight on those historical interventions for this design.

The [final adjustment](slack_stop_calibrate.py) for 100/2 and 200/3 uses
a separate sample and 11 shared feature interactions. It adds a smooth
penalty for missing historical K10 rates and retains the launch objective.
The installed K10 gate supplies the paired historical reference. Fixed
workload labels influence development weights only. For 100/3 and 200/2
the original fitted continuation rules remain in force. These choices
followed inspection of development results, including targeted cost and
historical checks. Scores on those draws are unsuitable for confirmation.

In the isolated numerical validator, set BLAS and OpenMP to one thread and
run the following modules from the repository root. The environment must
include the existing source package, NumPy, SciPy and agentstats 0.14.0.

```powershell
$env:PYTHONPATH='src;.venv/Lib/site-packages'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:NUMEXPR_NUM_THREADS='1'
.venv/validator/Scripts/python.exe -m bench.slack_stop_search 100:3 200:2 200:3
.venv/validator/Scripts/python.exe -m bench.slack_stop_train 100:2 100:3 200:2 200:3
.venv/validator/Scripts/python.exe -m bench.slack_stop_calibrate 100:2 200:3 --assemble
.venv/validator/Scripts/python.exe -m bench.slack_stop_verify
```

The first three commands write under `runs/slack_stop/`. Compare the
reported hash of `lock.json` with the fingerprint in [the loader](slack_stop.py).
The lock records exact integers. Optimizer versions and numerical libraries
can affect a newly fitted model. The [last command](slack_stop_verify.py)
uses the pinned policy and compares the active batch, uncensored replay
and exact scalar outcomes on read-only inputs.
