import Arci.Curve

/-!
Log-concavity in the negative half of h. All ratios are compared by
cross multiplication. The argument also works when the row reaches zero.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

theorem cell_pos (a x : ℕ) : 0 < cell a (x+1) :=
  (cell_nonneg a x).trans_lt (sub_pos.mp (delta_bounds a x).1)

private theorem cell_cross_step (a : ℕ)
    (h : ∀ x y, x ≤ y → cell a x * cell a (y+1) ≤ cell a (x+1) * cell a y)
    (x y : ℕ) (hxy : x ≤ y) :
    cell (a+1) x * cell a (y+1) ≤ cell a (x+1) * cell (a+1) y := by
  induction x generalizing y with
  | zero => simp [mul_nonneg (cell_nonneg _ _) (cell_nonneg _ _)]
  | succ x ih =>
    cases y with
    | zero => omega
    | succ y =>
      have hh := h (x+1) (y+1) hxy
      have key : cell (a+1) x * cell a (y+1+1) ≤ cell a (x+1+1) * cell (a+1) y := by
        apply le_of_mul_le_mul_left _ (cell_pos a x)
        linarith only [mul_le_mul_of_nonneg_left hh (cell_nonneg (a+1) x),
          mul_le_mul_of_nonneg_left (ih y (by omega)) (cell_nonneg a (x+1+1))]
      linarith only [hh, key, congrArg (· * cell a (y+1+1)) (cell_rec a x),
        congrArg (· * cell a (x+1+1)) (cell_rec a y)]

theorem cell_ratio (a x y : ℕ) (hxy : x ≤ y) :
    cell a x * cell a (y+1) ≤ cell a (x+1) * cell a y := by
  induction a generalizing x y with
  | zero =>
    simp only [cell_left,Nat.cast_add,Nat.cast_one]
    linarith only [show (x:ℝ) ≤ y by exact_mod_cast hxy]
  | succ a ih =>
    have h := cell_cross_step a ih x y hxy
    linarith only [h, congrArg (· * cell (a+1) y) (cell_rec a x),
      congrArg (· * cell (a+1) x) (cell_rec a y)]

theorem cell_ratio_gap (a x y k : ℕ) (h : x ≤ y) :
    cell a x * cell a (y+k) ≤ cell a (x+k) * cell a y := by
  induction k generalizing x y with
  | zero => simp
  | succ k ih =>
    have hh := ih (x+1) (y+1) (by omega)
    rw [show x+1+k=x+(k+1) by omega, show y+1+k=y+(k+1) by omega] at hh
    apply le_of_mul_le_mul_left _ (cell_pos a x)
    linarith only [mul_le_mul_of_nonneg_left hh (cell_nonneg a x),
      mul_le_mul_of_nonneg_left (cell_ratio a x y h) (cell_nonneg a (x+(k+1)))]

def Cross (f g : ℕ → ℝ) : Prop :=
  ∀ i j k, i ≤ j → f i * g (j+k) ≤ f (i+k) * g j

theorem losses_cross (a b : ℕ) : Cross (losses a b) (losses a b) := by
  intro i j k hij
  rcases le_total b (j+k) with h | h
  · rw [losses_tail a h, mul_zero]
    exact mul_nonneg (losses_nonneg _ _ _) (losses_nonneg _ _ _)
  have hh := cell_ratio_gap a (b-(j+k)) (b-(i+k)) k (by omega)
  rw [show b-(j+k)+k=b-j by omega, show b-(i+k)+k=b-i by omega] at hh
  unfold losses
  rwa [mul_comm, mul_comm (cell a (b - (i+k)))]

def mixRow (s : ℝ) (f : ℕ → ℝ) (i : ℕ) : ℝ := (1-s)*f i + s*f (i+1)

theorem Cross.mix {f g : ℕ → ℝ} (h : Cross f g) {s t : ℝ} (hs : 0 ≤ s)
    (hst : s ≤ t) (ht : t ≤ 1) : Cross (mixRow s f) (mixRow t g) := by
  intro i j k hij
  have h1 := mul_le_mul_of_nonneg_left (h i j k hij) (mul_nonneg
    (sub_nonneg.mpr (hst.trans ht)) (sub_nonneg.mpr ht))
  have h2 := mul_le_mul_of_nonneg_left (h (i+1) (j+1) k (by omega)) (mul_nonneg hs (hs.trans hst))
  have h3 := h i (j+1) k (by omega)
  rw [show i+1+k=i+k+1 by omega, show j+1+k=j+k+1 by omega] at h2
  rw [show j+1+k=j+k+1 by omega] at h3
  unfold mixRow
  rcases hij.eq_or_lt with he | hl
  · subst j
    cases k with
    | zero => simp
    | succ k =>
      have h4 := h i i (k+1+1) le_rfl
      rw [← Nat.add_assoc] at h4
      have h5 := h (i+1) (i+1) k le_rfl
      rw [show i+1+k=i+(k+1) by omega] at h5
      linarith only [h1, h2, mul_le_mul_of_nonneg_left h3 (sub_nonneg.mpr hst),
        mul_le_mul_of_nonneg_left h4 (mul_nonneg hs (sub_nonneg.mpr ht)),
        mul_le_mul_of_nonneg_left h5 (mul_nonneg hs (sub_nonneg.mpr ht))]
  · have h4 := h (i+1) j k hl
    rw [show i+1+k=i+k+1 by omega] at h4
    linarith only [h1, h2, mul_le_mul_of_nonneg_left h3
      (mul_nonneg (sub_nonneg.mpr (hst.trans ht)) (hs.trans hst)),
      mul_le_mul_of_nonneg_left h4 (mul_nonneg hs (sub_nonneg.mpr ht))]

def roll (n : ℕ) (t : ℝ) (f : ℕ → ℝ) (i : ℕ) : ℝ := bin n t (fun j => f (i+j))

theorem roll_step (n : ℕ) (t : ℝ) (f : ℕ → ℝ) :
    roll (n+1) t f = mixRow t (roll n t f) := by
  ext i
  simp only [roll,bin,mixRow]
  rw [show nextRow (fun j => f (i+j)) = fun j => f (i+1+j) by
    ext j; rw [nextRow, show i+(j+1)=i+1+j by omega]]

theorem roll_cross (n a b : ℕ) {s t : ℝ} (hs : 0 ≤ s) (hst : s ≤ t) (ht : t ≤ 1) :
    Cross (roll n s (losses a b)) (roll n t (losses a b)) := by
  induction n with
  | zero => simpa [roll,bin] using losses_cross a b
  | succ n ih => rw [roll_step,roll_step]; exact ih.mix hs hst ht

theorem bin_cross (n a b : ℕ) {s t : ℝ} (hs : 0 ≤ s) (hst : s ≤ t) (ht : t ≤ 1) :
    bin n s (losses a b) * bin n t (nextRow (losses a b)) ≤
      bin n s (nextRow (losses a b)) * bin n t (losses a b) := by
  have h := roll_cross n a b hs hst ht 0 0 1 le_rfl
  have he : (fun j => losses a b (1+j)) = nextRow (losses a b) := by
    ext j; rw [nextRow, Nat.add_comm]
  simpa only [roll,zero_add,he] using h


theorem bin_drop (n a b : ℕ) (t : ℝ) :
    bin n t (dropAt a b) = bin n t (losses a b) - bin n t (nextRow (losses a b)) :=
  bin_sub n t (losses a b) (nextRow (losses a b))

theorem bin_ratio (n a b : ℕ) {s t : ℝ} (hs : 0 ≤ s) (hst : s ≤ t) (ht : t ≤ 1) :
    bin n s (dropAt a b) * bin (n+1) t (losses a b) ≤
      bin n t (dropAt a b) * bin (n+1) s (losses a b) := by
  have h := mul_nonneg (sub_nonneg.mpr hst) (mul_nonneg
    (bin_nonneg (n := n) hs (hst.trans ht) (drop_nonneg a b))
    (bin_nonneg (n := n) (hs.trans hst) ht (drop_nonneg a b)))
  rw [bin_drop, bin_drop] at h
  rw [bin_drop, bin_drop, bin, bin]
  linarith only [h, bin_cross n a b hs hst ht]

variable {n b : ℕ} {x y : ℝ}

theorem neg_formula (a b : ℕ) (hx : -(n:ℝ) ≤ x) (hx' : x ≤ 0) :
    curve n a b x = bin n (-x/n) (losses a b) ∧
    deriv n a b x = bin (n-1) (-x/n) (dropAt a b) := by
  have hu : -x ≤ n := neg_le.mp hx
  simp only [curve,wing,deriv,decline, if_pos hx', if_pos hu,min_eq_left hu,and_self]

theorem curve_ratio (hn : 0 < n) (a b : ℕ)
    (hx : -(n:ℝ) ≤ x) (hxy : x ≤ y) (hy : y ≤ 0) :
    deriv n a b y * curve n a b x ≤ deriv n a b x * curve n a b y := by
  obtain ⟨hf,hd⟩ := neg_formula a b hx (hxy.trans hy)
  obtain ⟨hg,he⟩ := neg_formula a b (hx.trans hxy) hy
  rw [hf,hd,hg,he]
  have h := bin_ratio (n-1) a b (div_nonneg (neg_nonneg.mpr hy) (Nat.cast_nonneg n))
    (div_le_div_of_nonneg_right (neg_le_neg hxy) (Nat.cast_nonneg _))
    (prob_scale hn (neg_nonneg.mpr (hxy.trans hy)) (neg_le.mp hx)).2
  rwa [Nat.sub_add_cancel hn] at h

theorem curve_strict (hn : 0 < n) (a : ℕ) (hb : 0 < b)
    (hx : -(n:ℝ) < x) (hx' : x ≤ 0) : 0 < curve n a b x := by
  rw [(neg_formula a b hx.le hx').1]
  exact bin_pos (div_nonneg (neg_nonneg.mpr hx') (Nat.cast_nonneg _))
    ((div_lt_one (by exact_mod_cast hn : (0:ℝ) < n)).mpr (neg_lt.mp hx))
    (losses_nonneg _ _) (losses_strict _ hb)

theorem deriv_strict (hn : 0 < n) (a : ℕ) (hb : 0 < b)
    (hx : -(n:ℝ) < x) (hx' : x ≤ 0) : 0 < deriv n a b x := by
  rw [(neg_formula a b hx.le hx').2]
  exact bin_pos (div_nonneg (neg_nonneg.mpr hx') (Nat.cast_nonneg _))
    ((div_lt_one (by exact_mod_cast hn : (0:ℝ) < n)).mpr (neg_lt.mp hx))
    (drop_nonneg _ _) (by rw [drop_eq _ hb]; exact (delta_bounds _ _).1)

theorem curve_vanish (hn : 0 < n) (a : ℕ) (hbn : b ≤ n)
    (hx : x ≤ -(n:ℝ)) : curve n a b x = 0 := by
  have hh : (0 : ℝ) < n := by exact_mod_cast hn
  rw [curve_neg _ _ _ (by linarith), wing, min_eq_right (by linarith : (n:ℝ) ≤ -x),
    div_self hh.ne', bin_one, losses_tail _ hbn]

end
end Arci
