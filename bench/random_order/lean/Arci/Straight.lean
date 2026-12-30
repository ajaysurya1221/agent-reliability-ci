import Arci.Peak
import Arci.Grid

/-! Closed form when the loss row is linear up to its last site. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n d o : ℕ} {y : ℝ}

theorem straight_curve (hn : 0 < n) (hy : -(n:ℝ) ≤ y) :
    curve n 0 n y = (n:ℝ) + y := by
  rcases le_total y 0 with hx | hx
  · rw [(neg_formula 0 n hy hx).1]
    have h := bin_eq (n := n) (-y/n) (f := losses 0 n) (g := fun j : ℕ => (n:ℝ)-j)
      (fun j hj => by rw [losses,cell_left,Nat.cast_sub hj])
    rw [h,bin_sub,bin_const,bin_linear,mul_div_cancel₀ _
      (by exact_mod_cast hn.ne' : (n:ℝ) ≠ 0)]
    ring
  rw [curve_pos _ _ _ hx,wing, show losses n 0 = fun _ : ℕ => (0:ℝ) by ext; simp [losses],
    bin_const]
  simp

theorem straight_slope (hn : 0 < n) (hy : -(n:ℝ) ≤ y) (hy' : y ≤ 0) :
    deriv n 0 n y = 1 := by
  rw [(neg_formula 0 n hy hy').2]
  exact (bin_eq (-y/n) (g := fun _ => (1:ℝ)) (by
    intro j hj
    rw [drop_eq 0 (by omega : j < n),delta_left])).trans (bin_const _ _ _)

theorem Omitted.straight_high (v : Omitted n 0 n d o) (hy : (d:ℝ) ≤ n+y) :
    envelope n 0 n d o y = (n:ℝ)+y := by
  have hd : (0:ℝ) < d := by exact_mod_cast v.hd
  have hx : -(n:ℝ) < (d:ℝ)-n := by linarith
  have hx' : (d:ℝ)-n ≤ 0 := sub_nonpos.mpr v.depth
  have he : d * deriv n 0 n ((d:ℝ)-n) ≤ curve n 0 n ((d:ℝ)-n) := by
    rw [straight_curve v.hn hx.le, straight_slope v.hn hx.le hx']
    linarith
  rw [v.above_cut hx he (by linarith : (d:ℝ)-n ≤ y), straight_curve v.hn (by linarith)]

theorem Omitted.straight_low (v : Omitted n 0 n d o) (hy : -(n:ℝ) - room d o < y)
    (hy' : (n:ℝ) + y < d) :
    envelope n 0 n d o y =
      d * ((room d o + ((n:ℝ)+y)) / (room d o + d))^(o+1) := by
  let w := (n:ℝ)+y
  let r := (room d o + w)/(room d o + d)
  let t := (d:ℝ)*r-w
  have hd : (0:ℝ) < d := by exact_mod_cast v.hd
  have hden := add_pos v.hr hd
  have hr : 0 < r := div_pos (by unfold w; linarith) hden
  have hr' : r < 1 := (div_lt_one hden).mpr (add_lt_add_left hy' _)
  have he : r * (room d o + d) = room d o + w := div_mul_cancel₀ _ hden.ne'
  have he' : room d o-t = room d o*r := by unfold t; linarith only [he]
  have ht : 0 ≤ t := by linarith only [he',mul_le_of_le_one_right v.hr.le hr'.le]
  have ht' : t ≤ room d o := by linarith only [he',mul_pos v.hr hr]
  have hw : (n:ℝ)+(y+t) = (d:ℝ)*r := by unfold t w; ring
  have hl : -(n:ℝ) < y+t := by linarith only [hw, mul_pos hd hr]
  have hu : y+t ≤ 0 := by linarith only [hw,mul_le_of_le_one_right hd.le hr'.le,v.depth]
  have hc : curve n 0 n (y+t) = (d:ℝ)*r := (straight_curve v.hn hl.le).trans hw
  have hp : (room d o-t)*deriv n 0 n (y+t) = o*curve n 0 n (y+t) := by
    rw [straight_slope v.hn hl.le hu, he', hc, room]
    ring
  have hq : remaining (room d o) t = r := by
    rw [remaining, he', mul_div_cancel_left₀ _ v.hr.ne']
  rw [v.peak ht ht' hl hu hp,bump,ext_neg _ _ _ hu,hc,hq]
  change _ = d * r^(o+1)
  ring

theorem cast_room (d o : ℕ) : ((d*o*S:ℕ):ℝ) = room d o * S := by
  simp only [Nat.cast_mul,room]

theorem straight_holds (v : Omitted n 0 n d o) (x : ℤ)
    (hx : -(n:ℝ) - room d o < (x:ℝ)/S) :
    Holds (straight n d o (d*o*S) x) (envelope n 0 n d o (x/S)) := by
  let w := ((n*S:ℕ):ℤ)+x
  have hw : (w:ℝ)/S = (n:ℝ) + (x:ℝ)/S := by
    unfold w
    push_cast
    rw [add_div,mul_div_cancel_right₀ _ S_real.ne']
  have hi : (((d*S:ℕ):ℤ) ≤ w) ↔ (d:ℝ) ≤ (n:ℝ)+(x:ℝ)/S := by
    rw [← hw,le_div_iff₀ S_real]
    exact_mod_cast Iff.rfl
  unfold straight
  dsimp only
  by_cases h : ((d*S:ℕ):ℤ) ≤ w
  · rw [if_pos h]
    apply enclose_holds _ _ _ _ (v.shape.nonneg _)
    rw [Rat.cast_mul,Rat.cast_natCast,cast_units,hw,v.straight_high (hi.mp h)]
  rw [if_neg h]
  apply enclose_holds _ _ _ _ (v.shape.nonneg _)
  rw [v.straight_low hx (lt_of_not_ge (mt hi.mpr h)), Rat.cast_mul,Rat.cast_mul,
    Rat.cast_natCast,Rat.cast_natCast,cast_qpow,Rat.cast_div,Rat.cast_intCast,
    Rat.cast_natCast,Int.cast_add,Int.cast_natCast,cast_room,Nat.cast_add,
    cast_room,Nat.cast_mul d S]
  have he : (room d o*S + (w:ℝ)) / (room d o*S + (d:ℝ)*S) =
      (room d o + ((n:ℝ) + (x:ℝ)/S)) / (room d o + d) := by
    rw [← hw, ← add_mul, add_div, mul_div_mul_right _ _ S_real.ne', div_mul_eq_div_div,
      add_div]
    ring
  rw [he]
  ring

end
end Arci
