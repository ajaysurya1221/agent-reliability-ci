import Arci.Forecast

/-!
Exact count-payoff and bound calculations. All fractions are Rat values.
The binomial evaluator prepares the coefficients before seeing its argument.
-/
set_option autoImplicit false
namespace Arci

def comb (n : Nat) : Nat → Nat
  | 0 => 1
  | k + 1 => comb n k * (n - k) / (k + 1)

def binQ (n : Nat) (f : Nat → Rat) : Rat → Rat :=
  let row := List.ofFn fun j : Fin (n + 1) => (j.val, (comb n j.val : Rat) * f j.val)
  fun t =>
    let terms := row.map fun c =>
      c.2 * ((t.num ^ c.1 : Int) : Rat) * ((((t.den : Int) - t.num) ^ (n - c.1) : Int) : Rat)
    terms.foldr (· + ·) 0 / (t.den ^ n : Nat)

/-- R before rounding. In the binomial branch all terms use denominator 2^(a+b). -/
def R (a b : Int) : Rat :=
  if b ≤ 0 then 0
  else if a ≤ 0 then ((b - a : Int) : Rat)
  else
    let n := (a + b).toNat
    let num := (List.ofFn fun j : Fin (n + 1) => comb n j.val * (b.toNat - j.val)).sum
    ((2 * num : Nat) : Rat) / (2 ^ n : Nat)

def negRow (a b j : Nat) : Rat := R a ((b : Int) - j)

def h (n a b : Nat) : Int → Rat :=
  let neg := binQ n (negRow a b)
  let pos := binQ n (negRow b a)
  fun x =>
    let y := units x
    if x ≤ 0 then neg ((if -y ≤ n then -y else n) / n)
    else (b : Rat) - a + y + pos ((if y ≤ n then y else n) / n)

def slope (n a b : Nat) : Nat → Rat :=
  let poly := binQ (n - 1) (fun j => negRow a b j - negRow a b (j + 1))
  fun k => poly ((k : Rat) / (n * S : Nat))

/-- The starting left endpoint always qualifies. The right endpoint is excluded. -/
def bisect (test : Nat → Bool) (lo hi : Nat) : Nat :=
  if lo + 1 < hi then
    let mid := (lo + hi) / 2
    if test mid then bisect test mid hi else bisect test lo mid
  else lo
termination_by hi - lo
decreasing_by all_goals omega

def cut (n d : Nat) (v : Int → Rat) (dv : Nat → Rat) : Nat :=
  bisect (fun k => decide ((d : Rat) * dv k ≤ v (-(k : Int)))) 0 (n * S)

def splitIndex (n o D : Nat) (v : Int → Rat) (dv : Nat → Rat) (x : Int) : Nat :=
  bisect (fun k => decide (((D : Int) + x + k : Int) * dv k ≤ (o * S : Nat) * v (-(k : Int))))
    (-x - D).toNat (min (-x).toNat (n * S))

structure Bounds where
  low : Nat
  high : Nat
  line : Nat

def enclose (tag : Nat) (x : Rat) : Bounds := ⟨down x, up x, tag⟩

def straight (b d o D : Nat) (x : Int) : Bounds :=
  let w : Int := (b * S : Nat) + x
  if (d * S : Nat) ≤ w then enclose 2 (P * units w)
  else enclose 2 ((d : Rat) * P * qpow (((D : Int) + w : Int) / ((D + d * S : Nat) : Rat)) (o + 1))

def bracket (o D : Nat) (v : Int → Rat) (x : Int) (i : Nat) : Bounds :=
  let j := i + 1
  let ratio := fun k : Nat => qpow (((D : Int) + x + k : Int) / (D : Rat)) o
  let low := down (P * v (-(j : Int)))
  let high := up (P * v (-(i : Int)))
  ⟨down ((low : Rat) * ratio i), up ((high : Rat) * ratio j), 4⟩

/-- n already includes the always-tied padding, if any. -/
def bound (n a b d o : Nat) : Int → Bounds :=
  let v := h n a b
  let dv := slope n a b
  let D := d * o * S
  fun x =>
    if o = 0 then enclose 0 (P * v x)
    else if x ≤ -((n * S : Nat) : Int) - D then ⟨0, 0, 1⟩
    else if a = 0 ∧ b = n then straight b d o D x
    else if x ≥ -(cut n d v dv : Int) then enclose 3 (P * v x)
    else bracket o D v x (splitIndex n o D v dv x)

end Arci
