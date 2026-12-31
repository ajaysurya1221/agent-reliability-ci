import Arci.Rule

/-! Exact rational arithmetic shared by the menus. Only nonnegative quantities
are rounded to natural money units. The signed offset uses Rat.floor directly. -/
set_option autoImplicit false
namespace Arci

def down (x : Rat) : Nat := x.floor.toNat
def up (x : Rat) : Nat := (-(-x).floor).toNat

def qpow (x : Rat) (k : Nat) : Rat :=
  ((x.num ^ k : Int) : Rat) / ((x.den ^ k : Nat) : Rat)

variable {n : Nat}

def separate (a b : Mask n) : Bool :=
  decide (∀ i, a i = true → b i = false)

def noLoss (a : Mask n) (xs : Signs n) : Bool :=
  decide (∀ i, a i = true → xs i ≠ .loss)

def winAll (a : Mask n) (xs : Signs n) : Bool :=
  decide (∀ i, a i = true → xs i = .win)

def hits (a : Mask n) (xs : Signs n) (d : Sign) : Nat :=
  count fun i => a i && xs i == d

def complement (a : Mask n) : Mask n := fun i => !(a i)

end Arci
