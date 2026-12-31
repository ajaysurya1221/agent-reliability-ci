import Cases.Geometric
import Cases.ManyPairs

/-!
# Step 3: at a wrong verdict, M is at least 40

If the mean loss is on the wrong side of the margin, the bounds f of an account have a mean of at
most 1. So their product is at most 1. This needs the same stake for all pairs, because only then
the mean of the bounds is the bound of the mean loss.
-/
set_option autoImplicit false
namespace Cases
noncomputable section
open Finset

variable {n : ℕ} {Ω Label : Type} [Fintype Ω] {w : World n Ω Label} {rule : Rule n}

/-- Both kinds of a wrong verdict in one line: s (m - l) is at most 0. -/
theorem Side.wrongAt_iff (s : Side) (m : ℚ) (l : ℝ) : s.WrongAt m l ↔ s.sign * (m - l) ≤ 0 := by
  cases s <;> simp only [Side.WrongAt, Side.sign] <;> push_cast <;>
    constructor <;> intro h <;> linarith

theorem bounds_le_one (valid : rule.Valid) {s : Side} {t : ℕ} (ht : 0 < t) {ω : Ω}
    (wrong : s.WrongAt rule.margin (w.meanLoss s t ω)) (h : Fin (rule.accounts s)) :
    bounds w rule s h t ω ≤ 1 := by
  apply prod_le_one _ t fun j _ => bound_pos valid s h j ω
  have htr : (0 : ℝ) < t := by exact_mod_cast ht
  have hp := price_pos valid s
  let a : ℝ := rule.stake s h / (S * (1 - s.sign * rule.margin))
  have ha : 0 ≤ a := by positivity
  have hw := (s.wrongAt_iff _ _).mp wrong
  have e : ∑ j ∈ range t, bound rule s h (w.loss s j ω) =
      t + t * (a * (s.sign * (rule.margin - w.meanLoss s t ω))) := by
    have hl : ∑ j ∈ range t, w.loss s j ω = t * w.meanLoss s t ω := by
      unfold World.meanLoss; field_simp
    have hb (l : ℝ) : bound rule s h l = 1 + a * s.sign * rule.margin - a * s.sign * l := by
      unfold bound; ring
    simp only [hb, sum_sub_distrib, sum_const, card_range, nsmul_eq_mul, ← mul_sum, hl]
    ring
  rw [e]
  have : t * (a * (s.sign * (rule.margin - w.meanLoss s t ω))) ≤ 0 :=
    mul_nonpos_of_nonneg_of_nonpos htr.le (mul_nonpos_of_nonneg_of_nonpos ha hw)
  linarith

theorem divided_large (valid : rule.Valid) {s : Side} {t : ℕ} {ω : Ω}
    (wrong : w.WrongWithin rule s t ω) :
    40 * (U * total (rule.weight s) : ℝ) ≤ divided w rule s t ω := by
  obtain ⟨verdict, wrong⟩ := wrong
  obtain ⟨some_pair, reached⟩ := run_claim (pairs := w.report ω) verdict
  have wealth : (40 * U * total (rule.weight s) : ℝ) ≤
      ∑ h, (rule.weight s h * (w.after rule ω t).balance s h : ℝ) := by
    have := (of_decide_eq_true reached).trans_eq (total_eq _)
    exact_mod_cast this
  rw [← mul_assoc]
  apply wealth.trans
  apply sum_le_sum
  intro h _
  apply mul_le_mul_of_nonneg_left _ (Nat.cast_nonneg _)
  rw [le_div_iff₀ (bounds_pos valid s h _ ω)]
  exact mul_le_of_le_one_right (Nat.cast_nonneg _) (bounds_le_one valid some_pair wrong h)

/-- The limit for one side. -/
theorem one_side (valid : rule.Valid) (fits : w.WhilePlayed rule) (s : Side) :
    w.law.chance (w.Wrong rule s) ≤ 1 / 40 := by
  have start : (0 : ℝ) < U * total (rule.weight s) := by
    have := valid.weights s
    have : (0 : ℝ) < U := by norm_num [U]
    positivity
  have := (w.law.markov (A := w.Wrong rule s) (fun ω _ => divided_nonneg valid s rule.most ω)
    fun ω _ wrong => divided_large valid wrong).trans (divided_mean valid fits s le_rfl)
  rw [mul_comm (40 : ℝ), mul_assoc] at this
  have := le_of_mul_le_mul_left (this.trans_eq (mul_one _).symm) start
  linarith

end
end Cases
