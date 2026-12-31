import Arci.Imports

/-!
# The finite product bound

This elementary form of AM–GM uses no logarithms. Pair a value above the
target with one below it. Set the larger one to the target and move its excess
to the smaller one. The product cannot decrease, and we can remove one index.
-/
set_option autoImplicit false

namespace Arci
open Finset

theorem product_bound {ι : Type} (s : Finset ι) (c : ℝ) (hc : 0 ≤ c)
    (f : ι → ℝ) (hf : ∀ i ∈ s, 0 ≤ f i) (hs : ∑ i ∈ s, f i ≤ (s.card : ℝ) * c) :
    ∏ i ∈ s, f i ≤ c ^ s.card := by
  classical
  induction s using Finset.strongInductionOn generalizing f with
  | _ s ih =>
    by_cases high : ∃ i ∈ s, c < f i
    case neg =>
      have hall : ∀ i ∈ s, f i ≤ c := fun i hi => le_of_not_gt fun h => high ⟨i, hi, h⟩
      simpa only [prod_const] using prod_le_prod hf hall
    obtain ⟨i, hi, hi'⟩ := high
    have hsum : ∑ k ∈ s, f k ≤ ∑ _k ∈ s, c := by
      simpa only [sum_const, nsmul_eq_mul] using hs
    obtain ⟨j, hj, hj'⟩ := exists_le_of_sum_le ⟨i, hi⟩ hsum
    have hji : j ≠ i := by
      intro eq
      subst j
      exact (not_le_of_gt hi') hj'
    let t := s.erase i
    have hjt : j ∈ t := mem_erase.mpr ⟨hji, hj⟩
    have hcard : s.card = t.card + 1 := (card_erase_add_one hi).symm
    let g := fun k => f k + if k = j then f i - c else 0
    have hg : ∀ k ∈ t, 0 ≤ g k := by
      intro k hk
      apply add_nonneg (hf k (mem_of_mem_erase hk))
      split
      · exact sub_nonneg.mpr hi'.le
      · exact le_rfl
    have hs' : ∑ k ∈ t, g k ≤ (t.card : ℝ) * c := by
      rw [← add_sum_erase s f hi, hcard, Nat.cast_add, Nat.cast_one] at hs
      change f i + ∑ k ∈ t, f k ≤ ((t.card : ℝ) + 1) * c at hs
      have heq : ∑ k ∈ t, g k = ∑ k ∈ t, f k + (f i - c) := by
        simp [g, sum_add_distrib, hjt]
      rw [heq]
      linarith
    have hpair : f i * f j ≤ c * g j := by
      have h := mul_nonneg (sub_nonneg.mpr hi'.le) (sub_nonneg.mpr hj')
      simp only [g, if_true]
      linarith
    have hrest : ∏ k ∈ t.erase j, g k = ∏ k ∈ t.erase j, f k := by
      apply prod_congr rfl
      intro k hk
      simp [g, (mem_erase.mp hk).1]
    rw [← mul_prod_erase s f hi, hcard, pow_succ']
    refine le_trans ?_ (mul_le_mul_of_nonneg_left (ih t (erase_ssubset hi) g hg hs') hc)
    change f i * ∏ k ∈ t, f k ≤ c * ∏ k ∈ t, g k
    rw [← mul_prod_erase t f hjt, ← mul_prod_erase t g hjt, ← mul_assoc, ← mul_assoc, hrest]
    exact mul_le_mul_of_nonneg_right hpair
      (prod_nonneg fun k hk => hf k (mem_of_mem_erase (mem_of_mem_erase hk)))

end Arci
