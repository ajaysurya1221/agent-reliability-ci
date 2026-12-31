import Arci.Bump
import Arci.Extension

/-!
The envelope H0. Include h itself and every translated, discounted copy
of its continuation along the support at zero. Only the envelope is used
in real inequalities. The executable bound still has all four page lines.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def options (n a b d o : ℕ) : Set (ℝ → ℝ) :=
  {G | G = curve n a b ∨ ∃ u, 0 ≤ u ∧ u ≤ room d o ∧
    G = fun y => bump o (room d o) (extCurve n a b) y u}

def envelope (n a b d o : ℕ) (y : ℝ) : ℝ :=
  sSup ((fun G => G y) '' options n a b d o)

variable {n a b d o : ℕ} {x y u : ℝ}

theorem options_nonempty (n a b d o : ℕ) : (options n a b d o).Nonempty :=
  ⟨_,Or.inl rfl⟩

theorem envelope_le {c : ℝ} (hc : curve n a b y ≤ c)
    (h : ∀ u, 0 ≤ u → u ≤ room d o → bump o (room d o) (extCurve n a b) y u ≤ c) :
    envelope n a b d o y ≤ c := by
  refine csSup_le ((options_nonempty n a b d o).image _) ?_
  rintro _ ⟨G,hg,rfl⟩
  rcases hg with rfl | ⟨u,hu,hu',rfl⟩
  · exact hc
  exact h u hu hu'

theorem Omitted.option_le (v : Omitted n a b d o) {G : ℝ → ℝ}
    (hg : G ∈ options n a b d o) (y : ℝ) : G y ≤ envelope n a b d o y := by
  have hb : BddAbove ((fun g => g y) '' options n a b d o) := by
    refine ⟨curve n a b (y + room d o), ?_⟩
    rintro _ ⟨g,h,rfl⟩
    have hs := curve_shape v.hn a v.hb
    rcases h with rfl | ⟨t,ht,ht',rfl⟩
    · exact hs.mono (le_add_of_nonneg_right v.hr.le)
    exact (mul_le_of_le_one_right ((ext_shape v.hn a v.hb).nonneg _)
      (pow_le_one₀ (remaining_nonneg v.hr ht') (remaining_le v.hr ht))).trans
        ((ext_le v.hn a v.hb _).trans (hs.mono (add_le_add le_rfl ht')))
  exact le_csSup hb ⟨_,hg,rfl⟩

theorem Omitted.curve_le (v : Omitted n a b d o) (y : ℝ) :
    curve n a b y ≤ envelope n a b d o y := v.option_le (Or.inl rfl) y

theorem Omitted.bump_le (v : Omitted n a b d o) (y : ℝ) (hu : 0 ≤ u) (hu' : u ≤ room d o) :
    bump o (room d o) (extCurve n a b) y u ≤ envelope n a b d o y :=
  v.option_le (Or.inr ⟨u,hu,hu',rfl⟩) y

theorem Omitted.shape (v : Omitted n a b d o) : Shape (envelope n a b d o) := by
  apply Shape.of_family _ (options_nonempty n a b d o)
  · intro G hg
    rcases hg with rfl | ⟨u,hu,hu',rfl⟩
    · exact curve_shape v.hn a v.hb
    exact bump_shape o v.hr (ext_shape v.hn a v.hb) hu hu'
  · exact fun _ hg => v.option_le hg
  · intro y z h
    exact envelope_le (h _ (Or.inl rfl)) (fun u hu hu' => h _ (Or.inr ⟨u,hu,hu',rfl⟩))

private theorem down_rate {r w p : ℝ} (hw : 0 ≤ w) (hp : 0 ≤ p) (hd : d*p ≤ r) :
    (room d o-w)*p ≤ o*r := by
  unfold room
  linarith only [mul_nonneg hw hp, mul_le_mul_of_nonneg_left hd (Nat.cast_nonneg o)]

/-- Step 4 with the four characteristics of h already transferred to H0.
Only the actual counted mean y + u is constrained to be at most n. -/
theorem Omitted.dominates (v : Omitted n a b d o) (hu : 0 ≤ u) (hu' : u ≤ room d o)
    (hx : y+u ≤ n) : bump o (room d o) (curve n a b) y u ≤ envelope n a b d o y := by
  by_cases h0 : y+u ≤ 0
  · simpa only [bump,ext_neg _ _ _ h0] using v.bump_le y hu hu'
  let t := max 0 (-y)
  have ht : 0 ≤ t := le_max_left _ _
  have hty : -y ≤ t := le_max_right _ _
  have htu : t ≤ u := max_le hu (by linarith)
  have h := bump_down v.ho v.hr hu' htu y (deriv n a b) (curve_touch v.hn a v.hb)
    (fun w hw hw' => down_rate ht (deriv_bounds v.hn a b _).1
      (v.right (by linarith) (by linarith)))
  apply h.trans
  rcases le_total 0 y with hy | hy
  · rw [show t = 0 from max_eq_left (neg_nonpos.mpr hy), bump_zero _ v.hr]
    exact v.curve_le _
  have ht0 : y+t ≤ 0 := by rw [show t = -y from max_eq_right (neg_nonneg.mpr hy)]; simp
  simpa only [bump,ext_neg _ _ _ ht0] using v.bump_le y ht (htu.trans hu')

/-- The impossible-left case of the grid. -/
theorem Omitted.vanish (v : Omitted n a b d o) (hy : y ≤ -(n:ℝ) - room d o) :
    envelope n a b d o y = 0 := by
  apply le_antisymm _ (v.shape.nonneg _)
  apply envelope_le
  · rw [curve_vanish v.hn a v.bn (by linarith only [hy,v.hr])]
  intro u _ hu
  have he : y+u ≤ -(n:ℝ) := by linarith
  rw [bump,ext_neg _ _ _ (he.trans (neg_nonpos.mpr (Nat.cast_nonneg _))),
    curve_vanish v.hn a v.bn he, zero_mul]

end
end Arci
