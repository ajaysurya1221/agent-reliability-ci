import Arci.Protection

/-!
Marked ties. At a marked coordinate the product of the three weights is
the ordinary credit minus the lost fraction of beta. This gives the
needed product-of-averages inequality before any order comparison.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n : ℕ} {Ω : Type} [Fintype Ω]

def tieFactor (A : Mask n) (r : ℝ) (i : Fin n) (s : Sign) : ℝ :=
  if A i = true ∧ s = .tie then r else 1

theorem tieFactor_prod (A : Mask n) (r : ℝ) (xs : Signs n) :
    weight (tieFactor A r) xs = r ^ hits A xs .tie :=
  (hits_pow A xs .tie _).symm

theorem tieFactor_bounds (A : Mask n) {r : ℝ} (hr : 0 ≤ r) (hr' : r ≤ 1)
    (i : Fin n) (s : Sign) : 0 ≤ tieFactor A r i s ∧ tieFactor A r i s ≤ 1 := by
  unfold tieFactor; split
  · exact ⟨hr,hr'⟩
  exact ⟨zero_le_one, le_rfl⟩

def tilt (W : Order → Mask n) (e : Order) := tieFactor (marked W e) (2/3)
def extra (W : Order → Mask n) (e : Order) := tieFactor (marked W e) (1/2)
def shareBeta (W : Order → Mask n) (e : Order) (xs : Signs n) :=
  beta (hits (marked W e) xs .tie)

theorem tilt_prod (W : Order → Mask n) (e : Order) (xs : Signs n) :
    weight (tilt W e) xs = shareBeta W e xs := tieFactor_prod _ _ _

theorem tilt_bounds (W : Order → Mask n) (e : Order) (i : Fin n) (s : Sign) :
    0 ≤ tilt W e i s ∧ tilt W e i s ≤ 1 :=
  tieFactor_bounds _ (by norm_num) (by norm_num) _ _

theorem beta_average (W : Order → Mask n) (e : Order) (T : Trial n Ω) :
    T.Q.E (fun ω => shareBeta W e (T.X ω)) = T.avgWeight (tilt W e) := by
  simp only [← tilt_prod,weight,T.factorize,Trial.avgWeight]

theorem tilt_low (W : Order → Mask n) (e : Order) (T : Trial n Ω) :
    0 ≤ T.avgWeight (tilt W e) :=
  T.avg_nonneg fun i s => (tilt_bounds W e i s).1

theorem tilt_high (W : Order → Mask n) (e : Order) (T : Trial n Ω) :
    T.avgWeight (tilt W e) ≤ 1 := by
  rw [← beta_average]
  exact T.Q.E_le_const fun _ => beta_le _

namespace CountBet

def combined (b : CountBet n) (W : Order → Mask n) (e : Order) (i : Fin n) (s : Sign) : ℝ :=
  tilt W e i s * (b.credit e i s * extra W e i s)

def V (b : CountBet n) (W : Order → Mask n) (e : Order) (xs : Signs n) : ℝ :=
  (weight (b.credit e) xs * weight (extra W e) xs) * b.U e xs

variable {b : CountBet n} {W : Order → Mask n}

theorem extra_nonneg (W : Order → Mask n) (e : Order) (i : Fin n) (s : Sign) :
    0 ≤ extra W e i s := (tieFactor_bounds _ (by norm_num) (by norm_num) _ _).1

theorem V_nonneg (b : CountBet n) (W : Order → Mask n) (e : Order) (xs : Signs n) :
    0 ≤ b.V W e xs :=
  mul_nonneg (mul_nonneg (prod_nonneg fun i _ => (b.credit_bounds e i (xs i)).1)
    (prod_nonneg fun i _ => extra_nonneg W e i (xs i))) (b.U_nonneg _ _)

theorem combined_nonneg (b : CountBet n) (W : Order → Mask n) (e : Order)
    (i : Fin n) (s : Sign) : 0 ≤ b.combined W e i s :=
  mul_nonneg (tilt_bounds W e i s).1
    (mul_nonneg (b.credit_bounds e i s).1 (extra_nonneg W e i s))

theorem combined_counted (ok : b.legal) (h : b.need = some W) (e : Order)
    (i : Fin n) (hi : b.use i) (s : Sign) : b.combined W e i s = 1 := by
  have hw : W e i = false := by simpa [watch,h] using watch_free ok e i hi
  simp [combined, credit_counted ok e i hi, tilt,extra,tieFactor,marked,hw]

theorem combined_prod (b : CountBet n) (W : Order → Mask n) (e : Order) (xs : Signs n) :
    shareBeta W e xs * b.V W e xs = weight (b.combined W e) xs * b.U e xs := by
  rw [V, ← tilt_prod]
  simp only [combined, weight, prod_mul_distrib,mul_assoc]

theorem combined_eq (h : b.need = some W) (e : Order) (i : Fin n) (s : Sign) :
    b.combined W e i s = b.credit e i s - (1 - tilt W e i s) := by
  by_cases hm : marked W e i = true ∧ s = .tie
  · have hw := (Bool.and_eq_true_iff.mp hm.1).1
    simp [combined,credit,depth,watch,tilt,extra,tieFactor,hm.1,hm.2,h,hw]
    norm_num
  simp [combined,tilt,extra,tieFactor,hm]

theorem combined_average (h : b.need = some W) (e : Order) (T : Trial n Ω) :
    T.avgWeight (b.combined W e) ≤ T.avgWeight (tilt W e) * T.avgWeight (b.credit e) := by
  unfold Trial.avgWeight
  rw [← prod_mul_distrib]
  apply prod_le_prod (fun i _ => T.Q.E_nonneg fun ω => b.combined_nonneg W e i (T.X ω i))
  intro i _
  have ht := T.Q.E_le_const fun ω => (tilt_bounds W e i (T.X ω i)).2
  have hc := T.Q.E_le_const fun ω => (b.credit_bounds e i (T.X ω i)).2
  simp only [combined_eq h,Law.E_sub,Law.E_const]
  linarith only [mul_nonneg (sub_nonneg.mpr ht) (sub_nonneg.mpr hc)]

theorem marked_mean (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W) (e : Order)
    (T : Trial n Ω) :
    T.Q.E (fun ω => shareBeta W e (T.X ω) * b.V W e (T.X ω)) ≤
      T.avgWeight (tilt W e) * b.H e (T.M - b.target e) := by
  simp only [combined_prod,U]
  apply (T.count_bound b.use (size_pos hn ok e) (b.size_ge e) _ (b.B_pos ok e)
    (b.combined W e) (b.combined_nonneg W e) (combined_counted ok h e)).trans
  have hn' := (curve_shape (size_pos hn ok e) (b.A e) (b.B_pos ok e)).nonneg (T.subMean b.use)
  apply (mul_le_mul_of_nonneg_right (combined_average h e T) hn').trans
  rw [mul_assoc]
  exact mul_le_mul_of_nonneg_left (weighted_mean hn ok e T) (tilt_low W e T)

end CountBet
end
end Arci
