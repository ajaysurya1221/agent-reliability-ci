import Arci.Waiting

/-!
# Reading the first verdict directly from the evidence

The contract below consults the money and case histories at complete round
ends. It tests a past threshold hit by an existential quantifier. It uses no
stored crossing flags, holds, verdicts, or tie breaking between directions.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

/-- The side has crossed at some look, and none of the three waits applies now.
Both comparisons exempt equality from a spread hold. The lead is scaled by b. -/
def Eligible (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) : Prop :=
  let z := (replay p xs t).book s
  (∃ j, 0 < j ∧ j ≤ t ∧ threshold ≤ ((replay p xs j).book s).money.total) ∧
  6 ≤ t ∧ 0 < lead p s t z ∧
  (3 * apart p t z ≤ 4 * alone t z ∨
    10 * apart p t z * (p.b : Int) ^ 2 ≤ lead p s t z ^ 2 * ((t : Int) - 3))

/-- What a single look would produce if no earlier one had stopped the test. -/
def criterion (errors limit : Nat) (pass block : Prop) : Verdict → Prop
  | .error => limit < errors
  | .pass => errors ≤ limit ∧ pass
  | .block => errors ≤ limit ∧ block
  | .inconclusive => errors ≤ limit ∧ ¬ pass ∧ ¬ block

def atLook (p : Plan) (xs : Nat → Round n) (t : Nat) : Verdict → Prop :=
  criterion (replay p xs t).errors (errorLimit p n)
    (Eligible p xs .pass t) (Eligible p xs .block t)

def quietThrough (p : Plan) (xs : Nat → Round n) (t : Nat) : Prop :=
  ∀ j, 0 < j → j ≤ t → atLook p xs j .inconclusive

/-- The first decisive look wins. All K looks must be quiet for INCONCLUSIVE. -/
def FirstVerdict (p : Plan) (xs : Path n p.k) (v : Verdict) : Prop :=
  if v = .inconclusive then quietThrough p (stream xs) p.k
  else ∃ i, i < p.k ∧ quietThrough p (stream xs) i ∧ atLook p (stream xs) (i+1) v

theorem eligible_iff (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    Eligible p xs s t ↔ ((replay p xs t).book s).crossed = true ∧
      hold p s t ((replay p xs t).book s) = none := by
  unfold Eligible
  dsimp only
  rw [← crossed_iff]
  generalize (replay p xs t).book s = z
  by_cases hc : z.crossed = true
  · by_cases early : t < 6
    · simp [hold, hc, early, Nat.not_le.mpr early]
    · by_cases behind : lead p s t z ≤ 0
      · simp [hold, hc, early, behind, Int.not_lt.mpr behind]
      · simp [hold, hc, early, behind, Nat.le_of_not_gt early, Int.lt_of_not_ge behind]
        omega
  · simp [hc]

private theorem criterion_iff (e lim : Nat) (pass block : Reading)
    (hx : ¬ (pass.ready = true ∧ block.ready = true)) (v : Verdict) :
    resolve .inconclusive e lim pass block = v ↔
    criterion e lim (pass.ready = true) (block.ready = true) v := by
  by_cases over : lim < e
  · cases v <;> simp [resolve, criterion, over, Nat.not_le.mpr over]
  have ok := Nat.le_of_not_gt over
  by_cases hb : block.ready = true
  · have hp : ¬ pass.ready = true := fun h => hx ⟨h, hb⟩
    cases v <;> simp [criterion, resolve, over, ok, hp, hb]
  · by_cases hp : pass.ready = true <;>
      cases v <;> simp [criterion, resolve, over, ok, hp, hb]

private theorem reading_iff (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    let st := replay p xs t
    (readBook p s (st.t + 1) (update p s st.t (st.book s) (observed (xs t)))).ready = true ↔
      Eligible p xs s (t+1) := by
  dsimp only
  rw [eligible_iff, replay, advance_book, replay_t]
  simp [Reading.ready, readBook]

theorem open_look_iff (p : Plan) (xs : Nat → Round n) (t : Nat) (v : Verdict)
    (active : (replay p xs t).verdict = .inconclusive) :
    (replay p xs (t+1)).verdict = v ↔ atLook p xs (t+1) v := by
  let st := replay p xs t
  let read := fun s => readBook p s (st.t+1) (update p s st.t (st.book s) (observed (xs t)))
  have ready (s : Side) : (read s).ready = true ↔ Eligible p xs s (t+1) := reading_iff p xs s t
  have hx : ¬ ((read .pass).ready = true ∧ (read .block).ready = true) := by
    rw [ready, ready, eligible_iff, eligible_iff]
    exact fun h => not_both_ready p xs (t+1) (fun | .pass => h.1 | .block => h.2)
  change resolve (replay p xs t).verdict (replay p xs (t+1)).errors (errorLimit p n)
    (read .pass) (read .block) = v ↔ _
  rw [active, criterion_iff _ _ _ _ hx, ready, ready]
  rfl

theorem quiet_iff (p : Plan) (xs : Nat → Round n) (t : Nat) :
    (replay p xs t).verdict = .inconclusive ↔ quietThrough p xs t := by
  induction t with
  | zero => exact ⟨fun _ j _ _ => by omega, fun _ => rfl⟩
  | succ t ih =>
    have decomp : quietThrough p xs (t+1) ↔ quietThrough p xs t ∧
        atLook p xs (t+1) .inconclusive := by
      constructor
      · exact fun h => ⟨fun j hj hj' => h j hj (Nat.le_succ_of_le hj'),
          h (t+1) (Nat.succ_pos _) (Nat.le_refl _)⟩
      · rintro ⟨h, last⟩ j hj hj'
        by_cases eq : j = t+1
        · exact eq.symm ▸ last
        exact h j hj (by omega)
    rw [decomp, ← ih]
    by_cases active : (replay p xs t).verdict = .inconclusive
    · rw [open_look_iff p xs t _ active, and_iff_right active]
    · rw [replay_locked (Nat.le_succ t) active]
      simp [active]

private theorem first_decision (p : Plan) (xs : Nat → Round n) (t : Nat) (v : Verdict)
    (decisive : v ≠ .inconclusive) (h : (replay p xs t).verdict = v) :
    ∃ i, i < t ∧ (replay p xs i).verdict = .inconclusive ∧ (replay p xs (i+1)).verdict = v := by
  induction t with
  | zero => exact False.elim (decisive h.symm)
  | succ t ih =>
    by_cases active : (replay p xs t).verdict = .inconclusive
    · exact ⟨t, Nat.lt_succ_self _, active, h⟩
    rw [replay_locked (Nat.le_succ t) active] at h
    obtain ⟨i, hi, prev, now⟩ := ih h
    exact ⟨i, Nat.lt_succ_of_lt hi, prev, now⟩

/-- Includes ERROR and final INCONCLUSIVE, in addition to both directional verdicts. -/
theorem contract_verdict (p : Plan) (xs : Path n p.k) (v : Verdict) :
    (run p xs).verdict = v ↔ FirstVerdict p xs v := by
  unfold FirstVerdict
  split
  · next h => subst v; exact quiet_iff p (stream xs) p.k
  · next decisive =>
    constructor
    · intro h
      obtain ⟨i, hi, prev, now⟩ := first_decision p (stream xs) p.k v decisive h
      exact ⟨i, hi, (quiet_iff _ _ _).mp prev, (open_look_iff _ _ _ _ prev).mp now⟩
    · rintro ⟨i, hi, before, after⟩
      have prev := (quiet_iff _ _ _).mpr before
      have now := (open_look_iff _ _ _ _ prev).mpr after
      exact (replay_locked hi (show (replay p (stream xs) (i+1)).verdict ≠ .inconclusive
        from now ▸ decisive)).trans now

end Arci
