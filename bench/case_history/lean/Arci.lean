import Arci.Stopping
import Arci.Earliest
import Arci.Settlement
import Arci.Trace
import Arci.Margin
import Arci.Grouping
import Arci.Known
import Arci.Coins
import Arci.OneCoin

/-!
# ARCI case-history error bounds

The law below ranges over *all* joint real-valued probability vectors on complete
campaigns. `past` retains true pairs and loss flags. The decision function `run`
is the one called by Main.lean.

Three more files have theorems about the conditions:

* `Arci/Known.lean`: the limit for any knowledge about the past, also about a hidden state.
* `Arci/Coins.lean`: the limit with one fair coin for each case and round.
* `Arci/OneCoin.lean`: with one coin for a whole round, the limit can fail.
-/
set_option autoImplicit false

namespace Arci

/-- Each implication has its own null. Both apply at equality. -/
theorem case_history (n k a b : Nat) (hn : 1 ≤ n) (h6 : 6 ≤ k) (h40 : k ≤ 40)
    (ha : 0 < a) (hab : a < b) (P : Law (Path n k)) (hi : IndependentRounds P) :
    ((∀ (t : Fin k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
        (a : ℝ) / b ≤ conditionalLoss P t y hy) →
      P.prob (fun xs => (run ⟨k, a, b⟩ xs).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ (t : Fin k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
        conditionalLoss P t y hy ≤ (a : ℝ) / b) →
      P.prob (fun xs => (run ⟨k, a, b⟩ xs).verdict) .block ≤ (1 : ℝ) / 40) := by
  have valid : Plan.Valid ⟨k, a, b⟩ n := ⟨hn, h6, h40, ha, hab⟩
  exact ⟨fun h => wrong_verdict valid .pass P hi h, fun h => wrong_verdict valid .block P hi h⟩

/-- On the boundary, both directional decisions are errors. -/
theorem at_margin {p : Plan} {n : Nat} (valid : p.Valid n) (P : Law (Path n p.k))
    (hi : IndependentRounds P)
    (equal : ∀ (t : Fin p.k) (y : Path n t.val) (hy : 0 < P.prob (past t) y),
      conditionalLoss P t y hy = p.margin) :
    P.prob (fun xs => decide ((run p xs).verdict = .pass ∨ (run p xs).verdict = .block))
      true ≤ (1 : ℝ) / 20 := by
  have hp := wrong_verdict valid .pass P hi (fun t y hy => (equal t y hy).ge)
  have hb := wrong_verdict valid .block P hi (fun t y hy => (equal t y hy).le)
  refine le_trans ?_ ((add_le_add hp hb).trans (by norm_num))
  unfold Law.prob
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_le_sum
  intro xs _
  cases hv : (run p xs).verdict <;> simp [Law.piece, Side.claim, hv]

end Arci
