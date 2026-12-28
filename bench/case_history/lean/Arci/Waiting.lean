import Arci.History

/-!
# The waiting tests and the first winning look

The leads cancel except for two adverse differences per lost pair. The proof
uses the histories after substitution, with a separate book for each side.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

private theorem sum_gap (x y u v : Fin n → Int) (f : Fin n → Nat)
    (h : ∀ i, x i - y i = u i - v i + 2 * (f i : Int)) :
    isum x - isum y = isum u - isum v + 2 * (nsum f : Int) := by
  induction n with
  | zero => simp [isum, nsum]
  | succ n ih =>
    have step := ih (fun i => x i.succ) (fun i => y i.succ) (fun i => u i.succ)
      (fun i => v i.succ) (fun i => f i.succ) (fun i => h i.succ)
    have first := h 0
    simp only [isum, nsum, List.ofFn_succ, List.sum_cons, Int.ofNat_add] at step ⊢
    omega

theorem history_gap (p : Plan) (xs : Nat → Round n) (t : Nat) :
    let st := replay p xs t
    isum (st.book .block).S - isum (st.book .pass).S = 2 * (st.errors : Int) := by
  induction t with
  | zero =>
    change isum (startBook n).S - isum (startBook n).S = 2 * (0 : Int)
    omega
  | succ t ih =>
    let st := replay p xs t
    let r := observed (xs t)
    have step := sum_gap ((advance p st r).book .block).S ((advance p st r).book .pass).S
      (st.book .block).S (st.book .pass).S (fun i => (r i).isNone.toNat) (by
        intro i
        rw [advance_S, advance_S]
        have := lost_difference r i
        dsimp only
        omega)
    change isum (st.book .block).S - isum (st.book .pass).S = 2 * (st.errors : Int) at ih
    change isum ((advance p st r).book .block).S - isum ((advance p st r).book .pass).S =
      2 * ((advance p st r).errors : Int)
    rw [step, ih, advance_errors, Int.ofNat_add, lost]
    omega

theorem leads_sum (p : Plan) (xs : Nat → Round n) (t : Nat) :
    let st := replay p xs t
    lead p .pass t (st.book .pass) + lead p .block t (st.book .block) =
      -(2 * ((p.b : Int) * st.errors)) := by
  intro st
  have gap : isum (st.book .block).S - isum (st.book .pass).S = 2 * (st.errors : Int) :=
    history_gap p xs t
  have h := congrArg (fun a : Int => (p.b : Int) * a) gap
  simp only [Int.mul_sub, Int.mul_left_comm (p.b : Int) 2] at h
  simp [lead, Side.sign]
  omega

theorem not_both_ready (p : Plan) (xs : Nat → Round n) (t : Nat) :
    let st := replay p xs t
    ¬ (∀ s, (st.book s).crossed = true ∧ hold p s t (st.book s) = none) := by
  intro st both
  have hp := (ready_conditions p .pass t _ (both .pass).1 (both .pass).2).2
  have hb := (ready_conditions p .block t _ (both .block).1 (both .block).2).2
  have hsum : lead p .pass t (st.book .pass) + lead p .block t (st.book .block) =
      -(2 * ((p.b : Int) * st.errors)) := leads_sum p xs t
  have := Int.mul_nonneg (Int.ofNat_nonneg p.b) (Int.ofNat_nonneg st.errors)
  omega

/-- If a decision stands now, there was a first winning look with all gates open. -/
theorem winning_look (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat)
    (win : (replay p xs t).verdict = s.claim) :
    ∃ j, 6 ≤ j ∧ j ≤ t ∧ (replay p xs (j - 1)).verdict = .inconclusive ∧
      (replay p xs j).verdict = s.claim ∧ (replay p xs j).errors ≤ errorLimit p n ∧
      ((replay p xs j).book s).crossed = true ∧
      hold p s j ((replay p xs j).book s) = none ∧
      0 < lead p s j ((replay p xs j).book s) := by
  induction t with
  | zero => cases s <;> contradiction
  | succ t ih =>
    by_cases h : (replay p xs t).verdict = s.claim
    · obtain ⟨j, hj, hj', rest⟩ := ih h
      exact ⟨j, hj, Nat.le_succ_of_le hj', rest⟩
    have openLook : (replay p xs t).verdict = .inconclusive := by
      apply Classical.byContradiction
      intro hn
      rw [replay, advance_locked _ _ _ hn] at win
      exact h win
    have hnow := advance_claim p (replay p xs t) (observed (xs t)) s win
    obtain ⟨he, hc, hw⟩ := hnow.resolve_left h
    rw [replay_t] at hw
    have hready := ready_conditions p s (t + 1) _ hc hw
    exact ⟨t + 1, hready.1, Nat.le_refl _, openLook, win, he, hc, hw, hready.2⟩

end Arci
