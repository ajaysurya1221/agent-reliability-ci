import Cases.Mean
import Cases.Model

/-!
# Small worlds for examples

Two cases, equal draw tickets, and results that follow from the draw. So all randomness is in the
draws, and each pair has four outcomes with the chance 1/4. This file shows that such a world meets
the conditions, and what its losses are.
-/
set_option autoImplicit false
namespace Cases
open Finset
open scoped Classical

/-- The case and the coin of one pair. The coin is true if the old version runs first. -/
abbrev Draw := Fin 2 × Bool

variable {T : ℕ} (result : ℕ → Draw → Result)

/-- Pair t of a course with T draws. Later pairs are never played. -/
def drawnPair (ω : Fin T → Draw) (t : ℕ) : Report 2 :=
  let d := if h : t < T then ω ⟨t, h⟩ else (0, true)
  ⟨d.1, d.2, result t d⟩

/-- All courses have the same chance. What is known before a pair is what the rule has seen. -/
noncomputable def fair (T : ℕ) (result : ℕ → Draw → Result) :
    World 2 (Fin T → Draw) (List (Report 2)) where
  law := ⟨fun _ => 1 / 4 ^ T, fun _ => by positivity, by simp⟩
  report := drawnPair result
  known t ω := (List.range t).map (drawnPair result ω)

theorem fair_known {t : ℕ} {ω ω' : Fin T → Draw} :
    (fair T result).known t ω' = (fair T result).known t ω ↔
      ∀ j < t, drawnPair result ω' j = drawnPair result ω j := by
  simp [fair, List.map_inj_left]

theorem drawnPair_eq {ω ω' : Fin T → Draw} {j : ℕ} (hj : j < T) :
    drawnPair result ω' j = drawnPair result ω j ↔ ω' ⟨j, hj⟩ = ω ⟨j, hj⟩ := by
  constructor
  · intro h
    have h1 := congrArg Report.case h
    have h2 := congrArg Report.oldFirst h
    simp only [drawnPair, hj, dif_pos] at h1 h2
    exact Prod.ext h1 h2
  · intro h
    simp only [drawnPair, hj, dif_pos, h]

/-- The chance of any event is the number of its courses divided by the number of all courses. -/
theorem fair_chance (A : (Fin T → Draw) → Prop) :
    (fair T result).law.chance A = (univ.filter A).card / 4 ^ T := by
  simp [Law.chance, fair, ← sum_filter, div_eq_mul_inv]

/-- Whatever was drawn before, each draw comes in a quarter of the courses. -/
theorem fair_quarter {t : ℕ} (ht : t < T) (ω : Fin T → Draw) (d : Draw) :
    (fair T result).law.chance (fun ω' =>
      (fair T result).known t ω' = (fair T result).known t ω ∧ ω' ⟨t, ht⟩ = d) =
    1 / 4 * (fair T result).law.chance
      (fun ω' => (fair T result).known t ω' = (fair T result).known t ω) := by
  set Q := (fair T result).law
  set B : (Fin T → Draw) → Prop := fun ω' =>
    (fair T result).known t ω' = (fair T result).known t ω with hB
  -- Exchange the draws d and e in pair t. This leaves all earlier pairs as they are.
  have same (e : Draw) :
      Q.chance (fun ω' => B ω' ∧ ω' ⟨t, ht⟩ = e) = Q.chance (fun ω' => B ω' ∧ ω' ⟨t, ht⟩ = d) := by
    let swap : (Fin T → Draw) ≃ (Fin T → Draw) :=
      Equiv.piCongrRight fun j => if j = ⟨t, ht⟩ then Equiv.swap d e else Equiv.refl _
    unfold Law.chance
    apply Fintype.sum_equiv swap
    intro ω'
    have here : swap ω' ⟨t, ht⟩ = Equiv.swap d e (ω' ⟨t, ht⟩) := by simp [swap]
    have there (j : ℕ) (hj : j < t) : swap ω' ⟨j, hj.trans ht⟩ = ω' ⟨j, hj.trans ht⟩ := by
      simp [swap, hj.ne]
    have past : B (swap ω') ↔ B ω' := by
      simp only [hB, fair_known]
      refine forall₂_congr fun j hj => ?_
      rw [drawnPair_eq result (hj.trans ht), drawnPair_eq result (hj.trans ht), there j hj]
    have now : swap ω' ⟨t, ht⟩ = d ↔ ω' ⟨t, ht⟩ = e := by
      rw [here, Equiv.swap_apply_eq_iff, Equiv.swap_apply_left]
    simp only [past, now]
    split_ifs <;> rfl
  have all : Q.chance B = ∑ e, Q.chance (fun ω' => B ω' ∧ ω' ⟨t, ht⟩ = e) := by
    unfold Law.chance
    rw [sum_comm]
    apply sum_congr rfl
    intro ω' _
    by_cases h : B ω' <;> simp [h]
  rw [all, sum_congr rfl fun e _ => same e]
  simp
  ring

/-- Such a world meets the conditions, if all draw tickets are 1. -/
theorem fair_always {rule : Rule 2} (most : rule.most ≤ T)
    (ones : ∀ seen i, (rule.tickets seen).draw i = 1) : (fair T result).Always rule := by
  intro ω t _ ht
  have ht := ht.trans_le most
  constructor
  · intro ω' _ h j hj
    have h := (fair_known result).mp h
    exact ⟨(fair_known result).mpr fun i hi => h i (hi.trans hj), h j hj⟩
  · intro i o r
    have pos : 0 < (fair T result).law.chance
        (fun ω' => (fair T result).known t ω' = (fair T result).known t ω) :=
      Law.chance_pos _ (ω := ω) (by simp [fair]) rfl
    have quarter := fair_quarter result ht ω (i, o)
    unfold Law.chanceGiven
    rw [Law.chance_congr _ (B := fun ω' =>
      (fair T result).known t ω' = (fair T result).known t ω ∧ ω' ⟨t, ht⟩ = (i, o)), quarter,
      mul_div_assoc, div_self pos.ne']
    · rw [show r = fun _ => 1 from funext (ones _)]
      norm_num [total]
    · intro ω'
      simp only [fair, drawnPair, ht, dif_pos, Prod.ext_iff]
      exact and_comm

/-- The loss is minus the mean of x over the four draws. -/
theorem fair_loss (s : Side) {t : ℕ} (ht : t < T) (ω : Fin T → Draw) :
    (fair T result).loss s t ω = -(1 / 4) * ((∑ d, counted s (result t d) : ℤ) : ℝ) := by
  have pos : 0 < (fair T result).law.chance
      (fun ω' => (fair T result).known t ω' = (fair T result).known t ω) :=
    Law.chance_pos _ (ω := ω) (by simp [fair]) rfl
  have cell (i : Fin 2) (o : Bool) :
      (fair T result).meanChange s t ω i o = counted s (result t (i, o)) := by
    have e (ω' : Fin T → Draw) : ((fair T result).known t ω' = (fair T result).known t ω ∧
        ((fair T result).report ω' t).case = i ∧ ((fair T result).report ω' t).oldFirst = o) ↔
        ((fair T result).known t ω' = (fair T result).known t ω ∧ ω' ⟨t, ht⟩ = (i, o)) := by
      simp only [fair, drawnPair, ht, dif_pos, Prod.ext_iff]
    unfold World.meanChange
    simp only [e]
    have part : 0 < (fair T result).law.chance (fun ω' =>
        (fair T result).known t ω' = (fair T result).known t ω ∧ ω' ⟨t, ht⟩ = (i, o)) := by
      rw [fair_quarter result ht]; positivity
    apply le_antisymm
    all_goals
      rw [← Law.meanGiven_const _ part (counted s (result t (i, o)) : ℝ)]
      apply Law.meanGiven_mono
      rintro ω' ⟨_, h⟩
      apply le_of_eq
      simp only [fair, drawnPair, ht, dif_pos, h]
  unfold World.loss
  simp only [cell, Fintype.sum_prod_type]
  push_cast
  ring

end Cases
