import Arci.Enclose

/-! Largest-index statements with the page's explicit endpoint alternatives. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n a b d o : ℕ} {x : ℤ}

theorem Last.change {q q' : ℕ → Prop} {lo hi r : ℕ} (h : Last q lo hi r)
    (e : ∀ k, lo ≤ k → k < hi → (q k ↔ q' k)) : Last q' lo hi r :=
  ⟨h.low,h.high,(e _ h.low h.high).mp h.valid,fun k hl hr hv =>
    h.maximal k hl hr ((e k hl hr).mpr hv)⟩

theorem cut_largest (v : Omitted n a b d o) :
    Last (fun k => k = 0 ∨ (d:ℚ) * slope n a b k ≤ h n a b (-(k:ℤ)))
      0 (n*S) (cut n d (h n a b) (slope n a b)) := by
  apply Last.page
  apply v.cut_spec.change
  intro k _ hk
  rw [cutOK,← Rat.cast_le (K := ℝ), Rat.cast_mul, Rat.cast_natCast,
    slope_cast a b hk, axis_cast]

theorem split_largest (v : Omitted n a b d o)
    (hx : -((n*S:ℕ):ℤ) - (d*o*S:ℕ) < x) (hc : x < -(cutAt n a b d:ℤ)) :
    let D := d*o*S
    let k0 := (-x-D).toNat
    Last (fun k => k = k0 ∨ (((D:ℤ)+x+k:ℤ):ℚ) * slope n a b k ≤
      ((o*S:ℕ):ℚ) * h n a b (-(k:ℤ))) k0 (min (-x).toNat (n*S))
        (splitIndex n o D (h n a b) (slope n a b) x) := by
  dsimp only
  apply Last.page
  apply (v.split_spec hx (by omega)).change
  exact fun _ _ hk => (split_cast _ _ _ _ _ (last_lt hk)).symm

/-- The first branch of straight is an exact integer. -/
theorem straight_integer (w : ℤ) :
    down (P * units w) = (w * (P/S:ℕ)).toNat ∧
    up (P * units w) = (w * (P/S:ℕ)).toNat := by
  have he : ((P * units w:ℚ):ℝ) = ((w * (P/S:ℕ):ℤ):ℝ) := by
    rw [Rat.cast_mul, Rat.cast_natCast,cast_units,Int.cast_mul,Int.cast_natCast]
    norm_num [P,S]
    ring
  rw [down_eq,up_eq,he,Int.floor_intCast,Int.ceil_intCast]
  exact ⟨rfl,rfl⟩

end
end Arci
