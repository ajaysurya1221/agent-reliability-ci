import Cases.Mean
import Cases.Rounding

/-!
# Step 1: one pair

On average, one pair multiplies a balance by at most f = 1 + a s (m - l). Here l is the loss of the
pair and a = b/(S (1 - s m)). The draw tickets and the cash tickets have dropped out of f.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open Finset
open scoped Classical

variable {n : ℕ} {Ω Label : Type} [Fintype Ω]

/-- The factor f of step 1. -/
def bound (rule : Rule n) (s : Side) (h : Fin (rule.accounts s)) (l : ℝ) : ℝ :=
  1 + rule.stake s h / (S * (1 - s.sign * rule.margin)) * s.sign * (rule.margin - l)

variable {w : World n Ω Label} {rule : Rule n}

/-- There is at least one case. -/
theorem cases_pos (w : World n Ω Label) (ω : Ω) : (0 : ℝ) < n := by
  exact_mod_cast Fin.pos (w.report ω 0).case

/-- 1 - s m is above 0, because the margin lies between 0 and 1. -/
theorem price_pos (valid : rule.Valid) (s : Side) : (0 : ℝ) < 1 - s.sign * rule.margin := by
  have h0 : (0 : ℝ) < rule.margin := by exact_mod_cast valid.margin_pos
  have h1 : (rule.margin : ℝ) < 1 := by exact_mod_cast valid.margin_lt
  cases s <;> simp only [Side.sign] <;> push_cast <;> linarith

/-- The mean of X is not negative, so neither is 1 - s l. -/
theorem one_sub_loss_nonneg (s : Side) (t : ℕ) (ω : Ω) : 0 ≤ 1 - s.sign * w.loss s t ω := by
  have hn := cases_pos w ω
  have cell (i : Fin n) (o : Bool) : 0 ≤ 1 + s.sign * w.meanChange s t ω i o := by
    unfold World.meanChange
    set B : Ω → Prop := fun ω' => w.known t ω' = w.known t ω ∧
      (w.report ω' t).case = i ∧ (w.report ω' t).oldFirst = o
    have h0 : 0 ≤ w.law.chance B := w.law.chance_nonneg B
    rcases h0.eq_or_lt with hz | hp
    · simp [Law.meanGiven, ← hz]
    · rw [← w.law.meanGiven_linear hp]
      apply div_nonneg _ h0
      apply sum_nonneg
      intro ω' _
      split
      · beta_reduce; rw [← gain_eq]; exact mul_nonneg (w.law.nonneg ω') (Nat.cast_nonneg _)
      · exact le_rfl
  have h : 1 - s.sign * w.loss s t ω =
      1 / (2 * n) * ∑ i : Fin n, ∑ o, (1 + s.sign * w.meanChange s t ω i o) := by
    simp only [sum_add_distrib, ← mul_sum, sum_const, card_univ, Fintype.card_fin,
      Fintype.card_bool, nsmul_eq_mul]
    unfold World.loss
    field_simp
  rw [h]
  exact mul_nonneg (by positivity) (sum_nonneg fun i _ => sum_nonneg fun o _ => cell i o)

/-- Step 1. Given the label of pair t, one pair multiplies the balance by at most f on average. The
balances V before the pair may be any numbers. -/
theorem one_pair (valid : rule.Valid) {ω : Ω} {t : ℕ} (hw : 0 < w.law.weight ω)
    (fit : w.Fits rule ω t) (V : Balances rule.accounts) (s : Side) (h : Fin (rule.accounts s)) :
    w.law.meanGiven
      (fun ω' => (rule.pay (rule.tickets (w.seen ω t)) V (w.report ω' t) s h : ℝ))
      (fun ω' => w.known t ω' = w.known t ω) ≤ V s h * bound rule s h (w.loss s t ω) := by
  set k := rule.tickets (w.seen ω t)
  set B : Ω → Prop := fun ω' => w.known t ω' = w.known t ω
  set b := rule.stake s h
  set D := price rule.margin s
  let X : Ω → Fin n × Bool := fun ω' => ((w.report ω' t).case, (w.report ω' t).oldFirst)
  have hn : (0 : ℝ) < n := cases_pos w ω
  have hS : (0 : ℝ) < S := by norm_num [S]
  have hr (i : Fin n) : (0 : ℝ) < k.draw i := by exact_mod_cast k.draw_pos i
  have hR : (0 : ℝ) < total k.draw := by
    rw [total_eq]; push_cast
    exact sum_pos (fun i _ => hr i) ⟨(w.report ω t).case, mem_univ _⟩
  have hC : (0 : ℝ) < total (k.cash s h) := by
    rw [total_eq]; push_cast
    exact sum_pos (fun i _ => by exact_mod_cast k.cash_pos s h i) ⟨(w.report ω t).case, mem_univ _⟩
  have hp := price_pos valid s
  have hD : (0 : ℝ) < D := (mul_pos hS hp).trans_le (price_ge rule.margin s)
  have hBp : 0 < w.law.chance B := w.law.chance_pos hw rfl
  -- Each case and order has its own chance, and it is not 0.
  have draw (x : Fin n × Bool) : w.law.chanceGiven (fun ω' => X ω' = x) B =
      (k.draw x.1 : ℝ) / total k.draw * (1 / 2) := by
    rw [← fit.drawn x.1 x.2]
    unfold Law.chanceGiven
    congr 1
    exact w.law.chance_congr fun ω' => and_congr (by simp [X, Prod.ext_iff]) Iff.rfl
  have parts (x : Fin n × Bool) : 0 < w.law.chance fun ω' => B ω' ∧ X ω' = x := by
    have h := draw x
    have hx := hr x.1
    have : 0 < w.law.chanceGiven (fun ω' => X ω' = x) B := by rw [h]; positivity
    unfold Law.chanceGiven at this
    rw [w.law.chance_congr fun ω' => and_comm (a := B ω')]
    exact (div_pos_iff_of_pos_right hBp).mp this
  -- Without rounding, the factor for the case i is A i + G i * X. A i is what is not at stake.
  let A (i : Fin n) : ℝ :=
    (S - b) * k.cash s h i * total k.draw / (S * total (k.cash s h) * k.draw i)
  let G (i : Fin n) : ℝ := b * total k.draw / (D * n * k.draw i)
  let paid (ω' : Ω) : ℝ := rule.pay k V (w.report ω' t) s h
  have cell (x : Fin n × Bool) :
      w.law.meanGiven paid (fun ω' => B ω' ∧ X ω' = x) ≤
      V s h * (A x.1 + G x.1) + V s h * G x.1 * s.sign * w.meanChange s t ω x.1 x.2 := by
    refine (w.law.meanGiven_mono (g := fun ω' => V s h * (A x.1 + G x.1) +
      V s h * G x.1 * s.sign * (counted s (w.report ω' t).result : ℝ)) ?_).trans (le_of_eq ?_)
    · rintro ω' ⟨_, hx⟩
      apply (pay_le valid k V _ s h).trans (le_of_eq _)
      have : (w.report ω' t).case = x.1 := congrArg Prod.fst hx
      rw [this, gain_eq]
      simp only [A, G]
      ring
    · rw [w.law.meanGiven_linear (parts x)]
      congr 2
      unfold World.meanChange Law.meanGiven
      have e (ω' : Ω) : (B ω' ∧ X ω' = x) ↔ (w.known t ω' = w.known t ω ∧
          (w.report ω' t).case = x.1 ∧ (w.report ω' t).oldFirst = x.2) := by
        exact and_congr Iff.rfl (by simp [X, Prod.ext_iff])
      simp only [e]
  -- Add up over the draw. Its chances cancel the tickets.
  rw [w.law.meanGiven_split X B _ parts]
  have step : ∑ x, w.law.chanceGiven (fun ω' => X ω' = x) B *
        w.law.meanGiven paid (fun ω' => B ω' ∧ X ω' = x) ≤
      ∑ x : Fin n × Bool, (k.draw x.1 : ℝ) / total k.draw * (1 / 2) *
        (V s h * (A x.1 + G x.1) + V s h * G x.1 * s.sign * w.meanChange s t ω x.1 x.2) := by
    apply sum_le_sum
    intro x _
    rw [draw x]
    have := hr x.1
    exact mul_le_mul_of_nonneg_left (cell x) (by positivity)
  refine step.trans ?_
  have term (i : Fin n) (o : Bool) : (k.draw i : ℝ) / total k.draw * (1 / 2) *
        (V s h * (A i + G i) + V s h * G i * s.sign * w.meanChange s t ω i o) =
      V s h * ((S - b) / (2 * S * total (k.cash s h)) * k.cash s h i + b / (2 * D * n)) +
        V s h * (b / (2 * D * n) * s.sign) * w.meanChange s t ω i o := by
    have := (hr i).ne'
    simp only [A, G]
    field_simp
    ring
  rw [Fintype.sum_prod_type]
  simp only [term, sum_add_distrib, ← mul_sum, sum_const, card_univ, Fintype.card_fin,
    Fintype.card_bool, nsmul_eq_mul]
  have hc : ∑ i, (k.cash s h i : ℝ) = total (k.cash s h) := by rw [total_eq]; push_cast; rfl
  have hl : ∑ i, ∑ o, w.meanChange s t ω i o = -(2 * n) * w.loss s t ω := by
    unfold World.loss; field_simp
  have hs := one_sub_loss_nonneg (w := w) s t ω
  rw [hc, hl]
  have e : (V s h : ℝ) * ((S - b) / (2 * S * total (k.cash s h)) * (2 * total (k.cash s h)) +
        2 * (n * (b / (2 * D * n)))) +
      V s h * (b / (2 * D * n) * s.sign) * (-(2 * n) * w.loss s t ω) =
      V s h * ((S - b) / S + b / D * (1 - s.sign * w.loss s t ω)) := by
    field_simp; ring
  push_cast at e ⊢
  rw [e]
  -- The price D is rounded against the side.
  apply mul_le_mul_of_nonneg_left _ (Nat.cast_nonneg _)
  have hd : (b : ℝ) / D ≤ b / (S * (1 - s.sign * rule.margin)) :=
    div_le_div_of_nonneg_left (Nat.cast_nonneg _) (mul_pos hS hp) (price_ge rule.margin s)
  apply (add_le_add_left (mul_le_mul_of_nonneg_right hd hs) _).trans (le_of_eq _)
  unfold bound
  have := hp.ne'
  field_simp
  ring

/-- f is above 0, whatever the loss is. -/
theorem bound_pos (valid : rule.Valid) (s : Side) (h : Fin (rule.accounts s)) (t : ℕ) (ω : Ω) :
    0 < bound rule s h (w.loss s t ω) := by
  have hp := price_pos valid s
  have hS : (0 : ℝ) < S := by norm_num [S]
  have hb : (rule.stake s h : ℝ) < S := by
    have := (valid.stakes s h).2
    have : rule.stake s h < S := lt_of_le_of_lt this (by decide)
    exact_mod_cast this
  have hl := one_sub_loss_nonneg (w := w) s t ω
  have e : bound rule s h (w.loss s t ω) = (1 - rule.stake s h / S) +
      rule.stake s h / (S * (1 - s.sign * rule.margin)) * (1 - s.sign * w.loss s t ω) := by
    unfold bound
    have := hp.ne'
    field_simp
    ring
  rw [e]
  have : (rule.stake s h : ℝ) / S < 1 := (div_lt_one hS).mpr hb
  have : 0 ≤ rule.stake s h / (S * (1 - s.sign * rule.margin)) * (1 - s.sign * w.loss s t ω) := by
    positivity
  linarith

end
end Cases
