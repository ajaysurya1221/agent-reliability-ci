import Arci.Protection

/-!
Exact identities for the places where the page has signed differences
and mathematical floors while the executable uses natural arithmetic.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

theorem div_floor (a : ℕ) {b : ℕ} (hb : 0 < b) :
    ((a / b : ℕ) : ℤ) = ⌊(a : ℝ) / b⌋ := by
  rw [Int.ofNat_ediv]
  simpa using (ediv_floor (a : ℤ) (b := b) (by exact_mod_cast hb)).symm

theorem mix_floor {t : ℕ} (ht : t ≤ P) (u v : ℕ) :
    (mix t u v : ℤ) = ⌊(((P : ℝ) - t) * u + t * v) / P⌋ := by
  rw [mix, div_floor _ P_pos]
  simp only [Nat.cast_add, Nat.cast_mul, Nat.cast_sub ht]

theorem reserve_floor {c : ℕ} (hc : c ≤ P) (u : ℕ) :
    (reserve c u : ℤ) = (c : ℤ) + ⌊(((P : ℝ) - c) * u) / P⌋ := by
  rw [reserve, Nat.cast_add, div_floor _ P_pos, Nat.cast_mul, Nat.cast_sub hc]

theorem grow_floor (w f : ℕ) :
    (grow w f : ℤ) = ⌊(w : ℝ) * f / P⌋ := by
  rw [grow, div_floor _ P_pos, Nat.cast_mul]

theorem offset_exact (n : ℕ) (m : ℚ) (s : Side) :
    offset n m s = ⌊(s.sign : ℝ) * n * m * S⌋ := by
  unfold offset
  rw [floor_eq]
  cases s <;> simp [Side.sign]

/-- If the signed term of a total ceiling is negative, the other term
is nonnegative and hence the maximum is unchanged. -/
theorem ceiling_total_signed {n : ℕ} (g : Mask n) {b k : ℤ} (hb : 1 ≤ b) (hk : 0 < k) :
    (ceiling k (.total g b) : ℤ) =
      max ((P : ℤ) - (P : ℤ)*k/(2*b*S)) ((P : ℤ) - (P : ℤ)*k/(S+k)) := by
  have hx : P * k.toNat / (S + k.toNat) ≤ P := by
    apply Nat.div_le_of_le_mul
    rw [Nat.mul_comm P]
    exact Nat.mul_le_mul_right P (Nat.le_add_left _ _)
  have h (x y : ℕ) (hy : y ≤ P) :
      ((max (P - x) (P - y) : ℕ) : ℤ) = max ((P : ℤ) - x) ((P : ℤ) - y) := by
    omega
  rw [ceiling, h _ _ hx]
  simp only [Int.ofNat_ediv, Nat.cast_mul, Nat.cast_add, Nat.cast_ofNat,
    Int.toNat_of_nonneg (show 0 ≤ b by omega), Int.toNat_of_nonneg hk.le]

/-- The positive part in the program gives exactly the stop test on the
signed step, also when the unrounded increment is negative. -/
theorem step_signed (raw high : ℕ) :
    (raw - high) * S / P = (⌊((raw : ℝ) - high) * S / P⌋ : ℤ).toNat := by
  by_cases h : high ≤ raw
  · have h' := div_floor ((raw-high)*S) P_pos
    rw [Nat.cast_mul, Nat.cast_sub h] at h'
    rw [← h', Int.toNat_natCast]
  · rw [Nat.sub_eq_zero_of_le (by omega), zero_mul, Nat.zero_div]
    symm
    apply Int.toNat_eq_zero.mpr
    apply Int.floor_nonpos
    exact div_nonpos_of_nonpos_of_nonneg
      (mul_nonpos_of_nonpos_of_nonneg (sub_nonpos.mpr (by exact_mod_cast Nat.le_of_not_ge h))
        S_real.le) P_real.le

theorem search_signed (here : ℤ → Bounds) (raw fuel z : ℕ) :
    search here raw (fuel + 1) z =
      let step := ⌊((raw : ℝ) - (here z).high) * S / P⌋
      if step ≤ 0 then z else search here raw fuel (z + step.toNat) := by
  simp only [search, step_signed, Int.toNat_eq_zero]

theorem cap_signed (base cost : ℕ) :
    ((max base (2 * P - cost) : ℕ) : ℤ) = max (base : ℤ) (2 * (P : ℤ) - cost) := by
  omega

end
end Arci
