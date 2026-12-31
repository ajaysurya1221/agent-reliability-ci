import Arci.ListScore

/-! Steps 8 and 10. The exact nested floors of a list forecast. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem units_pos {k : ℤ} (hk : 0 < k) : (0 : ℝ) < units k := by
  rw [cast_units]
  exact div_pos (Int.cast_pos.mpr hk) S_real

theorem list_cap (a : CaseList n) {k : ℤ} (hk : 0 < k) :
    ceiling k (.list a) ≤ P ∧
    phi (count a.neutral) (count a.need) (units k) ≤ (ceiling k (.list a) : ℝ) / P := by
  simp only [ceiling]
  constructor
  · apply up_le
    rw [Rat.cast_mul, Rat.cast_natCast, cast_listCurve]
    exact mul_le_of_le_one_right P_real.le (phi_le_one _ _ (units_pos hk).le)
  · rw [le_div_iff₀ P_real, mul_comm]
    simpa only [Rat.cast_mul, Rat.cast_natCast, cast_listCurve] using
      le_up ((P : ℚ) * listCurve (count a.neutral) (count a.need) (units k))

theorem listPay_le (a : CaseList n) (x u : ℕ) (xs : Signs n) (hx : x ≤ P) :
    listPay a x u xs ≤ u := by
  unfold listPay
  split
  · exact le_rfl
  · dsimp only
    apply Nat.div_le_of_le_mul
    rw [Nat.mul_comm P]
    apply Nat.mul_le_mul_left
    apply Nat.div_le_of_le_mul
    rw [Nat.mul_comm _ P]
    exact Nat.mul_le_mul (by omega) (Nat.sub_le _ _)

private theorem bonus_le (x q : ℕ) :
    (((x - 1) * (2 ^ q - 1) / 2 ^ q : ℕ) : ℝ) ≤
      (x : ℝ) * (1 - (1 / 2 : ℝ) ^ q) := by
  have h2 : 0 < (2 : ℕ) ^ q := Nat.two_pow_pos _
  apply (div_money _ h2).trans
  rw [Nat.cast_mul, Nat.cast_sub (show 1 ≤ 2 ^ q from h2)]
  have h : ((x - 1 : ℕ) : ℝ) ≤ x := Nat.cast_le.mpr (Nat.sub_le _ _)
  refine (div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_right h
    (sub_nonneg.mpr (Nat.cast_le.mpr h2))) (Nat.cast_nonneg _)).trans ?_
  push_cast
  rw [div_pow, one_pow]
  exact le_of_eq (by field_simp)

private theorem full_match {a : CaseList n} {xs ys : Signs n}
    (hide : Hides ys xs) (hy : (winAll a.need ys && noLoss (complement a.free) ys) = true) :
    ∏ i, a.keeps i (xs i) = 1 := by
  obtain ⟨hw, hl⟩ := Bool.and_eq_true_iff.mp hy
  simp only [winAll, decide_eq_true_eq] at hw
  apply prod_eq_one
  intro i _
  by_cases hu : a.need i = true
  · have hn : ys i ≠ .loss := by rw [hw i hu]; decide
    have he := (hide i).resolve_left hn
    simp [CaseList.keeps, hu, ← he, hw i hu]
  · by_cases hf : a.free i = true
    · simp [CaseList.keeps, hu, hf]
    · have hn := noLoss_iff.mp (noLoss_hide hide _ hl) i (by simp [complement, hf])
      simp [CaseList.keeps, hu, hf, hn]

theorem listPay_seen (a : CaseList n) (x u : ℕ) {xs ys : Signs n} (hide : Hides ys xs) :
    (listPay a x u ys : ℝ) ≤
      u * ((∏ i, a.keeps i (xs i)) + (x : ℝ) / P * (1 - ∏ i, a.weight i (xs i))) := by
  rw [a.weight_product]
  unfold listPay
  split
  · next h =>
    rw [full_match hide h]
    exact le_mul_of_one_le_right (Nat.cast_nonneg _) (le_add_of_nonneg_right
      (mul_nonneg (div_nonneg (Nat.cast_nonneg _) P_real.le)
        (sub_nonneg.mpr (pow_le_one₀ (by norm_num) (by norm_num)))))
  · dsimp only
    have hp : 0 ≤ ∏ i, a.keeps i (xs i) := prod_nonneg fun i _ => (a.site_bounds i (xs i)).1
    have hm := hits_hide hide a.need .tie (by decide)
    have hpow := pow_le_pow_of_le_one (by norm_num : (0 : ℝ) ≤ 1 / 2)
      (by norm_num) hm
    have hb := (bonus_le x (hits a.need ys .tie)).trans
      (mul_le_mul_of_nonneg_left (sub_le_sub_left hpow 1) (Nat.cast_nonneg x))
    refine (div_money _ P_pos).trans ?_
    rw [Nat.cast_mul]
    refine (div_le_div_of_nonneg_right
      (mul_le_mul_of_nonneg_left hb (Nat.cast_nonneg u)) P_real.le).trans ?_
    apply le_trans _ (mul_le_mul_of_nonneg_left (le_add_of_nonneg_left hp) (Nat.cast_nonneg u))
    exact le_of_eq (by ring)

theorem listPay_mean (a : CaseList n) (ok : separate a.need a.free = true)
    (T : Trial n Ω) {k : ℤ} (hk : 0 < k) (u : ℕ) {z : ℝ} (hz : 0 ≤ z)
    (hzL : z ≤ units k) (hzM : z = 0 ∨ z ≤ (a.target : ℝ) - T.M) :
    T.Q.E (fun ω => (listPay a (ceiling k (.list a)) u (T.Y ω) : ℝ)) ≤
      u * chord (units k) (ceiling k (.list a)) z := by
  have cap := list_cap a hk
  refine (T.Q.E_mono (fun ω => listPay_seen a (ceiling k (.list a)) u (T.hidden ω))).trans ?_
  rw [Law.E_smul]
  exact mul_le_mul_of_nonneg_left
    (a.score_mean T ok (units_pos hk) hz hzL hzM cap.1 cap.2) (Nat.cast_nonneg _)

end
end Arci
