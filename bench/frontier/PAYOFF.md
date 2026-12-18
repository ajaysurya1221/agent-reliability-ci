# One-round evidence from losses and gains

This is a research certificate for a restricted family of wagers. A new
independent proof review and prospective qualification are required before
release. The construction leaves the directional error allowances and the
ledger unchanged.

## Conditional model and result

Condition on everything available before launching either evaluated arm of
the next round. Fix a task count $n$, a positive integer margin count
$\mu=nm/100<n$ for margin $m$ in percentage points, and the complete-data
labels $X_i \in \{-1,0,1\}$, with $+1$ for a loss and $-1$ for a gain.
Task pairs must be conditionally independent across tasks. Dependence within
a pair is unrestricted. Write $L$ and $G$ for the numbers of losses and gains.

* For PASS the null is $\sum_i E[X_i]\ge\mu$. The payoff $f(L,G)$ decreases
  weakly in $L$ and increases weakly in $G$.
* For BLOCK the null is $\sum_i E[X_i]\le\mu$. Both monotonicities reverse.
  The boundary still has **positive** loss count $\mu$.

Choose a finite, nonnegative table before this round. At every point with
all indicated successors in the triangle $L+G\le n$, require

$$
f(L+1,G)+f(L,G+1)\le 2 f(L,G),
\qquad f(L+1,G+1)\le f(L,G).
$$

The first inequality applies even on $L+G=n-1$. For either null the exact
largest expectation of this table is

$$
C=\max_{d,h} E f\big(d+\mathrm{Bin}(h,(\mu-d)/h),0\big).
$$

Include the point mass at $\mu$ and all integers $0\le d<\mu$ and
$\mu-d<h\le n-d$. This leaves $1+\mu(n-\mu)$ laws. At the largest supported
design of 200 tasks and three points, there are 1,165. The factor $f/C$
has conditional expectation at most one for $C>0$.

## Proof

1. **Reduce to equality.** Under the PASS null, independently mix each task
   with a deterministic gain at a common mixing probability chosen to reach
   equality. This can only increase the payoff. Under the BLOCK null mix
   instead with a deterministic loss.
2. **Cancel within a task.** Hold the others fixed. Replace equal masses on
   loss and gain by ties until only one sign remains for this task. The
   first inequality makes the change nondecreasing in expectation, with
   unchanged mean net loss. Perform this independently in every task.
3. **Cancel across tasks.** Choose two tasks with opposite signs, one losing
   with probability $p$ and one gaining with probability $q$. Replace them
   by a tie and a single task with the same net mean $p-q$, carrying only
   the surviving sign. With all other counts held fixed, let $f_{ij}$ be
   the payoff after adding $i$ losses and $j$ gains. The exact expectation
   increment is

   $$
   (\min(p,q)-pq)(2f_{00}-f_{10}-f_{01})+pq(f_{00}-f_{11})\ge 0.
   $$

   Both coefficients are nonnegative. Each operation removes at least one
   nonzero task. The positive total mean leaves only independent Bernoulli
   losses with probabilities summing to $\mu$.
4. **Enumerate the Bernoulli extreme points.** Choose a maximizer with the
   fewest fractional probabilities. A maximizer exists by continuity on a
   compact set. For any two interior probabilities at fixed sum the
   symmetric, separately affine expectation is a constant plus a coefficient
   times their product. A positive coefficient requires equal probabilities.
   Otherwise a boundary choice is at least as good, contradicting the minimal
   number of interior coordinates. Thus all interior probabilities are
   equal. This gives the shifted binomials above, including the deterministic
   case when no coordinate is interior. Every enumerated law is admissible,
   proving equality. This last step is the classical
   [Bernoulli extremal reduction](https://doi.org/10.1214/aoms/1177728178).

The verifier checks both local inequalities and monotonicity on **every**
integer numerator, then compares all null expectations by exact cross
multiplication. It rejects malformed or unnormalizable wagers.

## Two constructions

### Soft PASS wagers

Start with row $A_\ell=(1-q)^{\max(0,\ell-k)}$ at zero gains, with $q$ in
sixty-fourths. For each next gain count construct the row

$$
B_\ell=\min(2A_\ell-A_{\ell+1}, A_{\ell-1})
$$

and omit the second term at $\ell=0$. This is the largest next row allowed
by the two inequalities given the previous row. Since $B_\ell\ge A_\ell
\ge B_{\ell+1}$, this extends a nonnegative decreasing row reliably. At
$k=0$ it recovers the normalized common product of $1-qX_i$. The greedy
extension makes no claim about optimality over later rows.

### Terminal events

The terminal menu uses $3L-2G\le b$ for PASS and $4G-3L\le b$ for BLOCK.
A binary indicator often violates the local inequalities. To bound its
probability, compute the smallest admissible majorant of the indicator $I$.
Work backwards from the edge $L+G=n$ where the majorant equals $I$. At
interior points use

$$
f(L,G)=\max\left(
I(L,G),\ \frac{f(L+1,G)+f(L,G+1)}{2},\ f(L+1,G+1)
\right)
$$

and omit the last term when it falls outside the triangle. The dyadic
denominator $2^n$ suffices since moving one step inward increases the
denominator by at most a factor of two.

For PASS let $u=f(L+1,G)$ and $v=f(L,G+1)$. On the boundary of the
recursion $u\le v$ by the score. Further inward the induction hypothesis
gives $u\le f(L+1,G+1)\le v$. Since $I(L,G)\le v$, the new value lies in
$[u,v]$, which proves monotonicity. Interchange loss and gain for BLOCK.
Every admissible majorant must dominate each term by backward induction,
so this one minimizes the certified price within the restricted family.

Let $C$ be its exact null expectation bound. The pinned menu uses
$\widehat C=\lceil 2^{48} C\rceil/2^{48}$. The event wager pays
$1/\widehat C$ on a hit and zero otherwise. Its mean is at most one since
$I\le f$. The price can be conservative for the event itself. In particular,
this argument gives no support for using a smaller price estimated on a
single boundary law.

## Combining rounds and verification

Choose one factor per direction from the prefix, using only the
remaining affordable horizon and information observed so far. A payoff chosen on a round's data must never
be applied to that round. Use the least favorable completion of missing
labels separately for each direction. Monotonicity makes the observed
factor no larger than its complete-data counterpart, even for informative
missingness. With each null assumed conditional on prior history, multiplying
predictable certified wagers gives a nonnegative supermartingale. Early
retirement freezes wealth. Ville's inequality bounds the probability of
ever reaching 40 by initial wealth divided by 40. This is per campaign.

Pooling the losses across adaptively distributed rounds can fail. With
two tasks and mean loss one per round, draw two fair Bernoulli losses
initially. After zero losses force exactly one loss in the second round,
otherwise repeat the first-round law. The probability of at most one
total loss is $3/8$, exceeding the pooled binomial $5/16$.

Run the certificate and independent small-suite tests offline.

~~~sh
python -B -m bench.frontier.payoff
python -B -m pytest tests/unit/frontier/test_payoff.py
~~~

The tests enumerate all four-task loss, gain and tie laws on a sixths grid
up to permutation. The grid includes all extremizers at mean two. The
tests also check a rational implementation of the majorant, invalid
tables, the adaptive counterexample and all 301 pinned event prices.
