import Arci.Stopping

/-!
# The limit for any knowledge about the past

`case_history` looks at each round given all pairs of the earlier rounds. Real launches may also
depend on things that no result shows, such as a service that has a good or a bad hour. The
theorems here allow that.

The campaign comes from any finite sample space `Ω` with any law `P`, and `R ω` is the path of
results in the outcome `ω`. For each round `t` there is a function `H t` that says what is taken
as known about that round. It must fix all that the rule has seen in the earlier rounds: which
pairs got lost, and the grades of the others. It may hold more: the grades of lost pairs, a hidden
state of a service in earlier rounds, and also the state in round `t` itself. The functions need
not be nested: `H 5` may forget something that `H 4` holds.

The conditions are about the true pairs of round `t`, also of those that got lost. Given each
value of `H t` with a positive chance, the pairs of all cases are independent all together, and
the mean loss is on the wrong side for the claim. `known_while_open` needs this only as long as
the rule says INCONCLUSIVE. `known_history` is the plain version for all rounds.
-/
set_option autoImplicit false

namespace Arci
noncomputable section
variable {n : Nat} {p : Plan} {Ω : Type} [Fintype Ω]
variable {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]

/-- The value of `H t` fixes all that the rule has seen before round `t`: which pairs got lost,
and the grades of the others. -/
def Knows {k : Nat} {A : Fin k → Type} (R : Ω → Path n k) (H : ∀ t : Fin k, Ω → A t) : Prop :=
  ∀ t ω ω', H t ω = H t ω' → ∀ j : Fin k, j < t → observed (R ω j) = observed (R ω' j)

/-- If `H t` has the value `x`, the rule says INCONCLUSIVE after the rounds before round `t`. -/
def Undecided (p : Plan) {A : Fin p.k → Type} (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (t : Fin p.k) (x : A t) : Prop :=
  ∀ ω, H t ω = x → (replay p (stream (R ω)) t.val).verdict = .inconclusive

/-- The conditions for one claim, only for values with a positive chance and only while there is
no verdict: given `H t`, the true pairs of round `t` are independent all together, and their mean
loss is on the wrong side for this claim. -/
def WrongWhileOpen (s : Side) (P : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) : Prop :=
  ∀ t (x : A t) (hx : 0 < P.prob (H t) x), Undecided p R H t x →
    (P.given (H t) x hx).Independent (fun ω => (R ω t).1) ∧
    Null s p ((P.given (H t) x hx).meanLoss (fun ω => (R ω t).1))

/-- A value with a positive chance comes up in some outcome. -/
theorem exists_of_prob_pos {α : Type} [DecidableEq α] (P : Law Ω) (X : Ω → α) (x : α)
    (hx : 0 < P.prob X x) : ∃ ω, X ω = x := by
  by_contra none
  push_neg at none
  exact hx.ne' (Finset.sum_eq_zero fun ω _ => by simp [Law.piece, none ω])

/-- One round, given what is known before it: the expected payout does not grow. -/
theorem known_step (valid : p.Valid n) (s : Side) (P : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (knows : Knows R H) (wrong : WrongWhileOpen s P R H)
    (t : Fin p.k) (x : A t) (hx : 0 < P.prob (H t) x) :
    (P.given (H t) x hx).E (fun ω => payout s (replay p (stream (R ω)) (t.val + 1))) ≤
      (P.given (H t) x hx).E (fun ω => payout s (replay p (stream (R ω)) t.val)) := by
  let Q := P.given (H t) x hx
  obtain ⟨ω₀, h₀⟩ := exists_of_prob_pos P (H t) x hx
  let st := replay p (stream (R ω₀)) t.val
  have prior (ω : Ω) (h : H t ω = x) : replay p (stream (R ω)) t.val = st := by
    apply replay_congr
    intro j hj
    have hk := Nat.lt_trans hj t.isLt
    simpa [stream, hk] using knows t ω ω₀ (h.trans h₀.symm) ⟨j, hk⟩ hj
  have after : Q.E (fun ω => payout s (replay p (stream (R ω)) (t.val + 1))) =
      Q.E (fun ω => payout s (advance p st (observed (R ω t)))) := by
    apply P.given_congr (H t) x hx
    intro ω h
    rw [replay, prior ω h, stream_index]
  have before : Q.E (fun ω => payout s (replay p (stream (R ω)) t.val)) = payout s st := by
    rw [← Q.E_const (payout s st)]
    apply P.given_congr (H t) x hx
    intro ω h
    rw [prior ω h]
  change Q.E _ ≤ Q.E _
  rw [after, before]
  by_cases active : st.verdict = .inconclusive
  · obtain ⟨hi, hn⟩ := wrong t x hx (fun ω h => by rw [prior ω h]; exact active)
    calc
      _ ≤ Q.E (fun ω => capital s (advance p st (observed (R ω t)))) :=
        Q.E_mono (fun ω => payout_le _ _ _ _ active)
      _ ≤ capital s st := capital_step valid s st Q (fun ω => R ω t) hi hn
      _ = payout s st := by rw [payout, if_pos active]
  · have frozen (ω : Ω) : payout s (advance p st (observed (R ω t))) = payout s st := by
      simp only [payout, advance_locked _ _ _ active, if_neg active]
    simp only [frozen, Law.E_const, le_refl]

variable [∀ t, Fintype (A t)]

/-- **The limit for any knowledge about the past.** If the conditions for one claim hold as long
as there is no verdict, the chance of that verdict is at most 1/40. -/
theorem known_while_open (valid : p.Valid n) (s : Side) (P : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (knows : Knows R H) (wrong : WrongWhileOpen s P R H) :
    P.prob (fun ω => (run p (R ω)).verdict) s.claim ≤ (1 : ℝ) / 40 := by
  have hpos : (0 : ℝ) < threshold := by exact_mod_cast (show 0 < threshold by decide)
  have rounds : ∀ t ≤ p.k,
      P.E (fun ω => payout s (replay p (stream (R ω)) t)) ≤ payout s (initial n) := by
    intro t
    induction t with
    | zero => intro _; simp [replay]
    | succ t ih =>
      intro ht
      exact (P.total_le (H ⟨t, ht⟩) (known_step valid s P R H knows wrong ⟨t, ht⟩)).trans
        (ih (Nat.le_of_succ_le ht))
  apply le_of_mul_le_mul_right _ hpos
  calc
    _ ≤ P.E (fun ω => payout s (run p (R ω))) :=
      P.event_le _ _ _ _ (fun ω => payout_nonneg _ _) fun ω h => (payout_won s _ h).ge
    _ ≤ payout s (initial n) := rounds p.k le_rfl
    _ = _ := threshold_value s n

/-- The plain version, with the conditions in all rounds. If the mean loss given `H t` is always
at least the margin `a / b`, a PASS has a chance of at most 1/40. If it is always at most the
margin, a BLOCK has a chance of at most 1/40. -/
theorem known_history (n k a b : Nat) (hn : 1 ≤ n) (h6 : 6 ≤ k) (h40 : k ≤ 40)
    (ha : 0 < a) (hab : a < b) {A : Fin k → Type} [∀ t, Fintype (A t)] [∀ t, DecidableEq (A t)]
    (P : Law Ω) (R : Ω → Path n k) (H : ∀ t : Fin k, Ω → A t) (knows : Knows R H)
    (hi : ∀ t (x : A t) (hx : 0 < P.prob (H t) x),
      (P.given (H t) x hx).Independent (fun ω => (R ω t).1)) :
    ((∀ t (x : A t) (hx : 0 < P.prob (H t) x),
        (a : ℝ) / b ≤ (P.given (H t) x hx).meanLoss (fun ω => (R ω t).1)) →
      P.prob (fun ω => (run ⟨k, a, b⟩ (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t (x : A t) (hx : 0 < P.prob (H t) x),
        (P.given (H t) x hx).meanLoss (fun ω => (R ω t).1) ≤ (a : ℝ) / b) →
      P.prob (fun ω => (run ⟨k, a, b⟩ (R ω)).verdict) .block ≤ (1 : ℝ) / 40) := by
  have valid : Plan.Valid ⟨k, a, b⟩ n := ⟨hn, h6, h40, ha, hab⟩
  exact ⟨
    fun h => known_while_open valid .pass P R H knows fun t x hx _ => ⟨hi t x hx, h t x hx⟩,
    fun h => known_while_open valid .block P R H knows fun t x hx _ => ⟨hi t x hx, h t x hx⟩⟩

/-- `case_history` once more, now from `known_history`: the paths are the sample space. All true
pairs of the earlier rounds are known, and which of them got lost. -/
theorem case_history_from_known (n k a b : Nat) (hn : 1 ≤ n) (h6 : 6 ≤ k) (h40 : k ≤ 40)
    (ha : 0 < a) (hab : a < b) (P : Law (Path n k)) (hi : IndependentRounds P) :
    ((∀ (t : Fin k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
        (a : ℝ) / b ≤ conditionalLoss P t y hy) →
      P.prob (fun xs => (run ⟨k, a, b⟩ xs).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ (t : Fin k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
        conditionalLoss P t y hy ≤ (a : ℝ) / b) →
      P.prob (fun xs => (run ⟨k, a, b⟩ xs).verdict) .block ≤ (1 : ℝ) / 40) :=
  known_history n k a b hn h6 h40 ha hab P id (fun t => past t)
    (fun _ _ _ same j hj => congrArg observed (congrFun same ⟨j.val, hj⟩)) hi

end
end Arci
