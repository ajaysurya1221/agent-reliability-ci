import Arci.ListPay

/-! The two total-forecast prices control the slope of the same chord.
The first natural subtraction may saturate at zero. The second is always
nonnegative, so this does not change the maximum. -/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n : ℕ}

theorem rate_scale {L : ℝ} (hL : 0 < L) (x : ℕ) :
    rate L x * (P * L) = (P : ℝ) - x := by
  unfold rate
  field_simp [P_real.ne']

private theorem slope_bound {k : ℤ} {d x : ℕ} {c : ℝ} (hk : 0 < k)
    (hd : c * S = (d : ℝ)) (hx : P - P * k.toNat / d ≤ x) :
    rate (units k) x * c ≤ 1 := by
  have h : P * d ≤ x * d + P * k.toNat := by
    have h' : P ≤ x + P * k.toNat / d := by omega
    refine (Nat.mul_le_mul_right d h').trans ?_
    rw [Nat.add_mul]
    exact Nat.add_le_add (le_refl _) (Nat.div_mul_le_self _ _)
  have hr : (P : ℝ) * d ≤ (x : ℝ) * d + P * (k.toNat : ℝ) := by exact_mod_cast h
  rw [cast_toNat hk.le, ← hd] at hr
  have hL := units_pos hk
  have he : (units k : ℝ) * S = k := by rw [cast_units, div_mul_cancel₀ _ S_real.ne']
  apply le_of_mul_le_mul_right _ (mul_pos (mul_pos P_real hL) S_real)
  calc
    _ = ((P : ℝ) - x) * c * S := by rw [← rate_scale hL x]; ring
    _ ≤ (P : ℝ) * k := by linarith only [hr]
    _ = _ := by rw [one_mul, mul_assoc, he]

theorem total_cap (g : Mask n) {b k : ℤ} (hk : 0 < k) (hb : 1 ≤ b) :
    let t := rate (units k) (ceiling k (.total g b))
    0 ≤ t ∧ t * (2 * (b : ℝ)) ≤ 1 ∧ t * (1 + (units k : ℝ)) ≤ 1 := by
  dsimp only [ceiling]
  refine ⟨rate_nonneg (units_pos hk) (max_le (Nat.sub_le _ _) (Nat.sub_le _ _)),
    slope_bound hk ?_ (le_max_left _ _), slope_bound hk ?_ (le_max_right _ _)⟩
  · push_cast
    rw [cast_toNat (show 0 ≤ b by omega)]
  · push_cast
    rw [cast_toNat hk.le, add_mul, one_mul, div_mul_cancel₀ _ S_real.ne']

/-- Here Q is the probability of no outside loss, v the sum of the individual
outside loss probabilities, and B the mean number of inside points. -/
theorem total_arithmetic {c L z B Q v u t paid : ℝ}
    (ht : 0 ≤ t) (htc : t * c ≤ 1) (htL : t * (1 + L) ≤ 1)
    (hz : z = 0 ∨ z ≤ c - B + v) (hzL : z ≤ L)
    (hQ : 0 ≤ Q) (hv : 0 ≤ v) (hq : Q * (1 + v) ≤ 1) (hu : 0 ≤ u)
    (h1 : paid ≤ u * Q) (h2 : paid * c ≤ u * Q * B) :
    paid ≤ u * (1 - t * z) := by
  rcases hz with he | he
  · rw [he, mul_zero, sub_zero, mul_one]
    exact h1.trans (mul_le_of_le_one_right hu (by nlinarith))
  have h0 : t ≤ 1 - t * z := by nlinarith [mul_le_mul_of_nonneg_left hzL ht]
  have hb : paid ≤ u * Q * (1 - t * (c - B)) := by
    have hm := mul_le_mul_of_nonneg_right h1 (sub_nonneg.mpr htc)
    have hn := mul_le_mul_of_nonneg_right h2 ht
    linarith only [hm, hn]
  have hb' : 1 - t * (c - B) ≤ (1 + v) * (1 - t * z) := by
    linarith only [mul_le_mul_of_nonneg_right h0 hv, mul_le_mul_of_nonneg_left he ht]
  refine hb.trans ((mul_le_mul_of_nonneg_left hb' (mul_nonneg hu hQ)).trans ?_)
  rw [← mul_assoc, mul_assoc u Q]
  exact mul_le_mul_of_nonneg_right (mul_le_of_le_one_right hu hq) (ht.trans h0)

end
end Arci
