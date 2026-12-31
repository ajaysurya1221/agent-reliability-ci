import Arci.Model

/-! A fixed pair of validated choices. All three divisions round down. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : Nat} {B Ω : Type} [Fintype Ω] {M : Menu n B} {p : Plan}

theorem P_real : (0 : ℝ) < P := by exact_mod_cast P_pos
theorem S_real : (0 : ℝ) < S := by exact_mod_cast S_pos

theorem Law.E_div_le (Q : Law Ω) (f : Ω → ℕ) (a : ℝ)
    (h : Q.E (fun ω => (f ω : ℝ)) ≤ a * P) :
    Q.E (fun ω => ((f ω / P : ℕ) : ℝ)) ≤ a := by
  apply le_of_mul_le_mul_right _ P_real
  rw [← Q.E_mul]
  exact (Q.E_mono fun ω => by exact_mod_cast Nat.div_mul_le_self (f ω) P).trans h

theorem mix_mean (Q : Law Ω) (t : ℕ) (ht : t ≤ P) (u v : Ω → ℕ)
    (hu : Q.E (fun ω => (u ω : ℝ)) ≤ P) (hv : Q.E (fun ω => (v ω : ℝ)) ≤ P) :
    Q.E (fun ω => (mix t (u ω) (v ω) : ℝ)) ≤ P := by
  apply Q.E_div_le
  simp only [Nat.cast_add, Nat.cast_mul, Q.E_add, Q.E_smul]
  calc
    _ ≤ ((P - t : ℕ) : ℝ) * P + (t : ℝ) * P :=
      add_le_add (mul_le_mul_of_nonneg_left hu (Nat.cast_nonneg _))
        (mul_le_mul_of_nonneg_left hv (Nat.cast_nonneg _))
    _ = _ := by rw [← add_mul, ← Nat.cast_add, Nat.sub_add_cancel ht]

theorem reserve_mean (Q : Law Ω) (c : ℕ) (hc : c ≤ P) (u : Ω → ℕ)
    (hu : Q.E (fun ω => (u ω : ℝ)) ≤ P) :
    Q.E (fun ω => (reserve c (u ω) : ℝ)) ≤ P := by
  simp only [reserve, Nat.cast_add, Q.E_add, Q.E_const]
  have hr : Q.E (fun ω => (((P - c) * u ω / P : ℕ) : ℝ)) ≤ ((P - c : ℕ) : ℝ) := by
    apply Q.E_div_le
    simp only [Nat.cast_mul, Q.E_smul]
    exact mul_le_mul_of_nonneg_left hu (Nat.cast_nonneg _)
  exact (add_le_add (le_refl (c : ℝ)) hr).trans_eq (by rw [← Nat.cast_add, Nat.add_sub_of_le hc])

theorem grow_mean (Q : Law Ω) (w : ℕ) (f : Ω → ℕ)
    (hf : Q.E (fun ω => (f ω : ℝ)) ≤ P) :
    Q.E (fun ω => (grow w (f ω) : ℝ)) ≤ w := by
  apply Q.E_div_le
  simp only [Nat.cast_mul, Q.E_smul]
  exact mul_le_mul_of_nonneg_left hf (Nat.cast_nonneg _)

theorem factor_mean (fm : FairMenu M p.m) (s : Side) (c : Choice B)
    (ok : checked M (offset n p.m s) c = true)
    (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R)
    (hi : Within Q R h) (hn : Null s p.m (loss Q R h)) :
    Q.E (fun ω => (factor M (offset n p.m s) c (R ω).order (seen s (observed (R ω))) : ℝ)) ≤ P := by
  cases c with
  | keep => simp [factor]
  | bet cash share b second =>
    simp only [checked, Bool.and_eq_true, decide_eq_true_eq] at ok
    obtain ⟨⟨⟨_, hc, _, ht⟩, hb⟩, hs⟩ := ok
    have hfirst := fm s b hb Q R h hi hn
    cases second with
    | none => exact reserve_mean Q _ (Int.toNat_le.mpr hc) _ hfirst
    | some v =>
      exact reserve_mean Q _ (Int.toNat_le.mpr hc) _
        (mix_mean Q _ (Int.toNat_le.mpr ht) _ _ hfirst (fm s v hs Q R h hi hn))

theorem advance_mean (fm : FairMenu M p.m) (choose : Strategy n B) (s : Side)
    (st : State n) (Q : Law Ω) (R : Ω → Round n) (h : Fair Q R)
    (hi : Within Q R h) (hn : Null s p.m (loss Q R h)) :
    Q.E (fun ω => ((advance p M choose st (observed (R ω))).balance s : ℝ)) ≤ st.balance s := by
  by_cases active : st.verdict = .running
  · by_cases ok : ready p M (choose st.history) = true
    · simp only [advance, settle, if_pos active, if_pos ok, nextBalance]
      exact grow_mean Q _ _ (factor_mean fm s _ (checked_side ok s) Q R h hi hn)
    · simp [advance, settle, active, ok]
  · simp [advance, settle, active]

end
end Arci
