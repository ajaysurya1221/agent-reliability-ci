import Arci.Example
import Arci.Trace

/-!
# Both accounts can cross in the same round

The verdicts section leaves this possibility open. Here one case suffices
even with loss exactly at the margin. Each round uses two fresh fair bits,
one for the order and one for the result under the new-first order.
-/
set_option autoImplicit false

namespace Arci.Double
open Finset
open Witness (Coins)

def plan : Plan := ⟨6, 1/4⟩

def bet : OrderBet 1 :=
  ⟨fun e => .list ⟨fun _ => !e, fun _ => false⟩, fun e => if e then (2*P : ℕ) else 0⟩

def choose : Strategy 1 (Bet 1) := fun _ _ => .bet 0 0 (.forecast bet) none

def row (e x : Bool) : Round 1 := ⟨e, fun _ => (true, e || x), fun _ => false⟩

abbrev Sample := Coins × Coins

def path (w : Sample) : Path 1 6 := fun t => row (w.1 t) (w.2 t)

def past (t : Fin 6) (w : Sample) := (Witness.earlier t w.1, Witness.earlier t w.2)

theorem valid : plan.Valid 1 := by
  constructor <;> decide +kernel

theorem legal (xs : List (Observed 1)) : ready plan (menu 1) (choose xs) = true := by
  change ready plan (menu 1) (choose []) = true
  decide +kernel

noncomputable section

def law : Law Sample where
  weight _ := 1/4096
  nonneg _ := by norm_num
  total := by norm_num [Sample, Coins]

theorem knows : Knows law path past := by
  intro t w v _ _ same j hj
  have eo : w.1 j = v.1 j := congrFun (congrArg Prod.fst same) ⟨j.val, hj⟩
  have ex : w.2 j = v.2 j := congrFun (congrArg Prod.snd same) ⟨j.val, hj⟩
  rw [path, path, eo, ex]

private def flip (t : Fin 6) : Coins ≃ Coins :=
  Function.Involutive.toPerm (fun c => Function.update c t (!c t)) fun c => by simp

private theorem past_flip (t : Fin 6) (c : Coins) :
    Witness.earlier t (flip t c) = Witness.earlier t c := by
  funext i
  have ne : (⟨i.val, Nat.lt_trans i.isLt t.isLt⟩ : Fin 6) ≠ t := fun h =>
    absurd (congrArg Fin.val h) i.isLt.ne
  exact Function.update_of_ne ne _ _

private theorem half (Q : Law Sample) (bit : Sample → Bool) (f : Sample ≃ Sample)
    (keep : ∀ w, Q.weight (f w) = Q.weight w) (swap : ∀ w, bit (f w) = !bit w)
    (e : Bool) : Q.prob bit e = 1/2 := by
  have eq : Q.prob bit e = Q.prob (fun w => !bit w) e := by
    unfold Law.prob
    rw [← Equiv.sum_comp f]
    apply sum_congr rfl
    intro w _
    simp only [Law.piece, keep, swap]
  have add : Q.prob bit e + Q.prob (fun w => !bit w) e = 1 := by
    rw [Law.prob, Law.prob, ← sum_add_distrib, ← Q.total]
    apply sum_congr rfl
    intro w _
    cases h : bit w <;> cases e <;> simp [Law.piece, h]
  linarith

variable (t : Fin 6) (x : (Fin t.val → Bool) × (Fin t.val → Bool)) (hx : 0 < law.prob (past t) x)

theorem fair : Fair (law.given (past t) x hx) (fun w => path w t) := by
  refine half _ (fun w => w.1 t) (Equiv.prodCongr (flip t) (Equiv.refl _)) ?_ ?_
  · intro w
    simp only [Law.given, Law.piece, past, Equiv.prodCongr_apply, Equiv.refl_apply, Prod.map, past_flip]
    rfl
  · intro w
    simp [flip]

theorem result_fair (e : Bool) (b : Bool) :
    (inOrder (law.given (past t) x hx) (fun w => path w t) (fair t x hx) e).prob
      (fun w => w.2 t) b = 1/2 := by
  refine half _ _ (Equiv.prodCongr (Equiv.refl _) (flip t)) ?_ ?_ b
  · intro w
    simp only [inOrder, Law.given, Law.piece, past, path, row,
      Equiv.prodCongr_apply, Equiv.refl_apply, Prod.map, past_flip]
    rfl
  · intro w
    simp [flip]

theorem within : Within (law.given (past t) x hx) (fun w => path w t) (fair t x hx) := by
  intro e xs
  rw [Fin.prod_univ_one]
  unfold Law.prob
  apply sum_congr rfl
  intro w _
  have h : (path w t).truth = xs ↔ (path w t).truth 0 = xs 0 := by
    constructor
    · exact fun he => congrFun he 0
    · intro he
      funext i
      rw [Subsingleton.elim i 0, he]
  simp only [Law.piece, h]

theorem draws : Draws law path past := ⟨knows, fair, within⟩

theorem mean (e : Bool) :
    meanDiff (inOrder (law.given (past t) x hx) (fun w => path w t) (fair t x hx) e)
      (fun w => (path w t).truth) = if e then 0 else -1/2 := by
  simp only [meanDiff, Fin.sum_univ_one, Nat.cast_one, div_one]
  let Q := law.given (past t) x hx
  let L := inOrder Q (fun w => path w t) (fair t x hx) e
  let f := fun b => (diff ((row e b).truth 0) : ℝ)
  have he : L.E (fun w => (diff ((path w t).truth 0) : ℝ)) =
      L.E (fun w => f (w.2 t)) := by
    apply Law.given_congr
    intro w hw
    change w.1 t = e at hw
    simp only [path, hw, f]
  rw [he, L.E_value (fun w => w.2 t) f]
  simp only [Fintype.sum_bool, L, Q, result_fair]
  cases e <;> norm_num [f, row, diff]

theorem at_quarter : conditionalLoss draws t x hx = (plan.m : ℝ) := by
  unfold conditionalLoss loss
  simp only [draws, mean]
  norm_num [plan]

end

private theorem paid : ∀ e x : Bool, ∀ s : Side,
    factor (menu 1) (offset 1 plan.m s) (choose [] s) e (seen s (observed (row e x))) =
      if e then 2*P else 0 := by
  intro e x s
  cases e <;> cases x <;> cases s <;> decide +kernel

/-- The extra bit cannot affect either account. -/
private theorem view_step (st : State 1) (e x : Bool) :
    reading (advance plan (menu 1) choose st (observed (row e x))) =
      if st.verdict = .running then
        let w := fun s => grow (st.balance s) (if e then 2*P else 0)
        ⟨st.round+1, st.lost, w .pass, w .block, judge 1 6 (st.round+1) st.lost w⟩
      else reading st := by
  have bal : nextBalance plan (menu 1) (choose st.history) st.balance (observed (row e x)) =
      fun s => grow (st.balance s) (if e then 2*P else 0) := by
    funext s
    exact congrArg (grow (st.balance s)) (paid e x s)
  simp only [advance, settle, legal, if_true, bal]
  split <;> rfl

private theorem view_congr {st st' : State 1} (h : reading st = reading st') (e x y : Bool) :
    reading (advance plan (menu 1) choose st (observed (row e x))) =
      reading (advance plan (menu 1) choose st' (observed (row e y))) := by
  have bal : st.balance = st'.balance := by
    funext s
    cases s
    · exact congrArg Reading.pass h
    · exact congrArg Reading.block h
  have hv : st.verdict = st'.verdict := congrArg Reading.verdict h
  have ht : st.round = st'.round := congrArg Reading.round h
  have hl : st.lost = st'.lost := congrArg Reading.lost h
  rw [view_step, view_step, bal, hv, ht, hl, h]

def outcome (w : Sample) := reading (run plan (menu 1) choose (path w))

theorem outcome_order (c a b : Coins) : outcome (c,a) = outcome (c,b) := by
  suffices h : ∀ t : ℕ, t ≤ 6 →
      reading (replay plan (menu 1) choose (stream (path (c,a))) t) =
      reading (replay plan (menu 1) choose (stream (path (c,b))) t) from h 6 le_rfl
  intro t
  induction t with
  | zero => exact fun _ => rfl
  | succ t ih =>
    intro ht
    rw [replay, replay, stream_index _ ⟨t, ht⟩, stream_index _ ⟨t, ht⟩]
    exact view_congr (ih (Nat.le_of_succ_le ht)) _ _ _

set_option maxHeartbeats 3000000 in
private theorem canonical : ∀ c : Coins, outcome (c, fun _ => false) =
    if c = fun _ => true then ⟨6,0,64*P,64*P,.block⟩ else ⟨6,0,0,0,.inconclusive⟩ := by
  decide +kernel

theorem final_reading (w : Sample) : outcome w =
    if w.1 = fun _ => true then ⟨6,0,64*P,64*P,.block⟩ else ⟨6,0,0,0,.inconclusive⟩ := by
  obtain ⟨c,a⟩ := w
  rw [outcome_order c a (fun _ => false)]
  exact canonical c

def both (w : Sample) : Bool :=
  decide (threshold ≤ (outcome w).pass ∧ threshold ≤ (outcome w).block ∧
    (outcome w).verdict = .block)

theorem both_iff (w : Sample) : both w = true ↔ w.1 = fun _ => true := by
  rw [both, final_reading]
  split <;> simp_all [threshold, P]

theorem chance : law.prob both true = 1/64 := by
  rw [Law.prob, Fintype.sum_prod_type]
  simp [Law.piece, both_iff, law, Coins]
  norm_num

/-- The simultaneous-crossing event has positive mass under the full
hypotheses at the margin, on the smallest case count and round cap. -/
theorem simultaneous :
    plan.Valid 1 ∧ (∀ xs, ready plan (menu 1) (choose xs) = true) ∧
    Draws law path past ∧
    (∀ t x (hx : 0 < law.prob (past t) x), conditionalLoss draws t x hx = (plan.m : ℝ)) ∧
    law.prob both true = 1/64 :=
  ⟨valid, legal, draws, at_quarter, chance⟩

end Arci.Double
