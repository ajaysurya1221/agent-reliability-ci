import Arci.WhileOpen

/-!
# Random-order campaigns

The conditioning and total-expectation arguments adapt Arci.Known from the
case-history proof. Here we work directly with the frozen integer balances.
Draws.while_open shows that the full hypotheses imply those needed for
a stopped campaign. Each conclusion below uses the corresponding result
with the weaker hypotheses from Arci.WhileOpen.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n : Nat} {B Ω : Type} [Fintype Ω] {M : Menu n B} {p : Plan}
variable {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
variable {Q : Law Ω} {R : Ω → Path n p.k} {H : ∀ t : Fin p.k, Ω → A t}

/-- On every positive-mass fibre all arguments of the strategy are fixed.
The current order and the current grades are only used in settlement. -/
theorem known_step (fm : FairMenu M p.m) (choose : Strategy n B) (s : Side)
    (h : Draws Q R H)
    (wrong : ∀ t x (hx : 0 < Q.prob (H t) x), Null s p.m (conditionalLoss h t x hx))
    (t : Fin p.k) (x : A t) (hx : 0 < Q.prob (H t) x) :
    (Q.given (H t) x hx).E
      (fun ω => ((replay p M choose (stream (R ω)) (t.val + 1)).balance s : ℝ)) ≤
    (Q.given (H t) x hx).E
      (fun ω => ((replay p M choose (stream (R ω)) t.val).balance s : ℝ)) :=
  open_step fm choose s (h.while_open M choose s wrong) t x hx

theorem balance_mean (fm : FairMenu M p.m) (choose : Strategy n B) (s : Side)
    (h : Draws Q R H)
    (wrong : ∀ t x (hx : 0 < Q.prob (H t) x), Null s p.m (conditionalLoss h t x hx)) :
    ∀ t ≤ p.k, Q.E (fun ω => ((replay p M choose (stream (R ω)) t).balance s : ℝ)) ≤ P :=
  open_balance_mean fm choose s (h.while_open M choose s wrong)

theorem wrong_verdict (bd : Bounded M p.m) (fm : FairMenu M p.m)
    (choose : Strategy n B) (s : Side) (h : Draws Q R H)
    (wrong : ∀ t x (hx : 0 < Q.prob (H t) x), Null s p.m (conditionalLoss h t x hx)) :
    Q.prob (fun ω => (run p M choose (R ω)).verdict) s.claim ≤ (1 : ℝ) / 40 :=
  frame_while_open bd fm choose s (h.while_open M choose s wrong)

/-- The frame theorem has just the two local bet hypotheses. -/
theorem frame (bd : Bounded M p.m) (fm : FairMenu M p.m)
    (choose : Strategy n B) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p M choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p M choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  ⟨fun hp => wrong_verdict bd fm choose .pass h hp,
   fun hb => wrong_verdict bd fm choose .block h hb⟩

theorem frame_at_margin (bd : Bounded M p.m) (fm : FairMenu M p.m)
    (choose : Strategy n B) (h : Draws Q R H)
    (equal : ∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx = (p.m : ℝ)) :
    Q.prob (fun ω => decide ((run p M choose (R ω)).verdict = .pass ∨
      (run p M choose (R ω)).verdict = .block)) true ≤ (1 : ℝ) / 20 := by
  obtain ⟨pass, block⟩ := frame bd fm choose h
  have hp := pass fun t x hx => (equal t x hx).ge
  have hb := block fun t x hx => (equal t x hx).le
  refine le_trans ?_ ((add_le_add hp hb).trans (by norm_num))
  unfold Law.prob
  rw [← Finset.sum_add_distrib]
  apply Finset.sum_le_sum
  intro ω _
  cases hv : (run p M choose (R ω)).verdict <;> simp [Law.piece, hv]

end
end Arci
