import Arci.Hull

/-!
Monotonicity comparisons for an omitted-case shortfall u. Split a change
into o equal pieces. A supporting line compares successive values with
one factor of the power, in either direction.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def remaining (D u : ℝ) : ℝ := (D-u)/D

def bump (o : ℕ) (D : ℝ) (F : ℝ → ℝ) (y u : ℝ) : ℝ :=
  F (y+u) * remaining D u ^ o

variable {D u v : ℝ} {F : ℝ → ℝ} {o : ℕ}

theorem remaining_nonneg (hD : 0 < D) (hu : u ≤ D) : 0 ≤ remaining D u :=
  div_nonneg (sub_nonneg.mpr hu) hD.le

theorem remaining_le (hD : 0 < D) (hu : 0 ≤ u) : remaining D u ≤ 1 :=
  (div_le_one hD).mpr (sub_le_self _ hu)

theorem remaining_anti (hD : 0 < D) (huv : u ≤ v) : remaining D v ≤ remaining D u :=
  div_le_div_of_nonneg_right (sub_le_sub_left huv D) hD.le

theorem bump_zero (o : ℕ) (hD : 0 < D) (F : ℝ → ℝ) (y : ℝ) : bump o D F y 0 = F y := by
  simp [bump, remaining, div_self hD.ne']

theorem bump_shape (o : ℕ) (hD : 0 < D) (h : Shape F) (hu : 0 ≤ u) (hu' : u ≤ D) :
    Shape (fun y => bump o D F y u) :=
  (h.translate u).scale (pow_nonneg (remaining_nonneg hD hu') _)
    (pow_le_one₀ (remaining_nonneg hD hu') (remaining_le hD hu))

private theorem chain_power {a b : ℝ} (ha : 0 ≤ a) (hb : 0 ≤ b) (g : ℕ → ℝ)
    (k : ℕ) (h : ∀ i, i < k → g i * a ≤ g (i+1) * b) : g 0 * a^k ≤ g k * b^k := by
  induction k with
  | zero => simp
  | succ k ih =>
    rw [pow_succ, pow_succ, ← mul_assoc, ← mul_assoc]
    apply (mul_le_mul_of_nonneg_right (ih (fun i hi => h i (by omega))) ha).trans
    rw [mul_right_comm, mul_right_comm (g (k+1))]
    exact mul_le_mul_of_nonneg_right (h k (by omega)) (pow_nonneg hb k)

theorem bump_compare (ho : 0 < o) (hD : 0 < D) (hu : u ≤ D) (hv : v ≤ D) (y : ℝ)
    (h : ∀ w, min u v ≤ w → w ≤ max u v →
      ∃ s, Touch F (y+w) s ∧ 0 ≤ (v-u) * ((D-v)*s - o*F (y+w))) :
    bump o D F y u ≤ bump o D F y v := by
  have ho' : (0:ℝ) < o := by exact_mod_cast ho
  let step := (v-u)/o
  let g (i : ℕ) := F (y + (u + (i:ℝ)*step))
  have he : (o:ℝ)*step = v-u := mul_div_cancel₀ _ ho'.ne'
  have hstep (i : ℕ) (hi : i < o) : g i * (D-u) ≤ g (i+1) * (D-v) := by
    have hi' : (i:ℝ) ≤ o := by exact_mod_cast hi.le
    have hi0 := Nat.cast_nonneg (α := ℝ) i
    let w := u + (i:ℝ)*step
    have hw : min u v ≤ w ∧ w ≤ max u v := by
      unfold w
      rcases le_total u v with h | h
      · rw [min_eq_left h,max_eq_right h]
        have hs : 0 ≤ step := div_nonneg (sub_nonneg.mpr h) ho'.le
        exact ⟨le_add_of_nonneg_right (mul_nonneg hi0 hs),
          by linarith only [he,mul_le_mul_of_nonneg_right hi' hs]⟩
      rw [min_eq_right h,max_eq_left h]
      have hs : step ≤ 0 := div_nonpos_of_nonpos_of_nonneg (sub_nonpos.mpr h) ho'.le
      exact ⟨by linarith only [he,mul_le_mul_of_nonpos_right hi' hs],
        add_le_of_nonpos_right (mul_nonpos_of_nonneg_of_nonpos hi0 hs)⟩
    obtain ⟨s,hs,hsign⟩ := h w hw.1 hw.2
    have hline := hs (y+w+step)
    rw [add_sub_cancel_left] at hline
    have hgain : F (y+w) * (v-u) ≤ (D-v)*s * step := by
      apply le_of_mul_le_mul_right _ ho'
      linarith only [hsign,congrArg (fun q => (D-v)*s*q) he]
    rw [show g i = F (y+w) by rfl, show g (i+1) = F (y+w+step) by
      unfold g w; push_cast; congr 1; ring]
    linarith only [hgain,mul_le_mul_of_nonneg_right hline (sub_nonneg.mpr hv)]
  have hs := chain_power (sub_nonneg.mpr hu) (sub_nonneg.mpr hv) g o hstep
  simp only [g, Nat.cast_zero, zero_mul, add_zero, he, add_sub_cancel] at hs
  simp only [bump, remaining, div_pow, ← mul_div_assoc]
  exact div_le_div_of_nonneg_right hs (pow_nonneg hD.le o)

/-- To bound a term from the right, check the rate against the *larger*
remaining amount at the left endpoint, throughout the interval. -/
theorem bump_down (ho : 0 < o) (hD : 0 < D) (hu : u ≤ D) (hvu : v ≤ u) (y : ℝ)
    (s : ℝ → ℝ) (ht : ∀ x, Touch F x (s x))
    (h : ∀ w, v ≤ w → w ≤ u → (D-v)*s (y+w) ≤ o*F (y+w)) :
    bump o D F y u ≤ bump o D F y v := by
  apply bump_compare ho hD hu (hvu.trans hu)
  rw [min_eq_right hvu,max_eq_left hvu]
  exact fun w hv hw => ⟨_,ht _,mul_nonneg_of_nonpos_of_nonpos (sub_nonpos.mpr hvu)
    (sub_nonpos.mpr (h w hv hw))⟩

theorem bump_up (ho : 0 < o) (hD : 0 < D) (hv : v ≤ D) (huv : u ≤ v) (y : ℝ)
    (s : ℝ → ℝ) (ht : ∀ x, Touch F x (s x))
    (h : ∀ w, u ≤ w → w ≤ v → o*F (y+w) ≤ (D-v)*s (y+w)) :
    bump o D F y u ≤ bump o D F y v := by
  apply bump_compare ho hD (huv.trans hv) hv
  rw [min_eq_left huv,max_eq_right huv]
  exact fun w hu hw => ⟨_,ht _,mul_nonneg (sub_nonneg.mpr huv) (sub_nonneg.mpr (h w hu hw))⟩

end
end Arci
