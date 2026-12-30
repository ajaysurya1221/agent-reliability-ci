import Arci.Money

/-! Kind 2. Targets, the gap and the two ceilings are recomputed from the
candidate. Signed price and half-total fields allow the check to reject them. -/
set_option autoImplicit false
namespace Arci

structure CaseList (n : Nat) where
  need : Mask n
  free : Mask n

inductive Forecast (n : Nat) where
  | list (a : CaseList n)
  | total (group : Mask n) (half : Int)

structure OrderBet (n : Nat) where
  pred : Order → Forecast n
  price : Order → Int

variable {n : Nat}

def CaseList.target (a : CaseList n) : Int := (count a.need : Int) - count a.free

def CaseList.neutral (a : CaseList n) : Mask n := fun i => !(a.need i) && !(a.free i)

def Forecast.target : Forecast n → Int
  | .list a => a.target
  | .total g b => 2 * b - count g

def Forecast.valid : Forecast n → Bool
  | .list a => separate a.need a.free
  | .total g b => decide (1 ≤ b ∧ b ≤ count g)

def gap (r : Int) (t : Order → Int) : Int := 2 * r + S * (t true + t false)
def units (k : Int) : Rat := (k : Rat) / S

def listCurve (a b : Nat) (z : Rat) : Rat :=
  if (a : Rat) + 2 * b ≤ z then 0
  else if z ≤ b then qpow (1 - z / (2 * b)) b
  else qpow (((a : Rat) + 2 * b - z) / ((a : Rat) + b)) (a + b) / (2 ^ b : Nat)

def ceiling (k : Int) : Forecast n → Nat
  | .list a => up (P * listCurve (count a.neutral) (count a.need) (units k))
  | .total _ b =>
    max (P - P * k.toNat / (2 * b.toNat * S)) (P - P * k.toNat / (S + k.toNat))

def OrderBet.gap (r : Int) (b : OrderBet n) : Int := Arci.gap r fun e => (b.pred e).target

def OrderBet.u (b : OrderBet n) (e : Order) : Nat := (b.price e).toNat

def OrderBet.legal (r : Int) (b : OrderBet n) : Bool :=
  let k := b.gap r
  (b.pred true).valid && (b.pred false).valid && decide (0 < k) &&
  decide (0 ≤ b.price true ∧ 0 ≤ b.price false) &&
  decide (P * b.u true + ceiling k (b.pred false) * b.u false ≤ 2 * P * P ∧
          ceiling k (b.pred true) * b.u true + P * b.u false ≤ 2 * P * P)

def listPay (a : CaseList n) (x u : Nat) (xs : Signs n) : Nat :=
  if winAll a.need xs && noLoss (complement a.free) xs then u
  else
    let q := hits a.need xs .tie
    let bonus := (x - 1) * (2 ^ q - 1) / 2 ^ q
    u * bonus / P

def totalPay (g : Mask n) (b : Int) (u : Nat) (xs : Signs n) : Nat :=
  if noLoss (complement g) xs then
    let v := count g + hits g xs .win - hits g xs .loss
    u * min v (2 * b.toNat) / (2 * b.toNat)
  else 0

def forecastPay (k : Int) (f : Forecast n) (u : Nat) (xs : Signs n) : Nat :=
  match f with
  | .list a => listPay a (ceiling k (.list a)) u xs
  | .total g b => totalPay g b u xs

def OrderBet.pay (r : Int) (b : OrderBet n) (e : Order) (xs : Signs n) : Nat :=
  forecastPay (b.gap r) (b.pred e) (b.u e) xs

def forecasts (n : Nat) : Menu n (OrderBet n) := ⟨OrderBet.legal, OrderBet.pay⟩

end Arci
