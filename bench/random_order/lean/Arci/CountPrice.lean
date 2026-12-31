import Arci.CountMean
import Arci.Split

/-!
The integer origin of each order shifts its real upper bound. The two
differences of boundary locations cancel. A raw payoff on the report
is bounded directly by a real variable on the truth.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem curve_grid {k a b : ℕ} (hk : 0 < k) (hb : 0 < b) (d : ℕ) :
    Grid (bound k a b d 0) (curve k a b) := by
  refine ⟨curve_shape hk a hb, fun z => ?_⟩
  simp only [bound, if_true]
  exact enclose_holds _ _ _ (by rw [Rat.cast_mul, Rat.cast_natCast, cast_h])
    ((curve_shape hk _ hb).nonneg _)

namespace CountBet

def A (b : CountBet n) (e : Order) : ℕ := (b.limits e).a.toNat
def B (b : CountBet n) (e : Order) : ℕ := (b.limits e).b.toNat

def origin (b : CountBet n) (e : Order) : ℤ → Bounds :=
  bound (b.size e) (b.A e) (b.B e) b.depth (b.o e)

def U (b : CountBet n) (e : Order) (xs : Signs n) : ℝ := countValue b.use (b.A e) (b.B e) xs

variable {b : CountBet n} {r : ℤ} {F : Order → ℝ → ℝ}

theorem valid_limits (ok : b.legal) (e : Order) :
    0 ≤ (b.limits e).a ∧ 1 ≤ (b.limits e).b := by
  simp only [legal, Bool.and_eq_true, Boundary.valid, decide_eq_true_eq] at ok
  cases e
  · exact ok.1.2
  · exact ok.1.1

theorem B_pos (ok : b.legal) (e : Order) : 0 < b.B e := by
  have h := valid_limits ok e
  unfold B
  omega

theorem U_nonneg (b : CountBet n) (e : Order) (xs : Signs n) : 0 ≤ b.U e xs :=
  countValue_nonneg _ _ _ _

theorem raw_le (ok : b.legal) (e : Order) {xs ys : Signs n} (h : Hides ys xs) (t : ℕ) :
    (b.raw e ys t : ℝ) / P ≤ b.U e xs / 2^t := by
  let q := P * R ((b.limits e).a - hits b.use ys .win)
    ((b.limits e).b - hits b.use ys .loss) / (2^t : ℕ)
  have he : (q : ℝ) = (P:ℝ)*b.U e ys / 2^t := by
    obtain ⟨ha,hb⟩ := valid_limits ok e
    unfold q U countValue payoff A B
    rw [Int.toNat_of_nonneg ha, Int.toNat_of_nonneg (by omega : 0 ≤ (b.limits e).b)]
    push_cast
    rfl
  have hq : (0:ℝ) ≤ q := by
    rw [he]
    exact div_nonneg (mul_nonneg P_real.le (b.U_nonneg e ys)) (by positivity)
  apply (div_le_iff₀ P_real).mpr
  apply ((down_le hq).trans_eq he).trans
  rw [div_mul_eq_mul_div, mul_comm (b.U e xs)]
  exact div_le_div_of_nonneg_right (mul_le_mul_of_nonneg_left
    (countValue_hide _ _ _ h) P_real.le) (by positivity)

theorem offered_eq (b : CountBet n) (r : ℤ) (e : Order) (xs : Signs n) (t : ℕ) :
    b.offered r e xs t = offer (b.bounds r e) (b.bounds r (!e)) (b.raw e xs t) := by
  unfold offered
  dsimp only
  split
  · next h => simp [offer,h]
  rfl

theorem offered_price (ok : b.legal) (e : Order) {L : Price}
    (hl : Prices L (b.bounds r e) (b.bounds r (!e))) {xs ys : Signs n} (h : Hides ys xs) (t : ℕ) :
    (b.offered r e ys t:ℝ) ≤ L.atValue (b.U e xs / 2^t) := by
  rw [offered_eq]
  exact (hl _).trans (L.mono (raw_le ok e h t))

theorem offered_max (e : Order) {f : ℝ → ℝ} (h : Grid (b.origin e) f)
    (r : ℤ) (xs : Signs n) (t : ℕ) : b.offered r e xs t ≤ 2*P := by
  rw [offered_eq]
  exact (h.shift (b.center r e)).offer_max _ _

theorem sum_centers (b : CountBet n) (r : ℤ) :
    (b.center r true : ℝ)/S + (b.center r false : ℝ)/S = -(2*((b.adjust r:ℝ)/S)) := by
  simp only [center,shift,Bool.not_true,Bool.not_false]
  push_cast
  ring

theorem prices (hg : ∀ e, Grid (b.origin e) (F e)) (x : Order → ℝ)
    (hx : x true + x false + 2*((b.adjust r:ℝ)/S) ≤ 0) :
    ∃ L R : Price, Prices L (b.bounds r true) (b.bounds r false) ∧
      Prices R (b.bounds r false) (b.bounds r true) ∧
      L.atValue (F true (x true)) + R.atValue (F false (x false)) ≤ 2*P := by
  let z := fun e => x e - (b.center r e:ℝ)/S
  have hz : z true + z false ≤ 0 := by
    unfold z
    linarith only [hx,b.sum_centers r]
  have hp := price_pair ((hg true).shift (b.center r true)) ((hg false).shift (b.center r false)) hz
  simpa only [z, sub_add_cancel] using hp

/-- With no required wins, all the outside cases carry no-loss indicators. -/
def plainValue (b : CountBet n) (e : Order) (xs : Signs n) : ℝ :=
  if noLoss (complement b.use) xs then b.U e xs else 0

theorem plain_max (hn : b.need = none) (e : Order) {f : ℝ → ℝ} (h : Grid (b.origin e) f)
    (r : ℤ) (xs : Signs n) : pay r b e xs ≤ 2*P := by
  simp only [pay, hn]
  split
  · exact offered_max e h r xs 0
  exact Nat.zero_le _

theorem plain_price (ok : b.legal) (hn : b.need = none) (e : Order) {L : Price}
    (hl : Prices L (b.bounds r e) (b.bounds r (!e))) {xs ys : Signs n} (h : Hides ys xs) :
    (pay r b e ys : ℝ) ≤ L.atValue (b.plainValue e xs) := by
  simp only [pay, hn]
  split
  · next hv =>
    rw [plainValue, if_pos (noLoss_hide h _ hv)]
    simpa only [pow_zero,div_one] using offered_price ok e hl h 0
  rw [Nat.cast_zero]
  apply L.nonneg
  unfold plainValue
  split
  · exact b.U_nonneg _ _
  exact le_rfl

theorem plain_paired (ok : b.legal) (hn : b.need = none) (hg : ∀ e, Grid (b.origin e) (F e))
    (T : Order → Trial n Ω) (hb : ∀ e, (T e).Q.E (fun ω => b.plainValue e ((T e).X ω)) ≤
      F e (T e).M) (hx : (T true).M + (T false).M + 2*((r:ℝ)/S) ≤ 0) :
    (T true).Q.E (fun ω => (pay r b true ((T true).Y ω) : ℝ)) +
    (T false).Q.E (fun ω => (pay r b false ((T false).Y ω) : ℝ)) ≤ 2*P := by
  obtain ⟨L,R,hl,hr,hs⟩ := prices (r := r) hg (fun e => (T e).M)
    (by simpa only [adjust,hn] using hx)
  have ht (e : Order) (D : Price) (hd : Prices D (b.bounds r e) (b.bounds r (!e))) :
      (T e).Q.E (fun ω => (pay r b e ((T e).Y ω):ℝ)) ≤ D.atValue (F e (T e).M) :=
    ((T e).Q.E_mono fun ω => plain_price ok hn e hd ((T e).hidden ω)).trans
      (D.unweighted _ _ _ (hb e))
  exact (add_le_add (ht true L hl) (ht false R hr)).trans hs

end CountBet
end
end Arci
