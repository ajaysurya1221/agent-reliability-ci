import Cases.Model

/-!
# Every rounding makes a balance smaller

The payment uses whole numbers. This file compares it with the same payment without any rounding.
-/
set_option autoImplicit false
namespace Cases
open Finset

theorem total_eq {k : ℕ} (f : Fin k → ℕ) : total f = ∑ i, f i := List.sum_ofFn ..

theorem floor_eq (x : ℚ) : x.floor = ⌊(x : ℝ)⌋ := by
  rw [Rat.floor_cast]; rfl

theorem ceil_eq (x : ℚ) : x.ceil = ⌈(x : ℝ)⌉ := by
  have h : x.ceil = -(-x).floor := by
    unfold Rat.ceil Rat.floor
    rcases eq_or_ne x.den 1 with h | h
    · simp [h]
    · have hd : ¬ (x.den : ℤ) ∣ x.num := fun hd => h (by
        have := Int.natCast_dvd.mp hd
        exact x.reduced.symm.eq_one_of_dvd this)
      simp only [Rat.neg_den, h, if_false, Rat.neg_num, Int.neg_ediv, hd]
      rw [Int.sign_eq_one_of_pos (by exact_mod_cast x.pos)]
      omega
  rw [h, floor_eq, Rat.cast_neg, Int.floor_neg, neg_neg]

/-- D is at least S (1 - s m). -/
theorem price_ge (m : ℚ) (s : Side) :
    (S : ℝ) * (1 - s.sign * m) ≤ price m s := by
  have pos (z : ℤ) : (z : ℝ) ≤ z.toNat := by exact_mod_cast Int.self_le_toNat z
  cases s
  · refine le_trans ?_ (pos _)
    have := Int.floor_le (((m * S : ℚ) : ℝ))
    rw [floor_eq]
    push_cast at this ⊢
    simp only [Side.sign, Int.cast_one]
    linarith
  · refine le_trans ?_ (pos _)
    have := Int.le_ceil (((m * S : ℚ) : ℝ))
    rw [ceil_eq]
    push_cast at this ⊢
    simp only [Side.sign, Int.cast_neg, Int.cast_one]
    linarith

theorem div_le (a b : ℕ) : ((a / b : ℕ) : ℝ) ≤ (a : ℝ) / b := Nat.cast_div_le

/-- X = 1 + s x, also for a lost pair. -/
theorem gain_eq (s : Side) (r : Result) : (gain s r : ℝ) = 1 + s.sign * counted s r := by
  have h : (gain s r : ℤ) = 1 + s.sign * counted s r := by
    rcases r with _ | ⟨x, y⟩
    · cases s <;> decide
    · cases x <;> cases y <;> cases s <;> decide
  exact_mod_cast h

variable {n : ℕ} {rule : Rule n}

/-- The rounded payment is at most the exact one. -/
theorem pay_le (valid : rule.Valid) (k : Tickets n rule.accounts) (V : Balances rule.accounts)
    (a : Report n) (s : Side) (h : Fin (rule.accounts s)) :
    (rule.pay k V a s h : ℝ) ≤ V s h *
      ((S - rule.stake s h) * k.cash s h a.case * total k.draw /
          (S * total (k.cash s h) * k.draw a.case) +
        rule.stake s h * gain s a.result * total k.draw /
          (price rule.margin s * n * k.draw a.case)) := by
  have hb : rule.stake s h ≤ S := by have := (valid.stakes s h).2; omega
  have hU : (0 : ℝ) < U := by norm_num [U]
  have h1 := div_le (U * (S - rule.stake s h) * k.cash s h a.case * total k.draw)
    (S * total (k.cash s h) * k.draw a.case)
  have h2 := div_le (U * rule.stake s h * gain s a.result * total k.draw)
    (price rule.margin s * n * k.draw a.case)
  unfold Rule.pay newBalance
  refine le_trans (Nat.cast_le.mpr (min_le_right _ _)) ((div_le _ _).trans ?_)
  rw [Nat.cast_mul, mul_div_assoc]
  apply mul_le_mul_of_nonneg_left _ (Nat.cast_nonneg _)
  rw [div_le_iff₀ hU, Nat.cast_add]
  apply (add_le_add h1 h2).trans (le_of_eq _)
  push_cast [Nat.cast_sub hb]
  ring

end Cases
