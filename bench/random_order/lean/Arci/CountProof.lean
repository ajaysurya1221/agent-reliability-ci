import Arci.MarkedPay

/-! Step 7. Average the price and the cap separately with the same beta,
then take the smaller bound. The four endpoint inequalities are enough
for the remaining two linear mixtures. -/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : ℕ} {Ω : Type} [Fintype Ω] {W : Order → Mask n}

namespace CountBet

variable {b : CountBet n} {r : ℤ}

theorem price_clip_mean (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W)
    (e : Order) (T : Trial n Ω) (L : Price) :
    T.Q.E (fun ω => shareBeta W e (T.X ω) * clip W e (L.atValue (b.V W e (T.X ω)))) ≤
      T.avgWeight (tilt W e) * clip W e (L.atValue (b.H e (T.M-b.target e))) := by
  have hm := L.average T.Q (fun ω => shareBeta W e (T.X ω)) (fun ω => b.V W e (T.X ω))
    _ _ (beta_average W e T) (marked_mean hn ok h e T)
  have ha : T.Q.E (fun ω => shareBeta W e (T.X ω) *
      (2*P - (protection W (!e):ℝ))) = T.avgWeight (tilt W e) * (2*P-(protection W (!e):ℝ)) := by
    rw [Law.E_mul,beta_average]
  let z := L.atValue (b.H e (T.M-b.target e))
  rcases le_total z (2*P-(protection W (!e):ℝ)) with hz | hz
  · rw [show clip W e z = z from min_eq_left hz]
    exact (T.Q.E_mono fun ω =>
      mul_le_mul_of_nonneg_left (clip_le W e _) (beta_nonneg _)).trans hm
  rw [show clip W e z = _ from min_eq_right hz]
  exact (T.Q.E_mono fun ω =>
    mul_le_mul_of_nonneg_left (min_le_right _ _) (beta_nonneg _)).trans_eq ha

theorem required_bound (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W) (e : Order)
    (T : Trial n Ω) {L : Price} (hl : Prices L (b.bounds r e) (b.bounds r (!e))) :
    T.Q.E (fun ω => (pay r b e (T.Y ω):ℝ)) ≤
      blend (T.avgWeight (tilt W e))
        (clip W e (L.atValue (b.H e (T.M-b.target e)))) (protection W e) := by
  apply (T.Q.E_mono fun ω => pay_price hn ok h e hl (T.hidden ω)).trans
  simp only [blend,Law.E_add,Law.E_mul,Law.E_sub,Law.E_const,beta_average]
  exact add_le_add (price_clip_mean hn ok h e T L) le_rfl

theorem targets (h : b.need = some W) (r : ℤ) :
    2*((b.adjust r:ℝ)/S) = 2*((r:ℝ)/S) + b.target true + b.target false := by
  simp only [adjust,target,depth,o,h,Option.isSome_some,if_true]
  push_cast
  rw [add_div, mul_div_cancel_left₀ _ S_real.ne']
  ring

theorem required_pair (hn : 1 ≤ n) (ok : b.legal) (h : b.need = some W)
    (r : ℤ) (T : Order → Trial n Ω) (hc : (T true).M + (T false).M + 2*((r:ℝ)/S) ≤ 0) :
    (T true).Q.E (fun ω => (pay r b true ((T true).Y ω):ℝ)) +
    (T false).Q.E (fun ω => (pay r b false ((T false).Y ω):ℝ)) ≤ 2*P := by
  let x := fun e => (T e).M-b.target e
  have hx : x true + x false + 2*((b.adjust r:ℝ)/S) ≤ 0 := by
    unfold x
    linarith only [hc, targets h r]
  obtain ⟨L,R,hL,hR,hs⟩ := prices (grid hn ok) x hx
  apply (add_le_add (required_bound hn ok h true (T true) hL)
    (required_bound hn ok h false (T false) hR)).trans
  apply blend_pair (tilt_low _ _ _) (tilt_high _ _ _) (tilt_low _ _ _) (tilt_high _ _ _)
  · exact (add_le_add (clip_le _ _ _) (clip_le _ _ _)).trans hs
  · exact clip_other W true _
  · rw [add_comm]; exact clip_other W false _
  · linarith only [protection_cost W true, protection_cost W false]

end CountBet

theorem counts_bounded (hn : 1 ≤ n) (m : ℚ) : Bounded (counts n) m := by
  intro s b ok e xs
  change b.legal = true at ok
  cases h : b.need with
  | none => exact CountBet.plain_max h e (CountBet.grid hn ok e) _ xs
  | some W => exact CountBet.required_max hn ok h _ e xs

theorem counts_paired (hn : 1 ≤ n) (r : ℤ) : Paired (counts n) r := by
  intro b ok Ω _ T hc
  change b.legal = true at ok
  cases h : b.need with
  | none => exact CountBet.plain_pair hn ok h r T hc
  | some W => exact CountBet.required_pair hn ok h r T hc

theorem counts_fair (hn : 1 ≤ n) (m : ℚ) : FairMenu (counts n) m :=
  fair_of_paired hn (fun _ => counts_paired hn _)

theorem random_order_counts {p : Plan} (v : p.Valid n) {A : Fin p.k → Type}
    [∀ t, DecidableEq (A t)] (choose : Strategy n (CountBet n)) (Q : Law Ω)
    (R : Ω → Path n p.k) (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p (counts n) choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p (counts n) choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  frame (counts_bounded v.cases p.m) (counts_fair v.cases p.m) choose h

end
end Arci
