import Std
import Batteries.Data.Rat.Basic

/-!
The executable frame. A menu supplies the legality test and the payment per unit
staked. The strategy sees a chronological list of earlier reports. Neither its
type nor the type of a choice requires the strategy to be legal.
-/
set_option autoImplicit false

namespace Arci

def P : Nat := 2 ^ 48
def S : Nat := 2 ^ 14
def threshold : Nat := 40 * P

structure Plan where
  k : Nat
  m : Rat

structure Plan.Valid (p : Plan) (n : Nat) : Prop where
  cases : 1 ≤ n
  first : 6 ≤ p.k
  last : p.k ≤ 40
  positive : 0 < p.m
  proper : p.m < 1

inductive Side where
  | pass | block
  deriving DecidableEq, Repr

inductive Verdict where
  | running | error | block | pass | inconclusive
  deriving DecidableEq, Repr

def Side.claim : Side → Verdict
  | .pass => .pass
  | .block => .block

/-- True denotes old first (+). A pair always has the old grade first. -/
abbrev Order := Bool
abbrev Pair := Bool × Bool
abbrev Results (n : Nat) := Fin n → Pair
abbrev Mask (n : Nat) := Fin n → Bool

structure Round (n : Nat) where
  order : Order
  truth : Results n
  lost : Mask n

structure Observed (n : Nat) where
  order : Order
  report : Fin n → Option Pair

abbrev Path (n k : Nat) := Fin k → Round n

inductive Sign where
  | win | tie | loss
  deriving DecidableEq, Repr

abbrev Signs (n : Nat) := Fin n → Sign

def diff (a : Pair) : Int := (a.2.toNat : Int) - a.1.toNat

def grade (s : Side) (a : Pair) : Sign :=
  if a.1 = a.2 then .tie
  else if (s == .pass) == a.2 then .win else .loss

variable {n k : Nat} {B : Type}

def observed (r : Round n) : Observed n :=
  ⟨r.order, fun i => if r.lost i then none else some (r.truth i)⟩

def seen (s : Side) (r : Observed n) : Signs n :=
  fun i => ((r.report i).map (grade s)).getD .loss

def count (a : Mask n) : Nat := (List.ofFn fun i => (a i).toNat).sum

/-- Both signed offsets use floor, including the negative offset for BLOCK. -/
def offset (n : Nat) (m : Rat) (s : Side) : Int :=
  let x := (n : Rat) * m * S
  (if s = .pass then x else -x).floor

structure Menu (n : Nat) (B : Type) where
  legal : Int → B → Bool
  pay : Int → B → Order → Signs n → Nat

inductive Choice (B : Type) where
  | keep
  | bet (cash share : Int) (first : B) (second : Option B)

abbrev Strategy (n : Nat) (B : Type) := List (Observed n) → Side → Choice B

def checked (M : Menu n B) (r : Int) : Choice B → Bool
  | .keep => true
  | .bet c t b b' =>
    decide (0 ≤ c ∧ c ≤ P ∧ 0 ≤ t ∧ t ≤ P) && M.legal r b &&
    match b' with
    | none => decide (t = 0)
    | some v => M.legal r v

def mix (t u v : Nat) : Nat := ((P - t) * u + t * v) / P
def reserve (c u : Nat) : Nat := c + ((P - c) * u) / P
def grow (w f : Nat) : Nat := w * f / P

def factor (M : Menu n B) (r : Int) (c : Choice B) (e : Order) (xs : Signs n) : Nat :=
  match c with
  | .keep => P
  | .bet cash share b b' =>
    let u := M.pay r b e xs
    reserve cash.toNat (match b' with
      | none => u
      | some v => mix share.toNat u (M.pay r v e xs))

structure State (n : Nat) where
  history : List (Observed n)
  balance : Side → Nat
  lost : Nat
  round : Nat
  verdict : Verdict

def initial (n : Nat) : State n := ⟨[], fun _ => P, 0, 0, .running⟩

def errorLimit (n k : Nat) : Nat := (n * k + 99) / 100

def judge (n k t lost : Nat) (w : Side → Nat) : Verdict :=
  if lost > errorLimit n k then .error
  else if threshold ≤ w .block then .block
  else if threshold ≤ w .pass then .pass
  else if k ≤ t then .inconclusive
  else .running

def ready (p : Plan) (M : Menu n B) (c : Side → Choice B) : Bool :=
  checked M (offset n p.m .pass) (c .pass) &&
  checked M (offset n p.m .block) (c .block)

def nextBalance (p : Plan) (M : Menu n B) (c : Side → Choice B) (w : Side → Nat)
    (a : Observed n) (s : Side) : Nat :=
  grow (w s) (factor M (offset n p.m s) (c s) a.order (seen s a))

/-- A bad choice ends the round with ERROR and neither account changes.
The lost-pair limit is applied at round end, after updating the accounts. -/
def settle (p : Plan) (M : Menu n B) (c : Side → Choice B) (st : State n)
    (a : Observed n) : State n :=
  if st.verdict = .running then
    if ready p M c then
      let w := nextBalance p M c st.balance a
      let lost := st.lost + count (fun i => (a.report i).isNone)
      ⟨st.history ++ [a], w, lost, st.round + 1, judge n p.k (st.round + 1) lost w⟩
    else { st with verdict := .error, round := st.round + 1 }
  else st

def advance (p : Plan) (M : Menu n B) (choose : Strategy n B) (st : State n)
    (a : Observed n) : State n :=
  settle p M (choose st.history) st a

def stream (xs : Path n k) (t : Nat) : Observed n :=
  if h : t < k then observed (xs ⟨t, h⟩) else ⟨false, fun _ => none⟩

def replay (p : Plan) (M : Menu n B) (choose : Strategy n B)
    (rs : Nat → Observed n) : Nat → State n
  | 0 => initial n
  | t + 1 => advance p M choose (replay p M choose rs t) (rs t)

def run (p : Plan) (M : Menu n B) (choose : Strategy n B) (xs : Path n p.k) : State n :=
  replay p M choose (stream xs) p.k

end Arci
