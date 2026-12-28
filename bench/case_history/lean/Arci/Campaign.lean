import Arci.Rule

/-!
# Waiting, error precedence and the first decision

A look reports INCONCLUSIVE while a campaign is still open. The `done` flag
distinguishes this from the last look. Replaying more registered rounds after
a decision preserves the verdict and keeps updating the two books.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

def spread (t : Nat) (z : List Int) : Int :=
  (t : Int) * (z.map (fun x => x * x)).sum - z.sum ^ 2

def apart (p : Plan) (t : Nat) (z : Book n) : Int :=
  let g := spread t (z.launches.map (fun (x, y) => y - x))
  if t < p.k - t then
    max g (spread t (z.launches.map Prod.fst) + spread t (z.launches.map Prod.snd))
  else g

def alone (t : Nat) (z : Book n) : Int :=
  let term := fun (k : Nat) => (k : Int) * ((t : Int) - k)
  isum fun i => term (z.counts i).old + term (z.counts i).new

/-- b times the signed lead, to avoid dividing by b. -/
def lead (p : Plan) (s : Side) (t : Nat) (z : Book n) : Int :=
  s.sign * ((p.b : Int) * isum z.S + (p.a : Int) * n * t)

def hold (p : Plan) (s : Side) (t : Nat) (z : Book n) : Option Hold :=
  if !z.crossed then none
  else if t < 6 then some .round
  else
    let l := lead p s t z
    if l ≤ 0 then some .lead
    else
      let g := apart p t z
      if 3 * g > 4 * alone t z ∧ l ^ 2 * ((t : Int) - 3) < 10 * g * (p.b : Int) ^ 2
      then some .spread
      else none

def errorLimit (p : Plan) (n : Nat) : Nat := (n * p.k + 99) / 100

def lost (r : Observed n) : Nat := nsum fun i => (r i).isNone.toNat

structure Reading where
  slopes : Slopes
  money : Money
  crossed : Bool
  hold : Option Hold
  deriving Repr

def readBook (p : Plan) (s : Side) (t : Nat) (u : Book n × Slopes) : Reading :=
  ⟨u.2, u.1.money, u.1.crossed, hold p s t u.1⟩

def Reading.ready (x : Reading) : Bool := x.crossed && x.hold.isNone

def resolve (prior : Verdict) (errors limit : Nat) (pass block : Reading) : Verdict :=
  if prior ≠ .inconclusive then prior
  else if errors > limit then .error
  else if block.ready then .block
  else if pass.ready then .pass
  else .inconclusive

structure Look where
  round : Nat
  errors : Nat
  pass : Reading
  block : Reading
  verdict : Verdict
  done : Bool
  deriving Repr

structure State (n : Nat) where
  t : Nat
  errors : Nat
  book : Side → Book n
  verdict : Verdict
  trace : List Look   -- most recent first

def initial (n : Nat) : State n :=
  ⟨0, 0, fun _ => startBook n, .inconclusive, []⟩

def done (p : Plan) (t : Nat) (v : Verdict) : Bool :=
  decide (v ≠ .inconclusive ∨ p.k ≤ t)

def advance (p : Plan) (st : State n) (r : Observed n) : State n :=
  let t := st.t + 1
  let errors := st.errors + lost r
  let up := update p .pass st.t (st.book .pass) r
  let down := update p .block st.t (st.book .block) r
  let pass := readBook p .pass t up
  let block := readBook p .block t down
  let v := resolve st.verdict errors (errorLimit p n) pass block
  let look : Look := ⟨t, errors, pass, block, v, done p t v⟩
  let books := fun | Side.pass => up.1 | Side.block => down.1
  ⟨t, errors, books, v, look :: st.trace⟩

/-- The state after t complete rounds. The round at index t is the next round. -/
def replay (p : Plan) (xs : Nat → Round n) : Nat → State n
  | 0 => initial n
  | t + 1 => advance p (replay p xs t) (observed (xs t))

/-- Padding outside the registered indices. These entries are never used by run. -/
def stream {k : Nat} (xs : Path n k) (t : Nat) : Round n :=
  if ht : t < k then xs ⟨t, ht⟩ else default

def run (p : Plan) (xs : Path n p.k) : State n := replay p (stream xs) p.k

end Arci
