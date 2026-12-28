import Arci.Kernel
import Arci.Known

/-!
# One coin for a whole round is not enough

ARCI runs a round in one order: first all cases with one version, then all cases with the other
one. The order works like the toss of one coin for the whole round. This file has an example where
that coin is fair and the mean loss is exactly the margin in every round, but each verdict has a
chance above 1/40.

There are 40 cases, 6 rounds and a margin of 1/20. No pair gets lost.

* In a good half of a round, the old version passes all 40 cases. The new version passes all of
  them except the cases 0 and 1.
* In a bad half, the cases 10 to 33 fail as well, for both versions.
* In round 1 both halves are good. In the rounds 2 to 6 the first half is bad and the second half
  is good.
* Heads: the old version runs in the first half. Tails: the new version runs in the first half.

So in each kind of half, the new version passes 2 of 40 cases less. That is the margin, so both
verdicts are wrong. But the version in the bad half looks much worse. The rule says PASS if all
coins from round 2 on show heads, and BLOCK if all of them show tails. Each has a chance of 1/32.

The condition that fails is the independence of the pairs: 24 cases go right or wrong together. If
the coin of the round itself counts as known, the pairs are independent, but then the mean loss
jumps from one side of the margin to the other. With one coin for each case the limit holds, see
`Arci/Coins.lean`.

Lean counts the rounds from 0 to 5, so round 1 of this text is round 0 below.
-/
set_option autoImplicit false

namespace Arci.OneCoin
open Finset

/-! ## The example -/

/-- 6 rounds and a margin of 1/20. -/
def plan : Plan := ⟨6, 1, 20⟩

/-- Does the old version pass this case, in a good or in a bad half? -/
def oldPasses (good : Bool) (case : Nat) : Bool := good || !decide (10 ≤ case ∧ case < 34)

/-- The new version fails the cases 0 and 1 as well. -/
def newPasses (good : Bool) (case : Nat) : Bool := oldPasses good case && !decide (case < 2)

/-- Only the first round has a good first half. The second half is always good. -/
def firstHalfGood (t : Fin 6) : Bool := decide (t = 0)

/-- The results of round `t`. With heads, the old version runs in the first half and the new one in
the second half. With tails it is the other way round. No pair gets lost. -/
def round (t : Fin 6) (heads : Bool) : Round 40 :=
  (fun i =>
    if heads then (oldPasses (firstHalfGood t) i, newPasses true i)
    else (oldPasses true i, newPasses (firstHalfGood t) i),
   fun _ => false)

/-- The campaign for a row of six coins, one for each round. -/
def path (coins : Fin 6 → Bool) : Path 40 plan.k := fun t => round t (coins t)

/-- In a good and in a bad half, the new version passes 2 of 40 cases less. -/
theorem two_cases_less (good : Bool) :
    ∑ i : Fin 40, (oldPasses good i).toNat = ∑ i : Fin 40, (newPasses good i).toNat + 2 := by
  revert good
  decide

/-- From round 2 on, the new version is 22 cases better with heads and 26 cases worse with
tails. -/
theorem looks_like :
    ∑ i, diff ((round 1 true).1 i) = 22 ∧ ∑ i, diff ((round 1 false).1 i) = -26 := by
  decide

/-! ## The verdicts of all paths

The first coin changes nothing, so there are 32 different paths. The kernel computes all of them.
Paths that begin with the same coins share the work. -/

theorem round_first (a b : Bool) : round 0 a = round 0 b := by
  cases a <;> cases b <;> rfl

theorem round_later (t : Fin 6) (ht : t ≠ 0) (heads : Bool) : round t heads = round 1 heads := by
  simp [round, firstHalfGood, ht]

/-- The state after round 1. -/
def start : State 40 := Kernel.advance plan (initial 40) (observed (round 0 true))

/-- The state after one more round. -/
def step (st : State 40) (heads : Bool) : State 40 :=
  Kernel.advance plan st (observed (round 1 heads))

/-- PASS after heads only, BLOCK after tails only, and no verdict after all other coins. -/
def expected (allHeads allTails : Bool) : Verdict :=
  if allHeads then .pass else if allTails then .block else .inconclusive

/-- Do all ways in which `r` more coins can fall end with the expected verdict? The two flags say
if the coins up to now were all heads or all tails. -/
def check : Nat → State 40 → Bool → Bool → Bool
  | 0, st, allHeads, allTails => decide (st.verdict = expected allHeads allTails)
  | r + 1, st, allHeads, allTails =>
    check r (step st true) allHeads false && check r (step st false) false allTails

theorem check_succ (r : Nat) (st : State 40) (allHeads allTails : Bool) :
    check (r + 1) st allHeads allTails =
      (check r (step st true) allHeads false && check r (step st false) false allTails) := rfl

private theorem check_heads_heads : check 3 (step (step start true) true) true false = true := by
  decide +kernel

private theorem check_heads_tails : check 3 (step (step start true) false) false false = true := by
  decide +kernel

private theorem check_tails_heads : check 3 (step (step start false) true) false false = true := by
  decide +kernel

private theorem check_tails_tails : check 3 (step (step start false) false) false true = true := by
  decide +kernel

theorem check_all : check 5 start true true = true := by
  rw [check_succ 4, check_succ 3, check_succ 3, check_heads_heads, check_heads_tails,
    check_tails_heads, check_tails_tails]
  rfl

/-- What `check` says about one row of coins. -/
theorem verdict_of_check (l : List Bool) : ∀ (st : State 40) (allHeads allTails : Bool),
    check l.length st allHeads allTails = true →
      (l.foldl step st).verdict = expected (allHeads && l.all id) (allTails && l.all not) := by
  induction l with
  | nil =>
    intro st allHeads allTails ok
    simpa [check] using ok
  | cons heads l ih =>
    intro st allHeads allTails ok
    simp only [List.length_cons, check, Bool.and_eq_true] at ok
    cases heads
    · simpa using ih _ _ _ ok.2
    · simpa using ih _ _ _ ok.1

/-- The coins from round 2 on. -/
def later (c : Fin 6 → Bool) : List Bool := [c 1, c 2, c 3, c 4, c 5]

theorem run_eq_steps (c : Fin 6 → Bool) : run plan (path c) = (later c).foldl step start := by
  have at_ (t : Fin 6) : stream (path c) t.val = round t (c t) := stream_index (path c) t
  let go (st : State 40) (t : Fin 6) : State 40 :=
    Kernel.advance plan st (observed (stream (path c) t.val))
  rw [← Kernel.run_eq]
  change go (go (go (go (go (go (initial 40) 0) 1) 2) 3) 4) 5 = _
  simp only [go, at_, round_first (c 0) true, round_later 2 (by decide),
    round_later 3 (by decide), round_later 4 (by decide), round_later 5 (by decide)]
  rfl

/-- The verdict of `Arci.run` for each row of six coins. -/
theorem verdict_eq (c : Fin 6 → Bool) :
    (run plan (path c)).verdict = expected ((later c).all id) ((later c).all not) := by
  rw [run_eq_steps]
  simpa using verdict_of_check (later c) start true true check_all

/-! ## The chances for six fair, independent coins -/

noncomputable section

/-- Six fair, independent coins: each of the 64 rows has the same chance. -/
def coins : Law (Fin 6 → Bool) where
  weight _ := 1 / 64
  nonneg _ := by norm_num
  total := by simp

private theorem chance_of_two (v : Verdict)
    (two : (univ.filter fun c => expected ((later c).all id) ((later c).all not) = v).card = 2) :
    coins.prob (fun c => (run plan (path c)).verdict) v = 1 / 32 := by
  simp only [Law.prob, Law.piece, verdict_eq, coins]
  rw [← sum_filter, sum_const, two]
  norm_num

/-- The chance of PASS is exactly 1/32. -/
theorem chance_pass : coins.prob (fun c => (run plan (path c)).verdict) .pass = 1 / 32 :=
  chance_of_two .pass (by decide)

/-- The chance of BLOCK is exactly 1/32. -/
theorem chance_block : coins.prob (fun c => (run plan (path c)).verdict) .block = 1 / 32 :=
  chance_of_two .block (by decide)

/-! ## One round, given the earlier coins -/

/-- The coins of the rounds before round `t`. -/
def earlier (t : Fin 6) (c : Fin 6 → Bool) : Fin t.val → Bool :=
  fun i => c ⟨i.val, Nat.lt_trans i.isLt t.isLt⟩

/-- The earlier coins fix all that the rule has seen, as `Arci/Known.lean` asks for. -/
theorem knows_earlier : Knows path earlier := by
  intro t c c' same j hj
  have coin : c j = c' j := congrFun same ⟨j.val, hj⟩
  change observed (round j (c j)) = observed (round j (c' j))
  rw [coin]

section Given
variable (t : Fin 6) (y : Fin t.val → Bool) (hy : 0 < coins.prob (earlier t) y)

/-- Turn the coin of round `t` over. -/
private def flip : (Fin 6 → Bool) ≃ (Fin 6 → Bool) :=
  Function.Involutive.toPerm (fun c => Function.update c t (!c t)) fun c => by simp

private theorem flip_weight (c : Fin 6 → Bool) :
    (coins.given (earlier t) y hy).weight (flip t c) =
      (coins.given (earlier t) y hy).weight c := by
  have same : earlier t (flip t c) = earlier t c := by
    funext i
    have ne : (⟨i.val, Nat.lt_trans i.isLt t.isLt⟩ : Fin 6) ≠ t := fun h =>
      absurd (congrArg Fin.val h) i.isLt.ne
    exact Function.update_of_ne ne _ _
  simp only [Law.given, Law.piece, same]
  rfl

/-- The expected value of anything that depends only on the coin of round `t`. -/
theorem E_coin (f : Bool → ℝ) :
    (coins.given (earlier t) y hy).E (fun c => f (c t)) = (f true + f false) / 2 := by
  let Q := coins.given (earlier t) y hy
  have turned : Q.E (fun c => f (c t)) = Q.E (fun c => f (!c t)) := by
    unfold Law.E
    rw [← Equiv.sum_comp (flip t)]
    apply sum_congr rfl
    intro c _
    change (coins.given (earlier t) y hy).weight (flip t c) * _ = _
    rw [flip_weight]
    simp [Q, flip]
  have both : Q.E (fun c => f (c t)) + Q.E (fun c => f (!c t)) = f true + f false := by
    rw [← Q.E_add, ← Q.E_const (f true + f false)]
    congr 1
    funext c
    cases c t <;> simp [add_comm]
  change Q.E _ = _
  linarith

theorem prob_coin {α : Type} [DecidableEq α] (g : Bool → α) (a : α) :
    (coins.given (earlier t) y hy).prob (fun c => g (c t)) a =
      ((if g true = a then 1 else 0) + (if g false = a then 1 else 0)) / 2 := by
  rw [← E_coin t y hy (fun b => if g b = a then 1 else 0)]
  simp [Law.prob, Law.piece, Law.E]

/-- Given the earlier coins, the coin of the round is fair. -/
theorem coin_fair (heads : Bool) :
    (coins.given (earlier t) y hy).prob (fun c => c t) heads = 1 / 2 := by
  have half := prob_coin t y hy id heads
  simp only [id] at half
  rw [half]
  cases heads <;> simp

/-- Given the earlier coins, the mean loss of the round is exactly the margin. -/
theorem loss_eq :
    (coins.given (earlier t) y hy).meanLoss (fun c => (path c t).1) = plan.margin := by
  have all : ∀ t : Fin 6,
      ∑ i, (diff ((round t true).1 i) + diff ((round t false).1 i)) = -4 := by decide
  have total : ∑ i, ((diff ((round t true).1 i) : ℝ) + (diff ((round t false).1 i) : ℝ)) = -4 := by
    exact_mod_cast all t
  have each : ∀ i, (coins.given (earlier t) y hy).E (fun c => (diff ((path c t).1 i) : ℝ)) =
      ((diff ((round t true).1 i) : ℝ) + (diff ((round t false).1 i) : ℝ)) / 2 := fun i =>
    E_coin t y hy fun heads => (diff ((round t heads).1 i) : ℝ)
  simp only [Law.meanLoss, each]
  rw [← sum_div, total]
  norm_num [Plan.margin, plan]

/-- Given the earlier coins, the pairs of each round from round 2 on are not independent. The
results with heads have a chance of 1/2. If the 24 cases that fail in a bad half were independent,
that chance would be 1/2 to the power of 24. -/
theorem not_independent (ht : t ≠ 0) :
    ¬ (coins.given (earlier t) y hy).Independent (fun c => (path c t).1) := by
  intro independent
  have eq := independent (round 1 true).1
  have joint : (coins.given (earlier t) y hy).prob (fun c => (path c t).1) (round 1 true).1 =
      1 / 2 := by
    have differ : (round 1 false).1 ≠ (round 1 true).1 := fun h =>
      absurd (congrFun h 10) (by decide)
    have half := prob_coin t y hy (fun heads => (round 1 heads).1) (round 1 true).1
    simp only [differ, if_true, if_false] at half
    rw [show (fun c => (path c t).1) = fun c => (round 1 (c t)).1 from
      funext fun c => by rw [← round_later t ht]; rfl, half]
    norm_num
  have single (i : Fin 40) : (coins.given (earlier t) y hy).prob (fun c => (path c t).1 i)
      ((round 1 true).1 i) = if 10 ≤ i.val ∧ i.val < 34 then 1 / 2 else 1 := by
    have same : ∀ i : Fin 40, (round 1 false).1 i = (round 1 true).1 i ↔
        ¬ (10 ≤ i.val ∧ i.val < 34) := by decide
    rw [show (fun c => (path c t).1 i) = fun c => (round 1 (c t)).1 i from
      funext fun c => by rw [← round_later t ht]; rfl,
      prob_coin t y hy (fun heads => (round 1 heads).1 i) ((round 1 true).1 i)]
    simp only [same, if_true]
    split <;> simp_all
  rw [joint] at eq
  simp only [single] at eq
  rw [prod_ite, prod_const, prod_const_one,
    show (univ.filter fun i : Fin 40 => 10 ≤ i.val ∧ i.val < 34).card = 24 by decide] at eq
  norm_num at eq

end Given

/-- **With one coin for a whole round, the limit does not hold.** The law is that of six fair,
independent coins, and the verdicts are those of `Arci.run`. Given the earlier coins, each coin is
fair, and the mean loss of each round is exactly the margin. So PASS and BLOCK are both wrong. Each
of them has a chance of 1/32, and that is more than 1/40. Given the earlier coins, the pairs of
each round from round 2 on are not independent. -/
theorem one_coin_for_all_cases :
    (∀ (t : Fin 6) (y : Fin t.val → Bool) (hy : 0 < coins.prob (earlier t) y),
      (coins.given (earlier t) y hy).prob (fun c => c t) true = 1 / 2 ∧
      (coins.given (earlier t) y hy).prob (fun c => c t) false = 1 / 2 ∧
      (coins.given (earlier t) y hy).meanLoss (fun c => (path c t).1) = plan.margin ∧
      (t ≠ 0 → ¬ (coins.given (earlier t) y hy).Independent (fun c => (path c t).1))) ∧
    coins.prob (fun c => (run plan (path c)).verdict) .pass = 1 / 32 ∧
    coins.prob (fun c => (run plan (path c)).verdict) .block = 1 / 32 ∧
    (1 : ℝ) / 40 < 1 / 32 :=
  ⟨fun t y hy => ⟨coin_fair t y hy true, coin_fair t y hy false, loss_eq t y hy,
      not_independent t y hy⟩,
    chance_pass, chance_block, by norm_num⟩

end
end Arci.OneCoin
