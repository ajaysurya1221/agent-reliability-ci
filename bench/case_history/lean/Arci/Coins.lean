import Arci.Known

/-!
# One coin for each case

Take a round with two halves. In each half, every case runs once, with one of the two versions.
For each case and round there is one coin:

* heads: the old version runs in the first half and the new version in the second half,
* tails: the new version runs in the first half and the old version in the second half.

The coins are fair and independent, of each other and of all that is taken as known about the
round. In the first and in the second half, the old and the new version may pass with any chances.
So one half may be bad for many cases at once. The theorem `coin_for_each_case` says that the limit
still holds, if two things are true: given all coins, the pairs of the cases are independent, and
the halves act on each case only through its own coin. The old and the new result of one case may
depend on each other.

ARCI does not offer this design today. It uses one order for a whole round, and `Arci/OneCoin.lean`
shows that the limit can fail then.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
open Finset
variable {n : Nat} {Ω : Type} [Fintype Ω]

/-- The chances to pass of one case in one round: of the old and of the new version, in the first
and in the second half of the round. -/
structure Chances where
  oldFirst : ℝ
  oldSecond : ℝ
  newFirst : ℝ
  newSecond : ℝ

/-- The chance of the old version in the half where it runs: the first one for heads. -/
def Chances.old (c : Chances) (heads : Bool) : ℝ := if heads then c.oldFirst else c.oldSecond

/-- The chance of the new version in the half where it runs: the second one for heads. -/
def Chances.new (c : Chances) (heads : Bool) : ℝ := if heads then c.newSecond else c.newFirst

/-- The loss of one case: the mean chance of the old version over both halves, minus the mean
chance of the new version over both halves. -/
def Chances.loss (c : Chances) : ℝ :=
  (c.oldFirst + c.oldSecond) / 2 - (c.newFirst + c.newSecond) / 2

/-- One round with one coin for each case. `Q` is the law of all that can happen, given what is
known before the round. `coin ω i` is the coin of case `i` (`true` is heads), and `pairs ω i` is
its true pair, the old grade first. -/
structure CoinRound (Q : Law Ω) (coin : Ω → Fin n → Bool) (pairs : Ω → Results n)
    (chance : Fin n → Chances) : Prop where
  /-- The coins are fair and independent: each row of `n` coins has the same chance. -/
  fair : ∀ c, Q.prob coin c = (1 / 2 : ℝ) ^ n
  /-- Given all coins, the pairs of the cases are independent all together. -/
  independent : ∀ c (hc : 0 < Q.prob coin c), (Q.given coin c hc).Independent pairs
  /-- Given all coins, the law of a pair depends only on the coin of its own case. -/
  own_coin : ∀ c (hc : 0 < Q.prob coin c) c' (hc' : 0 < Q.prob coin c') i, c i = c' i →
    ∀ x, (Q.given coin c hc).prob (fun ω => pairs ω i) x =
      (Q.given coin c' hc').prob (fun ω => pairs ω i) x
  /-- Given all coins, the old version passes with the chance of the half where it runs. -/
  old_passes : ∀ c (hc : 0 < Q.prob coin c) i,
    (Q.given coin c hc).prob (fun ω => (pairs ω i).1) true = (chance i).old (c i)
  /-- Given all coins, the new version passes with the chance of the half where it runs. -/
  new_passes : ∀ c (hc : 0 < Q.prob coin c) i,
    (Q.given coin c hc).prob (fun ω => (pairs ω i).2) true = (chance i).new (c i)

/-- The chance of `X = x` is the mean of the chances given each value of `C`. -/
theorem Law.prob_split {α β : Type} [DecidableEq α] [Fintype β] [DecidableEq β] (Q : Law Ω)
    (C : Ω → β) (X : Ω → α) (x : α) (hC : ∀ c, 0 < Q.prob C c) :
    Q.prob X x = ∑ c, Q.prob C c * (Q.given C c (hC c)).prob X x := by
  have part : ∀ c, Q.prob C c * (Q.given C c (hC c)).prob X x =
      ∑ ω, if C ω = c then Q.piece X x ω else 0 := by
    intro c
    change Q.prob C c * (∑ ω, (Q.given C c (hC c)).piece X x ω) = _
    rw [mul_sum]
    apply sum_congr rfl
    intro ω _
    have ne := (hC c).ne'
    by_cases a : X ω = x <;> by_cases b : C ω = c <;> simp [a, b, Law.piece, Law.given]
    field_simp
  simp only [part]
  rw [sum_comm]
  simp [Law.prob]

/-- The chance of a pass is the sum over both possible grades of the other version. -/
theorem Law.prob_old (Q : Law Ω) (X : Ω → Pair) :
    Q.prob (fun ω => (X ω).1) true = Q.prob X (true, false) + Q.prob X (true, true) := by
  simp only [Law.prob, ← sum_add_distrib]
  apply sum_congr rfl
  intro ω _
  rcases h : X ω with ⟨a, b⟩
  cases a <;> cases b <;> simp [Law.piece, h]

theorem Law.prob_new (Q : Law Ω) (X : Ω → Pair) :
    Q.prob (fun ω => (X ω).2) true = Q.prob X (false, true) + Q.prob X (true, true) := by
  simp only [Law.prob, ← sum_add_distrib]
  apply sum_congr rfl
  intro ω _
  rcases h : X ω with ⟨a, b⟩
  cases a <;> cases b <;> simp [Law.piece, h]

namespace CoinRound
variable {Q : Law Ω} {coin : Ω → Fin n → Bool} {pairs : Ω → Results n} {chance : Fin n → Chances}

theorem pos (h : CoinRound Q coin pairs chance) (c : Fin n → Bool) : 0 < Q.prob coin c := by
  rw [h.fair]
  positivity

/-- The law of the pair of case `i` if its own coin shows `b`. -/
def pairLaw (h : CoinRound Q coin pairs chance) (i : Fin n) (b : Bool) (x : Pair) : ℝ :=
  (Q.given coin (fun _ => b) (h.pos _)).prob (fun ω => pairs ω i) x

theorem given_coins (h : CoinRound Q coin pairs chance) (c : Fin n → Bool) (i : Fin n) (x : Pair) :
    (Q.given coin c (h.pos c)).prob (fun ω => pairs ω i) x = h.pairLaw i (c i) x := by
  unfold pairLaw
  exact h.own_coin c (h.pos c) (fun _ => c i) (h.pos _) i rfl x

/-- Without a look at the coins, the chance of a whole row of pairs is a product. -/
theorem joint (h : CoinRound Q coin pairs chance) (x : Results n) :
    Q.prob pairs x = ∏ i, (h.pairLaw i true (x i) + h.pairLaw i false (x i)) / 2 := by
  rw [Q.prob_split coin pairs x h.pos]
  have half : ∀ i, (h.pairLaw i true (x i) + h.pairLaw i false (x i)) / 2 =
      ∑ b : Bool, 1 / 2 * h.pairLaw i b (x i) := by
    intro i
    rw [Fintype.sum_bool]
    ring
  simp only [half]
  rw [Fintype.prod_sum]
  apply sum_congr rfl
  intro c _
  rw [h.independent c (h.pos c) x, prod_mul_distrib, h.fair]
  simp [h.given_coins]

/-- Without a look at the coins, the law of one pair is the mean of its two laws. -/
theorem single (h : CoinRound Q coin pairs chance) (i : Fin n) (x : Pair) :
    Q.prob (fun ω => pairs ω i) x = (h.pairLaw i true x + h.pairLaw i false x) / 2 := by
  rw [Q.prob_split coin (fun ω => pairs ω i) x h.pos]
  have term : ∀ c : Fin n → Bool,
      Q.prob coin c * (Q.given coin c (h.pos c)).prob (fun ω => pairs ω i) x =
        ∏ j, (1 / 2 * if j = i then h.pairLaw i (c j) x else 1) := by
    intro c
    rw [h.given_coins, prod_mul_distrib, h.fair, prod_ite_eq']
    simp
  simp only [term]
  rw [← Fintype.prod_sum (fun j b => (1 / 2 : ℝ) * if j = i then h.pairLaw i b x else 1),
    prod_eq_single i]
  · simp
    ring
  · intro j _ hj
    simp [hj]
  · simp

/-- Without a look at the coins, the pairs of the round are independent all together. -/
theorem pairs_independent (h : CoinRound Q coin pairs chance) : Q.Independent pairs := by
  intro x
  rw [h.joint]
  exact prod_congr rfl fun i _ => (h.single i (x i)).symm

/-- The mean loss of the round is the mean of the losses of the cases. -/
theorem meanLoss_eq (h : CoinRound Q coin pairs chance) :
    Q.meanLoss pairs = (∑ i, (chance i).loss) / n := by
  have old (i : Fin n) (b : Bool) :
      h.pairLaw i b (true, false) + h.pairLaw i b (true, true) = (chance i).old b := by
    rw [← h.old_passes (fun _ => b) (h.pos _) i, Law.prob_old]
    rfl
  have new (i : Fin n) (b : Bool) :
      h.pairLaw i b (false, true) + h.pairLaw i b (true, true) = (chance i).new b := by
    rw [← h.new_passes (fun _ => b) (h.pos _) i, Law.prob_new]
    rfl
  unfold Law.meanLoss
  congr 1
  rw [← sum_neg_distrib]
  apply sum_congr rfl
  intro i _
  have o₁ := old i true
  have o₂ := old i false
  have n₁ := new i true
  have n₂ := new i false
  simp only [Chances.old, Chances.new, if_true, Bool.false_eq_true, if_false] at o₁ o₂ n₁ n₂
  rw [Q.E_value (fun ω => pairs ω i) (fun x => (diff x : ℝ))]
  simp only [h.single, Chances.loss, ← o₁, ← o₂, ← n₁, ← n₂, Fintype.sum_prod_type,
    Fintype.sum_bool, diff]
  simp
  ring

end CoinRound

/-- **The limit with one coin for each case and round.** `H t` is what is known before round `t`:
at least all that the rule has seen, as in `Arci/Known.lean`. `chance t x i` holds the four chances
of case `i` in round `t`, if `H t` has the value `x`. As long as there is no verdict, the round has
one fair, independent coin for each case. Given `H t` and all coins, the pairs are independent, and
each one depends only on its own coin.

If the mean loss of these rounds is always at least the margin `a / b`, a PASS has a chance of at
most 1/40. If it is always at most the margin, a BLOCK has a chance of at most 1/40. -/
theorem coin_for_each_case (n k a b : Nat) (hn : 1 ≤ n) (h6 : 6 ≤ k) (h40 : k ≤ 40)
    (ha : 0 < a) (hab : a < b) {A : Fin k → Type} [∀ t, Fintype (A t)] [∀ t, DecidableEq (A t)]
    (P : Law Ω) (R : Ω → Path n k) (H : ∀ t : Fin k, Ω → A t) (knows : Knows R H)
    (coin : Fin k → Ω → Fin n → Bool) (chance : ∀ t : Fin k, A t → Fin n → Chances)
    (coins : ∀ t (x : A t) (hx : 0 < P.prob (H t) x), Undecided ⟨k, a, b⟩ R H t x →
      CoinRound (P.given (H t) x hx) (coin t) (fun ω => (R ω t).1) (chance t x)) :
    ((∀ t (x : A t), 0 < P.prob (H t) x → Undecided ⟨k, a, b⟩ R H t x →
        (a : ℝ) / b ≤ (∑ i, (chance t x i).loss) / n) →
      P.prob (fun ω => (run ⟨k, a, b⟩ (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t (x : A t), 0 < P.prob (H t) x → Undecided ⟨k, a, b⟩ R H t x →
        (∑ i, (chance t x i).loss) / n ≤ (a : ℝ) / b) →
      P.prob (fun ω => (run ⟨k, a, b⟩ (R ω)).verdict) .block ≤ (1 : ℝ) / 40) := by
  have valid : Plan.Valid ⟨k, a, b⟩ n := ⟨hn, h6, h40, ha, hab⟩
  refine ⟨fun h => known_while_open valid .pass P R H knows fun t x hx still => ?_,
    fun h => known_while_open valid .block P R H knows fun t x hx still => ?_⟩
  all_goals
    have round := coins t x hx still
    refine ⟨round.pairs_independent, ?_⟩
    rw [round.meanLoss_eq]
    exact h t x hx still

end
end Arci
