import Arci.Rows
import Arci.Shape

/-!
The real function h and its supporting slopes. At the clamped endpoints
we use the inner slopes. The two middle slopes agree even when A = 0.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

def wing (n a b : ℕ) (x : ℝ) : ℝ := bin n (min x n / n) (losses a b)
def decline (n a b : ℕ) (x : ℝ) : ℝ :=
  if x ≤ n then bin (n-1) (x/n) (dropAt a b) else 0

def curve (n a b : ℕ) (x : ℝ) : ℝ :=
  if x ≤ 0 then wing n a b (-x) else (b : ℝ) - a + x + wing n b a x
def deriv (n a b : ℕ) (x : ℝ) : ℝ :=
  if x ≤ 0 then decline n a b (-x) else 1 - decline n b a x

theorem cast_h (n a b : ℕ) (x : ℤ) : (h n a b x : ℝ) = curve n a b (x / S) := by
  have hsign : x ≤ 0 ↔ (x : ℝ) / S ≤ 0 := by
    rw [div_le_iff₀ S_real, zero_mul, Int.cast_nonpos]
  have hmin (q : ℚ) : ((if q ≤ n then q else n : ℚ) : ℝ) = min (q : ℝ) n := by
    split
    · next ht => exact (min_eq_left (by exact_mod_cast ht)).symm
    · next ht =>
      push_cast
      exact (min_eq_right (by exact_mod_cast (not_le.mp ht).le)).symm
  simp only [h, curve, wing, ← hsign]
  split <;> simp only [Rat.cast_add, Rat.cast_sub, Rat.cast_natCast, cast_units,
    cast_binQ, Rat.cast_div, hmin, Rat.cast_neg, cast_negRow]

theorem cast_slope (n a b k : ℕ) :
    (slope n a b k : ℝ) = bin (n-1) ((k : ℝ) / S / n) (dropAt a b) := by
  rw [slope, cast_binQ, Rat.cast_div, Rat.cast_natCast, Rat.cast_natCast, Nat.cast_mul, div_div,
    mul_comm (S:ℝ)]
  simp only [Rat.cast_sub, cast_negRow]
  rfl

variable {n a b : ℕ} {x y : ℝ}

theorem prob_scale (hn : 0 < n) (hx : 0 ≤ x) (hx' : x ≤ n) :
    0 ≤ x / n ∧ x / n ≤ 1 :=
  ⟨div_nonneg hx (Nat.cast_nonneg _), (div_le_one (by exact_mod_cast hn : (0 : ℝ) < n)).mpr hx'⟩

theorem wing_nonneg (hn : 0 < n) (a b : ℕ) (hx : 0 ≤ x) : 0 ≤ wing n a b x := by
  obtain ⟨h₁,h₂⟩ := prob_scale hn (le_min hx (Nat.cast_nonneg _)) (min_le_right _ _)
  exact bin_nonneg h₁ h₂ (losses_nonneg _ _)

theorem decline_bounds (hn : 0 < n) (a b : ℕ) (hx : 0 ≤ x) :
    0 ≤ decline n a b x ∧ decline n a b x ≤ 1 := by
  unfold decline
  split
  · next hx' =>
    obtain ⟨ht, hu⟩ := prob_scale hn hx hx'
    exact ⟨bin_nonneg ht hu (drop_nonneg _ _),
      (bin_mono ht hu (g := fun _ => 1) fun _ _ => drop_le _ _ _).trans_eq (bin_const _ _ _)⟩
  exact ⟨le_rfl, zero_le_one⟩

theorem wing_support_inner (hn : 0 < n) (a b : ℕ) (hx : 0 ≤ x) (hx' : x ≤ n)
    (hy : 0 ≤ y) (hy' : y ≤ n) :
    wing n a b x - decline n a b x * (y-x) ≤ wing n a b y := by
  obtain ⟨ht, ht'⟩ := prob_scale hn hx hx'
  obtain ⟨hu, hu'⟩ := prob_scale hn hy hy'
  have h := bin_support n ht ht' hu hu' (losses_convex a b)
  have hm : (n : ℝ) * (y / n - x / n) = y - x := by
    have hn' : (0 : ℝ) < n := by exact_mod_cast hn
    field_simp
  rw [hm, show diffRow (losses a b) = fun j => (-1) * dropAt a b j by
    ext j; simp [diffRow, dropAt], bin_mul] at h
  simp only [wing, min_eq_left hx', min_eq_left hy', decline, if_pos hx']
  linarith only [h]

theorem wing_support (hn : 0 < n) (a b : ℕ) (hx : 0 ≤ x) (hy : 0 ≤ y) :
    wing n a b x - decline n a b x * (y-x) ≤ wing n a b y := by
  have h := wing_support_inner hn a b (le_min hx (Nat.cast_nonneg _)) (min_le_right _ _)
    (le_min hy (Nat.cast_nonneg _)) (min_le_right _ _)
  have he (z : ℝ) : wing n a b (min z n) = wing n a b z := by simp [wing]
  rw [he, he] at h
  by_cases hxn : x ≤ n
  · rw [min_eq_left hxn] at h
    linarith only [h, mul_le_mul_of_nonneg_left (min_le_left y (n:ℝ))
      (decline_bounds hn a b hx).1]
  rw [min_eq_right (le_of_not_ge hxn)] at h
  rw [decline, if_neg hxn]
  linarith only [h, mul_le_mul_of_nonneg_left (min_le_right y (n:ℝ))
    (decline_bounds hn a b (Nat.cast_nonneg n)).1]

@[simp] theorem wing_zero (n a b : ℕ) : wing n a b 0 = cell a b := by
  simp [wing, min_eq_left (Nat.cast_nonneg n : (0 : ℝ) ≤ n), losses]

@[simp] theorem decline_zero (n a b : ℕ) : decline n a b 0 = dropAt a b 0 := by
  simp [decline, Nat.cast_nonneg]

@[simp] theorem curve_zero (n a b : ℕ) : curve n a b 0 = cell a b := by simp [curve]

@[simp] theorem deriv_zero (n a b : ℕ) : deriv n a b 0 = dropAt a b 0 := by simp [deriv]

theorem curve_neg (n a b : ℕ) (hx : x ≤ 0) : curve n a b x = wing n a b (-x) :=
  if_pos hx

theorem curve_pos (n a b : ℕ) (hx : 0 ≤ x) :
    curve n a b x = (b : ℝ) - a + x + wing n b a x := by
  rcases hx.eq_or_lt with h | h
  · subst x
    rw [curve_zero, wing_zero]
    linarith only [cell_symm a b]
  exact if_neg (not_le.mpr h)

theorem deriv_pos (n a : ℕ) (hb : 0 < b) (hx : 0 ≤ x) :
    deriv n a b x = 1 - decline n b a x := by
  rcases hx.eq_or_lt with h | h
  · subst x
    rw [deriv_zero, decline_zero]
    linarith only [drop_join a hb]
  exact if_neg (not_le.mpr h)

theorem deriv_bounds (hn : 0 < n) (a b : ℕ) (x : ℝ) :
    0 ≤ deriv n a b x ∧ deriv n a b x ≤ 1 := by
  rw [deriv]
  split
  · next hx => exact decline_bounds hn a b (neg_nonneg.mpr hx)
  · next hx =>
    obtain ⟨hl,hu⟩ := decline_bounds hn b a (le_of_not_ge hx)
    constructor <;> linarith

theorem curve_touch (hn : 0 < n) (a : ℕ) (hb : 0 < b) (x : ℝ) :
    Touch (curve n a b) x (deriv n a b x) := by
  apply join_support
  · intro u hu v hv
    rw [curve_neg _ _ _ hu, curve_neg _ _ _ hv, deriv, if_pos hu]
    linarith only [wing_support hn a b (neg_nonneg.mpr hu) (neg_nonneg.mpr hv)]
  · intro u hu v hv
    rw [curve_pos _ _ _ hu, curve_pos _ _ _ hv, deriv_pos _ _ hb hu]
    linarith only [wing_support hn b a hu hv]

theorem curve_shape (hn : 0 < n) (a : ℕ) (hb : 0 < b) : Shape (curve n a b) where
  nonneg x := by
    rcases le_total x 0 with hx | hx
    · rw [curve_neg _ _ _ hx]
      exact wing_nonneg hn a b (neg_nonneg.mpr hx)
    have h := curve_touch hn a hb 0 x
    rw [curve_zero, sub_zero] at h
    exact (add_nonneg (cell_nonneg a b) (mul_nonneg (deriv_bounds hn a b 0).1 hx)).trans h
  support x := ⟨_, (deriv_bounds hn a b x).1, (deriv_bounds hn a b x).2, curve_touch hn a hb x⟩

theorem curve_wins (hn : 0 < n) (a : ℕ) (hb : 0 < b) (hx : 0 ≤ x) (hx' : x ≤ n) :
    bin n (x/n) (wins a b) = curve n a b x := by
  rw [curve_pos _ _ _ hx, wing, min_eq_left hx', funext (wins_eq a hb)]
  rw [bin_add, bin_add, bin_const, bin_linear, mul_div_cancel₀ _ (by exact_mod_cast hn.ne' : (n:ℝ) ≠ 0)]

end
end Arci
