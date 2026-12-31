import Arci.Forecast
import Batteries.Data.Nat.Basic

/-! Kind 3. All parameters, including the largest admissible whole v, are
computed from the plan and the two lists. -/
set_option autoImplicit false
namespace Arci

structure SlackBet (n : Nat) where
  lists : Order → CaseList n

def decayQ (n : Nat) (z : Rat) : Rat :=
  let x := 1 - 3 * z / (8 * n)
  qpow (if x ≤ 0 then 0 else x) n

def allowance (n : Nat) (k : Int) : Nat :=
  (down (1 / decayQ n (units k / 4))).log2

def slackCeiling (n : Nat) (k : Int) : Nat :=
  up ((P : Rat) * (2 ^ allowance n k : Nat) * decayQ n (3 * units k / 4))

def slackPrice (n : Nat) (k : Int) : Nat := 2 * P * P / (P + slackCeiling n k)

variable {n : Nat}

def SlackBet.gap (r : Int) (b : SlackBet n) : Int := Arci.gap r fun e => (b.lists e).target

def SlackBet.legal (r : Int) (b : SlackBet n) : Bool :=
  separate (b.lists true).need (b.lists true).free &&
  separate (b.lists false).need (b.lists false).free && decide (0 < b.gap r)

def misses (a : CaseList n) (xs : Signs n) : Nat :=
  count (fun i => a.need i && xs i != .win) +
  hits (complement a.free) xs .loss

def SlackBet.pay (r : Int) (b : SlackBet n) (e : Order) (xs : Signs n) : Nat :=
  let k := b.gap r
  slackPrice n k / 2 ^ (misses (b.lists e) xs - allowance n k)

def slack (n : Nat) : Menu n (SlackBet n) := ⟨SlackBet.legal, SlackBet.pay⟩

end Arci
