import Arci.Omission

/-! Part 4. Arbitrary counted sets, including the empty set, with no
required-win field. The preceding grid and weight proofs use both depths. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {b : CountBet n} {Ω : Type} [Fintype Ω]

theorem has_loss {xs : Signs n} {W : Mask n} (h : ¬noLoss W xs) :
    ∃ i, W i ∧ xs i = .loss := by
  by_contra hn
  exact h (noLoss_iff.mpr fun i hi he => hn ⟨i,hi,he⟩)

namespace CountBet

theorem plain_credit (hn : b.need = none) (e : Order) (xs : Signs n) :
    b.plainValue e xs = weight (b.credit e) xs * b.U e xs := by
  rw [plainValue,weight]
  split
  · next h =>
    have he (i : Fin n) : b.credit e i (xs i) = 1 := by
      have hi := noLoss_iff.mp h i
      cases hw : complement b.use i <;> cases hx : xs i <;>
        simp [credit,depth,watch,hn,hw,hx] at hi ⊢
    simp only [he, prod_const_one, one_mul]
  · next h =>
    obtain ⟨i,hi,he⟩ := has_loss h
    rw [prod_eq_zero (mem_univ i) (by simp [credit,watch,hn,hi,he]),zero_mul]

theorem plain_bound (hn : 1 ≤ n) (ok : b.legal) (ht : b.need = none) (e : Order)
    (T : Trial n Ω) :
    T.Q.E (fun ω => b.plainValue e (T.X ω)) ≤ b.H e T.M := by
  have he : b.target e = 0 := by simp [target,o,depth,ht]
  simpa only [plain_credit ht,he,sub_zero] using weighted_count hn ok e T

theorem plain_pair (hn : 1 ≤ n) (ok : b.legal) (ht : b.need = none)
    (r : ℤ) (T : Order → Trial n Ω) (hc : (T true).M + (T false).M + 2*((r:ℝ)/S) ≤ 0) :
    (T true).Q.E (fun ω => (pay r b true ((T true).Y ω):ℝ)) +
    (T false).Q.E (fun ω => (pay r b false ((T false).Y ω):ℝ)) ≤ 2*P :=
  plain_paired ok ht (grid hn ok) T (fun e => plain_bound hn ok ht e (T e)) hc

end CountBet

def plainCounts (n : ℕ) : Menu n (CountBet n) :=
  ⟨fun _ b => b.legal && b.need.isNone, CountBet.pay⟩

theorem plainCounts_bounded (hn : 1 ≤ n) (m : ℚ) : Bounded (plainCounts n) m := by
  intro s b ok e xs
  simp only [plainCounts, Bool.and_eq_true, Option.isNone_iff_eq_none] at ok
  exact CountBet.plain_max ok.2 e (CountBet.grid hn ok.1 e) _ xs

theorem plainCounts_paired (hn : 1 ≤ n) (r : ℤ) : Paired (plainCounts n) r := by
  intro b ok Ω _ T hc
  simp only [plainCounts,Bool.and_eq_true, Option.isNone_iff_eq_none] at ok
  exact CountBet.plain_pair hn ok.1 ok.2 r T hc

theorem plainCounts_fair (hn : 1 ≤ n) (m : ℚ) : FairMenu (plainCounts n) m :=
  fair_of_paired hn (fun _ => plainCounts_paired hn _)

theorem random_order_plainCounts {p : Plan} (v : p.Valid n) {A : Fin p.k → Type}
    [∀ t, DecidableEq (A t)] (choose : Strategy n (CountBet n)) (Q : Law Ω)
    (R : Ω → Path n p.k) (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p (plainCounts n) choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p (plainCounts n) choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  frame (plainCounts_bounded v.cases p.m) (plainCounts_fair v.cases p.m) choose h

end
end Arci
