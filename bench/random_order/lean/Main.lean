import Arci.Bets
import Arci.Input

/-!
Executable adapter for compare.py. It parses only plan, bet and result
fields. All legality and money calculations are in the rule itself.
-/
set_option autoImplicit false

open Arci Arci.Input

private def orders {α : Type} (readOne : Read α) : Read (Order → α) := do
  let plus ← readOne
  let minus ← readOne
  return fun e => if e then plus else minus

private def caseList (n : Nat) : Read (CaseList n) := do
  return ⟨← mask n, ← mask n⟩

private def prediction (n : Nat) : Read (Forecast n × Int) := do
  let f ← match ← token with
    | "L" => pure (Forecast.list (← caseList n))
    | "T" => pure (Forecast.total (← mask n) (← integer))
    | _ => throw "bad forecast tag"
  return (f, ← integer)

private def boundary : Read Boundary := do
  return ⟨← integer, ← integer⟩

private def parseBet (n : Nat) : Read (Bet n) := do
  match ← token with
  | "A" => return .count ⟨← mask n, none, ← orders boundary⟩
  | "W" => return .count ⟨← mask n, some (← orders (mask n)), ← orders boundary⟩
  | "F" =>
    let f ← orders (prediction n)
    return .forecast ⟨fun e => (f e).1, fun e => (f e).2⟩
  | "S" => return .slack ⟨← orders (caseList n)⟩
  | _ => throw "bad bet tag"

/-- Diagnostic for the two endpoints and the branch used in bound.
The argument n already includes padding, just as in CountBet.bounds. -/
private def request : Read String := do
  if (← get).head? == some "G" then
    let _ ← token
    let v := bound (← natural) (← natural) (← natural) (← natural) (← natural) (← integer)
    return s!"{v.low} {v.high} {v.line}"
  else
    process menu parseBet

def main : IO Unit := driver request
