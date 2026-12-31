import Arci.ForecastProof
import Arci.Slack

/-! Step 9. The positive-part power, its global supporting lines and
the largest allowable whole number of misses. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : ℕ} {z L : ℝ} {k : ℤ}

def decayBase (n : ℕ) (z : ℝ) := max (1 - 3*z/(8*n)) 0
def decay (n : ℕ) (z : ℝ) := decayBase n z ^ n

theorem cast_decay (n : ℕ) (q : ℚ) : (decayQ n q:ℝ) = decay n q := by
  unfold decayQ decay decayBase
  dsimp only
  rw [cast_qpow]
  congr 1
  split
  · next h =>
    rw [Rat.cast_zero,max_eq_right]
    exact_mod_cast h
  · next h =>
    rw [max_eq_left (by exact_mod_cast (le_of_not_ge h))]
    push_cast
    rfl

theorem decay_anti (n : ℕ) : Antitone (decay n) := by
  intro x y h
  apply pow_le_pow_left₀ (le_max_right _ _)
  exact max_le_max (sub_le_sub_left
    (div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left h (by norm_num)) (by positivity)) _)
    le_rfl

theorem decay_at_quarter (hn : 0 < n) (hL : 0 < L) (hu : L < 4*n) :
    0 < decay n (L/4) ∧ decay n (L/4) ≤ 1 ∧
    decay n (L/4) = (1-3*(L/4)/(8*n))^n := by
  have hx : 0 < 1-3*(L/4)/(8*n) :=
    sub_pos.mpr ((div_lt_one (by positivity : (0:ℝ) < 8*n)).mpr (by linarith))
  rw [decay,decayBase,max_eq_left hx.le]
  exact ⟨pow_pos hx _,pow_le_one₀ hx.le (sub_le_self _ (by positivity)),rfl⟩

theorem decay_support (hn : 0 < n) (x : ℝ) :
    ∃ s : ℝ, ∀ y, decay n x + s*(y-x) ≤ decay n y := by
  by_cases hx : 1 - 3*x/(8*n) ≤ 0
  · refine ⟨0,fun y => ?_⟩
    rw [decay,decayBase,max_eq_right hx,zero_pow hn.ne',zero_mul,zero_add]
    exact pow_nonneg (le_max_right _ _) _
  let a := (n:ℝ) * decayBase n x ^ (n-1)
  refine ⟨-a * (3/(8*n)), fun y => ?_⟩
  have hx0 : 0 ≤ decayBase n x := le_max_right _ _
  have hy0 : 0 ≤ decayBase n y := le_max_right _ _
  apply le_trans _ (power_tangent n hx0 hy0)
  apply add_le_add le_rfl
  have he : decayBase n x = 1-3*x/(8*n) := max_eq_left (le_of_not_ge hx)
  have ha : 0 ≤ a := mul_nonneg (Nat.cast_nonneg _) (pow_nonneg hx0 _)
  have hl : -(3/(8*n))*(y-x) ≤ decayBase n y - decayBase n x := by
    rw [he]
    apply le_trans (b := (1-3*y/(8*n)) - (1-3*x/(8*n))) (le_of_eq (by ring))
    exact sub_le_sub_right (le_max_left _ _) _
  exact le_trans (le_of_eq (by ring)) (mul_le_mul_of_nonneg_left hl ha)

theorem decay_middle (hn : 0 < n) (hl : L/4 ≤ z) (hr : z ≤ 3*L/4) :
    decay n z + decay n (L-z) ≤ decay n (L/4) + decay n (3*L/4) := by
  obtain ⟨s,h⟩ := decay_support hn z
  obtain ⟨t,h'⟩ := decay_support hn (L-z)
  rcases le_total s t with hst | hst
  · linarith only [h (L/4),h' (3*L/4),
      mul_nonneg (sub_nonneg.mpr hst) (sub_nonneg.mpr hl)]
  linarith only [h (3*L/4),h' (L/4),mul_nonneg (sub_nonneg.mpr hst) (sub_nonneg.mpr hr)]

theorem CaseList.target_le (b : CaseList n) : (b.target:ℝ) ≤ n := by
  unfold target
  have hh := count_le b.need
  exact_mod_cast (show (count b.need:ℤ) - count b.free ≤ n by omega)

theorem SlackBet.gap_lt (b : SlackBet n) {r : ℤ} (hr : (r:ℝ)/S < n) :
    (units (b.gap r):ℝ) < 4*n := by
  have he : (units (b.gap r):ℝ) =
      2*((r:ℝ)/S)+(b.lists true).target+(b.lists false).target := by
    unfold gap Arci.gap
    push_cast
    field_simp [S_real.ne']
    ring
  linarith only [hr,he,(b.lists true).target_le,(b.lists false).target_le]

theorem allowance_iff (hn : 0 < n) (hk : 0 < k) (hu : (units k:ℝ) < 4*n) (v : ℕ) :
    v ≤ allowance n k ↔ (2:ℝ)^v * decay n ((units k:ℝ)/4) ≤ 1 := by
  let q := 1 / decayQ n (units k / 4)
  have he : (q:ℝ) = 1 / decay n ((units k:ℝ)/4) := by
    unfold q
    rw [Rat.cast_div,Rat.cast_one,cast_decay,Rat.cast_div,Rat.cast_ofNat]
  obtain ⟨hpos,hlo,_⟩ := decay_at_quarter hn (units_pos hk) hu
  have hq : (1:ℝ) ≤ q := by rw [he,le_div_iff₀ hpos,one_mul]; exact hlo
  have hq' : (0:ℝ) ≤ q := zero_le_one.trans hq
  have hd : 1 ≤ down q := (down_spec hq' 1).mpr (by simpa using hq)
  change v ≤ (down q).log2 ↔ _
  rw [Nat.le_log2 (Nat.ne_of_gt hd),down_spec hq',Nat.cast_pow,Nat.cast_ofNat,he,
    le_div_iff₀ hpos]

theorem allowance_largest (hn : 0 < n) (hk : 0 < k) (hu : (units k:ℝ) < 4*n) (v : ℕ) :
    v ≤ allowance n k ↔ (2:ℝ)^v * (1 - 3*(k:ℝ)/(32*n*S))^n ≤ 1 := by
  rw [allowance_iff hn hk hu, (decay_at_quarter hn (units_pos hk) hu).2.2, cast_units]
  have he : (3:ℝ) * ((k:ℝ)/S/4) / (8*n) = 3*(k:ℝ)/(32*n*S) := by
    field_simp [S_real.ne']
    ring
  rw [he]

end
end Arci
