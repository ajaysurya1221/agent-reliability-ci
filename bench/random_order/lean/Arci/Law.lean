import Arci.Imports

/-!
# Finite probability and conditioning

A law is an arbitrary probability vector over a finite set. Its weights are
real. In particular there is no common denominator or equiprobability hypothesis.
Conditioning divides by the mass of the specified history only when positive.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
open Finset

structure Law (Ω : Type) [Fintype Ω] where
  weight : Ω → ℝ
  nonneg : ∀ ω, 0 ≤ weight ω
  total : ∑ ω, weight ω = 1

namespace Law
variable {Ω α ι : Type} [Fintype Ω] (P : Law Ω)

def E (f : Ω → ℝ) : ℝ := ∑ ω, P.weight ω * f ω

theorem E_mono {f g : Ω → ℝ} (h : ∀ ω, f ω ≤ g ω) : P.E f ≤ P.E g :=
  sum_le_sum fun ω _ => mul_le_mul_of_nonneg_left (h ω) (P.nonneg ω)

theorem E_nonneg {f : Ω → ℝ} (h : ∀ ω, 0 ≤ f ω) : 0 ≤ P.E f :=
  sum_nonneg fun ω _ => mul_nonneg (P.nonneg ω) (h ω)

@[simp] theorem E_const (a : ℝ) : P.E (fun _ => a) = a := by
  rw [E, ← sum_mul, P.total, one_mul]

theorem E_add (f g : Ω → ℝ) :
    P.E (fun ω => f ω + g ω) = P.E f + P.E g := by
  simp only [E, mul_add, sum_add_distrib]

theorem E_sub (f g : Ω → ℝ) :
    P.E (fun ω => f ω - g ω) = P.E f - P.E g := by
  simp only [E, mul_sub, sum_sub_distrib]

theorem E_smul (a : ℝ) (f : Ω → ℝ) :
    P.E (fun ω => a * f ω) = a * P.E f := by
  rw [E, E, mul_sum]
  exact sum_congr rfl fun ω _ => mul_left_comm _ _ _

theorem E_mul (f : Ω → ℝ) (a : ℝ) :
    P.E (fun ω => f ω * a) = P.E f * a := by
  simp only [E, sum_mul, mul_assoc]

variable [DecidableEq α]

/-- Original mass restricted to one fibre of X. -/
def piece (X : Ω → α) (x : α) (ω : Ω) : ℝ := if X ω = x then P.weight ω else 0

def prob (X : Ω → α) (x : α) : ℝ := ∑ ω, P.piece X x ω

theorem piece_nonneg (X : Ω → α) (x : α) (ω : Ω) : 0 ≤ P.piece X x ω := by
  unfold piece
  split
  · exact P.nonneg ω
  · exact le_rfl

theorem prob_nonneg (X : Ω → α) (x : α) : 0 ≤ P.prob X x :=
  sum_nonneg fun ω _ => P.piece_nonneg X x ω

theorem E_value [Fintype α] (X : Ω → α) (f : α → ℝ) :
    P.E (fun ω => f (X ω)) = ∑ x, P.prob X x * f x := by
  simp only [prob, sum_mul]
  rw [sum_comm]
  simp [piece, ite_mul, E]

/-- The full conditional law on the original space given X = x. -/
def given (X : Ω → α) (x : α) (hx : 0 < P.prob X x) : Law Ω where
  weight ω := P.piece X x ω / P.prob X x
  nonneg ω := div_nonneg (P.piece_nonneg X x ω) hx.le
  total := by
    rw [← sum_div]
    exact div_self hx.ne'

theorem given_congr (X : Ω → α) (x : α) (hx : 0 < P.prob X x)
    {f g : Ω → ℝ} (h : ∀ ω, X ω = x → f ω = g ω) :
    (P.given X x hx).E f = (P.given X x hx).E g := by
  apply sum_congr rfl
  intro ω _
  by_cases hw : X ω = x
  · rw [h ω hw]
  · simp [given, piece, hw]

private theorem E_partition [Fintype α] (X : Ω → α) (f : Ω → ℝ) :
    P.E f = ∑ x, ∑ ω, P.piece X x ω * f ω := by
  rw [sum_comm]
  simp [piece, ite_mul, E]

private theorem E_given_mul (X : Ω → α) (x : α) (hx : 0 < P.prob X x) (f : Ω → ℝ) :
    (P.given X x hx).E f * P.prob X x = ∑ ω, P.piece X x ω * f ω := by
  rw [E, sum_mul]
  apply sum_congr rfl
  intro ω _
  change P.piece X x ω / P.prob X x * f ω * P.prob X x = _
  rw [mul_right_comm, div_mul_cancel₀ _ hx.ne']

/-- Average the conditional inequalities. Zero-mass histories impose no conditions. -/
theorem total_le [Fintype α] (X : Ω → α) {f g : Ω → ℝ}
    (cond : ∀ x (hx : 0 < P.prob X x), (P.given X x hx).E f ≤ (P.given X x hx).E g) :
    P.E f ≤ P.E g := by
  rw [P.E_partition X f, P.E_partition X g]
  apply sum_le_sum
  intro x _
  by_cases hx : 0 < P.prob X x
  · rw [← P.E_given_mul X x hx, ← P.E_given_mul X x hx]
    exact mul_le_mul_of_nonneg_right (cond x hx) hx.le
  · have hz : ∑ ω, P.piece X x ω = 0 :=
      le_antisymm (le_of_not_gt hx) (P.prob_nonneg X x)
    have hz' := (sum_eq_zero_iff_of_nonneg (fun ω _ => P.piece_nonneg X x ω)).mp hz
    exact sum_le_sum fun ω hw => by rw [hz' ω hw, zero_mul, zero_mul]

theorem event_le (X : Ω → α) (x : α) (c : ℝ) (f : Ω → ℝ)
    (nonneg : ∀ ω, 0 ≤ f ω) (hit : ∀ ω, X ω = x → c ≤ f ω) :
    P.prob X x * c ≤ P.E f := by
  rw [prob, sum_mul, E]
  apply sum_le_sum
  intro ω _
  unfold piece
  split
  · next h => exact mul_le_mul_of_nonneg_left (hit ω h) (P.nonneg ω)
  · rw [zero_mul]; exact mul_nonneg (P.nonneg ω) (nonneg ω)

section Independence
variable [Fintype ι] [DecidableEq ι] [Fintype α]

/-- Mutual independence by joint point masses, with unrestricted single-site laws. -/
def Independent (X : Ω → ι → α) : Prop :=
  ∀ x : ι → α, P.prob X x = ∏ i, P.prob (fun ω => X ω i) (x i)

/-- Factorization of the expectation is a consequence of independence. -/
theorem E_prod {X : Ω → ι → α} (hi : P.Independent X) (u : ι → α → ℝ) :
    P.E (fun ω => ∏ i, u i (X ω i)) = ∏ i, P.E (fun ω => u i (X ω i)) := by
  calc
    _ = ∑ x : ι → α, P.prob X x * ∏ i, u i (x i) :=
      P.E_value X (fun x => ∏ i, u i (x i))
    _ = ∑ x : ι → α, ∏ i, P.prob (fun ω => X ω i) (x i) * u i (x i) := by
      apply sum_congr rfl
      intro x _
      rw [hi x, prod_mul_distrib]
    _ = ∏ i, ∑ a, P.prob (fun ω => X ω i) a * u i a :=
      (Fintype.prod_sum (fun i a => P.prob (fun ω => X ω i) a * u i a)).symm
    _ = _ := prod_congr rfl fun i _ => (P.E_value (fun ω => X ω i) (u i)).symm

end Independence
end Law
end
end Arci
