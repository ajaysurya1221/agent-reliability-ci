import Cases.FairDraws
import Cases.Limit

/-!
# The conditions can be met

Two small campaigns with the real numbers S, U and 40. In both, the conditions hold, the mean loss
is exactly the margin, and a wrong PASS has a chance above 0. So the theorems are about something.
The first campaign is steady. In the second one the loss changes from pair to pair.
-/
set_option autoImplicit false
namespace Cases.Example
open Finset
open scoped Classical

/-- One account for each side, all tickets 1, and a look after each pair. -/
def small (margin : ℚ) (most stake : ℕ) : Rule 2 where
  margin := margin
  most := most
  allowed := 0
  accounts _ := 1
  stake s _ := match s with
    | .pass => stake
    | .block => 1
  weight _ _ := 1
  tickets _ := ⟨fun _ => 1, fun _ _ _ => 1, fun _ => Nat.le_refl 1, fun _ _ _ => Nat.le_refl 1⟩
  groupEnds _ := true
  outage _ := .none

/-- If each PASS comes after the last pair, and the mean loss of all pairs is the margin, then each
PASS is wrong. So its chance is a matter of counting the courses. -/
theorem chance_of_wrong (margin : ℚ) (most stake : ℕ) (result : ℕ → Draw → Result)
    (late : ∀ ω : Fin most → Draw,
      let last := run (small margin most stake) (drawnPair result ω) most
      last.verdict = .pass → last.seen.length = most)
    (mean : ∀ ω, (fair most result).meanLoss .pass most ω = margin) :
    (fair most result).law.chance ((fair most result).Wrong (small margin most stake) .pass) =
      (univ.filter fun ω : Fin most → Draw =>
        (run (small margin most stake) (drawnPair result ω) most).verdict = .pass).card /
        4 ^ most := by
  rw [fair_chance]
  congr 3
  apply filter_congr
  intro ω _
  constructor
  · intro h; exact h.1
  · intro h
    refine ⟨h, ?_⟩
    change (margin : ℝ) ≤ (fair most result).meanLoss .pass
      (run (small margin most stake) (drawnPair result ω) most).seen.length ω
    rw [late ω h, mean ω]

/-! ## The loss stays the same -/

/-- At most 3 pairs, and a margin of 1/2. -/
def rule : Rule 2 := small (1 / 2) 3 9000000

/-- The new version passes and the old one fails only if case 0 is drawn and the old version runs
first. In the other three laws it is the other way round. -/
def result (_ : ℕ) (d : Draw) : Result :=
  some (if d = (0, true) then (false, true) else (true, false))

noncomputable def world : World 2 (Fin 3 → Draw) (List (Report 2)) := fair 3 result

/-- The rule is a valid one, the conditions hold, both losses of each pair are the margin, and a
wrong PASS has a chance of exactly 1/64. It comes if the first law is drawn three times. -/
theorem not_empty :
    rule.Valid ∧ world.Always rule ∧
    (∀ s ω t, t < 3 → world.loss s t ω = rule.margin) ∧
    world.law.chance (world.Wrong rule .pass) = 1 / 64 := by
  have loss (s : Side) (ω : Fin 3 → Draw) (t : ℕ) (ht : t < 3) : world.loss s t ω = 1 / 2 := by
    have e : ∑ d, counted s (result t d) = -2 := by
      change ∑ d, counted s (result 0 d) = -2
      cases s <;> decide +kernel
    rw [world, fair_loss result s ht, e]
    norm_num
  have mean (ω : Fin 3 → Draw) : world.meanLoss .pass 3 ω = (1 / 2 : ℚ) := by
    unfold World.meanLoss
    rw [sum_congr rfl fun j hj => loss .pass ω j (mem_range.mp hj)]
    norm_num
  have count : (univ.filter fun ω : Fin 3 → Draw =>
      (run (small (1 / 2) 3 9000000) (drawnPair result ω) 3).verdict = .pass).card = 1 := by
    decide +kernel
  refine ⟨⟨by decide +kernel, by decide +kernel, ?_, ?_⟩,
    fair_always result le_rfl fun _ _ => rfl, ?_, ?_⟩
  · intro s; cases s <;> decide +kernel
  · intro s; cases s <;> decide +kernel
  · intro s ω t ht
    rw [loss s ω t ht]
    norm_num [rule, small]
  · refine (chance_of_wrong _ 3 _ result (by decide +kernel) mean).trans ?_
    rw [count]
    norm_num

/-! ## The loss changes -/

/-- At most 4 pairs, and a margin of 3/8. -/
def unevenRule : Rule 2 := small (3 / 8) 4 9999999

/-- As before in the first and the third pair. In the second and the fourth pair, both versions pass
if case 0 is drawn and the new version runs first. -/
def unevenResult (t : ℕ) (d : Draw) : Result :=
  if t % 2 = 1 ∧ d = (0, false) then some (true, true) else result t d

noncomputable def unevenWorld : World 2 (Fin 4 → Draw) (List (Report 2)) := fair 4 unevenResult

/-- The loss is 1/2 in the first and the third pair, and 1/4 in the second and the fourth one. So
two of the losses are below the margin. But the mean loss of all four is exactly the margin, and a
PASS comes only after the last pair. So it is wrong, and its chance is exactly 3/256. `every_pair`
says nothing about this campaign. `random_cases` does, because it is about the mean loss. -/
theorem uneven :
    unevenRule.Valid ∧ unevenWorld.Always unevenRule ∧
    (∀ s ω t, t < 4 → unevenWorld.loss s t ω = if t % 2 = 0 then 1 / 2 else 1 / 4) ∧
    unevenWorld.law.chance (unevenWorld.Wrong unevenRule .pass) = 3 / 256 := by
  have loss (s : Side) (ω : Fin 4 → Draw) (t : ℕ) (ht : t < 4) :
      unevenWorld.loss s t ω = if t % 2 = 0 then 1 / 2 else 1 / 4 := by
    have e : ∑ d, counted s (unevenResult t d) = if t % 2 = 0 then -2 else -1 := by
      revert t
      cases s <;> decide +kernel
    rw [unevenWorld, fair_loss unevenResult s ht, e]
    split_ifs <;> norm_num
  have mean (ω : Fin 4 → Draw) : unevenWorld.meanLoss .pass 4 ω = (3 / 8 : ℚ) := by
    unfold World.meanLoss
    rw [sum_congr rfl fun j hj => loss .pass ω j (mem_range.mp hj)]
    norm_num [sum_range_succ]
  have count : (univ.filter fun ω : Fin 4 → Draw =>
      (run (small (3 / 8) 4 9999999) (drawnPair unevenResult ω) 4).verdict = .pass).card = 3 := by
    decide +kernel
  refine ⟨⟨by decide +kernel, by decide +kernel, ?_, ?_⟩,
    fair_always unevenResult le_rfl fun _ _ => rfl, loss, ?_⟩
  · intro s; cases s <;> decide +kernel
  · intro s; cases s <;> decide +kernel
  · refine (chance_of_wrong _ 4 _ unevenResult (by decide +kernel) mean).trans ?_
    rw [count]
    norm_num

end Cases.Example
