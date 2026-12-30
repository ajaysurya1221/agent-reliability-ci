import Arci.Bets
import Arci.Known

/-! Six fair coins. The one true pair is (pass, fail) if old ran first,
and (pass, pass) otherwise. The loss is exactly 1/2 on every fibre. -/
set_option autoImplicit false
namespace Arci.Witness
open Finset

def plan : Plan := ⟨6, 1 / 2⟩
def listed : CaseList 1 := ⟨fun _ => true, fun _ => false⟩

def bet : OrderBet 1 := ⟨fun _ => .list listed, fun e => if e then (2 * P : ℕ) else 0⟩

def choose : Strategy 1 (Bet 1) := fun _ s =>
  match s with
  | .pass => .keep
  | .block => .bet 0 0 (.forecast bet) none

def row (e : Bool) : Round 1 := ⟨e, fun _ => (true, !e), fun _ => false⟩
abbrev Coins := Fin 6 → Bool
def path (c : Coins) : Path 1 6 := fun t => row (c t)

theorem valid : plan.Valid 1 := by
  constructor <;> decide +kernel

theorem legal (past : List (Observed 1)) : ready plan (menu 1) (choose past) = true := by
  change ready plan (menu 1) (choose []) = true
  decide +kernel

set_option maxHeartbeats 2000000 in
theorem verdict : ∀ c : Coins,
    (run plan (menu 1) choose (path c)).verdict = .block ↔ c = fun _ => true := by
  decide +kernel

noncomputable section

def coins : Law Coins where
  weight _ := 1 / 64
  nonneg _ := by norm_num
  total := by simp [Coins]

theorem chance : coins.prob (fun c => (run plan (menu 1) choose (path c)).verdict)
    .block = 1 / 64 := by
  simp [Law.prob, Law.piece, verdict, coins]

def earlier (t : Fin 6) (c : Coins) : Fin t.val → Bool :=
  fun i => c ⟨i.val, Nat.lt_trans i.isLt t.isLt⟩

theorem knows : Knows coins path earlier := by
  intro t c c' _ _ same j hj
  have e : c j = c' j := congrFun same ⟨j.val, hj⟩
  change observed (row (c j)) = observed (row (c' j))
  rw [e]

section Given
variable (t : Fin 6) (y : Fin t.val → Bool) (hy : 0 < coins.prob (earlier t) y)

/- The prefix-preserving involution is from the earlier OneCoin proof. -/
private def flip : Coins ≃ Coins :=
  Function.Involutive.toPerm (fun c => Function.update c t (!c t)) fun c => by simp

private theorem flip_weight (c : Coins) :
    (coins.given (earlier t) y hy).weight (flip t c) =
      (coins.given (earlier t) y hy).weight c := by
  have same : earlier t (flip t c) = earlier t c := by
    funext i
    have ne : (⟨i.val, Nat.lt_trans i.isLt t.isLt⟩ : Fin 6) ≠ t := fun h =>
      absurd (congrArg Fin.val h) i.isLt.ne
    exact Function.update_of_ne ne _ _
  simp only [Law.given, Law.piece, same]
  rfl

theorem coin_fair : Fair (coins.given (earlier t) y hy) (fun c => path c t) := by
  intro e
  let Q := coins.given (earlier t) y hy
  have h : Q.prob (fun c => c t) e = Q.prob (fun c => !c t) e := by
    unfold Law.prob
    rw [← Equiv.sum_comp (flip t)]
    apply sum_congr rfl
    intro c _
    simp only [Law.piece, Q, flip_weight t y hy c]
    simp [flip]
  have h' : Q.prob (fun c => c t) e + Q.prob (fun c => !c t) e = 1 := by
    rw [Law.prob, Law.prob, ← sum_add_distrib, ← Q.total]
    apply sum_congr rfl
    intro c _
    cases he : c t <;> cases e <;> simp [Law.piece, he]
  change Q.prob (fun c => c t) e = 1 / 2
  linarith

theorem independent : Within (coins.given (earlier t) y hy) (fun c => path c t)
    (coin_fair t y hy) := by
  intro e xs
  rw [Fin.prod_univ_one]
  unfold Law.prob
  apply sum_congr rfl
  intro c _
  have h : (path c t).truth = xs ↔ (path c t).truth 0 = xs 0 := by
    constructor
    · exact fun he => congrFun he 0
    · intro he
      funext i
      rw [Subsingleton.elim i 0, he]
  simp only [Law.piece, h]

theorem mean (e : Order) :
    meanDiff (inOrder (coins.given (earlier t) y hy) (fun c => path c t)
      (coin_fair t y hy) e) (fun c => (path c t).truth) =
      (diff ((row e).truth 0) : ℝ) := by
  simp only [meanDiff, Fin.sum_univ_one, Nat.cast_one, div_one]
  let Q := coins.given (earlier t) y hy
  rw [← (inOrder Q (fun c => path c t) (coin_fair t y hy) e).E_const (diff ((row e).truth 0) : ℝ)]
  apply Law.given_congr
  intro c hc
  change c t = e at hc
  simp [path, hc]

end Given

theorem draws : Draws coins path earlier := ⟨knows, coin_fair, independent⟩

theorem at_half (t : Fin 6) (y : Fin t.val → Bool) (hy : 0 < coins.prob (earlier t) y) :
    conditionalLoss draws t y hy = (plan.m : ℝ) := by
  unfold conditionalLoss loss
  simp only [draws, mean]
  norm_num [row, diff, plan]

end
end Arci.Witness

namespace Arci
open Witness

/-- A law attaining a nonzero probability of a wrong BLOCK at the margin. -/
theorem not_empty :
    plan.Valid 1 ∧ (∀ past, ready plan (menu 1) (choose past) = true) ∧
    Draws coins path earlier ∧
    (∀ t x (hx : 0 < coins.prob (earlier t) x), conditionalLoss draws t x hx = (plan.m : ℝ)) ∧
    coins.prob (fun c => (run plan (menu 1) choose (path c)).verdict) .block = 1 / 64 ∧
    0 < coins.prob (fun c => (run plan (menu 1) choose (path c)).verdict) .block :=
  ⟨valid, legal, draws, at_half, chance, by rw [chance]; norm_num⟩

end Arci
