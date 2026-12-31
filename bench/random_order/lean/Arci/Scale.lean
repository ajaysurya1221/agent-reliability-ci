import Arci.Straight
import Arci.Example

/-!
The normalization in the text after (10). Multiplying both pieces by
2/Q multiplies the slope bound by 2/Q as well. The proof used for the
actual bets in Arci.Split keeps this factor in scalePrice throughout.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

/-- At the join, the right secant slopes are at most the slope 2/Q of
the left piece. Here C,D are the two baselines and v is the other value. -/
theorem scaled_join {C D u v : ℝ} (hQ : 0 < C+D) (hu : C < u) (hv : v ≤ D) :
    let s := 2 / (C+D)
    let g := s * min u (C+D-v)
    s*C ≤ g ∧ g ≤ s*u ∧ (g-s*C) / (u-C) ≤ s := by
  have hs : (0 : ℝ) ≤ 2 / (C+D) := by positivity
  have hm := mul_le_mul_of_nonneg_left (min_le_left u (C+D-v)) hs
  refine ⟨mul_le_mul_of_nonneg_left (le_min hu.le (by linarith)) hs, hm, ?_⟩
  rw [div_le_iff₀ (sub_pos.mpr hu), mul_sub]
  exact sub_le_sub hm le_rfl

/-- One case, both boundaries (0,1), PASS at m = 1/2. The unscaled
curve is a line. The slope of the second piece of (10) is exactly 2
throughout this nontrivial interval. -/
theorem one_case_join {z : ℝ} (hz : 0 ≤ z) (hz' : z ≤ 1/2) :
    let H := fun x => curve 1 0 1 (x - 1/2)
    let Q := H 0 + H 0
    H 0 = 1/2 ∧ Q = 1 ∧ H z = 1/2 + z ∧ H (-z) = 1/2 - z ∧
      2 / Q * min (H z) (Q - H (-z)) = 2 * H z := by
  have he (x : ℝ) (hx : -(1/2) ≤ x) : curve 1 0 1 (x - 1/2) = 1/2 + x := by
    rw [straight_curve (by decide) (by norm_num; linarith)]
    push_cast
    ring
  dsimp only
  rw [he 0 (by norm_num), he z (by linarith), he (-z) (by linarith)]
  norm_num
  constructor <;> linarith

end

namespace Witness

def sameBoundary : CountBet 1 := ⟨fun _ => true, none, fun _ => ⟨0, 1⟩⟩

set_option maxHeartbeats 2000000 in
/-- Under the witness law, this other legal bet on PASS has conditional
payments 0 and 2P. Its fair-coin mean is P. -/
theorem sameBoundary_paid :
    let M := menu 1
    let r := offset 1 plan.m .pass
    let b := Bet.count sameBoundary
    r = 8192 ∧ M.legal r b = true ∧
      (∀ e, M.pay r b e (seen .pass (observed (row e))) = if e then 0 else 2*P) := by
  decide +kernel

/-- The mean in every positive-mass fibre of the at-margin witness. -/
theorem sameBoundary_mean (t : Fin 6) (x : Fin t.val → Bool)
    (hx : 0 < coins.prob (earlier t) x) :
    (coins.given (earlier t) x hx).E (fun c =>
      ((menu 1).pay (offset 1 plan.m .pass) (.count sameBoundary) (path c t).order
        (seen .pass (observed (path c t))) : ℝ)) = P := by
  let L := coins.given (earlier t) x hx
  let f := fun e => ((menu 1).pay (offset 1 plan.m .pass) (.count sameBoundary) e
    (seen .pass (observed (row e))) : ℝ)
  have hf : ∀ e, L.prob (fun c => c t) e = 1/2 := coin_fair t x hx
  change L.E (fun c => f (c t)) = P
  rw [L.E_value (fun c => c t) f]
  simp only [Fintype.sum_bool, f, hf, sameBoundary_paid.2.2]
  norm_num
  ring

end Witness

set_option maxHeartbeats 5000000 in
/-- The lower bounds can both round to zero even though the true baseline
is positive. The actual order-+ payment is P. Expression (10), if applied
in this branch, would give only 110/32823 of a unit. -/
theorem zero_baseline_example :
    let b : CountBet 1 := ⟨fun _ => true, none, fun e => if e then ⟨48,1⟩ else ⟨49,2⟩⟩
    let r := offset 1 (16383/16384) .pass
    let C := h 1 48 1 (-r)
    let D := h 1 49 2 (-r)
    let Q := C+D
    let u := R 48 1
    let z := r
    r = 16383 ∧ b.legal = true ∧ b.raw true (fun _ => .tie) 0 = 1 ∧
      (b.bounds r true 0).low + (b.bounds r false 0).low = 0 ∧
      (P:ℚ)*C = 1/16384 ∧ (P:ℚ)*D = 32819/65536 ∧
      0 < Q ∧ C < u ∧ h 1 48 1 (z-r) = u ∧
      (2/Q) * min u (Q - h 1 49 2 (-z-r)) = 110/32823 ∧
      b.pay r true (fun _ => .tie) = P := by
  decide +kernel

end Arci
