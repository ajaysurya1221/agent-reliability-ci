import Arci.TotalScore

set_option autoImplicit false
namespace Arci
noncomputable section
open Finset Total
variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem totalPay_le (g : Mask n) (b : ℤ) (u : ℕ) (xs : Signs n) :
    totalPay g b u xs ≤ u := by
  unfold totalPay
  split
  · apply Nat.div_le_of_le_mul
    rw [Nat.mul_comm _ u]
    exact Nat.mul_le_mul_left _ (min_le_right _ _)
  · exact Nat.zero_le _

theorem totalPay_seen (g : Mask n) {b : ℤ} (hb : 1 ≤ b) (u : ℕ)
    {xs ys : Signs n} (hide : Hides ys xs) :
    (totalPay g b u ys : ℝ) ≤ u * (∏ i, outside g i (xs i)) ∧
    (totalPay g b u ys : ℝ) * (2 * b) ≤
      u * ((∏ i, outside g i (xs i)) * (points g xs : ℝ)) := by
  by_cases h : noLoss (complement g) ys = true
  · have he : ∏ i, outside g i (xs i) = 1 := by
      apply prod_eq_one
      intro i _
      unfold outside
      exact if_neg (fun ⟨hi, hf⟩ =>
        noLoss_iff.mp (noLoss_hide hide _ h) i (by simp [complement, hi]) hf)
    rw [he, mul_one, one_mul]
    refine ⟨by exact_mod_cast totalPay_le g b u ys, ?_⟩
    have hp : totalPay g b u ys * (2 * b.toNat) ≤ u * points g xs := by
      rw [totalPay, if_pos h]
      exact (Nat.div_mul_le_self _ _).trans
        (Nat.mul_le_mul_left _ ((min_le_left _ _).trans (points_hide g hide)))
    rw [← cast_toNat (show 0 ≤ b by omega)]
    exact_mod_cast hp
  · have hp : 0 ≤ ∏ i, outside g i (xs i) :=
      prod_nonneg fun i _ => by unfold outside; split <;> norm_num
    rw [totalPay, if_neg h, Nat.cast_zero, zero_mul]
    exact ⟨mul_nonneg (Nat.cast_nonneg _) hp,
      mul_nonneg (Nat.cast_nonneg _) (mul_nonneg hp (Nat.cast_nonneg _))⟩

theorem totalPay_mean (g : Mask n) {b : ℤ} (hb : 1 ≤ b)
    (T : Trial n Ω) {k : ℤ} (hk : 0 < k) (u : ℕ) {z : ℝ}
    (hzL : z ≤ units k) (hzM : z = 0 ∨ z ≤ ((Forecast.total g b).target : ℝ) - T.M) :
    T.Q.E (fun ω => (totalPay g b u (T.Y ω) : ℝ)) ≤
      u * chord (units k) (ceiling k (.total g b)) z := by
  obtain ⟨ht, htc, htL⟩ := total_cap g hk hb
  have hq := product_shortfall univ (q g T) (fun i _ => q0 g T i) (fun i _ => q1 g T i)
  have hs (ω : Ω) := totalPay_seen g hb u (T.hidden ω)
  have h1 := T.Q.E_mono fun ω => (hs ω).1
  have h2 := T.Q.E_mono fun ω => (hs ω).2
  rw [Law.E_smul, T.factorize (outside g)] at h1
  rw [Law.E_mul, Law.E_smul, average g T, ← mul_assoc (u : ℝ)] at h2
  exact total_arithmetic ht htc htL (hzM.imp_right (fun h => h.trans (Total.target g b T))) hzL
    (prod_nonneg fun i _ => q0 g T i)
    (sum_nonneg fun i _ => sub_nonneg.mpr (q1 g T i)) hq (Nat.cast_nonneg u) h1 h2

end
end Arci
