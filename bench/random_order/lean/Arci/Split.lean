import Arci.Grid
import Arci.Draw

/-!
Step 5. A nonnegative linear price (in units of integer money) suffices at
each possible split of the expected signs. It can be averaged with weights
later. This avoids both inverting a convex function and applying Jensen.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

structure Price where
  a : ℝ
  c : ℝ
  ha : 0 ≤ a
  hc : 0 ≤ c

def Price.atValue (L : Price) (u : ℝ) : ℝ := L.a*u + L.c

theorem Price.nonneg (L : Price) {u : ℝ} (h : 0 ≤ u) : 0 ≤ L.atValue u :=
  add_nonneg (mul_nonneg L.ha h) L.hc

theorem Price.mono (L : Price) : Monotone L.atValue :=
  fun _ _ h => add_le_add (mul_le_mul_of_nonneg_left h L.ha) le_rfl

/-- The line dominates the actual integer offer for each possible raw amount. -/
def Prices (L : Price) (here there : ℤ → Bounds) : Prop :=
  ∀ x : ℕ, (offer here there x : ℝ) ≤ L.atValue (x/P)

variable {here there : ℤ → Bounds} {F G : ℝ → ℝ} {z : ℝ}

private def scalePrice (Q t c : ℝ) (hQ : 0 < Q) (ht : 0 ≤ t) (hc : 0 ≤ c) : Price :=
  ⟨2*P*t/Q, 2*P*c/Q, by positivity, by positivity⟩

private theorem scale_eq {Q t c : ℝ} (hQ : 0 < Q) (ht : 0 ≤ t) (hc : 0 ≤ c) (x : ℝ) :
    (scalePrice Q t c hQ ht hc).atValue x * Q = 2*P*(t*x+c) := by
  unfold Price.atValue scalePrice
  dsimp only
  field_simp
  ring

private theorem bound_at_split (h : Grid here F) (k : Grid there G)
    (hl : 0 < (here 0).low + (there 0).low) (hz : 0 ≤ z) :
    ∃ t c : ℝ, 0 ≤ t ∧ 0 ≤ c ∧ t * F z + c + G (-z) ≤ F 0 + G 0 ∧
      ∀ x : ℕ, (offer here there x:ℝ) * (F 0 + G 0) ≤ 2*P*(t*((x:ℝ)/P)+c) := by
  obtain ⟨a,ha,_,ha'⟩ := h.shape.support z
  obtain ⟨b,hb,_,hb'⟩ := k.shape.support (-z)
  by_cases hab : a ≤ b
  · refine ⟨1,0,zero_le_one,le_rfl,?_,fun x => by simpa using h.direct k hl x⟩
    linarith only [ha' 0, hb' 0, mul_le_mul_of_nonneg_right hab hz]
  have ha0 : 0 < a := hb.trans_lt (lt_of_not_ge hab)
  let t := b/a
  let c := F 0 + G 0 - G (-z) - t * F z
  have ht : 0 ≤ t := div_nonneg hb ha
  have ht' : t ≤ 1 := (div_le_one ha0).mpr (le_of_not_ge hab)
  have he : t * a = b := div_mul_cancel₀ _ ha0.ne'
  have hc : (1-t)*F 0 ≤ c := by
    unfold c
    linarith only [mul_le_mul_of_nonneg_left (ha' 0) ht, hb' 0, congrArg (· * z) he]
  refine ⟨t,c,ht,(mul_nonneg (sub_nonneg.mpr ht') (h.shape.nonneg _)).trans hc,
    by unfold c; linarith, fun x => ?_⟩
  have hp : 0 ≤ 2*(P:ℝ) := by positivity
  by_cases hu : (x:ℝ)/P ≤ F 0
  · apply (h.direct k hl x).trans
    apply mul_le_mul_of_nonneg_left _ hp
    have hm := (mul_le_mul_of_nonneg_left hu (sub_nonneg.mpr ht')).trans hc
    rw [sub_mul, one_mul] at hm
    exact sub_le_iff_le_add'.mp hm
  rcases h.alternative k hl x with hbase | ⟨w,hw,hoff⟩
  · apply hbase.trans
    apply mul_le_mul_of_nonneg_left _ hp
    have hv := add_le_add (mul_le_mul_of_nonneg_left (le_of_not_ge hu) ht) hc
    rw [sub_mul, one_mul, add_sub_cancel] at hv
    exact hv
  apply hoff.trans
  apply mul_le_mul_of_nonneg_left _ hp
  unfold c
  linarith only [hb' (-w), mul_le_mul_of_nonneg_left ((ha' w).trans hw) ht,
    congrArg (· * w) he, congrArg (· * z) he]

theorem Grid.split (h : Grid here F) (k : Grid there G) (hz : 0 ≤ z) :
    ∃ L R : Price, Prices L here there ∧ Prices R there here ∧
      L.atValue (F z) + R.atValue (G (-z)) ≤ 2*P := by
  by_cases hl : (here 0).low + (there 0).low = 0
  · let L : Price := ⟨0,P,le_rfl,P_real.le⟩
    have cheap (u v : ℤ → Bounds) (hu : (u 0).low + (v 0).low = 0) : Prices L u v := by
      intro x
      simp [offer, hu, L, Price.atValue]
      split <;> simp
    exact ⟨L,L,cheap _ _ hl,cheap _ _ (by omega),by simp [L,Price.atValue]; linarith⟩
  have hl' := Nat.pos_of_ne_zero hl
  have hq := h.baseline_positive k hl'
  obtain ⟨t,c,ht,hc,hs,hp⟩ := bound_at_split h k hl' hz
  refine ⟨scalePrice _ _ _ hq ht hc, scalePrice _ _ _ hq zero_le_one le_rfl, ?_,?_,?_⟩
  · intro x
    apply le_of_mul_le_mul_right _ hq
    rw [scale_eq]
    exact hp x
  · intro x
    apply le_of_mul_le_mul_right _ hq
    rw [scale_eq, one_mul, add_zero, add_comm (F 0)]
    exact k.direct h (by omega) x
  · apply le_of_mul_le_mul_right _ hq
    rw [add_mul, scale_eq, scale_eq, one_mul, add_zero, ← mul_add]
    exact mul_le_mul_of_nonneg_left hs (by positivity)

theorem price_pair (h : Grid here F) (k : Grid there G) {x y : ℝ} (hz : x+y ≤ 0) :
    ∃ L R : Price, Prices L here there ∧ Prices R there here ∧
      L.atValue (F x) + R.atValue (G y) ≤ 2*P := by
  rcases le_total 0 x with hx | hx
  · obtain ⟨L,R,hl,hr,hs⟩ := h.split k hx
    exact ⟨L,R,hl,hr,(add_le_add le_rfl (R.mono (k.shape.mono (by linarith : y ≤ -x)))).trans hs⟩
  obtain ⟨R,L,hr,hl,hs⟩ := k.split h (neg_nonneg.mpr hx)
  rw [neg_neg,add_comm] at hs
  exact ⟨L,R,hl,hr,(add_le_add le_rfl (R.mono (k.shape.mono (by linarith : y ≤ -x)))).trans hs⟩

variable {Ω : Type} [Fintype Ω]

theorem Price.average (L : Price) (Q : Law Ω) (A U : Ω → ℝ) (r v : ℝ)
    (ha : Q.E A = r) (hu : Q.E (fun ω => A ω * U ω) ≤ r*v) :
    Q.E (fun ω => A ω * L.atValue (U ω)) ≤ r * L.atValue v := by
  calc
    _ = Q.E (fun ω => L.a * (A ω * U ω) + A ω * L.c) :=
      Q.E_congr fun ω => by unfold atValue; ring
    _ ≤ _ := by
      rw [Law.E_add, Law.E_smul, Law.E_mul, ha, atValue, mul_add, mul_left_comm r]
      exact add_le_add (mul_le_mul_of_nonneg_left hu L.ha) le_rfl

theorem Price.unweighted (L : Price) (Q : Law Ω) (U : Ω → ℝ) (v : ℝ) (hu : Q.E U ≤ v) :
    Q.E (fun ω => L.atValue (U ω)) ≤ L.atValue v := by
  simp only [atValue, Law.E_add, Law.E_const, Law.E_smul]
  exact add_le_add (mul_le_mul_of_nonneg_left hu L.ha) le_rfl

end
end Arci
