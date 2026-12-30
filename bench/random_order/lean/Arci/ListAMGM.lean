import Arci.ListCurve

/-! Step 8, list forecast. Apply AM–GM after rescaling required and
neutral cases by different factors when the shortfall is small. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n : ℕ}

def active (a : CaseList n) := sites (complement a.free)

def coeff (a : CaseList n) (i : Fin n) : ℝ := if a.need i then 2 else 1

theorem sep_iff {a b : Mask n} :
    separate a b = true ↔ ∀ i, a i = true → b i = false := by simp [separate]

@[simp] theorem mem_active {a : CaseList n} {i : Fin n} : i ∈ active a ↔ a.free i = false := by
  simp [active, complement]

theorem active_need {a : CaseList n} (ok : separate a.need a.free = true) :
    (active a).filter (fun i => a.need i) = sites a.need := by
  ext i
  simp only [mem_filter, mem_active, mem_sites]
  exact and_iff_right_of_imp (sep_iff.mp ok i)

theorem active_other (a : CaseList n) :
    (active a).filter (fun i => ¬a.need i = true) = sites a.neutral := by
  ext i
  simp [CaseList.neutral, and_comm]

theorem active_card {a : CaseList n} (ok : separate a.need a.free = true) :
    (active a).card = count a.neutral + count a.need := by
  have h := sum_ite (s := active a) (p := fun i => a.need i = true) (hp := fun i => inferInstance)
    (fun _ => (1 : ℕ)) (fun _ => 1)
  rw [active_need ok, active_other] at h
  simpa [add_comm] using h

theorem coeff_sum {a : CaseList n} (ok : separate a.need a.free = true) :
    (∑ i ∈ active a, coeff a i) = (count a.neutral : ℝ) + 2 * count a.need := by
  unfold coeff
  rw [sum_ite, active_need ok, active_other]
  simp [mul_comm, add_comm]

private theorem small_product {a : CaseList n} (ok : separate a.need a.free = true)
    {q : Fin n → ℝ} (h0 : ∀ i, 0 ≤ q i) (h1 : ∀ i, q i ≤ 1)
    {z : ℝ} (hz : 0 < z) (hb : z ≤ count a.need)
    (cost : z ≤ ∑ i ∈ active a, coeff a i * (1 - q i)) :
    ∏ i ∈ active a, q i ≤ (1 - z / (2 * count a.need)) ^ count a.need := by
  let u := 1 - z / (2 * (count a.need : ℝ))
  have hb' : (0 : ℝ) < count a.need := hz.trans_le hb
  have hu : 1 / 2 ≤ u := by
    have he := (div_le_iff₀ (by positivity : (0 : ℝ) < 2 * count a.need)).mpr
      (show z ≤ (1 / 2 : ℝ) * (2 * count a.need) by linarith)
    unfold u
    linarith
  have hu' : 0 < u := lt_of_lt_of_le (by norm_num) hu
  let w := fun i => if a.need i then u else (1 : ℝ)
  have hw (i) : 0 < w i := by unfold w; split <;> positivity
  have ht : (∑ i ∈ active a, coeff a i * (1 - w i)) = z := by
    have he (i) : coeff a i * (1 - w i) = if a.need i then 2 * (1 - u) else 0 := by
      cases h : a.need i <;> simp [coeff, w, h]
    simp only [he]
    rw [← sum_filter, active_need ok, sum_const, card_sites, nsmul_eq_mul]
    unfold u
    field_simp
    ring
  have hd (i) : 2 * u * (q i / w i - 1) ≤ coeff a i * (q i - w i) := by
    unfold w coeff
    split
    · rw [mul_sub, mul_assoc 2 u, mul_div_cancel₀ _ hu'.ne']
      linarith
    · rw [div_one, one_mul]
      exact (mul_le_mul_of_nonpos_right ((div_le_iff₀' (by norm_num : (0 : ℝ) < 2)).mp hu)
        (sub_nonpos.mpr (h1 i))).trans_eq (one_mul _)
  have hsum : ∑ i ∈ active a, q i / w i ≤ ((active a).card : ℝ) * 1 := by
    have h := sum_le_sum (s := active a) (fun i _ => hd i)
    rw [← mul_sum, sum_sub_distrib, sum_const, nsmul_eq_mul] at h
    have hsub : (∑ i ∈ active a, coeff a i * (q i - w i)) ≤ 0 := by
      simp only [mul_sub, mul_one, sum_sub_distrib] at cost ht ⊢
      linarith
    have := nonpos_of_mul_nonpos_right (h.trans hsub) (show 0 < 2 * u by positivity)
    linarith
  have h := product_bound (active a) 1 zero_le_one _ (fun i _ => div_nonneg (h0 i) (hw i).le) hsum
  have hwprod : ∏ i ∈ active a, w i = u ^ count a.need := by
    unfold w
    rw [← prod_filter, active_need ok, prod_const, card_sites]
  rw [prod_div_distrib, hwprod, one_pow, div_le_one (pow_pos hu' _)] at h
  exact h

private theorem large_product {a : CaseList n} (ok : separate a.need a.free = true)
    {q : Fin n → ℝ} (h0 : ∀ i, 0 ≤ q i)
    {z : ℝ} (hb : (count a.need : ℝ) < z) (hc : z ≤ (count a.neutral : ℝ) + 2 * count a.need)
    (cost : z ≤ ∑ i ∈ active a, coeff a i * (1 - q i)) :
    ∏ i ∈ active a, q i ≤
      (((count a.neutral : ℝ) + 2 * count a.need - z) /
        ((count a.neutral : ℝ) + count a.need)) ^ (count a.neutral + count a.need) /
        2 ^ count a.need := by
  let u := ((count a.neutral : ℝ) + 2 * count a.need - z) /
    ((count a.neutral : ℝ) + count a.need)
  have hn : 0 < (count a.neutral : ℝ) + count a.need := by linarith
  have hu : 0 ≤ u := div_nonneg (sub_nonneg.mpr hc) hn.le
  have hsum : ∑ i ∈ active a, coeff a i * q i ≤ ((active a).card : ℝ) * u := by
    simp only [mul_sub, mul_one, sum_sub_distrib, coeff_sum ok] at cost
    rw [active_card ok, Nat.cast_add]
    unfold u
    rw [mul_div_cancel₀ _ hn.ne']
    linarith
  have h := product_bound (active a) u hu _ (fun i _ =>
    mul_nonneg (show 0 ≤ coeff a i by unfold coeff; split <;> norm_num) (h0 i)) hsum
  rw [prod_mul_distrib, active_card ok] at h
  have he : (∏ i ∈ active a, coeff a i) = 2 ^ count a.need := by
    unfold coeff
    rw [← prod_filter, active_need ok, prod_const, card_sites]
  rw [he, mul_comm] at h
  exact (le_div_iff₀ (by positivity)).mpr h

theorem list_amgm {a : CaseList n} (ok : separate a.need a.free = true)
    {q : Fin n → ℝ} (h0 : ∀ i, 0 ≤ q i) (h1 : ∀ i, q i ≤ 1)
    {z L : ℝ} {x : ℕ} (hL : 0 < L) (hz : 0 ≤ z) (hzL : z ≤ L)
    (hx : phi (count a.neutral) (count a.need) L ≤ (x : ℝ) / P)
    (cost : z ≤ ∑ i ∈ active a, coeff a i * (1 - q i)) :
    ∏ i ∈ active a, q i ≤ chord L x z := by
  rcases hz.eq_or_lt with hz | hz
  · rw [← hz, chord, mul_zero, sub_zero]
    exact prod_le_one (fun i _ => h0 i) fun i _ => h1 i
  have hc : z ≤ (count a.neutral : ℝ) + 2 * count a.need := by
    rw [← coeff_sum ok]
    refine cost.trans (sum_le_sum fun i _ => ?_)
    exact mul_le_of_le_one_right (by unfold coeff; split <;> norm_num)
      (sub_le_self _ (h0 i))
  rcases le_or_gt z (count a.need : ℝ) with hb | hb
  · exact (small_product ok h0 h1 hz hb cost).trans (low_below_chord hL hz hb hzL hx)
  · exact (large_product ok h0 hb hc cost).trans (tail_below_chord hL hb hc hzL hx)

end
end Arci
