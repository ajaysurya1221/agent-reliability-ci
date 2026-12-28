import Arci.Round

/-!
# From conditional one-step bounds to a bound at all the registered looks

A path is the entire sequence of latent grade pairs and loss masks. An arbitrary
law on these paths has no temporal factorization requirement. Conditioning is
on the full prefix, including the grades of every pair previously lost.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
variable {n k : Nat} {p : Plan}

/-- The t completed rounds, including all masks. Index t is the next round. -/
def past (t : Fin k) (xs : Path n k) : Path n t.val :=
  fun i => xs ⟨i.val, Nat.lt_trans i.isLt t.isLt⟩

theorem stream_index (xs : Path n k) (t : Fin k) : stream xs t.val = xs t := by
  simp [stream]

theorem replay_past (p : Plan) (xs : Path n k) (t : Fin k) :
    replay p (stream xs) t.val = replay p (stream (past t xs)) t.val := by
  apply replay_congr
  intro i hi
  simp [stream, past, hi, Nat.lt_trans hi t.isLt]

/-- Joint point masses of the latent pairs factor on every positive-mass history.
No restriction is placed on the conditional law of the current mask. -/
def IndependentRounds (P : Law (Path n k)) : Prop :=
  ∀ (t : Fin k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
    (P.given (past t) y hy).Independent (fun xs => (xs t).1)

/-- Includes the latent old and new results even when the current mask hides them. -/
def conditionalLoss (P : Law (Path n k)) (t : Fin k) (y : Path n t.val)
    (hy : 0 < P.prob (past t) y) : ℝ :=
  (P.given (past t) y hy).meanLoss (fun xs => (xs t).1)

def NullRounds (p : Plan) (s : Side) (P : Law (Path n p.k)) : Prop :=
  ∀ (t : Fin p.k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
    Null s p (conditionalLoss P t y hy)

/-- Follow the actual wealth until the first crossing. Then keep exactly
the threshold, discarding the overshoot. This variable is only for the proof. -/
def capital (s : Side) (st : State n) : ℝ :=
  if (st.book s).crossed then (threshold : ℝ) else ((st.book s).money.total : ℝ)

theorem capital_nonneg (s : Side) (st : State n) : 0 ≤ capital s st := by
  unfold capital
  split <;> exact Nat.cast_nonneg _

theorem threshold_value (s : Side) (n : Nat) :
    capital s (initial n) = (1 : ℝ) / 40 * threshold := by
  change ((unit + 3 * unit : Nat) : ℝ) = 1 / 40 * ((160 * unit : Nat) : ℝ)
  push_cast
  ring

/-- Stopping at a crossing preserves the one-round expectation inequality. -/
theorem capital_step {Ω : Type} [Fintype Ω] (valid : p.Valid n) (s : Side) (st : State n)
    (P : Law Ω) (R : Ω → Round n) (hi : P.Independent (fun ω => (R ω).1))
    (hn : Null s p (P.meanLoss (fun ω => (R ω).1))) :
    P.E (fun ω => capital s (advance p st (observed (R ω)))) ≤ capital s st := by
  by_cases crossed : (st.book s).crossed = true
  · have frozen (ω : Ω) : capital s (advance p st (observed (R ω))) = (threshold : ℝ) := by
      unfold capital
      rw [advance_crossed, crossed, Bool.true_or, if_pos rfl]
    simp only [frozen, Law.E_const]
    rw [capital, if_pos crossed]
  · rw [capital, if_neg crossed]
    refine le_trans (P.E_mono ?_) (wealth_expectation valid s st.t (st.book s) P R hi hn)
    intro ω
    rw [← advance_book]
    unfold capital
    split
    · next h =>
      rw [advance_crossed, Bool.or_eq_true, decide_eq_true_eq] at h
      exact Nat.cast_le.mpr (h.resolve_left crossed)
    · exact le_rfl

/-- A local inequality on every positive-mass fibre, using the executable
state calculated directly from the prefix. -/
def StepBound (p : Plan) (P : Law (Path n p.k)) (F : State n → ℝ) : Prop :=
  ∀ (t : Fin p.k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
    let st := replay p (stream y) t.val
    (P.given (past t) y hy).E (fun xs => F (advance p st (observed (xs t)))) ≤ F st

theorem conditional_step (p : Plan) (P : Law (Path n p.k)) (F : State n → ℝ)
    (step : StepBound p P F) (t : Fin p.k) (y : Path n t.val)
    (hy : 0 < P.prob (past t) y) :
    let Q := P.given (past t) y hy
    Q.E (fun xs => F (replay p (stream xs) (t.val + 1))) ≤
      Q.E (fun xs => F (replay p (stream xs) t.val)) := by
  intro Q
  let st := replay p (stream y) t.val
  have prior (xs : Path n p.k) (h : past t xs = y) : replay p (stream xs) t.val = st := by
    rw [replay_past p xs t, h]
  calc
    _ = Q.E (fun xs => F (advance p st (observed (xs t)))) := by
      apply P.given_congr (past t) y hy
      intro xs h
      rw [replay, prior xs h, stream_index]
    _ ≤ F st := step t y hy
    _ = Q.E (fun _ => F st) := (Q.E_const _).symm
    _ = _ := by
      apply P.given_congr (past t) y hy
      intro xs h
      rw [prior xs h]

theorem iterate_bound (p : Plan) (P : Law (Path n p.k)) (F : State n → ℝ)
    (step : StepBound p P F) (t : Nat) (ht : t ≤ p.k) :
    P.E (fun xs => F (replay p (stream xs) t)) ≤ F (initial n) := by
  induction t with
  | zero => simp [replay]
  | succ t ih =>
    refine le_trans ?_ (ih (Nat.le_of_succ_le ht))
    exact P.total_le (past ⟨t, ht⟩) (conditional_step p P F step ⟨t, ht⟩)

/-- A finite-horizon proof of the maximal inequality, without a stopping theorem. -/
theorem capital_bound (valid : p.Valid n) (s : Side) (P : Law (Path n p.k))
    (hi : IndependentRounds P) (hn : NullRounds p s P) (t : Nat) (ht : t ≤ p.k) :
    P.E (fun xs => capital s (replay p (stream xs) t)) ≤ capital s (initial n) := by
  refine iterate_bound p P (capital s) ?_ t ht
  intro i y hy st
  exact capital_step valid s st (P.given (past i) y hy) (fun xs => xs i) (hi i y hy) (hn i y hy)

/-- Any event implying a crossing at or before the registered last look. -/
theorem crossing_event_bound {α : Type} [DecidableEq α] (valid : p.Valid n)
    (s : Side) (P : Law (Path n p.k)) (hi : IndependentRounds P) (hn : NullRounds p s P)
    (X : Path n p.k → α) (a : α)
    (hit : ∀ xs, X xs = a → ((run p xs).book s).crossed = true) :
    P.prob X a ≤ (1 : ℝ) / 40 := by
  have hpos : (0 : ℝ) < threshold := by
    exact_mod_cast (show 0 < threshold by decide)
  apply le_of_mul_le_mul_right _ hpos
  calc
    _ ≤ P.E (fun xs => capital s (run p xs)) := by
      apply P.event_le X a _ _ (fun xs => capital_nonneg _ _)
      intro xs h
      rw [capital, if_pos (hit xs h)]
    _ ≤ capital s (initial n) := capital_bound valid s P hi hn p.k le_rfl
    _ = _ := threshold_value s n

theorem ever_crossed (valid : p.Valid n) (s : Side) (P : Law (Path n p.k))
    (hi : IndependentRounds P) (hn : NullRounds p s P) :
    P.prob (fun xs => ((run p xs).book s).crossed) true ≤ (1 : ℝ) / 40 :=
  crossing_event_bound valid s P hi hn _ _ (fun _ h => h)

theorem wrong_verdict (valid : p.Valid n) (s : Side) (P : Law (Path n p.k))
    (hi : IndependentRounds P) (hn : NullRounds p s P) :
    P.prob (fun xs => (run p xs).verdict) s.claim ≤ (1 : ℝ) / 40 :=
  crossing_event_bound valid s P hi hn _ _ fun xs h => claim_crossed p (stream xs) s p.k h

end
end Arci
