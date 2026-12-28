import Arci.Decisions

/-!
# Connecting the tested trace to the theorem's verdict

The driver emits the reversed trace of `run`. Each entry is determined by the
consecutive states at that index. An emitted directional verdict is equivalent
to the same verdict at the registered last look.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat} {p : Plan}

def snapshot (p : Plan) (before after : State n) : Look :=
  let reading := fun s =>
    let z := before.book s
    let q := slopes p s before.t z (design p before.t z)
    readBook p s after.t (after.book s, q)
  ⟨after.t, after.errors, reading .pass, reading .block, after.verdict,
    done p after.t after.verdict⟩

theorem advance_trace (p : Plan) (st : State n) (r : Observed n) :
    (advance p st r).trace = snapshot p st (advance p st r) :: st.trace := rfl

theorem trace_at (p : Plan) (xs : Nat → Round n) (i t : Nat) (hi : i < t) :
    (replay p xs t).trace.reverse[i]? =
      some (snapshot p (replay p xs i) (replay p xs (i+1))) := by
  induction t with
  | zero => omega
  | succ t ih =>
    rw [replay, advance_trace, List.reverse_cons]
    by_cases h : i < t
    · rw [List.getElem?_append_left (by simpa [replay_length] using h)]
      exact ih h
    · have eq : i = t := by omega
      subst i
      rw [List.getElem?_append_right (by simp [replay_length])]
      simp [replay_length, replay]

theorem run_trace_at (p : Plan) (xs : Path n p.k) (i : Fin p.k) :
    (run p xs).trace.reverse[i.val]? =
      some (snapshot p (replay p (stream xs) i.val) (replay p (stream xs) (i.val + 1))) :=
  trace_at p (stream xs) i.val p.k i.isLt

theorem observed_only {x y : Path n p.k} (h : ∀ i, observed (x i) = observed (y i)) :
    run p x = run p y := by
  apply replay_congr
  intro j hj
  simp only [stream, dif_pos hj]
  exact h _

theorem emitted_iff (valid : p.Valid n) (xs : Path n p.k) (s : Side) :
    (∃ l ∈ (run p xs).trace.reverse, l.verdict = s.claim) ↔
      (run p xs).verdict = s.claim := by
  constructor
  · rintro ⟨l, hl, hv⟩
    obtain ⟨i, hi⟩ := List.mem_iff_getElem?.mp hl
    have hlt : i < p.k := by
      obtain ⟨hlt, _⟩ := List.getElem?_eq_some_iff.mp hi
      simpa [run_length] using hlt
    have hentry := run_trace_at p xs ⟨i, hlt⟩
    have heq : l = snapshot p (replay p (stream xs) i) (replay p (stream xs) (i+1)) :=
      Option.some.inj (hi.symm.trans hentry)
    rw [heq] at hv
    change (replay p (stream xs) (i+1)).verdict = s.claim at hv
    have hdec : (replay p (stream xs) (i+1)).verdict ≠ .inconclusive := by
      rw [hv]
      cases s <;> decide
    exact (replay_locked hlt hdec).trans hv
  · intro hv
    obtain ⟨l, ls, eq, _, he, _⟩ := run_last valid xs
    exact ⟨l, List.mem_reverse.mpr (by rw [eq]; exact List.mem_cons_self), he.trans hv⟩

end Arci
