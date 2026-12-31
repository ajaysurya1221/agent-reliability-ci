import Cases.Imports

/-!
# Chances

Finitely many ways in which everything can go, each with a chance. The chances are any real numbers
that are not negative and have the sum 1. So also a hidden state has only finitely many values here.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open scoped Classical

structure Law (Ω : Type) [Fintype Ω] where
  weight : Ω → ℝ
  nonneg : ∀ ω, 0 ≤ weight ω
  sum_one : ∑ ω, weight ω = 1

namespace Law
variable {Ω : Type} [Fintype Ω] (Q : Law Ω)

/-- The chance of the event A. -/
def chance (A : Ω → Prop) : ℝ := ∑ ω, if A ω then Q.weight ω else 0

/-- The chance of A, given B. -/
def chanceGiven (A B : Ω → Prop) : ℝ := Q.chance (fun ω => A ω ∧ B ω) / Q.chance B

/-- The mean of f, given B. -/
def meanGiven (f : Ω → ℝ) (B : Ω → Prop) : ℝ :=
  (∑ ω, if B ω then Q.weight ω * f ω else 0) / Q.chance B

end Law
end
end Cases
