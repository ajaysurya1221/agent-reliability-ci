import Arci.Binomial

/-!
Increasing, 1-Lipschitz convex bounds, specified by supporting lines.
This formulation suffices both for the split between orders and for the
integer offer search.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def Touch (F : ℝ → ℝ) (x s : ℝ) : Prop := ∀ y, F x + s * (y-x) ≤ F y

structure Shape (F : ℝ → ℝ) : Prop where
  nonneg : ∀ x, 0 ≤ F x
  support : ∀ x, ∃ s, 0 ≤ s ∧ s ≤ 1 ∧ Touch F x s

variable {F : ℝ → ℝ} {x y s t : ℝ}

theorem Touch.ordered (hx : Touch F x s) (hy : Touch F y t) (h : x < y) : s ≤ t := by
  apply le_of_mul_le_mul_right _ (sub_pos.mpr h)
  linarith only [hx y, hy x]

theorem Shape.mono (h : Shape F) : Monotone F := by
  intro x y hxy
  obtain ⟨s, hs, _, hs'⟩ := h.support x
  exact (le_add_of_nonneg_right (mul_nonneg hs (sub_nonneg.mpr hxy))).trans (hs' y)

theorem Shape.lip (h : Shape F) (hxy : x ≤ y) : F y ≤ F x + (y-x) := by
  obtain ⟨s, _, hs, hs'⟩ := h.support y
  linarith only [hs' x, mul_le_mul_of_nonneg_right hs (sub_nonneg.mpr hxy)]

theorem Shape.translate (h : Shape F) (a : ℝ) : Shape (fun x => F (x+a)) where
  nonneg x := h.nonneg _
  support x := by
    obtain ⟨s, hs, hu, hl⟩ := h.support (x+a)
    refine ⟨s, hs, hu, fun y => ?_⟩
    linarith only [hl (y+a)]

/-- Gluing supporting lines along a common tangent. -/
theorem join_support (F : ℝ → ℝ) (s : ℝ → ℝ)
    (left : ∀ x, x ≤ 0 → ∀ y, y ≤ 0 → F x + s x * (y-x) ≤ F y)
    (right : ∀ x, 0 ≤ x → ∀ y, 0 ≤ y → F x + s x * (y-x) ≤ F y)
    (x : ℝ) : Touch F x (s x) := by
  intro y
  rcases lt_trichotomy x 0 with hx | hx | hx
  · rcases le_total y 0 with hy | hy
    · exact left x hx.le y hy
    have h : s x ≤ s 0 := by
      apply le_of_mul_le_mul_right _ (neg_pos.mpr hx)
      linarith only [left x hx.le 0 le_rfl, left 0 le_rfl x hx.le]
    linarith only [left x hx.le 0 le_rfl, right 0 le_rfl y hy, mul_le_mul_of_nonneg_right h hy]
  · subst x
    exact (le_total y 0).elim (left 0 le_rfl y) (right 0 le_rfl y)
  · rcases le_total y 0 with hy | hy
    · have h : s 0 ≤ s x := by
        apply le_of_mul_le_mul_right _ hx
        linarith only [right x hx.le 0 le_rfl, right 0 le_rfl x hx.le]
      linarith only [right x hx.le 0 le_rfl, left 0 le_rfl y hy, mul_le_mul_of_nonpos_right h hy]
    exact right x hx.le y hy

end
end Arci
