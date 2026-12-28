import Arci.Arithmetic
import Arci.Law
import Arci.Mean

/-!
# One complete round, for either sign

First average the hypothetical factors with no losses. Independence is used
only for that product. Then compare the integer update, on every outcome, to
the hypothetical product. There is no independence hypothesis on the masks.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
open Finset
variable {n : Nat} {p : Plan} {Ω : Type} [Fintype Ω]

def Plan.margin (p : Plan) : ℝ := (p.a : ℝ) / p.b

/-- Mean of the expected old-minus-new differences on the latent results. -/
def Law.meanLoss (P : Law Ω) (X : Ω → Results n) : ℝ :=
  -(∑ i, P.E fun ω => (diff (X ω i) : ℝ)) / (n : ℝ)

def Null (s : Side) (p : Plan) (loss : ℝ) : Prop :=
  match s with
  | .pass => p.margin ≤ loss
  | .block => loss ≤ p.margin

theorem signed_mean (valid : p.Valid n) (s : Side) (P : Law Ω) (X : Ω → Results n)
    (hn : Null s p (P.meanLoss X)) :
    (s.sign : ℝ) * ((p.b : ℝ) * (∑ i, P.E fun ω => (diff (X ω i) : ℝ)) +
       (n : ℝ) * p.a) ≤ 0 := by
  have hN : (0 : ℝ) < n := by exact_mod_cast valid.cases
  have hB : (0 : ℝ) < p.b := by exact_mod_cast (Nat.lt_trans valid.positive valid.proper)
  cases s with
  | pass =>
    simp only [Null, Plan.margin, Law.meanLoss, div_le_div_iff₀ hB hN] at hn
    simp only [Side.sign, Int.cast_one, one_mul]
    linarith only [hn]
  | block =>
    simp only [Null, Plan.margin, Law.meanLoss, div_le_div_iff₀ hN hB] at hn
    simp only [Side.sign, Int.cast_neg, Int.cast_one, neg_one_mul]
    linarith only [hn]

theorem E_factor (p : Plan) (s : Side) (d : Design n) (q : Nat) (P : Law Ω)
    (X : Ω → Results n) (i : Fin n) :
    P.E (fun ω => (factor p s d q i (X ω i) : ℝ)) =
    (d.V p : ℝ) + (q : ℝ) * ((s.sign : ℝ) *
      (((p.b : ℝ) * P.E (fun ω => (diff (X ω i) : ℝ)) + p.a) * d.scale - d.C i)) := by
  simp only [factor, Design.X, Int.cast_add, Int.cast_mul, Int.cast_sub, Int.cast_natCast]
  rw [P.E_add, P.E_const, P.E_smul, P.E_smul, P.E_sub, P.E_const, P.E_mul,
    P.E_add, P.E_const, P.E_smul]

theorem sum_E_factors (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n) (q : Nat)
    (P : Law Ω) (X : Ω → Results n) (hn : Null s p (P.meanLoss X)) :
    let d := design p t z
    ∑ i, P.E (fun ω => (factor p s d q i (X ω i) : ℝ)) ≤ (n : ℝ) * d.V p := by
  intro d
  have hz : ∑ i, (d.C i : ℝ) = 0 := by
    have hz' : isum d.C = 0 := centers_zero p t z
    rw [isum, Fin.sum_ofFn] at hz'
    exact_mod_cast hz'
  simp only [E_factor]
  rw [sum_add_distrib, sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul,
    ← mul_sum, ← mul_sum, sum_sub_distrib, hz, sub_zero, ← sum_mul,
    sum_add_distrib, ← mul_sum, sum_const, card_univ, Fintype.card_fin, nsmul_eq_mul,
    ← mul_assoc (s.sign : ℝ)]
  exact add_le_of_nonpos_right (mul_nonpos_of_nonneg_of_nonpos (Nat.cast_nonneg _)
    (mul_nonpos_of_nonpos_of_nonneg (signed_mean valid s P X hn) (Nat.cast_nonneg _)))

/-- The unrounded numerator product under the latent joint law. -/
theorem expected_product (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n) (q : Nat)
    (P : Law Ω) (X : Ω → Results n) (hi : P.Independent X)
    (hn : Null s p (P.meanLoss X)) (hq : Nonnegative p s (design p t z) q) :
    let d := design p t z
    P.E (fun ω => ∏ i, (factor p s d q i (X ω i) : ℝ)) ≤ (d.V p : ℝ) ^ n := by
  intro d
  let u := fun (i : Fin n) (x : Pair) => (factor p s d q i x : ℝ)
  have hu : ∀ i ∈ (univ : Finset (Fin n)), 0 ≤ P.E (fun ω => u i (X ω i)) := by
    intro i _
    exact P.E_nonneg fun ω => Int.cast_nonneg.mpr (hq i (X ω i))
  refine (P.E_prod hi u).trans_le ?_
  have hs := sum_E_factors valid s t z q P X hn
  have result := product_bound univ (d.V p : ℝ) (Nat.cast_nonneg _)
    (fun i => P.E fun ω => u i (X ω i)) hu
  rw [card_univ, Fintype.card_fin] at result
  exact result hs

theorem nprod_eq (f : Fin n → Nat) : nprod f = ∏ i, f i := Fin.prod_ofFn f

/-- Pointwise comparison after the mask has been selected and the account floored. -/
theorem grow_le_latent (p : Plan) (s : Side) (d : Design n) (q money : Nat)
    (hq : Nonnegative p s d q) (r : Round n) :
    (grow p s d q money (seen s (observed r)) : ℝ) * (d.V p : ℝ) ^ n ≤
      (money : ℝ) * ∏ i, (factor p s d q i (r.1 i) : ℝ) := by
  let xs := seen s (observed r)
  let nums := fun i => (factor p s d q i (xs i)).toNat
  have hg : grow p s d q money xs * d.V p ^ n ≤ money * nprod nums :=
    Nat.div_mul_le_self _ _
  have hr : ((grow p s d q money xs * d.V p ^ n : Nat) : ℝ) ≤ ↑(money * nprod nums) :=
    Nat.cast_le.mpr hg
  rw [Nat.cast_mul, Nat.cast_pow, Nat.cast_mul, nprod_eq, Nat.cast_prod] at hr
  refine hr.trans (mul_le_mul_of_nonneg_left (prod_le_prod
    (fun i _ => Nat.cast_nonneg (nums i)) ?_) (Nat.cast_nonneg _))
  intro i _
  have h' : (nums i : Int) ≤ factor p s d q i (r.1 i) := by
    unfold nums
    rw [Int.toNat_of_nonneg (hq i (xs i))]
    exact seen_le p s d q r i
  exact_mod_cast h'

/-- One rounded account. The outcome may encode arbitrary randomized loss of results. -/
theorem account_expectation (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n)
    (q money : Nat) (hq : Nonnegative p s (design p t z) q)
    (P : Law Ω) (R : Ω → Round n) (hi : P.Independent (fun ω => (R ω).1))
    (hn : Null s p (P.meanLoss (fun ω => (R ω).1))) :
    P.E (fun ω => (grow p s (design p t z) q money (seen s (observed (R ω))) : ℝ)) ≤ money := by
  let d := design p t z
  have hv : (0 : ℝ) < d.V p := by exact_mod_cast positive_V valid t z
  apply le_of_mul_le_mul_right _ (pow_pos hv n)
  rw [← P.E_mul]
  refine (P.E_mono (fun ω => grow_le_latent p s d q money hq (R ω))).trans ?_
  rw [P.E_smul]
  exact mul_le_mul_of_nonneg_left (expected_product valid s t z q P _ hi hn hq)
    (Nat.cast_nonneg _)

/-- Four times one side's wealth in units. This is the actual two-account update. -/
theorem wealth_expectation (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n)
    (P : Law Ω) (R : Ω → Round n) (hi : P.Independent (fun ω => (R ω).1))
    (hn : Null s p (P.meanLoss (fun ω => (R ω).1))) :
    P.E (fun ω => ((update p s t z (observed (R ω))).1.money.total : ℝ)) ≤
      (z.money.total : ℝ) := by
  let d := design p t z
  have ha := account_expectation valid s t z _ z.money.a (fast_nonneg p s t z d) P R hi hn
  have hb := account_expectation valid s t z _ z.money.b (goal_nonneg p s t z d) P R hi hn
  simp only [update, settle, Money.total, Nat.cast_add, Nat.cast_mul, Nat.cast_ofNat]
  rw [P.E_add, P.E_smul]
  exact add_le_add ha (mul_le_mul_of_nonneg_left hb (by norm_num))

end
end Arci
