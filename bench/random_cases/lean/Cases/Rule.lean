import Std
import Batteries.Data.Rat.Basic

/-!
# The rule

This file is the rule of docs/STATISTICS_RANDOM_CASES.md, in whole numbers. It has the parts "The
payment" and "The verdict", and nothing about chance. `n` is the number of cases, N in the contract.
-/
set_option autoImplicit false
namespace Cases

/-- The unit of the stakes. -/
def S : Nat := 10 ^ 7

/-- The balance of each account at the start. -/
def U : Nat := 2 ^ 56

inductive Side where
  | pass | block
  deriving DecidableEq, Repr

/-- s in the contract. -/
def Side.sign : Side → Int
  | .pass => 1
  | .block => -1

/-- The old and the new result of a pair. True is a pass. `none` is a lost pair. -/
abbrev Result := Option (Bool × Bool)

/-- What the rule sees of one pair. -/
structure Report (n : Nat) where
  case : Fin n
  oldFirst : Bool
  result : Result
  deriving DecidableEq, Repr

def Report.lost {n : Nat} (a : Report n) : Bool := a.result.isNone

/-- The new result minus the old result, where a pass is 1 and a fail is 0. -/
def diff (p : Bool × Bool) : Int := (p.2.toNat : Int) - p.1.toNat

/-- X in the contract: 1 + s x, and 0 for a lost pair. -/
def gain (s : Side) : Result → Nat
  | none => 0
  | some p => (1 + s.sign * diff p).toNat

def total {k : Nat} (f : Fin k → Nat) : Nat := (List.ofFn f).sum

/-! ## The payment -/

/-- D in the contract, the price of a stake. -/
def price (m : Rat) : Side → Nat
  | .pass => (S - (m * S).floor).toNat
  | .block => (S + (m * S).ceil).toNat

/-- `b` is the stake. The case that was drawn has `c` of the `C` cash tickets of the account and `r`
of the `R` draw tickets. A division of natural numbers cuts off to a whole number. -/
def kept (b c C r R : Nat) : Nat := U * (S - b) * c * R / (S * C * r)

def won (n D b X r R : Nat) : Nat := U * b * X * R / (D * n * r)

def newBalance (V kept won : Nat) : Nat := min (2 ^ 30 * U) (V * (kept + won) / U)

/-- The tickets for one pair. `accounts s` is the number of accounts of the side s. -/
structure Tickets (n : Nat) (accounts : Side → Nat) where
  draw : Fin n → Nat
  cash : (s : Side) → Fin (accounts s) → Fin n → Nat
  draw_pos : ∀ i, 1 ≤ draw i
  cash_pos : ∀ s h i, 1 ≤ cash s h i

/-- What the search for an outage says. -/
inductive Outage where
  | none | suspected | sure
  deriving DecidableEq, Repr

/-- One rule, fixed before the first pair. The last three parts may be any functions of what the
rule has seen: the list of all earlier pairs, the first one first. ARCI keeps the tickets for a
whole group and often longer. That is a special case, because the list shows where each group
ended. -/
structure Rule (n : Nat) where
  margin : Rat
  /-- The most pairs, T in the contract. -/
  most : Nat
  /-- How many pairs may get lost. -/
  allowed : Nat
  accounts : Side → Nat
  stake : (s : Side) → Fin (accounts s) → Nat
  weight : (s : Side) → Fin (accounts s) → Nat
  tickets : List (Report n) → Tickets n accounts
  /-- Whether a group of pairs ends here. Only then there can be a verdict. -/
  groupEnds : List (Report n) → Bool
  outage : List (Report n) → Outage

/-- The numbers that the contract allows. N >= 1 needs no line, because each pair names a case. -/
structure Rule.Valid {n : Nat} (rule : Rule n) : Prop where
  margin_pos : 0 < rule.margin
  margin_lt : rule.margin < 1
  stakes : ∀ s h, 1 ≤ rule.stake s h ∧ rule.stake s h ≤ S - 1
  weights : ∀ s, 0 < total (rule.weight s)

abbrev Balances (accounts : Side → Nat) := (s : Side) → Fin (accounts s) → Nat

variable {n : Nat}

/-- All balances after the pair `a`, which was drawn with the tickets `t`. -/
def Rule.pay (rule : Rule n) (t : Tickets n rule.accounts) (V : Balances rule.accounts)
    (a : Report n) : Balances rule.accounts := fun s h =>
  let i := a.case
  let b := rule.stake s h
  let R := total t.draw
  let C := total (t.cash s h)
  let D := price rule.margin s
  newBalance (V s h) (kept b (t.cash s h i) C (t.draw i) R)
    (won n D b (gain s a.result) (t.draw i) R)

/-! ## The verdict -/

inductive Verdict where
  | running | error | block | pass | inconclusive
  deriving DecidableEq, Repr

/-- The wealth of the side is at least 40, compared without a division. -/
def Rule.reached (rule : Rule n) (V : Balances rule.accounts) (s : Side) : Bool :=
  decide (40 * U * total (rule.weight s) ≤ total fun h => rule.weight s h * V s h)

def firstLost : List (Report n) → Bool
  | [] => false
  | a :: _ => a.lost

/-- Three lost pairs in a row, at any place in the list. -/
def threeLost : List (Report n) → Bool
  | a :: b :: c :: rest => (a.lost && b.lost && c.lost) || threeLost (b :: c :: rest)
  | _ => false

def Rule.broken (rule : Rule n) (seen : List (Report n)) : Bool :=
  firstLost seen || threeLost seen || decide (rule.allowed < seen.countP Report.lost) ||
    decide (rule.outage seen = .sure)

/-- The verdict after the pairs in `seen`. The last pair always ends a group. -/
def Rule.judge (rule : Rule n) (seen : List (Report n)) (V : Balances rule.accounts) : Verdict :=
  let last := decide (rule.most ≤ seen.length)
  if !(rule.groupEnds seen || last) then .running
  else if rule.broken seen then .error
  else if rule.reached V .block then .block
  else if rule.reached V .pass && decide (rule.outage seen = .none) then .pass
  else if last then .inconclusive
  else .running

/-! ## The campaign -/

structure State (rule : Rule n) where
  /-- The pairs that were played. -/
  seen : List (Report n)
  balance : Balances rule.accounts
  verdict : Verdict

def start (rule : Rule n) : State rule := ⟨[], fun _ _ => U, .running⟩

/-- Play one more pair. After a verdict nothing changes any more. -/
def play {rule : Rule n} (now : State rule) (a : Report n) : State rule :=
  if now.verdict = .running then
    let V := rule.pay (rule.tickets now.seen) now.balance a
    let seen := now.seen ++ [a]
    ⟨seen, V, rule.judge seen V⟩
  else now

/-- The campaign after at most `t` pairs. `pairs j` is pair j + 1. -/
def run (rule : Rule n) (pairs : Nat → Report n) : Nat → State rule
  | 0 => start rule
  | t + 1 => play (run rule pairs t) (pairs t)

end Cases
