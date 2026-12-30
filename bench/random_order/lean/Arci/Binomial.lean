import Arci.Draw
import Arci.Bounds
import Mathlib.Data.Nat.Choose.Basic

/-!
A binomial average as repeated two-point averaging. We connect the recursion
to the executable formula once, then use it even at t = 0 and t = 1.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

def nextRow (f : ℕ → ℝ) (j : ℕ) : ℝ := f (j + 1)
def diffRow (f : ℕ → ℝ) (j : ℕ) : ℝ := f (j + 1) - f j

def bin : ℕ → ℝ → (ℕ → ℝ) → ℝ
  | 0, _, f => f 0
  | n + 1, t, f => (1 - t) * bin n t f + t * bin n t (nextRow f)

theorem comb_eq (n k : ℕ) : comb n k = n.choose k := by
  induction k with
  | zero => simp [comb]
  | succ k ih => rw [comb, ih, ← Nat.choose_succ_right_eq, Nat.mul_div_cancel _ (by omega)]

theorem bin_sum (n : ℕ) (t : ℝ) (f : ℕ → ℝ) :
    bin n t f = ∑ j ∈ range (n + 1),
      (n.choose j : ℝ) * t ^ j * (1 - t) ^ (n - j) * f j := by
  induction n generalizing f with
  | zero => simp [bin]
  | succ n ih =>
    let g := fun j => (n.choose j : ℝ) * t ^ j * (1 - t) ^ (n - j) * f j
    have h : ∑ j ∈ range (n + 1), g j =
        (∑ j ∈ range (n + 1), g (j + 1)) + g 0 := by
      rw [sum_range_succ' g, sum_range_succ (fun j => g (j + 1))]
      simp [g, Nat.choose_eq_zero_of_lt (show n < n + 1 by omega)]
    rw [bin, ih f, ih (nextRow f), h, sum_range_succ' _ (n + 1), mul_add,
        add_right_comm, mul_sum, mul_sum, ← sum_add_distrib]
    congr 1
    · apply sum_congr rfl
      intro j hj
      have hj' := mem_range.mp hj
      simp only [g, nextRow, Nat.choose_succ_succ', Nat.cast_add, Nat.add_sub_add_right]
      by_cases he : j = n
      · subst j
        simp [Nat.choose_eq_zero_of_lt (show n < n + 1 by omega), pow_succ]
        ring
      · rw [show n - j = n - (j + 1) + 1 by omega, pow_succ, pow_succ]
        ring
    · simp [g, pow_succ]
      ring

theorem cast_binQ (n : ℕ) (f : ℕ → ℚ) (t : ℚ) :
    (binQ n f t : ℝ) = bin n (t : ℝ) (fun j => f j) := by
  unfold binQ
  simp only [← List.sum_eq_foldr, List.map_ofFn, Function.comp_apply, Fin.sum_ofFn,
    Rat.cast_div, Rat.cast_natCast,
    Int.cast_pow, Int.cast_sub, Int.cast_natCast, Nat.cast_pow, comb_eq]
  rw [show ∀ (g : Fin (n+1) → ℚ), ((∑ i, g i : ℚ) : ℝ) = ∑ i, (g i : ℝ) from
    fun g => map_sum (Rat.castHom ℝ) g univ]
  push_cast
  rw [bin_sum, ← Fin.sum_univ_eq_sum_range, sum_div]
  apply sum_congr rfl
  intro j _
  have h := j.isLt
  have hd : (0 : ℝ) < t.den := by exact_mod_cast t.den_pos
  have he : (1 : ℝ) - t = ((t.den : ℝ) - t.num) / t.den := by
    rw [Rat.cast_def t, sub_div, div_self hd.ne']
  rw [he, Rat.cast_def t, div_pow, div_pow]
  rw [show (t.den : ℝ) ^ n = (t.den : ℝ) ^ j.val * (t.den : ℝ) ^ (n - j.val) by
    rw [← pow_add, Nat.add_sub_of_le (by omega : j.val ≤ n)]]
  ring


theorem bin_mono {n : ℕ} {t : ℝ} (ht : 0 ≤ t) (hu : t ≤ 1) {f g : ℕ → ℝ}
    (h : ∀ j, j ≤ n → f j ≤ g j) : bin n t f ≤ bin n t g := by
  induction n generalizing f g with
  | zero => exact h 0 le_rfl
  | succ n ih =>
    rw [bin, bin]
    exact add_le_add (mul_le_mul_of_nonneg_left (ih fun j hj => h j (by omega)) (by linarith))
      (mul_le_mul_of_nonneg_left (ih fun j hj => h (j+1) (by omega)) ht)

theorem bin_eq {n : ℕ} (t : ℝ) {f g : ℕ → ℝ}
    (h : ∀ j, j ≤ n → f j = g j) : bin n t f = bin n t g := by
  rw [bin_sum, bin_sum]
  exact sum_congr rfl fun j hj => by rw [h j (Nat.le_of_lt_succ (mem_range.mp hj))]

@[simp] theorem bin_const (n : ℕ) (t a : ℝ) : bin n t (fun _ => a) = a := by
  induction n with
  | zero => rfl
  | succ n ih => rw [bin, show nextRow (fun _ => a) = fun _ : ℕ => a by rfl, ih]; ring

theorem bin_nonneg {n : ℕ} {t : ℝ} (ht : 0 ≤ t) (hu : t ≤ 1) {f : ℕ → ℝ}
    (h : ∀ j, 0 ≤ f j) : 0 ≤ bin n t f :=
  (bin_const n t 0).symm.trans_le (bin_mono ht hu fun j _ => h j)

theorem bin_pos {n : ℕ} {t : ℝ} (ht : 0 ≤ t) (hu : t < 1) {f : ℕ → ℝ}
    (h : ∀ j, 0 ≤ f j) (h0 : 0 < f 0) : 0 < bin n t f := by
  induction n with
  | zero => exact h0
  | succ n ih =>
    rw [bin]
    exact add_pos_of_pos_of_nonneg (mul_pos (by linarith) ih)
      (mul_nonneg ht (bin_nonneg ht hu.le (fun j => h (j+1))))

@[simp] theorem bin_zero (n : ℕ) (f : ℕ → ℝ) : bin n 0 f = f 0 := by
  induction n <;> simp_all [bin]

@[simp] theorem bin_one (n : ℕ) (f : ℕ → ℝ) : bin n 1 f = f n := by
  induction n generalizing f with
  | zero => rfl
  | succ n ih => simp only [bin, sub_self, zero_mul, one_mul, zero_add, ih, nextRow]

theorem bin_add (n : ℕ) (t : ℝ) (f g : ℕ → ℝ) :
    bin n t (fun j => f j + g j) = bin n t f + bin n t g := by
  simp only [bin_sum, mul_add, sum_add_distrib]

theorem bin_sub (n : ℕ) (t : ℝ) (f g : ℕ → ℝ) :
    bin n t (fun j => f j - g j) = bin n t f - bin n t g := by
  simp only [bin_sum, mul_sub, sum_sub_distrib]

theorem bin_mul (n : ℕ) (t a : ℝ) (f : ℕ → ℝ) :
    bin n t (fun j => a * f j) = a * bin n t f := by
  rw [bin_sum, bin_sum, mul_sum]
  exact sum_congr rfl fun _ _ => by ring

theorem bin_linear (n : ℕ) (t : ℝ) : bin n t (fun j => (j : ℝ)) = n * t := by
  induction n with
  | zero => simp [bin]
  | succ n ih =>
    rw [bin, show nextRow (fun j => (j : ℝ)) = fun j : ℕ => (j : ℝ) + 1 by ext; simp [nextRow],
      bin_add, bin_const, ih]
    push_cast
    ring

theorem bin_diff (n : ℕ) (t : ℝ) (f : ℕ → ℝ) :
    bin n t (diffRow f) = bin n t (nextRow f) - bin n t f :=
  bin_sub n t (nextRow f) f

def RowConvex (f : ℕ → ℝ) : Prop := ∀ j, 0 ≤ diffRow (diffRow f) j

theorem RowConvex.next {f : ℕ → ℝ} (h : RowConvex f) : RowConvex (nextRow f) :=
  fun j => h (j+1)

/-- The support inequality for a Bernstein polynomial, valid from either side.
The extra second difference in the inductive step has a square coefficient. -/
theorem bin_support (n : ℕ) {t u : ℝ} (ht : 0 ≤ t) (ht' : t ≤ 1)
    (hu : 0 ≤ u) (hu' : u ≤ 1) {f : ℕ → ℝ} (hf : RowConvex f) :
    bin n t f + (n : ℝ) * (u - t) * bin (n-1) t (diffRow f) ≤ bin n u f := by
  induction n generalizing f with
  | zero => simp [bin]
  | succ n ih =>
    have h₁ := mul_le_mul_of_nonneg_left (ih hf) (sub_nonneg.mpr hu')
    have h₂ := mul_le_mul_of_nonneg_left (ih hf.next) hu
    rw [bin, bin, Nat.add_sub_cancel, Nat.cast_succ]
    have h₃ : (n : ℝ) * (u-t) ^ 2 * bin (n-1) t (diffRow (diffRow f)) ≥ 0 :=
      mul_nonneg (mul_nonneg (Nat.cast_nonneg _) (sq_nonneg _)) (bin_nonneg ht ht' hf)
    have key : (n : ℝ) * bin n t (diffRow f) =
        (n : ℝ) * ((1-t) * bin (n-1) t (diffRow f) +
          t * bin (n-1) t (diffRow (nextRow f))) := by
      cases n with
      | zero => simp
      | succ k => rfl
    rw [bin_diff (n-1) t (diffRow f)] at h₃
    change 0 ≤ (n : ℝ) * (u-t) ^ 2 *
      (bin (n-1) t (diffRow (nextRow f)) - bin (n-1) t (diffRow f)) at h₃
    have h₄ := congrArg (fun x => (u-t)*x) key
    dsimp only at h₄
    have h₅ := congrArg (fun x => (u-t)*x) (bin_diff n t f)
    dsimp only at h₅
    linarith only [h₁, h₂, h₃, h₄, h₅]

end
end Arci
