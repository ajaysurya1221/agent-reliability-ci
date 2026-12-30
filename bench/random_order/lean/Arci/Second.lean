import Arci.Rows

/-!
The exact second difference (4). Convexity was established separately
using the averaging recursion, so no ambiguity about a factor in the
paper calculation enters the error theorem. Here we also check (4) itself.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

/-- In the paper c is even. The unscaled bracket equals two at c = 0.
The contribution to the conditional average is one quarter of the bracket. -/
theorem even_bracket (q : ℤ) :
    max 0 (2*q+2) - 2 * max 0 (2*q) + max 0 (2*q-2) = if q = 0 then 2 else 0 := by
  split <;> omega

/-- Average out two, one, and zero extra fair signs respectively.
At c = 2q = 0 the conditional second difference is 1/2. -/
theorem quarter_bracket (q : ℤ) :
    let part := fun t : ℤ => ((max 0 (2*q+t) : ℤ) : ℝ)
    (part 2 + 2*part 0 + part (-2))/4 - 2*((part 0 + part (-2))/2) + part (-2) =
      if q = 0 then (1:ℝ)/2 else 0 := by
  have h := congrArg (fun k : ℤ => (k : ℝ)) (even_bracket q)
  dsimp only at h ⊢
  rw [Int.cast_add, Int.cast_sub] at h
  simp only [Int.cast_mul, Int.cast_ofNat, add_zero, sub_eq_add_neg] at h ⊢
  by_cases he : q = 0
  · subst q
    norm_num
  · rw [if_neg he, Int.cast_zero] at h
    rw [if_neg he]
    linarith only [h]

private def second (a : ℕ) : ℕ → ℝ
  | 0 => delta a 0
  | k+1 => delta a (k+1) - delta a k

private theorem second_rec (a k : ℕ) :
    2 * second (a+1) (k+1) = second a (k+1) + second (a+1) k := by
  cases k with
  | zero =>
    simp only [second]
    linarith only [delta_first a, delta_rec a 0]
  | succ k =>
    simp only [second]
    linarith only [delta_rec a (k+1), delta_rec a k]

private theorem second_zero (a : ℕ) : 2^a * second a 0 = 1 := by
  simp only [second]
  induction a with
  | zero => simp
  | succ a ih => rwa [pow_succ, mul_assoc, delta_first]

private theorem second_scaled (a k : ℕ) :
    2^(a+1+k) * second (a+1) k = ((a+k).choose k : ℝ) := by
  induction k generalizing a with
  | zero => simp [second_zero]
  | succ k ih =>
    induction a with
    | zero =>
      rw [← Nat.add_assoc, pow_succ, mul_assoc, second_rec, mul_add, ih]
      simp [second]
    | succ a ih' =>
      rw [← Nat.add_assoc, pow_succ, mul_assoc, second_rec, mul_add, ih,
        show a+1+1+k = a+1+(k+1) by omega, ih',
        show a+1+(k+1) = a+1+k+1 by omega, Nat.choose_succ_succ,
        show a+1+k = a+(k+1) by omega, Nat.cast_add]
      ring

/-- Formula (4), including the last nonzero index j = b - 1. -/
theorem losses_second_exact {a b j : ℕ} (ha : 1 ≤ a) (hj : j < b) :
    let k := b - 1 - j
    losses a b j - 2 * losses a b (j+1) + losses a b (j+2) =
      ((a+k-1).choose k : ℝ) / 2^(a+k) := by
  let k := b - 1 - j
  have h : dropAt a b j - dropAt a b (j+1) = second a k := by
    rw [drop_eq a hj, show b-(j+1) = k by dsimp [k]; omega]
    cases hk : k with
    | zero =>
      have hb : b ≤ j+1 := by unfold k at hk; omega
      rw [drop_tail a hb, sub_zero, second]
    | succ i =>
      have hb : j+1 < b := by unfold k at hk; omega
      rw [drop_eq a hb, show b-(j+1+1) = i by unfold k at hk; omega, second]
  have he : losses a b j - 2 * losses a b (j+1) + losses a b (j+2) = second a k := by
    rw [← h]
    unfold dropAt
    ring
  dsimp only
  rw [he, eq_div_iff (by positivity), mul_comm]
  obtain ⟨a, rfl⟩ := Nat.exists_eq_succ_of_ne_zero (by omega : a ≠ 0)
  change 2^(a+1+k) * second (a+1) k = ((a+1+k-1).choose k : ℝ)
  rw [show a+1+k-1 = a+k by omega, second_scaled]

end
end Arci
