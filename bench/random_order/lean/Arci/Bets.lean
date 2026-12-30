import Arci.Offer
import Arci.Slack

set_option autoImplicit false
namespace Arci

inductive Bet (n : Nat) where
  | count (b : CountBet n)
  | forecast (b : OrderBet n)
  | slack (b : SlackBet n)

variable {n : Nat}

def Bet.legal (r : Int) : Bet n → Bool
  | .count b => b.legal
  | .forecast b => b.legal r
  | .slack b => b.legal r

def Bet.pay (r : Int) : Bet n → Order → Signs n → Nat
  | .count b => b.pay r
  | .forecast b => b.pay r
  | .slack b => b.pay r

def menu (n : Nat) : Menu n (Bet n) := ⟨Bet.legal, Bet.pay⟩

end Arci
