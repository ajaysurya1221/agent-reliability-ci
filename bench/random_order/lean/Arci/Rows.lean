import Arci.Cell

/-! The rows indexed by losses and by wins, including their constant and linear tails. -/
set_option autoImplicit false
namespace Arci
noncomputable section

def losses (a b j : ℕ) : ℝ := cell a (b-j)
def dropAt (a b j : ℕ) : ℝ := losses a b j - losses a b (j+1)
def wins (a b j : ℕ) : ℝ := payoff (a-j : ℤ) b

theorem cast_negRow (a b j : ℕ) : (negRow a b j : ℝ) = losses a b j := by
  change payoff a (b-j) = cell a (b-j)
  by_cases hj : j ≤ b
  · rw [← Nat.cast_sub hj, payoff_nat]
  rw [payoff_closed (by omega), Nat.sub_eq_zero_of_le (by omega : b ≤ j), cell_right]

theorem losses_eq (a b j : ℕ) : payoff a (b-j) = losses a b j :=
  cast_negRow _ _ _

theorem wins_eq (a : ℕ) {b : ℕ} (hb : 0 < b) (j : ℕ) :
    wins a b j = (b : ℝ) - a + j + losses b a j := by
  unfold wins losses
  by_cases hj : j ≤ a
  · rw [← Nat.cast_sub hj, payoff_nat]
    have h := cell_symm (a-j) b
    rw [Nat.cast_sub hj] at h
    linarith only [h]
  rw [payoff_open (by omega) (by omega), Nat.sub_eq_zero_of_le (by omega : a ≤ j), cell_right]
  push_cast
  ring

theorem losses_nonneg (a b j : ℕ) : 0 ≤ losses a b j := cell_nonneg _ _

theorem losses_tail (a : ℕ) {b j : ℕ} (h : b ≤ j) : losses a b j = 0 :=
  by rw [losses, Nat.sub_eq_zero_of_le h, cell_right]

theorem losses_strict (a : ℕ) {b j : ℕ} (hj : j < b) : 0 < losses a b j := by
  have h := (delta_bounds a (b-(j+1))).1
  rw [delta, show b-(j+1)+1=b-j by omega] at h
  exact (cell_nonneg _ _).trans_lt (sub_pos.mp h)

theorem drop_eq (a : ℕ) {b j : ℕ} (hj : j < b) :
    dropAt a b j = delta a (b-(j+1)) := by
  rw [delta, show b-(j+1)+1=b-j by omega]
  rfl

theorem drop_tail (a : ℕ) {b j : ℕ} (h : b ≤ j) : dropAt a b j = 0 := by
  rw [dropAt, losses_tail a h, losses_tail a (by omega : b ≤ j+1), sub_zero]

theorem drop_nonneg (a b j : ℕ) : 0 ≤ dropAt a b j := by
  rcases lt_or_ge j b with h | h
  · rw [drop_eq a h]
    exact (delta_bounds _ _).1.le
  rw [drop_tail a h]

theorem drop_le (a b j : ℕ) : dropAt a b j ≤ 1 := by
  rcases lt_or_ge j b with h | h
  · rw [drop_eq a h]
    exact (delta_bounds _ _).2
  rw [drop_tail a h]
  exact zero_le_one

theorem drop_succ (a b j : ℕ) : dropAt a b (j+1) ≤ dropAt a b j := by
  rcases lt_or_ge (j+1) b with h | h
  · rw [drop_eq a h, drop_eq a (by omega : j < b),
      show b-(j+1) = b-(j+1+1)+1 by omega]
    exact delta_mono _ _
  rw [drop_tail a h]
  exact drop_nonneg _ _ _

theorem losses_convex (a b : ℕ) : RowConvex (losses a b) := by
  intro j
  have h := drop_succ a b j
  unfold dropAt at h
  unfold diffRow
  linarith only [h]

theorem wins_convex (a : ℕ) {b : ℕ} (hb : 0 < b) : RowConvex (wins a b) := by
  intro j
  have h := losses_convex b a j
  unfold diffRow at h ⊢
  simp only [wins_eq a hb, Nat.cast_add, Nat.cast_one]
  linarith only [h]

theorem drop_join (a : ℕ) {b : ℕ} (hb : 0 < b) :
    dropAt a b 0 + dropAt b a 0 = 1 := by
  have h : 2 * cell a b = wins a b 1 + losses a b 1 := by
    cases a with
    | zero =>
      simp only [cell_left, wins_eq 0 hb, Nat.cast_zero, Nat.cast_one, losses,
        Nat.zero_sub, cell_right, Nat.cast_sub hb]
      ring
    | succ a =>
      rw [wins, ← losses_eq, ← payoff_nat, Nat.cast_one]
      exact payoff_rec (by omega) (by omega)
  rw [wins_eq a hb, Nat.cast_one] at h
  unfold dropAt
  simp only [Nat.zero_add, show ∀ a b, losses a b 0 = cell a b by simp [losses]]
  linarith only [h, cell_symm a b]

end
end Arci
