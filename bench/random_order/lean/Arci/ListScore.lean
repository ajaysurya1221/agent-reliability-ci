import Arci.ListAMGM

/-! Step 8. Fractional credit for ties is bounded after replacing losses of
information by true grades. No independence of the loss mask is used. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {Ω : Type} [Fintype Ω]

namespace CaseList

def keeps (a : CaseList n) (i : Fin n) (x : Sign) : ℝ :=
  if a.need i then (if x = .win then 1 else 0)
  else if a.free i then 1 else (if x = .loss then 0 else 1)

def weight (a : CaseList n) (i : Fin n) (x : Sign) : ℝ :=
  if a.need i = true ∧ x = .tie then 1 / 2 else 1

def relaxed (a : CaseList n) (i : Fin n) (x : Sign) : ℝ :=
  a.keeps i x + (1 - a.weight i x)

theorem site_bounds (a : CaseList n) (i : Fin n) (x : Sign) :
    0 ≤ a.keeps i x ∧ 0 ≤ a.weight i x ∧ a.weight i x ≤ 1 ∧
    0 ≤ a.relaxed i x ∧ a.relaxed i x ≤ 1 := by
  cases hu : a.need i <;> cases hf : a.free i <;> cases x <;>
    simp +decide [relaxed, keeps, weight, hu, hf] <;> norm_num

theorem keeps_mean (a : CaseList n) (T : Trial n Ω) (i : Fin n) :
    T.Q.E (fun ω => a.keeps i (T.X ω i)) ≤
      T.Q.E (fun ω => a.relaxed i (T.X ω i)) * T.Q.E (fun ω => a.weight i (T.X ω i)) := by
  have hw := T.Q.E_le_const fun ω => (a.site_bounds i (T.X ω i)).2.2.1
  have hq := T.Q.E_le_const fun ω => (a.site_bounds i (T.X ω i)).2.2.2.2
  have h := mul_nonneg (sub_nonneg.mpr hq) (sub_nonneg.mpr hw)
  simp only [relaxed, Law.E_add, Law.E_sub, Law.E_const] at h ⊢
  linarith only [h]

theorem keeps_product (a : CaseList n) (T : Trial n Ω) (ok : separate a.need a.free = true) :
    T.Q.E (fun ω => ∏ i, a.keeps i (T.X ω i)) ≤
      (∏ i ∈ active a, T.Q.E (fun ω => a.relaxed i (T.X ω i))) *
      T.Q.E (fun ω => ∏ i, a.weight i (T.X ω i)) := by
  have h : (∏ i ∈ active a, T.Q.E (fun ω => a.relaxed i (T.X ω i))) =
      ∏ i, T.Q.E (fun ω => a.relaxed i (T.X ω i)) := by
    apply prod_subset (subset_univ _)
    intro i _ hi
    have hf : a.free i = true := by simpa using hi
    have hu : a.need i = false := Bool.eq_false_iff.mpr fun he =>
      Bool.false_ne_true ((sep_iff.mp ok i he).symm.trans hf)
    simp [relaxed, keeps, weight, hu, hf]
  rw [T.factorize a.keeps, T.factorize a.weight, h, ← prod_mul_distrib]
  exact prod_le_prod (fun i _ => T.Q.E_nonneg fun ω => (a.site_bounds i (T.X ω i)).1)
    fun i _ => a.keeps_mean T i

theorem site_cost (a : CaseList n) (ok : separate a.need a.free = true) (i : Fin n) (x : Sign) :
    (if a.need i then (1 : ℝ) else 0) - (if a.free i then 1 else 0) - val x ≤
      if i ∈ active a then coeff a i * (1 - a.relaxed i x) else 0 := by
  have hv := sep_iff.mp ok i
  cases hu : a.need i <;> cases hf : a.free i <;> cases x <;>
    simp +decide [val, Sign.value, coeff, relaxed, keeps, weight, hu, hf] at hv ⊢
  norm_num

theorem cost (a : CaseList n) (T : Trial n Ω) (ok : separate a.need a.free = true) :
    (a.target : ℝ) - T.M ≤
      ∑ i ∈ active a, coeff a i * (1 - T.Q.E (fun ω => a.relaxed i (T.X ω i))) := by
  have hs (i : Fin n) :
      (if a.need i then (1 : ℝ) else 0) - (if a.free i then 1 else 0) - T.mean i ≤
      if i ∈ active a then coeff a i * (1 - T.Q.E (fun ω => a.relaxed i (T.X ω i))) else 0 := by
    have h := T.Q.E_mono fun ω => a.site_cost ok i (T.X ω i)
    by_cases hi : i ∈ active a <;>
      simpa only [hi, if_true, if_false, Law.E_sub, Law.E_const, Law.E_smul, Trial.mean] using h
  simp only [target, Int.cast_sub, Int.cast_natCast, cast_count, Trial.M,
    ← sum_sub_distrib]
  have he : active a = univ.filter (fun i => i ∈ active a) := by ext; simp
  conv_rhs => rw [he, sum_filter]
  exact sum_le_sum fun i _ => hs i

theorem weight_product (a : CaseList n) (xs : Signs n) :
    (∏ i, a.weight i (xs i)) = (1 / 2 : ℝ) ^ hits a.need xs .tie :=
  (hits_pow a.need xs .tie _).symm

theorem score_mean (a : CaseList n) (T : Trial n Ω) (ok : separate a.need a.free = true)
    {L z : ℝ} {x : ℕ} (hL : 0 < L) (hz : 0 ≤ z) (hzL : z ≤ L)
    (hzM : z = 0 ∨ z ≤ (a.target : ℝ) - T.M)
    (hx : x ≤ P) (hphi : phi (count a.neutral) (count a.need) L ≤ (x : ℝ) / P) :
    T.Q.E (fun ω => (∏ i, a.keeps i (T.X ω i)) +
      (x : ℝ) / P * (1 - ∏ i, a.weight i (T.X ω i))) ≤ chord L x z := by
  let q := fun i => T.Q.E (fun ω => a.relaxed i (T.X ω i))
  have h0 (i) : 0 ≤ q i := T.Q.E_nonneg fun ω => (a.site_bounds i (T.X ω i)).2.2.2.1
  have h1 (i) : q i ≤ 1 := T.Q.E_le_const fun ω => (a.site_bounds i (T.X ω i)).2.2.2.2
  have hs : z ≤ ∑ i ∈ active a, coeff a i * (1 - q i) := by
    rcases hzM with he | hm
    · rw [he]
      exact sum_nonneg fun i _ =>
        mul_nonneg (by unfold coeff; split <;> norm_num) (sub_nonneg.mpr (h1 i))
    · exact hm.trans (a.cost T ok)
  have hch := list_amgm ok h0 h1 hL hz hzL hphi hs
  let w := fun ω => ∏ i, a.weight i (T.X ω i)
  have hw : 0 ≤ T.Q.E w := T.Q.E_nonneg fun ω =>
    prod_nonneg fun i _ => (a.site_bounds i (T.X ω i)).2.1
  have hw' : T.Q.E w ≤ 1 := T.Q.E_le_const fun ω =>
    prod_le_one (fun i _ => (a.site_bounds i (T.X ω i)).2.1) fun i _ =>
      (a.site_bounds i (T.X ω i)).2.2.1
  have hp := (a.keeps_product T ok).trans (mul_le_mul_of_nonneg_right hch hw)
  have hc := mul_le_mul_of_nonneg_right (chord_end hL hx hzL) (sub_nonneg.mpr hw')
  rw [Law.E_add, Law.E_smul, Law.E_sub, Law.E_const]
  exact (add_le_add hp hc).trans_eq (by ring)

end CaseList
end
end Arci
