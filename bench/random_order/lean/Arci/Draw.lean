import Arci.Rounding

/-!
Step 1. Derive the only constraint on the two sums of expected signs.
A Trial below is constructed from an actual conditional order law.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n : ℕ} {B Ω ι : Type} [Fintype Ω]

theorem Law.E_sum (Q : Law Ω) (t : Finset ι) (f : ι → Ω → ℝ) :
    Q.E (fun ω => ∑ i ∈ t, f i ω) = ∑ i ∈ t, Q.E (f i) := by
  simp only [Law.E, mul_sum]
  rw [sum_comm]

theorem Law.E_le_const (Q : Law Ω) {f : Ω → ℝ} {a : ℝ} (h : ∀ ω, f ω ≤ a) : Q.E f ≤ a :=
  (Q.E_mono h).trans_eq (Q.E_const a)

theorem Law.const_le_E (Q : Law Ω) {f : Ω → ℝ} {a : ℝ} (h : ∀ ω, a ≤ f ω) : a ≤ Q.E f :=
  (Q.E_const a).symm.trans_le (Q.E_mono h)

theorem Law.E_congr (Q : Law Ω) {f g : Ω → ℝ} (h : ∀ ω, f ω = g ω) : Q.E f = Q.E g :=
  congrArg Q.E (funext h)

def val (x : Sign) : ℝ := x.value

theorem val_le (x : Sign) : val x ≤ 1 := by cases x <;> norm_num [val, Sign.value]
theorem le_val (x : Sign) : -1 ≤ val x := by cases x <;> norm_num [val, Sign.value]

structure Trial (n : ℕ) (Ω : Type) [Fintype Ω] where
  Q : Law Ω
  X : Ω → Signs n
  Y : Ω → Signs n
  hidden : ∀ ω, Hides (Y ω) (X ω)
  factorize : ∀ f : Fin n → Sign → ℝ,
    Q.E (fun ω => ∏ i, f i (X ω i)) = ∏ i, Q.E (fun ω => f i (X ω i))

def Trial.mean (T : Trial n Ω) (i : Fin n) : ℝ := T.Q.E (fun ω => val (T.X ω i))
def Trial.M (T : Trial n Ω) : ℝ := ∑ i, T.mean i

theorem Trial.mean_le (T : Trial n Ω) (i : Fin n) : T.mean i ≤ 1 :=
  T.Q.E_le_const fun _ => val_le _

theorem Trial.le_mean (T : Trial n Ω) (i : Fin n) : -1 ≤ T.mean i :=
  T.Q.const_le_E fun _ => le_val _

def orderTrial (s : Side) (Q : Law Ω) (r : Ω → Round n) (h : Fair Q r)
    (hi : Within Q r h) (e : Order) : Trial n Ω where
  Q := inOrder Q r h e
  X ω := truth s (r ω)
  Y ω := seen s (observed (r ω))
  hidden ω := seen_hides s (r ω)
  factorize f := (inOrder Q r h e).E_prod (hi e) (fun i a => f i (grade s a))

theorem order_mean (hn : 1 ≤ n) (s : Side) (Q : Law Ω) (r : Ω → Round n) (h : Fair Q r)
    (hi : Within Q r h) (e : Order) :
    (orderTrial s Q r h hi e).M =
      (s.sign : ℝ) * n * meanDiff (inOrder Q r h e) (fun ω => (r ω).truth) := by
  have hpos : (0 : ℝ) < n := by exact_mod_cast hn
  simp only [Trial.M, Trial.mean, orderTrial, val, truth, grade_value, Int.cast_mul,
    Law.E_smul, ← mul_sum, meanDiff]
  field_simp
  ring

theorem cancellation {m : ℚ} {s : Side} (hn : 1 ≤ n) (Q : Law Ω) (r : Ω → Round n)
    (h : Fair Q r) (hi : Within Q r h) (hw : Null s m (loss Q r h)) :
    (orderTrial s Q r h hi true).M + (orderTrial s Q r h hi false).M +
      2 * ((offset n m s : ℝ) / S) ≤ 0 := by
  rw [order_mean hn, order_mean hn]
  have hx : (s.sign : ℝ) * m ≤ (s.sign : ℝ) * loss Q r h := by
    cases s <;> simp [Side.sign, Null] at hw ⊢ <;> exact hw
  have hmul := mul_le_mul_of_nonneg_left hx (Nat.cast_nonneg n)
  simp only [loss] at hmul
  linarith only [hmul, offset_le n m s]

/-- The possible average gains in the two orders are not constrained separately. -/
def Paired (M : Menu n B) (r : ℤ) : Prop :=
  ∀ b, M.legal r b = true → ∀ {Ω : Type} [Fintype Ω] (T : Order → Trial n Ω),
    (T true).M + (T false).M + 2 * ((r : ℝ) / S) ≤ 0 →
      (T true).Q.E (fun ω => (M.pay r b true ((T true).Y ω) : ℝ)) +
      (T false).Q.E (fun ω => (M.pay r b false ((T false).Y ω) : ℝ)) ≤ 2 * P

theorem fair_average (Q : Law Ω) (r : Ω → Round n) (h : Fair Q r) (f : Order → Ω → ℝ) :
    Q.E (fun ω => f (r ω).order ω) =
      ((inOrder Q r h true).E (f true) + (inOrder Q r h false).E (f false)) / 2 := by
  simp only [inOrder, Law.E, Law.given, h true, h false, Law.piece]
  rw [← sum_add_distrib, sum_div]
  apply sum_congr rfl
  intro ω _
  rcases Bool.eq_false_or_eq_true (r ω).order with he | he <;> simp [he] <;> ring

theorem fair_of_paired {m : ℚ} {M : Menu n B} (hn : 1 ≤ n)
    (hpair : ∀ s, Paired M (offset n m s)) : FairMenu M m := by
  intro s b ok Ω _ Q r h hi hw
  let T := orderTrial s Q r h hi
  have key := hpair s b ok T (cancellation hn Q r h hi hw)
  let f := fun e ω => (M.pay (offset n m s) b e (seen s (observed (r ω))) : ℝ)
  change Q.E (fun ω => f (r ω).order ω) ≤ P
  rw [fair_average Q r h f]
  change ((T true).Q.E _ + (T false).Q.E _) / 2 ≤ _
  exact (div_le_iff₀ (by norm_num : (0 : ℝ) < 2)).mpr (by rw [mul_comm]; exact key)

end
end Arci
