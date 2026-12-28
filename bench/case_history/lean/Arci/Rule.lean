import Std
import Batteries.Data.Nat.Basic

/-!
# The integer case-history rule

This file is the executable model. All division in it is natural-number division.
`Round` keeps the unobserved pairs for the probability model. Only `observed` is
passed to the decision procedure. `run` processes exactly the registered rounds.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

structure Plan where
  k : Nat
  a : Nat
  b : Nat
  deriving Repr

structure Plan.Valid (p : Plan) (n : Nat) : Prop where
  cases : 0 < n
  first : 6 ≤ p.k
  last : p.k ≤ 40
  positive : 0 < p.a
  proper : p.a < p.b

inductive Side where
  | pass | block
  deriving DecidableEq, Repr

inductive Hold where
  | round | lead | spread
  deriving DecidableEq, Repr

inductive Verdict where
  | pass | block | inconclusive | error
  deriving DecidableEq, Repr

def Side.sign : Side → Int
  | .pass => 1
  | .block => -1

def Side.claim : Side → Verdict
  | .pass => .pass
  | .block => .block

/-- Old result first, new result second. -/
abbrev Pair := Bool × Bool
abbrev Results (n : Nat) := Fin n → Pair
abbrev Mask (n : Nat) := Fin n → Bool
abbrev Round (n : Nat) := Results n × Mask n
abbrev Observed (n : Nat) := Fin n → Option Pair
abbrev Path (n k : Nat) := Fin k → Round n

def diff (x : Pair) : Int := (x.2.toNat : Int) - x.1.toNat

def observed (r : Round n) : Observed n :=
  fun i => if r.2 i then none else some (r.1 i)

def Side.worst : Side → Pair
  | .pass => (true, false)
  | .block => (false, true)

def seen (s : Side) (r : Observed n) : Results n :=
  fun i => (r i).getD s.worst

def isum (f : Fin n → Int) : Int := (List.ofFn f).sum
def nsum (f : Fin n → Nat) : Nat := (List.ofFn f).sum
def nprod (f : Fin n → Nat) : Nat := (List.ofFn f).foldr (· * ·) 1
def imax (f : Fin n → Int) : Int := (List.ofFn f).max?.getD 0

def unit : Nat := 10 ^ 120
def grid : Nat := 4096
def threshold : Nat := 160 * unit
def needed : Nat := threshold ^ 64

structure Money where
  a : Nat
  b : Nat
  deriving Repr

def Money.total (m : Money) : Nat := m.a + 3 * m.b

def digits (x : Nat) : Nat := if x = 0 then 0 else x.log2 + 1
def missing (m : Money) : Nat := needed / (max m.total (4 * 10 ^ 20)) ^ 64
def h (m : Money) : Nat := digits (missing m)

/-- Counts for one case on one side, including all worst-pair substitutions. -/
structure Counts where
  old : Nat
  new : Nat
  changed : Nat
  deriving Repr

def Counts.S (c : Counts) : Int := (c.new : Int) - c.old

def Counts.add (c : Counts) (x : Pair) : Counts :=
  ⟨c.old + x.1.toNat, c.new + x.2.toNat, c.changed + (x.1 != x.2).toNat⟩

structure Book (n : Nat) where
  entries : Vector Counts n
  launches : List (Int × Int)  -- most recent first
  money : Money
  crossed : Bool

def Book.counts (z : Book n) (i : Fin n) : Counts := z.entries[i.val]

def startBook (n : Nat) : Book n :=
  ⟨Vector.replicate n ⟨0, 0, 0⟩, [], ⟨unit, unit⟩, false⟩

def Book.S (z : Book n) (i : Fin n) : Int := (z.counts i).S
def Book.D (z : Book n) : Nat := nsum fun i => (z.counts i).changed

/-- Numerator and denominator of the variance estimate. -/
def variance (t : Nat) (z : Book n) : Nat × Nat :=
  if t = 0 then (1, 10)
  else if t = 1 then (n + 10 * z.D, 20 * n)
  else
    let ss := nsum fun i => (z.S i * z.S i).toNat
    (t * n + 10 * (t * z.D - ss), 10 * n * t * t)

/-- Common scale N T and scaled centres Cᵢ, fixed at the start of the round. -/
structure Design (n : Nat) where
  scale : Nat
  C : Fin n → Int

def design (p : Plan) (t : Nat) (z : Book n) : Design n :=
  let total := isum z.S
  ⟨n * (t + 2), fun i => (p.b : Int) * ((n : Int) * z.S i - total)⟩

def Design.V (d : Design n) (p : Plan) : Nat := grid * p.b * d.scale

def Design.M (d : Design n) (p : Plan) (s : Side) : Nat :=
  (((p.b : Int) - s.sign * p.a) * d.scale + imax (fun i => s.sign * d.C i)).toNat

def Design.X (d : Design n) (p : Plan) (s : Side) (i : Fin n) (x : Pair) : Int :=
  s.sign * (((p.b : Int) * diff x + p.a) * d.scale - d.C i)

/-- Both integer slopes count multiples of 1/4096. -/
structure Slopes where
  fast : Nat
  goal : Nat
  deriving Repr

def slopes (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) : Slopes :=
  let (top, low) := variance t z
  let fast := grid * low / (20 * top)
  let goal := Nat.sqrt (grid ^ 2 * 13 * h z.money * low / (600 * n * (p.k - t) * top))
  let V := d.V p
  let M := d.M p s
  ⟨min fast (7 * V / (10 * M)), min goal (19 * V / (20 * M))⟩

/-- Numerator of a factor. The denominator is V. -/
def factor (p : Plan) (s : Side) (d : Design n) (q : Nat) (i : Fin n) (x : Pair) : Int :=
  (d.V p : Int) + (q : Int) * d.X p s i x

/-- Round down once, after multiplying every factor in the round. -/
def grow (p : Plan) (s : Side) (d : Design n) (q money : Nat) (xs : Results n) : Nat :=
  money * nprod (fun i => (factor p s d q i (xs i)).toNat) / d.V p ^ n

def settle (p : Plan) (s : Side) (d : Design n) (q : Slopes) (m : Money)
    (xs : Results n) : Money :=
  ⟨grow p s d q.fast m.a xs, grow p s d q.goal m.b xs⟩

def launch (xs : Results n) : Int × Int :=
  (isum fun i => (xs i).1.toNat, isum fun i => (xs i).2.toNat)

/-- Advance one side, returning the slopes for the trace as well. -/
def update (p : Plan) (s : Side) (t : Nat) (z : Book n) (r : Observed n) : Book n × Slopes :=
  let d := design p t z
  let q := slopes p s t z d
  let xs := seen s r
  let m := settle p s d q z.money xs
  let counts := Vector.ofFn fun i => (z.counts i).add (xs i)
  (⟨counts, launch xs :: z.launches, m, z.crossed || decide (threshold ≤ m.total)⟩, q)

end Arci
