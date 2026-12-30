import Arci.Envelope

/-! Comparing the two sides of a possible maximum using the slope ratio.
The endpoint at -n is treated by vanishing, without division by zero. -/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n a b d o : ℕ} {x y u t c r : ℝ}

/-- A smaller coefficient still works farther right. -/
theorem rate_right (hn : 0 < n) (hb : 0 < b) (hx : -(n:ℝ) < x) (hxy : x ≤ y)
    (hy : y ≤ 0) (hr : 0 ≤ r) (hc : c ≤ r)
    (h : r * deriv n a b x ≤ o * curve n a b x) :
    c * deriv n a b y ≤ o * curve n a b y := by
  apply (mul_le_mul_of_nonneg_right hc (deriv_bounds hn a b y).1).trans
  apply le_of_mul_le_mul_right _ (curve_strict hn a hb hx (hxy.trans hy))
  linarith only [mul_le_mul_of_nonneg_left (curve_ratio hn a b hx.le hxy hy) hr,
    mul_le_mul_of_nonneg_right h ((curve_shape hn a hb).nonneg y)]

theorem rate_left (hn : 0 < n) (hb : 0 < b) (hx : -(n:ℝ) < x) (hxy : x ≤ y)
    (hy : y ≤ 0) (hr : 0 ≤ r) (h : o * curve n a b y ≤ r * deriv n a b y) :
    o * curve n a b x ≤ r * deriv n a b x := by
  apply le_of_mul_le_mul_right _ (curve_strict hn a hb (hx.trans_le hxy) hy)
  linarith only [mul_le_mul_of_nonneg_left (curve_ratio hn a b hx.le hxy hy) hr,
    mul_le_mul_of_nonneg_right h ((curve_shape hn a hb).nonneg x)]

theorem Omitted.right_rate (v : Omitted n a b d o) (hy : 0 ≤ y) (ht : 0 ≤ t) :
    (room d o-t)*extSlope n a b y ≤ o*extCurve n a b y := by
  have h : 0 ≤ extSlope n a b y := (deriv_bounds v.hn _ _ _).1
  unfold room
  linarith only [mul_nonneg ht h, mul_le_mul_of_nonneg_left (v.ext_right hy) v.os.le]

theorem Omitted.falling (v : Omitted n a b d o) (ht : 0 ≤ t) (htu : t ≤ u)
    (hu : u ≤ room d o) (hx : -(n:ℝ) < y+t)
    (h : (room d o-t)*deriv n a b (y+t) ≤ o*curve n a b (y+t)) :
    bump o (room d o) (extCurve n a b) y u ≤ bump o (room d o) (extCurve n a b) y t := by
  apply bump_down v.ho v.hr hu htu _ (extSlope n a b) (ext_touch v.hn a v.hb)
  intro w hw _
  rcases le_total 0 (y+w) with hw' | hw'
  · exact v.right_rate hw' ht
  rw [extSlope,min_eq_left hw',ext_neg _ _ _ hw']
  exact rate_right v.hn v.hb hx (add_le_add le_rfl hw) hw'
    (sub_nonneg.mpr (htu.trans hu)) le_rfl h

theorem Omitted.rising (v : Omitted n a b d o) (hut : u ≤ t)
    (ht : t ≤ room d o) (hx : y+t ≤ 0)
    (h : y+t ≤ -(n:ℝ) ∨ o*curve n a b (y+t) ≤ (room d o-t)*deriv n a b (y+t)) :
    bump o (room d o) (extCurve n a b) y u ≤ bump o (room d o) (extCurve n a b) y t := by
  by_cases h0 : y+u ≤ -(n:ℝ)
  · have he := curve_vanish v.hn a v.bn h0
    have hi : y+u ≤ 0 := by linarith
    rw [bump,ext_neg _ _ _ hi,he,zero_mul,bump]
    exact mul_nonneg ((ext_shape v.hn a v.hb).nonneg _) (pow_nonneg (remaining_nonneg v.hr ht) _)
  have h' := h.resolve_left (by linarith)
  apply bump_up v.ho v.hr ht hut _ (extSlope n a b) (ext_touch v.hn a v.hb)
  intro w hw hw'
  have hy : y+w ≤ 0 := by linarith
  rw [extSlope,min_eq_left hy,ext_neg _ _ _ hy]
  exact rate_left v.hn v.hb (by linarith) (add_le_add le_rfl hw') hx (sub_nonneg.mpr ht) h'

theorem Omitted.above_cut (v : Omitted n a b d o) (hx : -(n:ℝ) < x)
    (h : d*deriv n a b x ≤ curve n a b x) (hxy : x ≤ y) :
    envelope n a b d o y = curve n a b y := by
  apply le_antisymm _ (v.curve_le y)
  apply envelope_le le_rfl
  intro u hu hu'
  apply le_trans _ (ext_le v.hn a v.hb y)
  rw [← bump_zero o v.hr (extCurve n a b) y]
  apply bump_down v.ho v.hr hu' hu _ (extSlope n a b) (ext_touch v.hn a v.hb)
  intro w hw _
  rcases le_total 0 (y+w) with hw' | hw'
  · exact v.right_rate hw' le_rfl
  rw [extSlope,min_eq_left hw',ext_neg _ _ _ hw',sub_zero]
  exact rate_right v.hn v.hb hx (by linarith) hw' v.hr.le le_rfl
    (by unfold room; linarith only [mul_le_mul_of_nonneg_left h v.os.le])

theorem Omitted.peak (v : Omitted n a b d o) (ht : 0 ≤ t) (ht' : t ≤ room d o)
    (hx : -(n:ℝ) < y+t) (hx' : y+t ≤ 0)
    (h : (room d o-t)*deriv n a b (y+t) = o*curve n a b (y+t)) :
    envelope n a b d o y = bump o (room d o) (extCurve n a b) y t := by
  apply le_antisymm _ (v.bump_le y ht ht')
  have hg (u : ℝ) (hu : 0 ≤ u) (hu' : u ≤ room d o) :
      bump o (room d o) (extCurve n a b) y u ≤ bump o (room d o) (extCurve n a b) y t := by
    rcases le_total u t with hut | hut
    · exact v.rising hut ht' hx' (Or.inr h.ge)
    exact v.falling ht hut hu' hx h.le
  apply envelope_le _ hg
  have hl := hg 0 le_rfl v.hr.le
  rwa [bump_zero _ v.hr,ext_neg _ _ _ (by linarith : y ≤ 0)] at hl

/-- Two adjacent grid sites bracket the maximum. Each endpoint is enough
for one factor, in opposite order for the two bounds. -/
theorem Omitted.interval (v : Omitted n a b d o) (hu : 0 ≤ u) (hut : u ≤ t)
    (ht : t ≤ room d o) (hx : -(n:ℝ) < y+t) (hx' : y+t ≤ 0)
    (hr : (room d o-t)*deriv n a b (y+t) ≤ o*curve n a b (y+t))
    (hl : y+u ≤ -(n:ℝ) ∨ o*curve n a b (y+u) ≤ (room d o-u)*deriv n a b (y+u)) :
    curve n a b (y+u) * remaining (room d o) t ^ o ≤ envelope n a b d o y ∧
    envelope n a b d o y ≤ curve n a b (y+t) * remaining (room d o) u ^ o := by
  have hm := (curve_shape v.hn a v.hb).mono
  have hp (w : ℝ) (hw : u ≤ w) (hw' : w ≤ t) :
      bump o (room d o) (extCurve n a b) y w ≤
        curve n a b (y+t) * remaining (room d o) u ^ o := by
    rw [bump, ext_neg _ _ _ (by linarith : y+w ≤ 0)]
    have hq := remaining_nonneg v.hr (hw'.trans ht)
    exact mul_le_mul (hm (add_le_add le_rfl hw'))
      (pow_le_pow_left₀ hq (remaining_anti v.hr hw) o) (pow_nonneg hq _)
        ((curve_shape v.hn a v.hb).nonneg _)
  constructor
  · apply le_trans _ (v.bump_le y (hu.trans hut) ht)
    rw [bump, ext_neg _ _ _ hx']
    exact mul_le_mul_of_nonneg_right (hm (add_le_add le_rfl hut))
      (pow_nonneg (remaining_nonneg v.hr ht) _)
  have hleft (w : ℝ) (hw : w ≤ u) := (v.rising hw (hut.trans ht) (by linarith) hl).trans
    (hp u le_rfl hut)
  apply envelope_le
  · have h := hleft 0 hu
    rwa [bump_zero _ v.hr, ext_neg _ _ _ (by linarith : y ≤ 0)] at h
  intro w _ hw'
  rcases le_total w u with hw | hw
  · exact hleft w hw
  rcases le_total w t with hw'' | hw''
  · exact hp w hw hw''
  exact (v.falling (hu.trans hut) hw'' hw' hx hr).trans (hp t hut le_rfl)

end
end Arci
