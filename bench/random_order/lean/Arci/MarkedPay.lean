import Arci.Marked

/-! A true-result upper bound for the rounded payment on any report.
A hidden required pair kills the offer, and can only reduce the number
of observed marked ties. -/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n : ℕ} {xs ys : Signs n} {W : Order → Mask n} {e : Order}

theorem hits_agree (h : Hides ys xs) {A C : Mask n} (ha : noLoss A ys)
    (hc : ∀ i, C i → A i) (s : Sign) : hits C ys s = hits C xs s := by
  unfold hits
  apply congrArg count
  ext i
  cases hi : C i with
  | false => simp
  | true =>
    have he := (h i).resolve_left (noLoss_iff.mp ha i (hc i hi))
    rw [he]

def clip (W : Order → Mask n) (e : Order) (z : ℝ) : ℝ :=
  min z (2*P - (protection W (!e):ℝ))

theorem clip_nonneg (W : Order → Mask n) (e : Order) {z : ℝ} (hz : 0 ≤ z) :
    0 ≤ clip W e z :=
  le_min hz (sub_nonneg.mpr (by linarith only [protection_cost W (!e),P_real]))

theorem clip_le (W : Order → Mask n) (e : Order) (z : ℝ) : clip W e z ≤ z := min_le_left _ _

theorem clip_other (W : Order → Mask n) (e : Order) (z : ℝ) :
    clip W e z + protection W (!e) ≤ 2*P := by
  exact le_sub_iff_add_le.mp (min_le_right z _)

namespace CountBet

variable {b : CountBet n} {r : ℤ}

theorem V_eq (h : b.need = some W) (hp : noLoss (W e) xs) :
    b.V W e xs = b.U e xs / 2^(hits (W e) xs .tie + hits (marked W e) xs .tie) := by
  have hc : weight (b.credit e) xs = weight (tieFactor (W e) (1/2)) xs := by
    apply Finset.prod_congr rfl
    intro i _
    have hi := noLoss_iff.mp hp i
    cases hw : W e i <;> cases hx : xs i <;>
      simp [credit,watch,depth,h,tieFactor,hw,hx] at hi ⊢
  rw [V,hc,extra,tieFactor_prod,tieFactor_prod,← pow_add,div_pow,one_pow]
  ring

def baseReturn (b : CountBet n) (r : ℤ) (W : Order → Mask n) (e : Order) (xs : Signs n) : ℕ :=
  if noLoss (W e) xs then
    b.offered r e xs (hits (W e) xs .tie + hits (marked W e) xs .tie)
  else 0

theorem base_max (hn : 1 ≤ n) (ok : b.legal) (r : ℤ) (W : Order → Mask n) (e : Order)
    (xs : Signs n) : b.baseReturn r W e xs ≤ 2*P := by
  unfold baseReturn
  split
  · exact offered_max e (grid hn ok e) _ _ _
  exact Nat.zero_le _

theorem pay_covered (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W)
    (r : ℤ) (e : Order) (xs : Signs n) :
    pay r b e xs =
      covered (min (b.baseReturn r W e xs) (2*P-protection W (!e))) (hits (marked W e) xs .tie) := by
  let u := b.baseReturn r W e xs
  have he : (if protection W (!e) = 0 then u else min u (2*P-protection W (!e))) =
      min u (2*P-protection W (!e)) := by
    split
    · next hp =>
      rw [hp, Nat.sub_zero, min_eq_left (base_max hn ok r W e xs)]
    exact rfl
  simp only [pay,h]
  change covered (if protection W (!e) = 0 then u else min u (2*P-protection W (!e))) _ = _
  rw [he]

theorem required_max (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W)
    (r : ℤ) (e : Order) (xs : Signs n) : pay r b e xs ≤ 2*P := by
  rw [pay_covered hn ok h]
  exact covered_max W e (min_le_of_left_le (base_max hn ok r W e xs)) xs

theorem pay_price (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W)
    (e : Order) {L : Price} (hl : Prices L (b.bounds r e) (b.bounds r (!e)))
    (hy : Hides ys xs) :
    (pay r b e ys:ℝ) ≤ blend (shareBeta W e xs)
      (clip W e (L.atValue (b.V W e xs))) (protection W e) := by
  rw [pay_covered hn ok h]
  apply (covered_le W e _ ys).trans
  by_cases hp : noLoss (W e) ys
  · have hm := hits_agree hy hp (C := marked W e)
      (fun _ hi => (Bool.and_eq_true_iff.mp hi).1) .tie
    have hw := hits_agree hy hp (C := W e) (fun _ hi => hi) .tie
    have hc : protection W (!e) ≤ 2*P := by have := protection_le W (!e); omega
    simp only [shareBeta,baseReturn,if_pos hp,hm,hw,Nat.cast_min,Nat.cast_sub hc,Nat.cast_mul,
      Nat.cast_ofNat,clip,blend]
    apply add_le_add _ le_rfl
    apply mul_le_mul_of_nonneg_left _ (beta_nonneg _)
    apply min_le_min _ le_rfl
    rw [V_eq h (noLoss_hide hy _ hp)]
    exact offered_price ok e hl hy _
  · have hq := hits_hide hy (marked W e) .tie (by decide)
    have hc := clip_nonneg W e (L.nonneg (b.V_nonneg W e xs))
    simp only [baseReturn,if_neg hp,Nat.zero_min,Nat.cast_zero,blend,shareBeta]
    exact add_le_add (mul_zero _ |>.trans_le (mul_nonneg (beta_nonneg _) hc))
      (mul_le_mul_of_nonneg_right (sub_le_sub_left (beta_anti hq) _) (Nat.cast_nonneg _))

end CountBet
end
end Arci
