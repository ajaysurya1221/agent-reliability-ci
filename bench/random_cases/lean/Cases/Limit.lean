import Cases.WrongVerdict

/-!
# The error limit

The theorems about wrong verdicts. `n`, the rule and the world are any that meet the conditions.
The three steps of the proof are in OnePair.lean, ManyPairs.lean and WrongVerdict.lean.
-/
set_option autoImplicit false
namespace Cases
open World

variable {n : ℕ} {Ω Label : Type} [Fintype Ω] {w : World n Ω Label} {rule : Rule n}

/-- The limit, with conditions only for the pairs that are played. What would have happened after
the verdict does not matter. -/
theorem random_cases_while_played (valid : rule.Valid) (fits : w.WhilePlayed rule) :
    w.law.chance (w.Wrong rule .pass) ≤ 1 / 40 ∧
    w.law.chance (w.Wrong rule .block) ≤ 1 / 40 ∧
    w.law.chance (fun ω => w.Wrong rule .pass ω ∨ w.Wrong rule .block ω) ≤ 1 / 20 := by
  have pass := one_side valid fits .pass
  have block := one_side valid fits .block
  exact ⟨pass, block, (w.law.chance_or _ _).trans (by linarith)⟩

/-- The theorem of the contract. -/
theorem random_cases (valid : rule.Valid) (fits : w.Always rule) :
    w.law.chance (w.Wrong rule .pass) ≤ 1 / 40 ∧
    w.law.chance (w.Wrong rule .block) ≤ 1 / 40 ∧
    w.law.chance (fun ω => w.Wrong rule .pass ω ∨ w.Wrong rule .block ω) ≤ 1 / 20 :=
  random_cases_while_played valid fun ω t h => fits ω t h.1 h.2.1

/-- The campaign may also be cut off after any number of pairs, for any reason. `stop` may depend on
everything, also on what the rule cannot see and on what comes later. -/
theorem cut_off (valid : rule.Valid) (fits : w.WhilePlayed rule) (s : Side) (stop : Ω → ℕ)
    (early : ∀ ω, stop ω ≤ rule.most) :
    w.law.chance (fun ω => w.WrongWithin rule s (stop ω) ω) ≤ 1 / 40 := by
  refine (w.law.chance_mono fun ω _ h => ?_).trans (one_side valid fits s)
  have same : w.after rule ω rule.most = w.after rule ω (stop ω) :=
    run_frozen (by rw [show (run rule (w.report ω) (stop ω)).verdict = _ from h.1]
                   exact s.claim_ne) (early ω)
  unfold World.Wrong World.WrongWithin
  rw [same]
  exact h

/-- If every pair that is played has a loss on the wrong side, each verdict of the side is wrong. -/
theorem every_pair (valid : rule.Valid) (fits : w.WhilePlayed rule) (s : Side)
    (wrong : ∀ ω t, w.Played rule ω t → s.WrongAt rule.margin (w.loss s t ω)) :
    w.law.chance (fun ω => (w.after rule ω rule.most).verdict = s.claim) ≤ 1 / 40 := by
  refine (w.law.chance_mono fun ω hw h => ⟨h, ?_⟩).trans (one_side valid fits s)
  have pairs : (0 : ℝ) < (w.after rule ω rule.most).seen.length := by
    exact_mod_cast (run_claim (pairs := w.report ω) h).1
  have each (j : ℕ) (hj : j < (w.after rule ω rule.most).seen.length) :
      s.WrongAt rule.margin (w.loss s j ω) :=
    wrong ω j ⟨hw, run_played (pairs := w.report ω) hj⟩
  unfold World.meanLoss
  cases s
  · refine (le_div_iff₀ pairs).mpr ?_
    simpa [mul_comm] using Finset.card_nsmul_le_sum (Finset.range _) _ _ fun j hj =>
      each j (Finset.mem_range.mp hj)
  · refine (div_le_iff₀ pairs).mpr ?_
    simpa [mul_comm] using Finset.sum_le_card_nsmul (Finset.range _) _ _ fun j hj =>
      each j (Finset.mem_range.mp hj)

/-- Steady conditions in which no pair can get lost: both losses of every pair are the same number l.
A lost pair counts as -1 for PASS and as 1 for BLOCK. So if pairs can get lost, the two losses are
different numbers, and `every_pair` is the theorem for each side. -/
theorem steady (valid : rule.Valid) (fits : w.WhilePlayed rule) (l : ℝ)
    (same : ∀ ω t, w.Played rule ω t → ∀ s, w.loss s t ω = l) :
    (rule.margin ≤ l →
      w.law.chance (fun ω => (w.after rule ω rule.most).verdict = .pass) ≤ 1 / 40) ∧
    (l ≤ rule.margin →
      w.law.chance (fun ω => (w.after rule ω rule.most).verdict = .block) ≤ 1 / 40) := by
  constructor
  · intro h
    exact every_pair valid fits .pass fun ω t p => by rw [same ω t p]; exact h
  · intro h
    exact every_pair valid fits .block fun ω t p => by rw [same ω t p]; exact h

end Cases
