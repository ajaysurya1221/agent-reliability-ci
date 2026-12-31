import Arci.Bets
import Arci.CountProof
import Arci.SlackProof
import Arci.Example

/-!
# The random-order rule

All three bet families use the same unmodified executable legality and
payment functions in the proof and in the comparison driver. The strategy
is arbitrary, including at histories where it would return an illegal bet.
The two logical implications in random_order have separate C4 hypotheses.
The concrete witness not_empty is in Arci.Example.
-/
set_option autoImplicit false
namespace Arci
noncomputable section

variable {n : ℕ} {p : Plan}

/-- First local bound for the complete rule. Payments are natural numbers. -/
theorem menu_bounded (hn : 1 ≤ n) (m : ℚ) : Bounded (menu n) m := by
  intro s b ok
  cases b with
  | count b => exact counts_bounded hn m s b ok
  | forecast b => exact forecasts_bounded n m s b ok
  | slack b => exact slack_bounded n m s b ok

/-- Second local bound for the complete rule. The expectation is taken on
the actual integer payment after hiding all the missing pairs. -/
theorem menu_fair (v : p.Valid n) : FairMenu (menu n) p.m := by
  intro s b ok
  cases b with
  | count b => exact counts_fair v.cases p.m s b ok
  | forecast b => exact forecasts_fair v.cases p.m s b ok
  | slack b => exact slack_fair v s b ok

theorem local_bounds (v : p.Valid n) : Bounded (menu n) p.m ∧ FairMenu (menu n) p.m :=
  ⟨menu_bounded v.cases p.m, menu_fair v⟩

variable {Ω : Type} [Fintype Ω]

/-- The same bound for a chosen side when missing draws after a stop
are filled in arbitrarily. Only a label containing a positive-weight live
sample needs to fix the played history and satisfy C1–C4. -/
theorem random_order_while_open (v : p.Valid n) {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
    (choose : Strategy n (Bet n)) (s : Side) (Q : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (h : WhileOpen p (menu n) choose s Q R H) :
    Q.prob (fun ω => (run p (menu n) choose (R ω)).verdict) s.claim ≤ (1 : ℝ) / 40 :=
  frame_while_open (menu_bounded v.cases p.m) (menu_fair v) choose s h

/-- Neither direction assumes the other side's half of C4. -/
theorem random_order (v : p.Valid n) {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
    (choose : Strategy n (Bet n)) (Q : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p (menu n) choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p (menu n) choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  frame (menu_bounded v.cases p.m) (menu_fair v) choose h

/-- At equality, bound the probability of either decision. -/
theorem at_margin (v : p.Valid n) {A : Fin p.k → Type} [∀ t, DecidableEq (A t)]
    (choose : Strategy n (Bet n)) (Q : Law Ω) (R : Ω → Path n p.k)
    (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H)
    (equal : ∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx = (p.m : ℝ)) :
    Q.prob (fun ω => decide ((run p (menu n) choose (R ω)).verdict = .pass ∨
      (run p (menu n) choose (R ω)).verdict = .block)) true ≤ (1 : ℝ) / 20 :=
  frame_at_margin (menu_bounded v.cases p.m) (menu_fair v) choose h equal

/-- For any sequence of reports, including those of probability zero, at
every prefix the recorded decision round and the prefix length are both
at least six if a decision has been reached. No coin hypothesis is needed. -/
theorem not_before_round_six (hn : 1 ≤ n) (p : Plan) (choose : Strategy n (Bet n))
    (xs : ℕ → Observed n) (t : ℕ)
    (win : (replay p (menu n) choose xs t).verdict = .pass ∨
           (replay p (menu n) choose xs t).verdict = .block) :
    6 ≤ (replay p (menu n) choose xs t).round ∧ 6 ≤ t := by
  rcases win with h | h
  · exact frame_not_before_round_six (menu_bounded hn p.m) choose xs .pass t h
  exact frame_not_before_round_six (menu_bounded hn p.m) choose xs .block t h

theorem run_not_before_round_six (v : p.Valid n) (choose : Strategy n (Bet n))
    (xs : Path n p.k)
    (win : (run p (menu n) choose xs).verdict = .pass ∨ (run p (menu n) choose xs).verdict = .block) :
    6 ≤ (run p (menu n) choose xs).round :=
  (not_before_round_six v.cases p choose (stream xs) p.k win).1

end
end Arci
