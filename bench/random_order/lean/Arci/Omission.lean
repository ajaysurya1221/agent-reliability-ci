import Arci.Enclose
import Arci.CountPrice

/-!
Uncounted cases for both depths. Write T = d o - omitted. At a watched
site d times expected credit is at most 1 plus its mean sign. Summing
this inequality also accounts for all the free sites.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem cast_complement (C : Mask n) : (count (complement C):ℝ) = (n:ℝ)-count C := by
  have h : (count C:ℝ) + count (complement C) = n := by
    rw [cast_count,cast_count,← sum_add_distrib]
    have h1 (i : Fin n) : (if C i then (1:ℝ) else 0) +
        (if complement C i then 1 else 0) = 1 := by
      cases hc : C i <;> simp [complement,hc]
    simp only [h1, sum_const,card_univ,Fintype.card_fin,nsmul_eq_mul,mul_one]
  linarith only [h]

theorem count_complement (C : Mask n) : count (complement C) = n-count C := by
  exact Nat.cast_injective (R := ℝ) (by rw [cast_complement,Nat.cast_sub (count_le _)])

namespace CountBet

def watch (b : CountBet n) (e : Order) : Mask n :=
  match b.need with
  | none => complement b.use
  | some W => W e

def credit (b : CountBet n) (e : Order) (i : Fin n) (s : Sign) : ℝ :=
  if b.watch e i then
    match s with
    | .loss => 0
    | .tie => 1 / b.depth
    | .win => 1
  else 1

def target (b : CountBet n) (e : Order) : ℝ := b.depth * (b.o e:ℝ) - b.omitted

def H (b : CountBet n) (e : Order) : ℝ → ℝ :=
  if b.o e = 0 then curve (b.size e) (b.A e) (b.B e)
  else envelope (b.size e) (b.A e) (b.B e) b.depth (b.o e)

variable {b : CountBet n} {e : Order}

theorem depth_cases (b : CountBet n) : b.depth = 1 ∨ b.depth = 2 := by
  unfold depth
  split <;> simp

theorem depth_pos (b : CountBet n) : (0:ℝ) < b.depth := by
  rcases b.depth_cases with h | h <;> norm_num [h]

theorem need_valid {W : Order → Mask n} (ok : b.legal) (h : b.need = some W) (e : Order) :
    separate b.use (W e) ∧ 2 ≤ (b.limits e).b - (b.limits e).a := by
  simp only [legal,h,Bool.and_eq_true,Boundary.apart,decide_eq_true_eq] at ok
  cases e
  · exact ⟨ok.2.1.1.2,ok.2.2⟩
  exact ⟨ok.2.1.1.1,ok.2.1.2⟩

theorem watch_count (b : CountBet n) (e : Order) : count (b.watch e) = b.o e := by
  cases h : b.need <;> simp [o,watch,h,count_complement,omitted]

theorem watch_free (ok : b.legal) (e : Order) (i : Fin n) (hi : b.use i) :
    b.watch e i = false := by
  cases h : b.need with
  | none => simp [watch,h,complement,hi]
  | some W =>
    have hv := (need_valid ok h e).1
    simp only [separate,decide_eq_true_eq] at hv
    simpa [watch,h] using hv i hi

theorem credit_counted (ok : b.legal) (e : Order) (i : Fin n) (hi : b.use i) (s : Sign) :
    b.credit e i s = 1 := by simp [credit,watch_free ok e i hi]

theorem credit_bounds (b : CountBet n) (e : Order) (i : Fin n) (s : Sign) :
    0 ≤ b.credit e i s ∧ b.credit e i s ≤ 1 := by
  rcases b.depth_cases with h | h <;> cases s <;> cases hw : b.watch e i <;>
    norm_num [credit,hw,h]

theorem credit_site (ok : b.legal) (e : Order) (i : Fin n) (s : Sign) :
    (if b.watch e i then b.depth * b.credit e i s else 0) ≤
    (if b.use i then 0 else (1:ℝ)) + val s - (if b.use i then val s else 0) := by
  cases hi : b.use i
  · rcases b.depth_cases with h | h <;> cases s <;> cases hw : b.watch e i <;>
      norm_num [credit,hw,h,val,Sign.value]
  simp [watch_free ok e i hi]

theorem size_ge (b : CountBet n) (e : Order) : count b.use ≤ b.size e := by
  unfold size; split
  · exact le_rfl
  exact le_max_left _ _

theorem size_pos (hn : 1 ≤ n) (ok : b.legal) (e : Order) : 0 < b.size e := by
  have hb := b.B_pos ok e
  unfold size
  split
  · next h =>
    have hc := count_le b.use
    have hd := h.1
    have ho := h.2
    cases hv : b.need <;> simp [depth,o,hv,omitted] at hd ho
    change 0 < count b.use
    omega
  exact hb.trans_le (le_max_right _ _)

theorem region (ok : b.legal) (ho : 0 < b.o e) :
    Omitted (b.size e) (b.A e) (b.B e) b.depth (b.o e) := by
  refine ⟨b.B_pos ok e,?_,?_,ho⟩
  · rw [size,if_neg (by omega : ¬(b.depth = 1 ∧ b.o e = 0))]
    exact le_max_right _ _
  cases h : b.need with
  | none => exact Or.inl (by simp [depth,h])
  | some W =>
    have hh := (need_valid ok h e).2
    have ha := b.valid_limits ok e
    exact Or.inr ⟨by simp [depth,h],by unfold A B; omega⟩

theorem grid (hn : 1 ≤ n) (ok : b.legal) (e : Order) : Grid (b.origin e) (b.H e) := by
  rw [H]
  split
  · next ho =>
    rw [origin,ho]
    exact curve_grid (size_pos hn ok e) (b.B_pos ok e) _
  · next ho => exact (region ok (Nat.pos_of_ne_zero ho)).grid

theorem curve_below (ok : b.legal) (e : Order) (x : ℝ) :
    curve (b.size e) (b.A e) (b.B e) x ≤ b.H e x := by
  rw [H]
  split
  · exact le_rfl
  · next ho => exact (region ok (Nat.pos_of_ne_zero ho)).curve_le x


def avg (b : CountBet n) (e : Order) (T : Trial n Ω) (i : Fin n) : ℝ :=
  T.Q.E (fun ω => b.credit e i (T.X ω i))

theorem avg_nonneg (b : CountBet n) (e : Order) (T : Trial n Ω) (i : Fin n) :
    0 ≤ b.avg e T i := T.Q.E_nonneg (fun _ => (b.credit_bounds e i _).1)

theorem avg_le (b : CountBet n) (e : Order) (T : Trial n Ω) (i : Fin n) :
    b.avg e T i ≤ 1 := T.Q.E_le_const (fun _ => (b.credit_bounds e i _).2)

theorem avg_product (b : CountBet n) (e : Order) (T : Trial n Ω) :
    T.avgWeight (b.credit e) = ∏ i ∈ sites (b.watch e), b.avg e T i := by
  symm
  apply prod_subset (subset_univ _)
  intro i _ hi
  have hw : b.watch e i = false := by simpa using hi
  simp [avg,credit,hw]

theorem cost (ok : b.legal) (e : Order) (T : Trial n Ω) :
    b.depth * (∑ i ∈ sites (b.watch e), b.avg e T i) ≤
      b.omitted + T.M - T.subMean b.use := by
  have hs (i : Fin n) :
      (if b.watch e i then b.depth * b.avg e T i else 0) ≤
        (if b.use i then 0 else (1:ℝ)) + T.mean i - (if b.use i then T.mean i else 0) := by
    have hh := T.Q.E_mono (fun ω => credit_site ok e i (T.X ω i))
    cases hw : b.watch e i <;> cases hc : b.use i <;>
      simpa only [hw,hc, Bool.false_eq_true, if_false, if_true, Trial.mean,
        avg,Law.E_smul,Law.E_add,Law.E_sub,Law.E_const] using hh
  have he : (b.omitted:ℝ) = ∑ i, if b.use i then (0:ℝ) else 1 := by
    rw [omitted,← count_complement,cast_count]
    apply sum_congr rfl
    intro i _
    cases hx : b.use i <;> simp [complement,hx]
  rw [he,Trial.M,Trial.subMean,sites,sites,sum_filter,sum_filter,mul_sum]
  simp only [mul_ite,mul_zero,← sum_add_distrib,← sum_sub_distrib]
  exact sum_le_sum fun i _ => hs i

theorem weighted_mean (hn : 1 ≤ n) (ok : b.legal) (e : Order) (T : Trial n Ω) :
    T.avgWeight (b.credit e) * curve (b.size e) (b.A e) (b.B e) (T.subMean b.use) ≤
      b.H e (T.M - b.target e) := by
  let c := T.subMean b.use
  let y := T.M - b.target e
  let g := curve (b.size e) (b.A e) (b.B e)
  have hs : Shape g := curve_shape (size_pos hn ok e) _ (b.B_pos ok e)
  rw [avg_product]
  let a := sites (b.watch e)
  have hcard : a.card = b.o e := (card_sites _).trans (b.watch_count e)
  have h0 : ∀ i ∈ a, 0 ≤ b.avg e T i := fun i _ => b.avg_nonneg _ _ i
  rcases le_or_gt c y with h | h
  · have hp : (∏ i ∈ a, b.avg e T i) ≤ 1 :=
      prod_le_one h0 (fun i _ => b.avg_le e T i)
    exact (mul_le_of_le_one_left (hs.nonneg c) hp).trans
      ((hs.mono h).trans (curve_below ok _ _))
  let u := c-y
  have hu : 0 < u := sub_pos.mpr h
  have hl : b.depth * (∑ i ∈ a, b.avg e T i) ≤ room b.depth (b.o e) - u := by
    unfold u y c target room
    linarith only [cost ok e T]
  have hr := (mul_nonneg b.depth_pos.le (sum_nonneg h0)).trans hl
  have hu' := sub_nonneg.mp hr
  have ho : 0 < b.o e := Nat.pos_of_ne_zero (by
    intro he
    have h' := hu.trans_le hu'
    simp [room,he] at h')
  have v := region ok ho
  let D := room b.depth (b.o e)
  have hm : (∑ i ∈ a, b.avg e T i) ≤ (a.card:ℝ)*remaining D u := by
    rw [hcard]
    apply le_of_mul_le_mul_left _ b.depth_pos
    rw [← mul_assoc,← room,remaining,mul_div_cancel₀ _ v.hr.ne']
    exact hl
  have hp := product_bound a _ (remaining_nonneg v.hr hu') _ h0 hm
  rw [hcard] at hp
  have hy : y+u = c := add_sub_cancel _ _
  have hx : y+u ≤ b.size e := by
    rw [hy]
    exact (T.subMean_bounds b.use (b.size_ge e)).2
  apply (mul_le_mul_of_nonneg_right hp (hs.nonneg c)).trans
  have hb := v.dominates hu.le hu' hx
  rw [bump, hy,mul_comm] at hb
  rw [H,if_neg ho.ne']
  exact hb

theorem weighted_count (hn : 1 ≤ n) (ok : b.legal) (e : Order) (T : Trial n Ω) :
    T.Q.E (fun ω => weight (b.credit e) (T.X ω) * b.U e (T.X ω)) ≤
      b.H e (T.M - b.target e) :=
  (T.count_bound _ (size_pos hn ok e) (b.size_ge e) _ (b.B_pos ok e) _
    (fun i s => (b.credit_bounds e i s).1) (credit_counted ok e)).trans
    (weighted_mean hn ok e T)

end CountBet
end
end Arci
