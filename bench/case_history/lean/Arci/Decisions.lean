import Arci.Campaign

/-!
# Deterministic properties of the actual replay

Crossings are remembered even if the money subsequently falls. A new directional
decision requires a crossing, a positive lead and at least six completed rounds.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat} {p : Plan} {xs : Nat → Round n}

theorem digits_le_iff (x k : Nat) : digits x ≤ k ↔ x < 2 ^ k := by
  unfold digits
  split
  · next hx => subst x; exact iff_of_true (Nat.zero_le _) (Nat.two_pow_pos _)
  · next hx => exact Nat.log2_lt hx

theorem h_le_iff (m : Money) (k : Nat) : h m ≤ k ↔ missing m < 2 ^ k :=
  digits_le_iff _ _

theorem errorLimit_ceil (p : Plan) (n j : Nat) :
    errorLimit p n ≤ j ↔ n * p.k ≤ 100 * j := by
  unfold errorLimit
  omega

@[simp] theorem advance_t (p : Plan) (st : State n) (r : Observed n) :
    (advance p st r).t = st.t + 1 := rfl

@[simp] theorem advance_errors (p : Plan) (st : State n) (r : Observed n) :
    (advance p st r).errors = st.errors + lost r := rfl

theorem advance_book (p : Plan) (st : State n) (r : Observed n) (s : Side) :
    (advance p st r).book s = (update p s st.t (st.book s) r).1 := by
  cases s <;> rfl

theorem advance_crossed (p : Plan) (st : State n) (r : Observed n) (s : Side) :
    ((advance p st r).book s).crossed =
      ((st.book s).crossed || decide (threshold ≤ ((advance p st r).book s).money.total)) := by
  rw [advance_book]
  rfl

theorem advance_locked (p : Plan) (st : State n) (r : Observed n)
    (final : st.verdict ≠ .inconclusive) :
    (advance p st r).verdict = st.verdict := by
  simp only [advance, resolve, if_pos final]

theorem advance_error (p : Plan) (st : State n) (r : Observed n)
    (openLook : st.verdict = .inconclusive) (tooMany : errorLimit p n < st.errors + lost r) :
    (advance p st r).verdict = .error := by
  simp only [advance, resolve, openLook, ne_eq, not_true_eq_false, if_false, if_pos tooMany]

theorem ready_conditions (p : Plan) (s : Side) (t : Nat) (z : Book n)
    (hc : z.crossed = true) (hw : hold p s t z = none) :
    6 ≤ t ∧ 0 < lead p s t z := by
  unfold hold at hw
  simp only [hc, Bool.not_true, Bool.false_eq_true, if_false] at hw
  split at hw
  · contradiction
  · next ht =>
    refine ⟨Nat.le_of_not_gt ht, ?_⟩
    split at hw
    · contradiction
    · omega

/-- A side either won earlier, or is currently eligible to win. -/
theorem advance_claim (p : Plan) (st : State n) (r : Observed n) (s : Side)
    (win : (advance p st r).verdict = s.claim) :
    st.verdict = s.claim ∨
      (st.errors + lost r ≤ errorLimit p n ∧
       ((advance p st r).book s).crossed = true ∧
       hold p s (st.t + 1) ((advance p st r).book s) = none) := by
  by_cases hp : st.verdict ≠ .inconclusive
  · exact .inl ((advance_locked p st r hp).symm.trans win)
  right
  have he : st.errors + lost r ≤ errorLimit p n := by
    apply Nat.le_of_not_lt
    intro hn
    rw [advance_error p st r (Classical.byContradiction hp) hn] at win
    cases s <;> contradiction
  refine ⟨he, ?_⟩
  simp only [advance, resolve, if_neg hp, if_neg (Nat.not_lt.mpr he)] at win
  rw [advance_book]
  cases s <;> simp only [Side.claim] at win
  · split at win
    · contradiction
    · split at win
      · next hr => simpa only [Reading.ready, readBook, Bool.and_eq_true, Option.isNone_iff_eq_none] using hr
      · contradiction
  · split at win
    · next hr => simpa only [Reading.ready, readBook, Bool.and_eq_true, Option.isNone_iff_eq_none] using hr
    · split at win <;> contradiction

@[simp] theorem replay_t (p : Plan) (xs : Nat → Round n) (t : Nat) :
    (replay p xs t).t = t := by
  induction t with
  | zero => rfl
  | succ t ih => rw [replay, advance_t, ih]

theorem replay_congr {ys : Nat → Round n} {t : Nat}
    (he : ∀ j, j < t → observed (xs j) = observed (ys j)) :
    replay p xs t = replay p ys t := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [replay, replay, ih (fun j hj => he j (Nat.lt_succ_of_lt hj)), he t (Nat.lt_succ_self t)]

theorem replay_locked {t u : Nat} (htu : t ≤ u)
    (final : (replay p xs t).verdict ≠ .inconclusive) :
    (replay p xs u).verdict = (replay p xs t).verdict := by
  induction htu with
  | refl => rfl
  | step _ ih =>
    rw [replay, advance_locked _ _ _ (by rw [ih]; exact final), ih]

theorem crossed_iff (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    ((replay p xs t).book s).crossed = true ↔
    ∃ j, 0 < j ∧ j ≤ t ∧ threshold ≤ ((replay p xs j).book s).money.total := by
  induction t with
  | zero =>
    constructor
    · intro h; contradiction
    · rintro ⟨j, hj, hj', _⟩; omega
  | succ t ih =>
    have hstep := advance_crossed p (replay p xs t) (observed (xs t)) s
    change ((replay p xs (t + 1)).book s).crossed = _ at hstep
    rw [hstep, Bool.or_eq_true, decide_eq_true_eq, ih]
    constructor
    · rintro (⟨j, hj, hj', hm⟩ | h)
      · exact ⟨j, hj, Nat.le_succ_of_le hj', hm⟩
      · exact ⟨t+1, Nat.succ_pos _, Nat.le_refl _, h⟩
    · rintro ⟨j, hj, hj', hm⟩
      by_cases last : j = t + 1
      · subst j; exact .inr hm
      · exact .inl ⟨j, hj, by omega, hm⟩

theorem claim_crossed (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat)
    (win : (replay p xs t).verdict = s.claim) :
    ((replay p xs t).book s).crossed = true := by
  induction t with
  | zero => cases s <;> contradiction
  | succ t ih =>
    rw [replay] at win ⊢
    rcases advance_claim _ _ _ _ win with prev | ⟨_, hc, _⟩
    · rw [advance_crossed, ih prev, Bool.true_or]
    · exact hc

theorem replay_length (p : Plan) (xs : Nat → Round n) (t : Nat) :
    (replay p xs t).trace.length = t := by
  induction t with
  | zero => rfl
  | succ t ih => simp only [replay, advance, List.length_cons, ih]

theorem run_length (p : Plan) (xs : Path n p.k) :
    (run p xs).trace.length = p.k := replay_length p (stream xs) p.k

theorem run_last (valid : p.Valid n) (xs : Path n p.k) :
    ∃ l ls, (run p xs).trace = l :: ls ∧ l.round = p.k ∧
      l.verdict = (run p xs).verdict ∧ l.done = true := by
  have stepLast (ys : Nat → Round n) (t : Nat) (ht : t + 1 = p.k) :
      ∃ l ls, (replay p ys (t+1)).trace = l :: ls ∧ l.round = p.k ∧
        l.verdict = (replay p ys (t+1)).verdict ∧ l.done = true := by
    rw [replay]
    refine ⟨_, _, rfl, ?_, rfl, ?_⟩
    · exact (congrArg (· + 1) (replay_t p ys t)).trans ht
    · simp [done, replay_t, ht]
  have hk := valid.first
  have hsucc : p.k - 1 + 1 = p.k := by omega
  have := stepLast (stream xs) (p.k - 1) hsucc
  rw [hsucc] at this
  exact this

end Arci
