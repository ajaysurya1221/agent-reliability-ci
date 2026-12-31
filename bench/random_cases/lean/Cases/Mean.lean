import Cases.Law

/-!
# Chances and means

Rules for a finite set of courses. The last three are what the limit needs: means over classes that
do not go up, Markov's inequality, and the chance of one of two events.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open Finset
open scoped Classical

namespace Law
variable {Ω : Type} [Fintype Ω] (Q : Law Ω)

theorem chance_congr {A B : Ω → Prop} (h : ∀ ω, A ω ↔ B ω) : Q.chance A = Q.chance B := by
  unfold chance
  exact sum_congr rfl fun ω _ => if_congr (h ω) rfl rfl

theorem chance_nonneg (A : Ω → Prop) : 0 ≤ Q.chance A :=
  sum_nonneg fun ω _ => by split; exact Q.nonneg ω; exact le_rfl

theorem chance_pos {A : Ω → Prop} {ω : Ω} (hw : 0 < Q.weight ω) (h : A ω) : 0 < Q.chance A := by
  apply sum_pos' (fun ω _ => ?_) ⟨ω, mem_univ _, by simp [h, hw]⟩
  split; exact Q.nonneg ω; exact le_rfl

theorem meanGiven_const {B : Ω → Prop} (h : 0 < Q.chance B) (a : ℝ) :
    Q.meanGiven (fun _ => a) B = a := by
  unfold meanGiven
  rw [div_eq_iff h.ne', chance, mul_sum]
  exact sum_congr rfl fun ω _ => by split <;> ring

/-- The mean over a class is the mean of the means over its parts, one for each value of X. -/
theorem meanGiven_split {α : Type} [Fintype α] (X : Ω → α) (B : Ω → Prop) (f : Ω → ℝ)
    (parts : ∀ x, 0 < Q.chance fun ω => B ω ∧ X ω = x) :
    Q.meanGiven f B =
      ∑ x, Q.chanceGiven (fun ω => X ω = x) B * Q.meanGiven f (fun ω => B ω ∧ X ω = x) := by
  have h (x : α) : Q.chanceGiven (fun ω => X ω = x) B * Q.meanGiven f (fun ω => B ω ∧ X ω = x) =
      (∑ ω, if X ω = x then (if B ω then Q.weight ω * f ω else 0) else 0) / Q.chance B := by
    unfold chanceGiven
    rw [Q.chance_congr fun ω => and_comm (a := X ω = x)]
    unfold meanGiven
    rw [mul_comm, div_mul_div_cancel₀ (parts x).ne']
    congr 1
    apply sum_congr rfl
    intro ω _
    by_cases hB : B ω <;> by_cases hX : X ω = x <;> simp [hB, hX]
  simp only [h]
  rw [← sum_div, sum_comm]
  unfold meanGiven
  congr 1
  apply sum_congr rfl
  intro ω _
  simp

theorem meanGiven_mono {B : Ω → Prop} {f g : Ω → ℝ} (h : ∀ ω, B ω → f ω ≤ g ω) :
    Q.meanGiven f B ≤ Q.meanGiven g B := by
  unfold meanGiven
  apply div_le_div_of_nonneg_right _ (Q.chance_nonneg B)
  apply sum_le_sum
  intro ω _
  split
  · next hb => exact mul_le_mul_of_nonneg_left (h ω hb) (Q.nonneg ω)
  · exact le_rfl

theorem meanGiven_linear {B : Ω → Prop} (h : 0 < Q.chance B) (a b : ℝ) (f : Ω → ℝ) :
    Q.meanGiven (fun ω => a + b * f ω) B = a + b * Q.meanGiven f B := by
  unfold meanGiven
  rw [div_eq_iff h.ne', add_mul, mul_assoc, div_mul_cancel₀ _ h.ne', chance, mul_sum, mul_sum,
    ← sum_add_distrib]
  exact sum_congr rfl fun ω _ => by split <;> ring

/-- The mean of f over all courses. -/
def mean (f : Ω → ℝ) : ℝ := ∑ ω, Q.weight ω * f ω

/-- The part of a mean that comes from the courses in B. -/
def part (f : Ω → ℝ) (B : Ω → Prop) : ℝ := ∑ ω, if B ω then Q.weight ω * f ω else 0

theorem part_eq (f : Ω → ℝ) {B : Ω → Prop} (h : 0 < Q.chance B) :
    Q.part f B = Q.chance B * Q.meanGiven f B := by
  unfold part meanGiven
  field_simp

/-- Only courses that can happen count. -/
theorem part_congr {f g : Ω → ℝ} {B : Ω → Prop}
    (h : ∀ ω, 0 < Q.weight ω → B ω → f ω = g ω) : Q.part f B = Q.part g B := by
  unfold part
  apply sum_congr rfl
  intro ω _
  split
  · next hb =>
    rcases (Q.nonneg ω).eq_or_lt with h0 | h0
    · simp [← h0]
    · rw [h ω h0 hb]
  · rfl

/-- X puts the courses into classes. If the mean of f is at most that of g in each class that can
happen, it is so over all courses. -/
theorem mean_le_of_classes {Label : Type} (X : Ω → Label) (f g : Ω → ℝ)
    (h : ∀ ω, 0 < Q.weight ω → Q.part f (X · = X ω) ≤ Q.part g (X · = X ω)) :
    Q.mean f ≤ Q.mean g := by
  have split (f : Ω → ℝ) : Q.mean f = ∑ x ∈ univ.image X, Q.part f (X · = x) := by
    unfold mean part
    rw [sum_comm]
    apply sum_congr rfl
    intro ω _
    rw [sum_ite_eq, if_pos (mem_image_of_mem X (mem_univ ω))]
  rw [split f, split g]
  apply sum_le_sum
  intro x _
  by_cases hx : ∃ ω, 0 < Q.weight ω ∧ X ω = x
  · obtain ⟨ω, hw, rfl⟩ := hx
    exact h ω hw
  · exact (Q.part_congr fun ω hw e => absurd ⟨ω, hw, e⟩ hx).le

/-- Markov's inequality: a number that is never negative is seldom far above its mean. -/
theorem markov {f : Ω → ℝ} {A : Ω → Prop} {a : ℝ} (nonneg : ∀ ω, 0 < Q.weight ω → 0 ≤ f ω)
    (large : ∀ ω, 0 < Q.weight ω → A ω → a ≤ f ω) : a * Q.chance A ≤ Q.mean f := by
  unfold chance mean
  rw [mul_sum]
  apply sum_le_sum
  intro ω _
  rcases (Q.nonneg ω).eq_or_lt with h0 | h0
  · simp [← h0]
  · split
    · next h => rw [mul_comm]; exact mul_le_mul_of_nonneg_left (large ω h0 h) h0.le
    · rw [mul_zero]; exact mul_nonneg h0.le (nonneg ω h0)

theorem chance_mono {A B : Ω → Prop} (h : ∀ ω, 0 < Q.weight ω → A ω → B ω) :
    Q.chance A ≤ Q.chance B := by
  unfold chance
  apply sum_le_sum
  intro ω _
  rcases (Q.nonneg ω).eq_or_lt with h0 | h0
  · simp [← h0]
  · by_cases ha : A ω
    · simp [ha, h ω h0 ha]
    · rw [if_neg ha]; split; exact h0.le; exact le_rfl

theorem chance_or (A B : Ω → Prop) :
    Q.chance (fun ω => A ω ∨ B ω) ≤ Q.chance A + Q.chance B := by
  unfold chance
  rw [← sum_add_distrib]
  apply sum_le_sum
  intro ω _
  have := Q.nonneg ω
  by_cases ha : A ω <;> by_cases hb : B ω <;> simp [ha, hb, this]

end Law
end
end Cases
