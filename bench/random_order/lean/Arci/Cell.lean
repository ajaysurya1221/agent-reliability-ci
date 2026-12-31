import Arci.Binomial

/-!
Step 2 and the two convex rows of step 3. The executable R also has branches
outside the first quadrant. Inside it, the fair-sign representation extends
to the axes and gives the averaging recursion.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

def cell (a b : ℕ) : ℝ := 2 * bin (a+b) (1/2) (fun j => ((b-j : ℕ) : ℝ))

theorem cell_nonneg (a b : ℕ) : 0 ≤ cell a b :=
  mul_nonneg (by norm_num) (bin_nonneg (by norm_num) (by norm_num) (fun _ => Nat.cast_nonneg _))

@[simp] theorem cell_right (a : ℕ) : cell a 0 = 0 := by simp [cell]

@[simp] theorem cell_left (b : ℕ) : cell 0 b = b := by
  have h := bin_eq (n := b) (1/2) (f := fun j => ((b-j : ℕ) : ℝ))
    (g := fun j : ℕ => (b : ℝ) - j) (fun _ hj => Nat.cast_sub hj)
  rw [cell, zero_add, h, bin_sub, bin_const, bin_linear]
  ring

theorem cell_rec (a b : ℕ) :
    2 * cell (a+1) (b+1) = cell a (b+1) + cell (a+1) b := by
  have h : nextRow (fun j => ((b+1-j : ℕ) : ℝ)) = fun j : ℕ => ((b-j : ℕ) : ℝ) := by
    ext j
    simp [nextRow]
  unfold cell
  rw [show a+1+(b+1) = a+1+b+1 by omega, bin, h, show a+(b+1) = a+1+b by omega]
  ring

theorem cell_symm (a b : ℕ) : cell a b - cell b a = (b : ℝ) - a := by
  induction a generalizing b with
  | zero => simp
  | succ a ih =>
    induction b with
    | zero => simp
    | succ b ih' =>
      have h := ih (b+1)
      push_cast at h ih' ⊢
      linarith only [h, ih', cell_rec a b, cell_rec b a]

theorem cell_lower (a b : ℕ) : (b : ℝ) - a ≤ cell a b := by
  linarith only [cell_symm a b, cell_nonneg b a]

theorem cell_diag (a b : ℕ) : cell a b ≤ cell (a+1) (b+1) := by
  induction a generalizing b with
  | zero =>
    rw [cell_left]
    have h := cell_lower 1 (b+1)
    push_cast at h
    linarith only [h]
  | succ a ih =>
    induction b with
    | zero => rw [cell_right]; apply cell_nonneg
    | succ b ih' =>
      linarith only [cell_rec a b, cell_rec (a+1) (b+1), ih (b+1), ih']

def delta (a b : ℕ) : ℝ := cell a (b+1) - cell a b

@[simp] theorem delta_left (b : ℕ) : delta 0 b = 1 := by simp [delta]

theorem delta_first (a : ℕ) : 2 * delta (a+1) 0 = delta a 0 := by
  simp [delta, cell_rec a 0]

theorem delta_rec (a b : ℕ) :
    2 * delta (a+1) (b+1) = delta a (b+1) + delta (a+1) b := by
  unfold delta
  linarith only [cell_rec a (b+1), cell_rec a b]

theorem delta_bounds (a b : ℕ) : 0 < delta a b ∧ delta a b ≤ 1 := by
  induction a generalizing b with
  | zero => simp
  | succ a ih =>
    induction b with
    | zero => constructor <;> linarith only [(ih 0).1, (ih 0).2, delta_first a]
    | succ b ih' =>
      constructor <;>
        linarith only [(ih (b+1)).1, (ih (b+1)).2, ih'.1, ih'.2, delta_rec a b]

theorem delta_mono (a b : ℕ) : delta a b ≤ delta a (b+1) := by
  induction a generalizing b with
  | zero => simp
  | succ a ih =>
    induction b with
    | zero =>
      linarith only [delta_rec a 0, delta_first a, ih 0, (delta_bounds a 0).1]
    | succ b ih' =>
      linarith only [delta_rec a (b+1), delta_rec a b, ih (b+1), ih']

def payoff (a b : ℤ) : ℝ := R a b

@[simp] theorem payoff_closed {a b : ℤ} (hb : b ≤ 0) : payoff a b = 0 := by
  simp [payoff, R, hb]

theorem payoff_open {a b : ℤ} (ha : a ≤ 0) (hb : 0 < b) :
    payoff a b = (b : ℝ) - a := by
  simp [payoff, R, ha, not_le.mpr hb]

@[simp] theorem payoff_nat (a b : ℕ) : payoff a b = cell a b := by
  rcases Nat.eq_zero_or_pos b with h | hb
  · simp [h, payoff, R]
  rcases Nat.eq_zero_or_pos a with h | ha
  · subst a
    rw [payoff_open (by simp) (by omega)]
    simp
  rw [payoff, R, if_neg (by omega), if_neg (by omega),
    ← Nat.cast_add, Int.toNat_natCast, Int.toNat_natCast, cell, bin_sum, ← Fin.sum_univ_eq_sum_range]
  dsimp only
  rw [Fin.sum_ofFn, Rat.cast_div, Rat.cast_natCast, Rat.cast_natCast]
  simp only [Nat.cast_mul, Nat.cast_ofNat, Nat.cast_pow, Nat.cast_sum, comb_eq]
  rw [mul_div_assoc, sum_div]
  congr 1
  apply sum_congr rfl
  intro j _
  have hj := j.isLt
  rw [show (1 : ℝ) - 1/2 = 1/2 by norm_num, mul_assoc _ (((1:ℝ)/2)^j.val) _,
    ← pow_add, Nat.add_sub_of_le (show j.val ≤ a+b by omega), div_pow, one_pow]
  ring

theorem payoff_nonneg (a b : ℤ) : 0 ≤ payoff a b := by
  by_cases hb : b ≤ 0
  · rw [payoff_closed hb]
  by_cases ha : a ≤ 0
  · rw [payoff_open ha (by omega)]
    exact sub_nonneg.mpr (by exact_mod_cast (show a ≤ b by omega))
  lift a to ℕ using (by omega)
  lift b to ℕ using (by omega)
  rw [payoff_nat]
  exact cell_nonneg _ _

theorem payoff_floor (a b : ℤ) (hb : 0 < b) : (b : ℝ) - a ≤ payoff a b := by
  by_cases ha : a ≤ 0
  · rw [payoff_open ha hb]
  lift a to ℕ using (by omega)
  lift b to ℕ using hb.le
  rw [payoff_nat, Int.cast_natCast, Int.cast_natCast]
  exact cell_lower _ _

theorem payoff_rec {a b : ℤ} (ha : 0 < a) (hb : 0 < b) :
    2 * payoff a b = payoff (a-1) b + payoff a (b-1) := by
  obtain ⟨a', rfl⟩ : ∃ i : ℕ, a = ↑(i+1) := ⟨(a-1).toNat, by omega⟩
  obtain ⟨b', rfl⟩ : ∃ i : ℕ, b = ↑(i+1) := ⟨(b-1).toNat, by omega⟩
  rw [show ((a'+1 : ℕ) : ℤ)-1 = a' by omega, show ((b'+1 : ℕ) : ℤ)-1 = b' by omega,
    payoff_nat, payoff_nat, payoff_nat]
  exact cell_rec _ _

theorem payoff_super (a b : ℤ) :
    payoff (a-1) b + payoff a (b-1) ≤ 2 * payoff a b := by
  by_cases hb : b ≤ 0
  · rw [payoff_closed hb, payoff_closed (by omega : b-1 ≤ 0), payoff_closed hb]
    norm_num
  by_cases ha : a ≤ 0
  · rw [payoff_open (by omega : a-1 ≤ 0) (by omega), payoff_open ha (by omega : 0 < b)]
    by_cases hx : b-1 ≤ 0
    · rw [payoff_closed hx]
      push_cast
      have ha' : (a : ℝ) ≤ 0 := by exact_mod_cast ha
      have : (1 : ℝ) ≤ b := by exact_mod_cast (show 1 ≤ b by omega)
      linarith
    · rw [payoff_open ha (by omega)]
      push_cast
      linarith
  exact (payoff_rec (by omega) (by omega)).ge

theorem payoff_diag (a b : ℤ) : payoff (a-1) (b-1) ≤ payoff a b := by
  by_cases hx : b-1 ≤ 0
  · rw [payoff_closed hx]
    exact payoff_nonneg _ _
  by_cases ha : a ≤ 0
  · rw [payoff_open (by omega) (by omega), payoff_open ha (by omega)]
    push_cast
    linarith
  obtain ⟨a', rfl⟩ : ∃ i : ℕ, a = ↑(i+1) := ⟨(a-1).toNat, by omega⟩
  obtain ⟨b', rfl⟩ : ∃ i : ℕ, b = ↑(i+1) := ⟨(b-1).toNat, by omega⟩
  rw [show ((a'+1 : ℕ) : ℤ)-1 = a' by omega, show ((b'+1 : ℕ) : ℤ)-1 = b' by omega,
    payoff_nat, payoff_nat]
  exact cell_diag _ _

theorem payoff_loss (a b : ℤ) : payoff a (b-1) ≤ payoff a b := by
  by_cases hx : b-1 ≤ 0
  · rw [payoff_closed hx]
    exact payoff_nonneg _ _
  by_cases ha : a ≤ 0
  · rw [payoff_open ha (by omega), payoff_open ha (by omega)]
    push_cast
    linarith
  lift a to ℕ using (by omega)
  obtain ⟨b', rfl⟩ : ∃ i : ℕ, b = ↑(i+1) := ⟨(b-1).toNat, by omega⟩
  rw [show ((b'+1 : ℕ) : ℤ)-1 = b' by omega, payoff_nat, payoff_nat]
  exact (sub_nonneg.mp (delta_bounds a b').1.le)

theorem payoff_win (a b : ℤ) : payoff a b ≤ payoff (a-1) b := by
  by_cases hb : b ≤ 0
  · rw [payoff_closed hb, payoff_closed hb]
  by_cases ha : a ≤ 0
  · rw [payoff_open ha (by omega), payoff_open (by omega) (by omega)]
    push_cast
    linarith
  linarith only [payoff_rec (by omega : 0 < a) (by omega : 0 < b), payoff_loss a b]

theorem payoff_antitone (b : ℤ) : Antitone (fun a => payoff a b) := by
  intro x y h
  obtain ⟨k, rfl⟩ : ∃ k : ℕ, y = x + k := ⟨(y-x).toNat, by omega⟩
  induction k with
  | zero => simp
  | succ k ih =>
    have u := payoff_win (x + ↑(k+1 : ℕ)) b
    rw [show x + ↑(k+1 : ℕ) - 1 = x + k by omega] at u
    exact u.trans (ih (by omega))

theorem payoff_mono (a : ℤ) : Monotone (payoff a) := by
  intro x y h
  obtain ⟨k, rfl⟩ : ∃ k : ℕ, y = x + k := ⟨(y-x).toNat, by omega⟩
  induction k with
  | zero => simp
  | succ k ih =>
    have u := payoff_loss a (x + ↑(k+1 : ℕ))
    rw [show x + ↑(k+1 : ℕ) - 1 = x + k by omega] at u
    exact (ih (by omega)).trans u

end
end Arci
