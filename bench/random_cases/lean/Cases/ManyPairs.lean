import Cases.Course
import Cases.OnePair

/-!
# Step 2: many pairs

M is the weighted sum of the balances of one side, where each balance is divided by the bounds f of
all pairs that were played. On average M does not go up, whatever the tickets are. After the verdict
no pair is played and M stays the same.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open Finset
open scoped Classical

variable {n : ℕ} {Ω Label : Type} [Fintype Ω] {w : World n Ω Label} {rule : Rule n}

/-- The product of the bounds f of the first t pairs. -/
def bounds (w : World n Ω Label) (rule : Rule n) (s : Side) (h : Fin (rule.accounts s)) (t : ℕ)
    (ω : Ω) : ℝ := ∏ j ∈ range t, bound rule s h (w.loss s j ω)

/-- M, without the division by U and by the sum of the weights. -/
def divided (w : World n Ω Label) (rule : Rule n) (s : Side) (t : ℕ) (ω : Ω) : ℝ :=
  let now := w.after rule ω t
  ∑ h, rule.weight s h * (now.balance s h / bounds w rule s h now.seen.length ω)

theorem bounds_pos (valid : rule.Valid) (s : Side) (h : Fin (rule.accounts s)) (t : ℕ) (ω : Ω) :
    0 < bounds w rule s h t ω := prod_pos fun j _ => bound_pos valid s h j ω

theorem divided_nonneg (valid : rule.Valid) (s : Side) (t : ℕ) (ω : Ω) :
    0 ≤ divided w rule s t ω := by
  apply sum_nonneg
  intro h _
  have := bounds_pos (w := w) valid s h (w.after rule ω t).seen.length ω
  positivity

/-- The loss follows from the label. -/
theorem loss_congr {s : Side} {t : ℕ} {ω ω' : Ω} (h : w.known t ω' = w.known t ω) :
    w.loss s t ω' = w.loss s t ω := by
  unfold World.loss World.meanChange
  rw [h]

/-- Courses with the same label had the same campaign so far. -/
theorem same_campaign {t : ℕ} {ω ω' : Ω} (fit : w.Fits rule ω t) (hw : 0 < w.law.weight ω')
    (h : w.known t ω' = w.known t ω) : w.after rule ω' t = w.after rule ω t :=
  run_congr fun j hj => (fit.remembers ω' hw h j hj).2

/-- The campaign after one more pair, if there was no verdict. -/
theorem after_next {ω : Ω} {t : ℕ} (going : (w.after rule ω t).verdict = .running) :
    w.after rule ω (t + 1) =
      let V := rule.pay (rule.tickets (w.after rule ω t).seen) (w.after rule ω t).balance
        (w.report ω t)
      let seen := (w.after rule ω t).seen ++ [w.report ω t]
      ⟨seen, V, rule.judge seen V⟩ := run_running going

/-- One pair does not make M larger, on average over the courses with one label. -/
theorem divided_step (valid : rule.Valid) {ω : Ω} {t : ℕ} (hw : 0 < w.law.weight ω)
    (fit : w.Fits rule ω t) (going : (w.after rule ω t).verdict = .running) (s : Side) :
    w.law.part (divided w rule s (t + 1)) (w.known t · = w.known t ω) ≤
      w.law.part (divided w rule s t) (w.known t · = w.known t ω) := by
  set B : Ω → Prop := (w.known t · = w.known t ω)
  set V := (w.after rule ω t).balance
  have hB : 0 < w.law.chance B := w.law.chance_pos hw rfl
  have seen : (w.after rule ω t).seen = w.seen ω t := run_seen going
  have length : (w.after rule ω t).seen.length = t := by simp [seen, World.seen]
  let P (h : Fin (rule.accounts s)) := bounds w rule s h t ω
  let f (h : Fin (rule.accounts s)) := bound rule s h (w.loss s t ω)
  let pay (h : Fin (rule.accounts s)) (ω' : Ω) : ℝ :=
    rule.pay (rule.tickets (w.seen ω t)) V (w.report ω' t) s h
  have past {ω' : Ω} (hw' : 0 < w.law.weight ω') (e : B ω') (h : Fin (rule.accounts s)) :
      bounds w rule s h t ω' = P h :=
    prod_congr rfl fun j hj => by
      rw [loss_congr (fit.remembers ω' hw' e j (mem_range.mp hj)).1]
  have before : w.law.part (divided w rule s t) B =
      w.law.chance B * ∑ h, rule.weight s h * (V s h / P h) := by
    rw [w.law.part_congr (g := fun _ => ∑ h, rule.weight s h * (V s h / P h)), w.law.part_eq _ hB,
      w.law.meanGiven_const hB]
    intro ω' hw' e
    simp only [divided, same_campaign fit hw' e, length, past hw' e, V]
  have after : w.law.part (divided w rule s (t + 1)) B =
      ∑ h, rule.weight s h / (P h * f h) * w.law.part (pay h) B := by
    rw [w.law.part_congr (g := fun ω' => ∑ h, rule.weight s h / (P h * f h) * pay h ω')]
    · unfold Law.part
      simp only [mul_sum]
      rw [sum_comm]
      apply sum_congr rfl
      intro ω' _
      split
      · exact sum_congr rfl fun h _ => by ring
      · simp
    · intro ω' hw' e
      have same := same_campaign fit hw' e
      simp only [divided, after_next (same ▸ going : (w.after rule ω' t).verdict = _), same]
      apply sum_congr rfl
      intro h _
      rw [List.length_append, List.length_singleton, length, seen]
      rw [show bounds w rule s h (t + 1) ω' = P h * f h by
        rw [bounds, prod_range_succ, loss_congr e]; exact congrArg (· * _) (past hw' e h)]
      simp only [pay, V]
      ring
  rw [before, after, mul_sum]
  apply sum_le_sum
  intro h _
  have hP : 0 < P h := bounds_pos valid s h t ω
  have hf : 0 < f h := bound_pos valid s h t ω
  rw [w.law.part_eq _ hB]
  calc _ ≤ rule.weight s h / (P h * f h) * (w.law.chance B * (V s h * f h)) := by
        apply mul_le_mul_of_nonneg_left _ (by positivity)
        exact mul_le_mul_of_nonneg_left (one_pair valid hw fit V s h) hB.le
    _ = _ := by field_simp; ring

/-- On average, M is never above its start. -/
theorem divided_mean (valid : rule.Valid) (fits : w.WhilePlayed rule) (s : Side) {t : ℕ}
    (ht : t ≤ rule.most) :
    w.law.mean (divided w rule s t) ≤ U * total (rule.weight s) := by
  induction t with
  | zero =>
    have e (ω : Ω) : divided w rule s 0 ω = U * total (rule.weight s) := by
      simp [divided, World.after, run, start, bounds, total_eq, mul_sum, mul_comm]
    simp only [Law.mean, e, ← sum_mul, w.law.sum_one, one_mul, le_refl]
  | succ t ih =>
    refine le_trans ?_ (ih (Nat.le_of_succ_le ht))
    apply w.law.mean_le_of_classes (w.known t)
    intro ω hw
    by_cases go : ∃ ω', 0 < w.law.weight ω' ∧ w.known t ω' = w.known t ω ∧
        (w.after rule ω' t).verdict = .running
    · obtain ⟨ω', hw', e, going⟩ := go
      rw [← e]
      exact divided_step valid hw' (fits ω' t ⟨hw', ht, going⟩) going s
    · apply le_of_eq
      apply w.law.part_congr
      intro ω' hw' e
      have stopped : (w.after rule ω' t).verdict ≠ .running := fun h => go ⟨ω', hw', e, h⟩
      simp only [divided, World.after, run_stopped stopped]

end
end Cases
