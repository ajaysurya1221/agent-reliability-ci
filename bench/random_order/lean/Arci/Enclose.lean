import Arci.Index

/-! Both layers of integer rounding in line 4 and the complete grid proof. -/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n a b d o : ℕ} {x : ℤ}

theorem remaining_cast (d o k : ℕ) (x : ℤ) :
    (((((((d*o*S:ℕ):ℤ)+x+k:ℤ):ℚ) / ((d*o*S:ℕ):ℚ)) : ℚ) : ℝ) =
      remaining (room d o) (gapAt x k) := by
  rw [Rat.cast_div,Rat.cast_intCast,Rat.cast_natCast,cast_room,remaining,room_gap,
    div_div,mul_comm (S:ℝ)]

theorem bracket_floor {z q : ℚ} (hz : (0:ℝ) ≤ z) (hq : (0:ℝ) ≤ q) :
    (down ((down (P*z):ℚ) * q):ℝ) ≤ P*((z:ℝ)*q) := by
  have hp : (0:ℝ) ≤ (↑((P:ℚ)*z):ℝ) := by
    rw [Rat.cast_mul,Rat.cast_natCast]
    exact mul_nonneg P_real.le hz
  have h := down_le hp
  rw [Rat.cast_mul,Rat.cast_natCast] at h
  apply (down_le (x := (down (P*z):ℚ)*q) (by
    rw [Rat.cast_mul,Rat.cast_natCast]; exact mul_nonneg (Nat.cast_nonneg _) hq)).trans
  rw [Rat.cast_mul,Rat.cast_natCast, ← mul_assoc]
  exact mul_le_mul_of_nonneg_right h hq

theorem bracket_ceil {z q : ℚ} (hq : (0:ℝ) ≤ q) :
    P*((z:ℝ)*q) ≤ (up ((up (P*z):ℚ) * q):ℝ) := by
  have h := le_up (P*z)
  rw [Rat.cast_mul,Rat.cast_natCast] at h
  apply le_trans _ (le_up _)
  rw [Rat.cast_mul,Rat.cast_natCast, ← mul_assoc]
  exact mul_le_mul_of_nonneg_right h hq

theorem Omitted.line_four (v : Omitted n a b d o)
    (hx : -((n*S:ℕ):ℤ) - (d*o*S:ℕ) < x) (hc : x < -(cutAt n a b d:ℤ)) :
    Holds (bracket o (d*o*S) (h n a b) x (nearIndex n a b d o x)) (envelope n a b d o (x/S)) := by
  let i := nearIndex n a b d o x
  let q (k : ℕ) := qpow (((((d*o*S:ℕ):ℤ)+x+k:ℤ):ℚ) / ((d*o*S:ℕ):ℚ)) o
  have he (k : ℕ) : (q k:ℝ) = remaining (room d o) (gapAt x k) ^ o := by
    rw [show q k = _ from rfl,cast_qpow,remaining_cast]
  have hi := v.split_spec hx (by omega)
  have hq (k : ℕ) (hk : i ≤ k) : (0:ℝ) ≤ q k := by
    rw [he]
    exact pow_nonneg (remaining_nonneg v.hr (first_gap (hi.low.trans hk))) _
  have hz : (0:ℝ) ≤ h n a b (-((i+1:ℕ):ℤ)) := by
    rw [axis_cast]
    apply (curve_shape v.hn a v.hb).nonneg
  obtain ⟨hl,hu⟩ := v.neighbors hx hc
  constructor
  · apply (bracket_floor hz (hq i le_rfl)).trans
    rw [axis_cast,he]
    exact mul_le_mul_of_nonneg_left hl P_real.le
  apply le_trans _ (bracket_ceil (z := h n a b (-(i:ℤ))) (hq (i+1) (Nat.le_succ _)))
  rw [axis_cast,he]
  exact mul_le_mul_of_nonneg_left hu P_real.le

theorem line_one_iff (n d o : ℕ) (x : ℤ) :
    x ≤ -((n*S:ℕ):ℤ) - (d*o*S:ℕ) ↔ (x:ℝ)/S ≤ -(n:ℝ)-room d o := by
  rw [div_le_iff₀ S_real, sub_mul,neg_mul,← cast_room]
  exact_mod_cast Iff.rfl

theorem Omitted.grid (v : Omitted n a b d o) : Grid (bound n a b d o) (envelope n a b d o) := by
  refine ⟨v.shape, fun x => ?_⟩
  simp only [bound, if_neg v.ho.ne']
  split
  · next hx =>
    rw [v.vanish ((line_one_iff _ _ _ x).mp hx)]
    simp [Holds]
  · next hx =>
    have hx' := lt_of_not_ge hx
    split
    · next h =>
      obtain ⟨rfl,rfl⟩ := h
      exact straight_holds v x (lt_of_not_ge (mt (line_one_iff _ _ _ x).mpr hx))
    split
    · next hc =>
      apply enclose_holds _ _ _ _ (v.shape.nonneg _)
      rw [Rat.cast_mul,Rat.cast_natCast,cast_h,v.line_three x hc]
    · next hc =>
      exact v.line_four hx' (lt_of_not_ge hc)

end
end Arci
