import Arci.CountPrice

/-! Part 3. The menu of count bets using every case and no required wins. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

def everyCase (n : ℕ) : Menu n (CountBet n) :=
  ⟨fun _ b => b.legal && b.need.isNone && decide (b.omitted = 0), CountBet.pay⟩

variable {n : ℕ} {b : CountBet n} {Ω : Type} [Fintype Ω]

theorem CountBet.all_sites (h : b.omitted = 0) : sites b.use = univ := by
  apply eq_univ_of_card
  rw [card_sites, Fintype.card_fin]
  have hc := count_le b.use
  unfold omitted at h
  omega

theorem CountBet.every_grid (hn : 1 ≤ n) (ok : b.legal) (ht : b.need = none)
    (h : b.omitted = 0) (e : Order) :
    Grid (b.origin e) (curve n (b.A e) (b.B e)) := by
  have he : count b.use = n := by rw [← card_sites,b.all_sites h,card_univ,Fintype.card_fin]
  simp only [origin,size,depth,o,ht,h,Option.isSome_none, Bool.false_eq_true, if_false,
    and_self, if_true, he]
  exact curve_grid hn (b.B_pos ok e) 1

theorem CountBet.every_bound (hn : 1 ≤ n) (ok : b.legal) (h : b.omitted = 0)
    (e : Order) (T : Trial n Ω) :
    T.Q.E (fun ω => b.plainValue e (T.X ω)) ≤ curve n (b.A e) (b.B e) T.M := by
  have hall (i : Fin n) : b.use i = true := mem_sites.mp ((all_sites h).symm ▸ mem_univ i)
  have hp (xs : Signs n) : b.plainValue e xs = b.U e xs := by
    simp [plainValue, noLoss, complement, hall]
  have hh := T.count_bound b.use hn (count_le _) (b.A e) (b.B_pos ok e)
    (fun _ _ => 1) (fun _ _ => zero_le_one) (fun _ _ _ => rfl)
  simpa only [hp, U, Trial.subMean, all_sites h, Trial.M, weight, Trial.avgWeight,
    Law.E_const, prod_const_one, one_mul] using hh

theorem everyCase_legal {r : ℤ} (ok : (everyCase n).legal r b) :
    b.legal ∧ b.need = none ∧ b.omitted = 0 := by
  simpa [everyCase, and_assoc] using ok

theorem everyCase_bounded (hn : 1 ≤ n) (m : ℚ) : Bounded (everyCase n) m := by
  intro s b ok e xs
  obtain ⟨h,ht,ho⟩ := everyCase_legal ok
  exact CountBet.plain_max ht e (CountBet.every_grid hn h ht ho e) _ xs

theorem everyCase_paired (hn : 1 ≤ n) (r : ℤ) : Paired (everyCase n) r := by
  intro b ok Ω _ T hc
  obtain ⟨h,ht,ho⟩ := everyCase_legal ok
  exact CountBet.plain_paired (F := fun e => curve n (b.A e) (b.B e)) h ht
    (CountBet.every_grid hn h ht ho) T (fun e => CountBet.every_bound hn h ho e (T e)) hc

theorem everyCase_fair (hn : 1 ≤ n) (m : ℚ) : FairMenu (everyCase n) m :=
  fair_of_paired hn (fun _ => everyCase_paired hn _)

theorem random_order_everyCase {p : Plan} (v : p.Valid n) {A : Fin p.k → Type}
    [∀ t, DecidableEq (A t)] (choose : Strategy n (CountBet n)) (Q : Law Ω)
    (R : Ω → Path n p.k) (H : ∀ t : Fin p.k, Ω → A t) (h : Draws Q R H) :
    ((∀ t x (hx : 0 < Q.prob (H t) x), (p.m : ℝ) ≤ conditionalLoss h t x hx) →
      Q.prob (fun ω => (run p (everyCase n) choose (R ω)).verdict) .pass ≤ (1 : ℝ) / 40) ∧
    ((∀ t x (hx : 0 < Q.prob (H t) x), conditionalLoss h t x hx ≤ (p.m : ℝ)) →
      Q.prob (fun ω => (run p (everyCase n) choose (R ω)).verdict) .block ≤ (1 : ℝ) / 40) :=
  frame (everyCase_bounded v.cases p.m) (everyCase_fair v.cases p.m) choose h

end
end Arci
