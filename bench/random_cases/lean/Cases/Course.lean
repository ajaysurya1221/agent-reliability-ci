import Cases.Model

/-!
# The course of one campaign

Nothing here is about chance. A campaign plays its pairs one after the other. It stops at the first
verdict, and from then on nothing changes. A PASS or a BLOCK needs a wealth of at least 40.
-/
set_option autoImplicit false
namespace Cases

variable {n : Nat} {rule : Rule n} {pairs : Nat → Report n}

theorem Side.claim_ne (s : Side) : s.claim ≠ .running := by cases s <;> decide

/-- One more pair, if there is no verdict yet. -/
theorem run_running {t : Nat} (h : (run rule pairs t).verdict = .running) :
    run rule pairs (t + 1) =
      let V := rule.pay (rule.tickets (run rule pairs t).seen) (run rule pairs t).balance (pairs t)
      let seen := (run rule pairs t).seen ++ [pairs t]
      ⟨seen, V, rule.judge seen V⟩ := by
  simp [run, play, h]

theorem run_stopped {t : Nat} (h : (run rule pairs t).verdict ≠ .running) :
    run rule pairs (t + 1) = run rule pairs t := by
  simp [run, play, h]

/-- After a verdict nothing changes any more. -/
theorem run_frozen {t u : Nat} (h : (run rule pairs t).verdict ≠ .running) (le : t ≤ u) :
    run rule pairs u = run rule pairs t := by
  induction u, le using Nat.le_induction with
  | base => rfl
  | succ u _ ih => rw [run_stopped (by rw [ih]; exact h), ih]

/-- As long as there is no verdict, the rule has seen all pairs. -/
theorem run_seen {t : Nat} (h : (run rule pairs t).verdict = .running) :
    (run rule pairs t).seen = (List.range t).map pairs := by
  induction t with
  | zero => rfl
  | succ t ih =>
    by_cases ht : (run rule pairs t).verdict = .running
    · rw [run_running ht, List.range_succ, List.map_append, ← ih ht]; rfl
    · rw [run_stopped ht] at h; exact absurd h ht

/-- Before each pair that was played, there was no verdict. -/
theorem run_played {t j : Nat} (h : j < (run rule pairs t).seen.length) :
    j < t ∧ (run rule pairs j).verdict = .running := by
  induction t with
  | zero => simp [run, start] at h
  | succ t ih =>
    by_cases ht : (run rule pairs t).verdict = .running
    · rw [run_running ht] at h
      simp only [List.length_append, List.length_singleton] at h
      rcases Nat.lt_succ_iff_lt_or_eq.mp h with h | h
      · exact ⟨(ih h).1.trans (Nat.lt_succ_self t), (ih h).2⟩
      · rw [run_seen ht, List.length_map, List.length_range] at h
        subst h
        exact ⟨Nat.lt_succ_self j, ht⟩
    · rw [run_stopped ht] at h
      exact ⟨(ih h).1.trans (Nat.lt_succ_self t), (ih h).2⟩

/-- The campaign follows from the pairs so far. -/
theorem run_congr {other : Nat → Report n} {t : Nat} (h : ∀ j < t, other j = pairs j) :
    run rule other t = run rule pairs t := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [run, run, ih fun j hj => h j (hj.trans (Nat.lt_succ_self t)), h t (Nat.lt_succ_self t)]

theorem judge_claim {seen : List (Report n)} {V : Balances rule.accounts} {s : Side}
    (h : rule.judge seen V = s.claim) : rule.reached V s = true := by
  unfold Rule.judge at h
  cases s <;> simp only [Side.claim] at h <;> split_ifs at h <;> simp_all

/-- The verdict of a side comes only after at least one pair, and with a wealth of at least 40. -/
theorem run_claim {t : Nat} {s : Side} (h : (run rule pairs t).verdict = s.claim) :
    0 < (run rule pairs t).seen.length ∧ rule.reached (run rule pairs t).balance s = true := by
  induction t with
  | zero => exact absurd h.symm s.claim_ne
  | succ t ih =>
    by_cases ht : (run rule pairs t).verdict = .running
    · rw [run_running ht] at h ⊢
      exact ⟨by simp, judge_claim h⟩
    · rw [run_stopped ht] at h ⊢
      exact ih h

end Cases
