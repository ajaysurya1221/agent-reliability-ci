import Cases.Imports

/-!
# Positive numbers with a mean of at most 1 have a product of at most 1

This is the inequality between the geometric and the arithmetic mean, as step 3 of the contract uses
it.
-/
set_option autoImplicit false
namespace Cases
open Finset

theorem prod_le_mean_pow (x : ℕ → ℝ) (t : ℕ) (pos : ∀ j < t, 0 < x j) :
    ∏ j ∈ range t, x j ≤ ((∑ j ∈ range t, x j) / t) ^ t := by
  induction t with
  | zero => simp
  | succ t ih =>
    rcases Nat.eq_zero_or_pos t with rfl | ht
    · simp
    have ih := ih fun j hj => pos j (Nat.lt_succ_of_lt hj)
    have hx := pos t (Nat.lt_succ_self t)
    have hs : 0 < ∑ j ∈ range t, x j :=
      sum_pos (fun j hj => pos j (Nat.lt_succ_of_lt (mem_range.mp hj))) ⟨0, mem_range.mpr ht⟩
    have htr : (0 : ℝ) < t := by exact_mod_cast ht
    rw [prod_range_succ, sum_range_succ]
    set a := (∑ j ∈ range t, x j) / t with ha
    have hsum : ∑ j ∈ range t, x j = a * t := by rw [ha]; field_simp
    have hap : 0 < a := div_pos hs htr
    let d := (x t - a) / (a * (t + 1))
    have e : (∑ j ∈ range t, x j + x t) / ((t + 1 : ℕ) : ℝ) = a * (1 + d) := by
      rw [hsum]; push_cast; simp only [d]; field_simp; ring
    have hd : -2 ≤ d := by
      have : -1 ≤ d := by
        rw [le_div_iff₀ (by positivity)]
        nlinarith
      linarith
    have hb := one_add_mul_le_pow hd (t + 1)
    rw [e, mul_pow]
    calc _ ≤ a ^ t * x t := mul_le_mul_of_nonneg_right ih hx.le
      _ = a ^ (t + 1) * (1 + ((t + 1 : ℕ) : ℝ) * d) := by
        push_cast; simp only [d]; field_simp; ring
      _ ≤ _ := mul_le_mul_of_nonneg_left hb (by positivity)

theorem prod_le_one (x : ℕ → ℝ) (t : ℕ) (pos : ∀ j < t, 0 < x j)
    (mean : ∑ j ∈ range t, x j ≤ t) : ∏ j ∈ range t, x j ≤ 1 := by
  refine (prod_le_mean_pow x t pos).trans (pow_le_one₀ ?_ (div_le_one_of_le₀ mean t.cast_nonneg))
  exact div_nonneg (sum_nonneg fun j hj => (pos j (mem_range.mp hj)).le) t.cast_nonneg

end Cases
