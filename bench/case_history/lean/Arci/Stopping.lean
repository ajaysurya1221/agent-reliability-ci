import Arci.Sequential

/-!
# Assumptions only while a campaign is open

This strengthening permits arbitrary padding after a terminal verdict. The
first-decision convention ensures that post-decision results cannot affect
the event of interest, even if a later account crosses in a diagnostic replay.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
variable {n : Nat} {p : Plan}

/-- Until a decision, use the capped process from the crossing proof. At a
decision, pay the threshold only to the winning side, then freeze that payout. -/
def payout (s : Side) (st : State n) : ℝ :=
  if st.verdict = .inconclusive then capital s st
  else if st.verdict = s.claim then (threshold : ℝ)
  else 0

theorem payout_nonneg (s : Side) (st : State n) : 0 ≤ payout s st := by
  unfold payout
  split
  · exact capital_nonneg s st
  · split
    · exact Nat.cast_nonneg _
    · exact le_rfl

theorem payout_won (s : Side) (st : State n) (win : st.verdict = s.claim) :
    payout s st = threshold := by
  cases s <;> simp [payout, win, Side.claim]

theorem payout_le (p : Plan) (s : Side) (st : State n) (r : Observed n)
    (active : st.verdict = .inconclusive) :
    payout s (advance p st r) ≤ capital s (advance p st r) := by
  unfold payout
  split
  · exact le_rfl
  · split
    · next win =>
      have prev : st.verdict ≠ s.claim := by cases s <;> simp [active, Side.claim]
      obtain ⟨_, crossed, _⟩ := (advance_claim p st r s win).resolve_left prev
      rw [capital, if_pos crossed]
    · exact capital_nonneg _ _

/-- Only positive-probability histories with no decision have to meet the assumptions. -/
def WhileOpen (p : Plan) (s : Side) (P : Law (Path n p.k)) : Prop :=
  ∀ (t : Fin p.k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
    (replay p (stream y) t.val).verdict = .inconclusive →
      (P.given (past t) y hy).Independent (fun xs => (xs t).1) ∧
      Null s p (conditionalLoss P t y hy)

theorem payout_step (valid : p.Valid n) (s : Side) (P : Law (Path n p.k))
    (assumptions : WhileOpen p s P) : StepBound p P (payout s) := by
  intro t y hy st
  let Q := P.given (past t) y hy
  by_cases active : st.verdict = .inconclusive
  · obtain ⟨hi, hn⟩ := assumptions t y hy active
    calc
      _ ≤ Q.E (fun xs => capital s (advance p st (observed (xs t)))) :=
        Q.E_mono (fun xs => payout_le _ _ _ _ active)
      _ ≤ capital s st := capital_step valid s st Q (fun xs => xs t) hi hn
      _ = payout s st := by rw [payout, if_pos active]
  · have frozen (xs : Path n p.k) : payout s (advance p st (observed (xs t))) = payout s st := by
      simp only [payout, advance_locked _ _ _ active, if_neg active]
    simp only [frozen, Law.E_const, le_refl]

theorem wrong_while_open (valid : p.Valid n) (s : Side) (P : Law (Path n p.k))
    (assumptions : WhileOpen p s P) :
    P.prob (fun xs => (run p xs).verdict) s.claim ≤ (1 : ℝ) / 40 := by
  have hpos : (0 : ℝ) < threshold := by
    exact_mod_cast (show 0 < threshold by decide)
  apply le_of_mul_le_mul_right _ hpos
  calc
    _ ≤ P.E (fun xs => payout s (run p xs)) :=
      P.event_le _ _ _ _ (fun xs => payout_nonneg _ _) fun xs h => (payout_won s _ h).ge
    _ ≤ payout s (initial n) :=
      iterate_bound p P _ (payout_step valid s P assumptions) p.k le_rfl
    _ = _ := threshold_value s n

end
end Arci
