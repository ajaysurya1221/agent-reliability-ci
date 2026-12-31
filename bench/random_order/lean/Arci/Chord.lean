import Arci.Masks

/-!
A forecast is bounded by the straight line joining its two allowed endpoint
prices. This section proves the bound on the powers in the list ceiling
without taking any derivatives.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def rate (L : ℝ) (x : ℕ) : ℝ := (1 - (x : ℝ) / P) / L
def chord (L : ℝ) (x : ℕ) (z : ℝ) : ℝ := 1 - rate L x * z

theorem rate_nonneg {L : ℝ} {x : ℕ} (hL : 0 < L) (hx : x ≤ P) : 0 ≤ rate L x :=
  div_nonneg (sub_nonneg.mpr ((div_le_one P_real).mpr (by exact_mod_cast hx))) hL.le

theorem chord_end {L z : ℝ} {x : ℕ} (hL : 0 < L) (hx : x ≤ P) (hz : z ≤ L) :
    (x : ℝ) / P ≤ chord L x z := by
  have h := mul_le_mul_of_nonneg_left hz (rate_nonneg hL hx)
  have he : rate L x * L = 1 - (x : ℝ) / P := div_mul_cancel₀ _ hL.ne'
  unfold chord
  linarith

theorem below_chord {L z s v : ℝ} {x : ℕ} (hL : 0 < L) (hz : 0 ≤ z) (hzL : z ≤ L)
    (h0 : v + s * z ≤ 1) (h1 : v - s * (L - z) ≤ (x : ℝ) / P) :
    v ≤ chord L x z := by
  have h := add_le_add (mul_le_mul_of_nonneg_right h0 (sub_nonneg.mpr hzL))
    (mul_le_mul_of_nonneg_right h1 hz)
  have he : rate L x * L = 1 - (x : ℝ) / P := div_mul_cancel₀ _ hL.ne'
  apply le_of_mul_le_mul_right _ hL
  unfold chord
  linarith only [h, congrArg (fun t : ℝ => t * z) he]

theorem power_tangent (n : ℕ) {x y : ℝ} (hx : 0 ≤ x) (hy : 0 ≤ y) :
    x ^ n + n * x ^ (n - 1) * (y - x) ≤ y ^ n := by
  induction n with
  | zero => simp
  | succ n ih =>
    cases n with
    | zero => simp
    | succ n =>
      have h := mul_le_mul_of_nonneg_left ih hy
      have h' := mul_nonneg (mul_nonneg (Nat.cast_nonneg (n + 1) : (0 : ℝ) ≤ ↑(n + 1))
        (pow_nonneg hx n)) (sq_nonneg (y - x))
      simp only [Nat.succ_sub_one, pow_succ, Nat.cast_succ] at h h' ⊢
      linarith only [h, h']

def phi (a b : ℕ) (z : ℝ) : ℝ :=
  if (a : ℝ) + 2 * b ≤ z then 0
  else if z ≤ b then (1 - z / (2 * b)) ^ b
  else (((a : ℝ) + 2 * b - z) / ((a : ℝ) + b)) ^ (a + b) / 2 ^ b

theorem cast_listCurve (a b : ℕ) (z : ℚ) : (listCurve a b z : ℝ) = phi a b z := by
  unfold listCurve phi
  split_ifs <;> push_cast <;> first | rfl | norm_cast at *

theorem phi_le_one (a b : ℕ) {z : ℝ} (hz : 0 ≤ z) : phi a b z ≤ 1 := by
  unfold phi
  split
  · exact zero_le_one
  · next hc =>
    split
    · next hb =>
      by_cases h : b = 0
      · simp [h]
      have h0 : 0 < (b : ℝ) := by exact_mod_cast Nat.pos_of_ne_zero h
      apply pow_le_one₀ _ (sub_le_self _ (div_nonneg hz (by positivity)))
      rw [sub_nonneg, div_le_one (by positivity)]
      linarith
    · next hb =>
      have hpos : (0 : ℝ) < a + (b : ℝ) := by linarith
      apply (div_le_one (by positivity)).mpr
      apply le_trans _ (one_le_pow₀ (by norm_num))
      exact pow_le_one₀ (div_nonneg (by linarith) hpos.le)
        ((div_le_one hpos).mpr (by linarith))

end
end Arci
