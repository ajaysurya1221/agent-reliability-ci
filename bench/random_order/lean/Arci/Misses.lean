import Arci.Decay

/-! Step 9. Each miss contributes a factor 1/2. An independent product
bound uses the shortfall of the target from the true mean. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {Ω : Type} [Fintype Ω]

namespace CaseList

def miss (a : CaseList n) (i : Fin n) (s : Sign) : ℕ :=
  (if a.need i && s != .win then 1 else 0) +
  (if complement a.free i = true ∧ s = .loss then 1 else 0)

def want (a : CaseList n) (i : Fin n) : ℝ :=
  (if a.need i then 1 else 0) - (if a.free i then 1 else 0)

theorem misses_sum (a : CaseList n) (xs : Signs n) :
    misses a xs = ∑ i, a.miss i (xs i) := by
  apply Nat.cast_injective (R := ℝ)
  rw [misses, Nat.cast_add, cast_count, cast_hits]
  simp only [miss, sum_add_distrib, Nat.cast_add, Nat.cast_sum,Nat.cast_ite,Nat.cast_one,Nat.cast_zero]

theorem target_sum (a : CaseList n) : (a.target:ℝ) = ∑ i, a.want i := by
  simp only [target,Int.cast_sub,Int.cast_natCast,cast_count,want,sum_sub_distrib]

theorem miss_value (a : CaseList n) (ok : separate a.need a.free) (i : Fin n) (s : Sign) :
    (a.miss i s:ℝ) = max (a.want i - val s) 0 := by
  have hi := sep_iff.mp ok i
  cases hu : a.need i <;> cases hf : a.free i <;> cases s <;>
    simp +decide [miss,want,complement,hu,hf,val,Sign.value] at hi ⊢
  norm_num

theorem misses_hidden (a : CaseList n) (ok : separate a.need a.free)
    {xs ys : Signs n} (h : Hides ys xs) : misses a xs ≤ misses a ys := by
  rw [misses_sum,misses_sum]
  apply sum_le_sum
  intro i _
  apply (Nat.cast_le (α := ℝ)).mp
  rw [miss_value a ok,miss_value a ok]
  exact max_le_max (sub_le_sub_left (Int.cast_le.mpr (h.le i)) _) le_rfl

theorem miss_two (a : CaseList n) (i : Fin n) (s : Sign) : a.miss i s ≤ 2 := by
  unfold miss
  split_ifs <;> decide

theorem miss_chord (a : CaseList n) (ok : separate a.need a.free) (i : Fin n) (s : Sign) :
    (1/2:ℝ)^a.miss i s ≤ 1-(3/8)*(a.want i - val s) := by
  have hh : (a.want i-val s) ≤ (a.miss i s:ℝ) := by rw [miss_value a ok]; exact le_max_left _ _
  apply le_trans _ (sub_le_sub_left (mul_le_mul_of_nonneg_left hh
    (by norm_num : (0:ℝ) ≤ 3/8)) 1)
  have hm := miss_two a i s
  rcases (show a.miss i s = 0 ∨ a.miss i s = 1 ∨ a.miss i s = 2 by omega)
    with he | he | he <;> norm_num [he]

def chance (a : CaseList n) (T : Trial n Ω) (i : Fin n) : ℝ :=
  T.Q.E (fun ω => (1/2:ℝ) ^ a.miss i (T.X ω i))

theorem chance_le (a : CaseList n) (ok : separate a.need a.free) (T : Trial n Ω) (i : Fin n) :
    a.chance T i ≤ 1-(3/8)*(a.want i-T.mean i) := by
  have h := T.Q.E_mono (fun ω => a.miss_chord ok i (T.X ω i))
  simpa only [chance,Trial.mean,Law.E_sub,Law.E_const,Law.E_smul] using h

theorem chance_sum (a : CaseList n) (hn : 0 < n) (ok : separate a.need a.free)
    (T : Trial n Ω) {z : ℝ} (hz : z = 0 ∨ z ≤ (a.target:ℝ)-T.M) :
    ∑ i, a.chance T i ≤ n * decayBase n z := by
  rcases hz with rfl | hz
  · have h : ∑ i, a.chance T i ≤ ∑ _i : Fin n, (1:ℝ) :=
      sum_le_sum fun i _ => T.Q.E_le_const fun _ =>
        pow_le_one₀ (by norm_num : (0:ℝ) ≤ 1/2) (by norm_num)
    simpa [decayBase] using h
  have h := sum_le_sum (s := univ) (fun i _ => a.chance_le ok T i)
  rw [sum_sub_distrib,← mul_sum,sum_sub_distrib,sum_const,card_univ,Fintype.card_fin,
    nsmul_eq_mul,mul_one,← target_sum] at h
  apply h.trans
  apply le_trans _ (mul_le_mul_of_nonneg_left (le_max_left _ _) (Nat.cast_nonneg _))
  rw [mul_sub (n:ℝ),mul_one, ← mul_div_assoc, mul_comm (n:ℝ) (3*z),
    mul_div_mul_right _ _ (by exact_mod_cast hn.ne' : (n:ℝ) ≠ 0)]
  unfold Trial.M at hz
  linarith only [hz]

theorem misses_mean (a : CaseList n) (hn : 0 < n) (ok : separate a.need a.free)
    (T : Trial n Ω) {z : ℝ} (hz : z = 0 ∨ z ≤ (a.target:ℝ)-T.M) :
    T.Q.E (fun ω => (1/2:ℝ) ^ misses a (T.X ω)) ≤ decay n z := by
  simp only [misses_sum,← prod_pow_eq_pow_sum]
  rw [T.factorize (fun i s => (1/2:ℝ)^a.miss i s)]
  simpa only [card_univ,Fintype.card_fin] using
    product_bound univ (decayBase n z) (le_max_right _ _) (a.chance T)
      (fun i _ => T.Q.E_nonneg (fun _ => by positivity))
      (by rw [card_univ,Fintype.card_fin]; exact a.chance_sum hn ok T hz)

end CaseList
end
end Arci
