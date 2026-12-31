import Arci.Shape

/-!
A pointwise supremum of increasing convex 1-Lipschitz functions has the
same properties. It need not be assumed to attain the supremum.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

theorem Shape.from_chords (F : ℝ → ℝ) (hn : ∀ x, 0 ≤ F x) (hm : Monotone F)
    (hl : ∀ x y, x ≤ y → F y ≤ F x + (y-x))
    (hc : ∀ x y z, x < y → y < z → (F y-F x)*(z-y) ≤ (F z-F y)*(y-x)) :
    Shape F := by
  refine ⟨hn, fun y => ?_⟩
  let slopes := {s : ℝ | ∃ x : ℝ, x < y ∧ s = (F y-F x)/(y-x)}
  have hs : (F y-F (y-1))/(y-(y-1)) ∈ slopes := ⟨_,by linarith,rfl⟩
  have ne : slopes.Nonempty := ⟨_,hs⟩
  have hu : ∀ s ∈ slopes, s ≤ 1 := by
    rintro _ ⟨x,hx,rfl⟩
    exact (div_le_one (sub_pos.mpr hx)).mpr (by linarith only [hl x y hx.le])
  have hb : BddAbove slopes := ⟨1,hu⟩
  have h0 : 0 ≤ sSup slopes :=
    (div_nonneg (sub_nonneg.mpr (hm (show y-1 ≤ y by linarith))) (by linarith)).trans
      (le_csSup hb hs)
  refine ⟨_,h0,csSup_le ne hu,fun z => ?_⟩
  rcases lt_trichotomy z y with hz | hz | hz
  · have h : (F y-F z)/(y-z) ≤ sSup slopes := le_csSup hb ⟨z,hz,rfl⟩
    linarith only [(div_le_iff₀ (sub_pos.mpr hz)).mp h]
  · simp [hz]
  have h : sSup slopes ≤ (F z-F y)/(z-y) := by
    apply csSup_le ne
    rintro _ ⟨x,hx,rfl⟩
    exact (div_le_div_iff₀ (sub_pos.mpr hx) (sub_pos.mpr hz)).mpr (hc x y z hx hz)
  linarith only [(le_div_iff₀ (sub_pos.mpr hz)).mp h]

theorem Shape.of_family {C : Set (ℝ → ℝ)} (F : ℝ → ℝ) (ne : C.Nonempty)
    (shape : ∀ g ∈ C, Shape g)
    (below : ∀ g ∈ C, ∀ x, g x ≤ F x)
    (least : ∀ x u, (∀ g ∈ C, g x ≤ u) → F x ≤ u) : Shape F := by
  apply from_chords
  · obtain ⟨g,hg⟩ := ne
    exact fun x => ((shape g hg).nonneg x).trans (below g hg x)
  · exact fun x y h => least x _ fun g hg => ((shape g hg).mono h).trans (below g hg y)
  · exact fun x y h => least y _ fun g hg =>
      ((shape g hg).lip h).trans (add_le_add (below g hg x) le_rfl)
  · intro x y z hx hz
    have hpos := sub_pos.mpr (hx.trans hz)
    have hf : F y ≤ (F x * (z-y) + F z * (y-x))/(z-x) := by
      apply least
      intro g hg
      obtain ⟨s,_,_,hs⟩ := (shape g hg).support y
      have hu := (hs x).trans (below g hg x)
      have hv := (hs z).trans (below g hg z)
      apply (le_div_iff₀ hpos).mpr
      linarith only [mul_le_mul_of_nonneg_right hu (sub_nonneg.mpr hz.le),
        mul_le_mul_of_nonneg_right hv (sub_nonneg.mpr hx.le)]
    linarith only [(le_div_iff₀ hpos).mp hf]

theorem Shape.scale {F : ℝ → ℝ} (h : Shape F) {t : ℝ} (ht : 0 ≤ t) (ht' : t ≤ 1) :
    Shape (fun x => F x * t) where
  nonneg x := mul_nonneg (h.nonneg x) ht
  support x := by
    obtain ⟨s,hs,hs',hh⟩ := h.support x
    refine ⟨s*t, mul_nonneg hs ht, (mul_le_mul hs' ht' ht zero_le_one).trans_eq (one_mul _),
      fun y => ?_⟩
    dsimp only
    linarith only [mul_le_mul_of_nonneg_right (hh y) ht]

end
end Arci
