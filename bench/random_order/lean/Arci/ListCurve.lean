import Arci.Chord

set_option autoImplicit false
namespace Arci
noncomputable section

theorem phi_tail (a b : ℕ) {L : ℝ} (hL : 0 < L) (hb : (b : ℝ) ≤ L) (hn : 0 < a + b) :
    phi a b L =
      (max 0 (((a : ℝ) + 2 * b - L) / ((a : ℝ) + b))) ^ (a + b) / 2 ^ b := by
  have hn' : (0 : ℝ) < a + (b : ℝ) := by exact_mod_cast hn
  unfold phi
  split
  · next h =>
    rw [max_eq_left (div_nonpos_of_nonpos_of_nonneg (by linarith) hn'.le),
      zero_pow hn.ne', zero_div]
  · next h =>
    rw [max_eq_right (div_nonneg (by linarith) hn'.le)]
    split
    · next h' =>
      have he : L = (b : ℝ) := le_antisymm h' hb
      rw [he] at hL ⊢
      rw [show (a : ℝ) + 2 * b - b = a + (b : ℝ) by ring, div_self hn'.ne',
        one_pow, show 1 - (b : ℝ) / (2 * b) = 1 / 2 by field_simp; ring, div_pow, one_pow]
    · rfl

/-- A supporting line to the second power, valid even past its zero. -/
theorem phi_tail_line (a b : ℕ) {L z u : ℝ} (hL : 0 < L) (hb : (b : ℝ) ≤ L)
    (hn : 0 < a + b) (hu : 0 ≤ u) (hu' : ((a : ℝ) + b) * u = (a : ℝ) + 2 * b - z) :
    u ^ (a + b) / 2 ^ b - u ^ (a + b - 1) / 2 ^ b * (L - z) ≤ phi a b L := by
  let y := max 0 (((a : ℝ) + 2 * b - L) / ((a : ℝ) + b))
  have hn' : (0 : ℝ) < a + (b : ℝ) := by exact_mod_cast hn
  have hy : (a : ℝ) + 2 * b - L ≤ y * (a + (b : ℝ)) := (div_le_iff₀ hn').mp (le_max_right _ _)
  have hs : z - L ≤ ((a + b : ℕ) : ℝ) * (y - u) := by push_cast; linarith
  have ht := power_tangent (a + b) hu (le_max_left 0 (((a : ℝ) + 2 * b - L) / (a + (b : ℝ))))
  have hm := mul_le_mul_of_nonneg_left hs (pow_nonneg hu (a + b - 1))
  rw [phi_tail a b hL hb hn]
  rw [div_mul_eq_mul_div, ← sub_div]
  apply div_le_div_of_nonneg_right _ (by positivity)
  change _ ≤ y ^ (a + b)
  change _ ≤ y ^ (a + b) at ht
  linarith only [ht, hm]

theorem tail_below_chord {a b x : ℕ} {z L : ℝ} (hL : 0 < L)
    (hz : (b : ℝ) < z) (hc : z ≤ (a : ℝ) + 2 * b) (hzL : z ≤ L)
    (hx : phi a b L ≤ (x : ℝ) / P) :
    (((a : ℝ) + 2 * b - z) / ((a : ℝ) + b)) ^ (a + b) / 2 ^ b ≤ chord L x z := by
  let u := ((a : ℝ) + 2 * b - z) / ((a : ℝ) + b)
  have hn' : (0 : ℝ) < a + (b : ℝ) := by linarith
  have hn : 0 < a + b := by exact_mod_cast hn'
  have hu : 0 ≤ u := div_nonneg (sub_nonneg.mpr hc) hn'.le
  have h1 : u ≤ 1 := (div_le_one hn').mpr (by linarith)
  have he : ((a : ℝ) + b) * u = (a : ℝ) + 2 * b - z := mul_div_cancel₀ _ hn'.ne'
  refine below_chord (s := u ^ (a + b - 1) / 2 ^ b) hL (by linarith) hzL ?_
    ((phi_tail_line a b hL (hz.le.trans hzL) hn hu he).trans hx)
  change u ^ (a + b) / 2 ^ b + _ ≤ 1
  rw [div_mul_eq_mul_div, ← add_div, div_le_one (by positivity)]
  have ht := power_tangent (a + b) hu (by norm_num : (0 : ℝ) ≤ 1)
  rw [one_pow, Nat.cast_add] at ht
  have hm := mul_le_mul_of_nonneg_right (pow_le_one₀ (n := a + b - 1) hu h1)
    (Nat.cast_nonneg b : (0 : ℝ) ≤ b)
  have h2 : 1 + (b : ℝ) ≤ 2 ^ b := by
    simpa [one_add_one_eq_two] using one_add_mul_le_pow (by norm_num : (-2 : ℝ) ≤ 1) b
  rw [show z = ((a : ℝ) + b) * (1 - u) + b by linarith only [he]]
  linarith only [ht, hm, h2]

private theorem low_line {b : ℕ} {z y : ℝ} (hb : (0 : ℝ) < b)
    (hz : z ≤ b) (hy : y ≤ b) :
    (1 - z / (2 * b)) ^ b - (1 - z / (2 * b)) ^ (b - 1) / 2 * (y - z) ≤
      (1 - y / (2 * b)) ^ b := by
  have hn (w : ℝ) (hw : w ≤ b) : 0 ≤ 1 - w / (2 * (b : ℝ)) := by
    rw [sub_nonneg, div_le_one (by positivity)]
    linarith
  have h := power_tangent b (hn z hz) (hn y hy)
  have he : (b : ℝ) * ((1 - y / (2 * b)) - (1 - z / (2 * b))) = -(y - z) / 2 := by
    field_simp
    ring
  rw [mul_right_comm, he] at h
  linarith only [h]

theorem low_below_chord {a b x : ℕ} {z L : ℝ} (hL : 0 < L)
    (hz : 0 < z) (hb : z ≤ b) (hzL : z ≤ L)
    (hx : phi a b L ≤ (x : ℝ) / P) :
    (1 - z / (2 * b)) ^ b ≤ chord L x z := by
  have hb' : (0 : ℝ) < b := hz.trans_le hb
  let u := 1 - z / (2 * (b : ℝ))
  refine below_chord (s := u ^ (b - 1) / 2) hL hz.le hzL ?_ (le_trans ?_ hx)
  · have h := low_line hb' hb hb'.le
    simpa [u] using h
  by_cases h : L ≤ (b : ℝ)
  · rw [phi, if_neg (show ¬(a : ℝ) + 2 * b ≤ L by linarith), if_pos h]
    exact low_line hb' hb h
  have hn : 0 < a + b := by
    have : (0 : ℝ) < a + (b : ℝ) := by linarith
    exact_mod_cast this
  have tail := phi_tail_line a b hL (le_of_not_ge h) hn (zero_le_one : (0 : ℝ) ≤ 1)
    (z := b) (by ring)
  have half : 1 - (b : ℝ) / (2 * b) = 1 / 2 := by field_simp; ring
  have edge := low_line hb' hb (le_refl (b : ℝ))
  rw [half, div_pow, one_pow] at edge
  have hhalf : (1 : ℝ) / 2 ≤ u := by
    rw [← half]
    exact sub_le_sub_left (div_le_div_of_nonneg_right hb (by positivity)) _
  have hs : (1 : ℝ) / 2 ^ b ≤ u ^ (b - 1) / 2 := by
    have hp : 0 < b := by exact_mod_cast hb'
    calc
      _ = ((1 : ℝ) / 2) ^ (b - 1) / 2 := by
        rw [div_pow, one_pow, div_div]
        rw [← pow_succ, Nat.sub_add_cancel hp]
      _ ≤ _ := div_le_div_of_nonneg_right (pow_le_pow_left₀ (by norm_num) hhalf _) (by norm_num)
  simp only [one_pow] at tail
  have hm := mul_le_mul_of_nonneg_right hs (sub_nonneg.mpr (le_of_not_ge h))
  change u ^ b - u ^ (b - 1) / 2 * (b - z) ≤ _ at edge
  change u ^ b - _ ≤ _
  linarith only [hm, edge, tail]

end
end Arci
