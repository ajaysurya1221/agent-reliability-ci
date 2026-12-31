import Cases.Model

/-!
# Why the stake has to stay the same

The rule fixes each stake for the whole campaign. Here the stake depends on the number of the pair,
and all the rest is as in the rule: the PASS side, one case, and the payment with every rounding.
Then the limit fails. So there is no such theorem for stakes that may change in any way.

The results here do not depend on the coin. So both orders have the same law, and the loss of a pair
is minus the mean of x.
-/
set_option autoImplicit false
namespace Cases.Changing

/-- The balance `V` of a PASS account after one pair with the stake `b`. There is one case, so each
number of tickets is 1. -/
def next (m : ℚ) (b V : ℕ) (r : Result) : ℕ :=
  newBalance V (kept b 1 1 1 1) (won 1 (price m .pass) b (gain .pass r) 1 1)

/-- This is the payment of the rule for one case. -/
theorem same_payment (rule : Rule 1) (V : Balances rule.accounts) (oldFirst : Bool) (r : Result)
    (h : Fin (rule.accounts .pass)) :
    rule.pay ⟨fun _ => 1, fun _ _ _ => 1, fun _ => Nat.le_refl 1, fun _ _ _ => Nat.le_refl 1⟩ V
      ⟨0, oldFirst, r⟩ .pass h = next rule.margin (rule.stake .pass h) (V .pass h) r := rfl

/-- The old and the new version pass. -/
def both : Result := some (true, true)

/-- The old version passes and the new one fails. -/
def worse : Result := some (true, false)

/-- The mean of f if the pair is `worse` with the chance p, and `both` otherwise. -/
def mean (p : ℚ) (f : Result → ℚ) : ℚ := (1 - p) * f both + p * f worse

/-- The loss of such a pair. -/
def loss (p : ℚ) : ℚ := -mean p fun r => counted .pass r

/-- The numbers of the contract. The margin is 1/10. The first pair has a loss of 2/10 and a stake
of one tenth, the second pair a loss of 0 and a stake of nine tenths. The mean loss is the margin,
so a PASS would be wrong. But the mean balance goes up to 979/900 of its start. The rounding takes
less than 10 of the 2^56 units away. -/
theorem balance_rises :
    let m : ℚ := 1 / 10
    let first (r : Result) : ℕ := next m 1000000 U r
    let second (r r' : Result) : ℕ := next m 9000000 (first r) r'
    let after : ℚ := mean (2 / 10) fun r => mean 0 fun r' => second r r'
    (loss (2 / 10) + loss 0) / 2 = m ∧ after ≤ 979 / 900 * U ∧ 979 / 900 * U - 10 < after := by
  decide +kernel

/-- Twelve pairs with the margin 1/2, each with its stake and its result. In the first pair of each
two, the new version is worse for sure, and the stake is the smallest one. In the second pair both
pass for sure, and the stake is the largest one. -/
def course : List (ℕ × Result) := (List.replicate 6 [(1, worse), (9999999, both)]).flatten

/-- A wrong PASS for sure. Each result is certain, so the loss of a pair is minus its x. The mean
loss of the twelve pairs is exactly the margin. If this is the only account of the PASS side, its
wealth is the balance divided by U, and that is at least 40 at the end. Nothing here is left to
chance. -/
theorem wrong_for_sure :
    (course.map fun a => -(counted .pass a.2 : ℚ)).sum / course.length = 1 / 2 ∧
    40 * U ≤ course.foldl (fun V a => next (1 / 2) a.1 V a.2) U := by
  decide +kernel

end Cases.Changing
