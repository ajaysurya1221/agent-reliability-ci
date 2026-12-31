import Cases.Law
import Cases.Rule

/-!
# The model

This file says what may happen in a campaign, which conditions the theorems need, and when a verdict
is wrong. The numbers of the pairs start at 0 here. So `t` stands for pair t + 1.

One condition of real life is no line here: a run must not react to being drawn. It is in the
meaning of the loss, see `World.meanChange`.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open Finset

/-- x in the contract: the new result minus the old one. A lost pair counts against the verdict of
the side, so it is -1 for PASS and 1 for BLOCK. -/
def counted (s : Side) : Result → ℤ
  | none => -s.sign
  | some p => diff p

/-- Everything that can happen. `Ω` is the set of all possible courses. -/
structure World (n : ℕ) (Ω Label : Type) [Fintype Ω] where
  law : Law Ω
  /-- All pairs of a course. Those after the end of the campaign are never played. -/
  report : Ω → ℕ → Report n
  /-- A label with all that is known or fixed before the draw of pair t. It may hold more than the
  rule has seen, for example the state of a service. To get the loss of the contract, it has to hold
  everything that the 2N laws of pair t depend on. Pairs that run at the same time come one after
  the other here, in the order of their numbers. -/
  known : ℕ → Ω → Label

variable {n : ℕ} {Ω Label : Type} [Fintype Ω]

namespace World
variable (w : World n Ω Label) (rule : Rule n)

/-- The first t pairs of a course. -/
def seen (ω : Ω) (t : ℕ) : List (Report n) := (List.range t).map (w.report ω)

/-- The campaign after at most t pairs. It stops at the first verdict. -/
def after (ω : Ω) (t : ℕ) : State rule := run rule (w.report ω) t

/-! ## The conditions -/

/-- The conditions for pair t of the course ω. -/
structure Fits (ω : Ω) (t : ℕ) : Prop where
  /-- Nothing is forgotten. If the label of pair t is the same, all earlier labels and pairs are. -/
  remembers : ∀ ω', 0 < w.law.weight ω' → w.known t ω' = w.known t ω →
    ∀ j < t, w.known j ω' = w.known j ω ∧ w.report ω' j = w.report ω j
  /-- Given the label, case i has the chance r(i)/R, and the order is a fair coin of its own. -/
  drawn : ∀ (i : Fin n) (oldFirst : Bool),
    let r := (rule.tickets (w.seen ω t)).draw
    w.law.chanceGiven
      (fun ω' => (w.report ω' t).case = i ∧ (w.report ω' t).oldFirst = oldFirst)
      (fun ω' => w.known t ω' = w.known t ω) = (r i : ℝ) / total r * (1 / 2)

/-- The conditions hold for all pairs up to the most pairs, in every course that can happen. -/
def Always : Prop :=
  ∀ ω t, 0 < w.law.weight ω → t < rule.most → w.Fits rule ω t

/-- The pair t is played in the course ω: there was no verdict before it. -/
def Played (ω : Ω) (t : ℕ) : Prop :=
  0 < w.law.weight ω ∧ t < rule.most ∧ (w.after rule ω t).verdict = .running

/-- The conditions hold for all pairs that are played. -/
def WhilePlayed : Prop := ∀ ω t, w.Played rule ω t → w.Fits rule ω t

/-! ## The loss -/

/-- The mean of x in one of the 2N laws, the one for case i and this order. It is the mean given the
label of pair t, the case and the order. These laws may be any laws.

In the contract, nature fixes the 2N laws before the draw. Lean cannot check that. If a run reacts
to being drawn, the theorems still hold, but then this loss is about runs that react. And if the
label leaves out a hidden state that the laws depend on, this is a mean over that state. -/
def meanChange (s : Side) (t : ℕ) (ω : Ω) (i : Fin n) (oldFirst : Bool) : ℝ :=
  w.law.meanGiven (fun ω' => (counted s (w.report ω' t).result : ℝ))
    (fun ω' => w.known t ω' = w.known t ω ∧
      (w.report ω' t).case = i ∧ (w.report ω' t).oldFirst = oldFirst)

/-- The loss of pair t, as the side s counts lost pairs. It depends on the label of pair t. -/
def loss (s : Side) (t : ℕ) (ω : Ω) : ℝ :=
  -(1 / (2 * n)) * ∑ i, ∑ oldFirst, w.meanChange s t ω i oldFirst

/-- The mean loss of the first t pairs. -/
def meanLoss (s : Side) (t : ℕ) (ω : Ω) : ℝ := (∑ j ∈ range t, w.loss s j ω) / t

end World

/-! ## Wrong verdicts -/

def Side.claim : Side → Verdict
  | .pass => .pass
  | .block => .block

/-- The verdict of the side s is wrong if the loss is l. At l = m both are wrong. -/
def Side.WrongAt (s : Side) (m : ℚ) (l : ℝ) : Prop :=
  match s with
  | .pass => m ≤ l
  | .block => l ≤ m

/-- Within t pairs there was the verdict of the side s, and it is wrong for the mean loss of the
pairs that were played up to it. -/
def World.WrongWithin (w : World n Ω Label) (rule : Rule n) (s : Side) (t : ℕ) (ω : Ω) : Prop :=
  let last := w.after rule ω t
  last.verdict = s.claim ∧ s.WrongAt rule.margin (w.meanLoss s last.seen.length ω)

/-- The campaign ends in a wrong verdict of the side s. -/
def World.Wrong (w : World n Ω Label) (rule : Rule n) (s : Side) : Ω → Prop :=
  w.WrongWithin rule s rule.most

end
end Cases
