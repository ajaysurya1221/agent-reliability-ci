import Arci.Bounds

/-! Kind 1 and its ten-step cap. -/
set_option autoImplicit false
namespace Arci

def search (here : Int → Bounds) (raw : Nat) : Nat → Nat → Nat
  | 0, z => z
  | fuel + 1, z =>
    let step := (raw - (here z).high) * S / P
    if step = 0 then z else search here raw fuel (z + step)

def offer (here there : Int → Bounds) (raw : Nat) : Nat :=
  if raw = 0 then 0
  else
    let l := (here 0).low
    let lower := l + (there 0).low
    if lower = 0 then P
    else
      let upper := (here 0).high + (there 0).high
      let line := 2 * P * raw / upper
      if raw ≤ l then line
      else
        let z := search here raw 10 0
        let top := (there (-(z : Int))).high
        let reflected := 2 * P - up (((2 * P * top : Nat) : Rat) / lower)
        let cap := max (2 * P * l / upper) reflected
        min line cap

structure Boundary where
  a : Int
  b : Int

def Boundary.valid (v : Boundary) : Bool := decide (0 ≤ v.a ∧ 1 ≤ v.b)
def Boundary.apart (v : Boundary) : Bool := decide (2 ≤ v.b - v.a)

structure CountBet (n : Nat) where
  use : Mask n
  need : Option (Order → Mask n)
  limits : Order → Boundary

variable {n : Nat}

def CountBet.legal (b : CountBet n) : Bool :=
  (b.limits true).valid && (b.limits false).valid &&
  match b.need with
  | none => true
  | some W =>
    separate b.use (W true) && separate b.use (W false) &&
    (b.limits true).apart && (b.limits false).apart

def CountBet.omitted (b : CountBet n) : Nat := n - count b.use

def CountBet.depth (b : CountBet n) : Nat := if b.need.isSome then 2 else 1

def CountBet.o (b : CountBet n) (e : Order) : Nat :=
  match b.need with
  | none => b.omitted
  | some W => count (W e)

def CountBet.size (b : CountBet n) (e : Order) : Nat :=
  let c := count b.use
  if b.depth = 1 ∧ b.o e = 0 then c else max c (b.limits e).b.toNat

def CountBet.adjust (b : CountBet n) (r : Int) : Int :=
  match b.need with
  | none => r
  | some W => r + S * ((count (W true) : Int) + count (W false) - b.omitted)

def CountBet.shift (b : CountBet n) (e : Order) : Int :=
  let delta := fun j => (b.limits j).b - (b.limits j).a
  (delta e - delta (!e)) * (S / 2 : Nat)

def CountBet.center (b : CountBet n) (r : Int) (e : Order) : Int :=
  -(b.adjust r) - b.shift e

def CountBet.bounds (b : CountBet n) (r : Int) (e : Order) : Int → Bounds :=
  let ab := b.limits e
  let f := bound (b.size e) ab.a.toNat ab.b.toNat b.depth (b.o e)
  fun z => f (z + b.center r e)

def CountBet.raw (b : CountBet n) (e : Order) (xs : Signs n) (t : Nat) : Nat :=
  let a := (b.limits e).a - hits b.use xs .win
  let c := (b.limits e).b - hits b.use xs .loss
  down (P * R a c / (2 ^ t : Nat))

def CountBet.offered (b : CountBet n) (r : Int) (e : Order) (xs : Signs n) (t : Nat) : Nat :=
  let u := b.raw e xs t
  if u = 0 then 0 else offer (b.bounds r e) (b.bounds r (!e)) u

def marked (W : Order → Mask n) (e : Order) : Mask n := fun i => W e i && !(W (!e) i)

def protection (W : Order → Mask n) (e : Order) : Nat :=
  if 0 < count (marked W e) then P / 4 else 0

/-- The displacement from P/4 is signed. This is floor even below P/4. -/
def protect (paid q : Nat) : Nat :=
  let a : Int := (P / 4 : Nat)
  (a + ((paid : Int) - a) * (2 ^ q : Nat) / (3 ^ q : Nat)).toNat

def CountBet.pay (r : Int) (b : CountBet n) (e : Order) (xs : Signs n) : Nat :=
  match b.need with
  | none => if noLoss (complement b.use) xs then b.offered r e xs 0 else 0
  | some W =>
    let ties := hits (W e) xs .tie
    let q := hits (marked W e) xs .tie
    let u := if noLoss (W e) xs then b.offered r e xs (ties + q) else 0
    let paid := if protection W (!e) = 0 then u else min u (2 * P - protection W (!e))
    if q = 0 then paid else protect paid q

def counts (n : Nat) : Menu n (CountBet n) := ⟨fun _ b => b.legal, CountBet.pay⟩

end Arci
