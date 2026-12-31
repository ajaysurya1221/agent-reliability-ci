import Arci.Draw
import Arci.Mean

/-! The executable cases are Boolean masks. These identities let us reason
with finite products on exactly the same sets. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset
variable {n : ℕ} {Ω : Type} [Fintype Ω]

def sites (a : Mask n) : Finset (Fin n) := univ.filter fun i => a i

@[simp] theorem mem_sites {a : Mask n} {i : Fin n} : i ∈ sites a ↔ a i = true := by
  simp [sites]

private theorem bit_nat (b : Bool) : b.toNat = if b then 1 else 0 := by cases b <;> rfl

@[simp] theorem card_sites (a : Mask n) : (sites a).card = count a := by
  simp [sites, count, Fin.sum_ofFn, bit_nat, sum_boole]

theorem count_le (a : Mask n) : count a ≤ n := by
  simpa using card_le_card (subset_univ (sites a))

theorem cast_count (a : Mask n) : (count a : ℝ) = ∑ i, if a i then (1 : ℝ) else 0 := by
  rw [← card_sites, sum_boole]; rfl

theorem cast_hits (a : Mask n) (xs : Signs n) (d : Sign) :
    (hits a xs d : ℝ) = ∑ i, if a i = true ∧ xs i = d then (1 : ℝ) else 0 := by
  simp [hits, cast_count]

theorem count_mono {a b : Mask n} (h : ∀ i, a i = true → b i = true) : count a ≤ count b := by
  rw [← card_sites, ← card_sites]
  apply card_le_card
  intro i hi
  exact mem_sites.mpr (h i (mem_sites.mp hi))

theorem hits_le (a : Mask n) (xs : Signs n) (d : Sign) : hits a xs d ≤ count a :=
  count_mono fun _ h => (Bool.and_eq_true_iff.mp h).1

theorem hits_hide {xs ys : Signs n} (h : Hides ys xs) (a : Mask n) (d : Sign) (hd : d ≠ .loss) :
    hits a ys d ≤ hits a xs d := by
  apply count_mono
  intro i
  simp only [Bool.and_eq_true, beq_iff_eq]
  rcases h i with hi | hi
  · exact fun ⟨_, e⟩ => (hd (e.symm.trans hi)).elim
  · rw [hi]; exact id

theorem losses_hide {xs ys : Signs n} (h : Hides ys xs) (a : Mask n) :
    hits a xs .loss ≤ hits a ys .loss := by
  apply count_mono
  intro i
  simp only [Bool.and_eq_true, beq_iff_eq]
  exact fun ⟨ha, he⟩ => ⟨ha, (h i).elim id (·.trans he)⟩

theorem noLoss_iff {xs : Signs n} {a : Mask n} :
    noLoss a xs = true ↔ ∀ i, a i = true → xs i ≠ .loss := by simp [noLoss]

theorem noLoss_hide {xs ys : Signs n} (h : Hides ys xs) (a : Mask n)
    (hy : noLoss a ys = true) : noLoss a xs = true := by
  refine noLoss_iff.mpr fun i hi => ?_
  have he := noLoss_iff.mp hy i hi
  rwa [← (h i).resolve_left he]

theorem count_pow (a : Mask n) (c : ℝ) :
    c ^ count a = ∏ i, if a i then c else 1 := by
  rw [← prod_filter, prod_const, ← card_sites]; rfl

theorem hits_pow (a : Mask n) (xs : Signs n) (d : Sign) (c : ℝ) :
    c ^ hits a xs d = ∏ i, if a i = true ∧ xs i = d then c else 1 := by
  simp [hits, count_pow]

theorem Trial.subprod (T : Trial n Ω) (a : Finset (Fin n)) (f : Fin n → Sign → ℝ) :
    T.Q.E (fun ω => ∏ i ∈ a, f i (T.X ω i)) = ∏ i ∈ a, T.Q.E (fun ω => f i (T.X ω i)) := by
  have h := T.factorize (fun i x => if i ∈ a then f i x else 1)
  have eq (i : Fin n) :
      T.Q.E (fun ω => if i ∈ a then f i (T.X ω i) else 1) =
        if i ∈ a then T.Q.E (fun ω => f i (T.X ω i)) else 1 := by
    by_cases hi : i ∈ a <;> simp [hi]
  simpa only [eq, ← prod_filter, filter_mem_eq_inter, univ_inter] using h

/-- A useful product bound without exponentials. -/
theorem product_shortfall {ι : Type} (a : Finset ι) (q : ι → ℝ)
    (h0 : ∀ i ∈ a, 0 ≤ q i) (h1 : ∀ i ∈ a, q i ≤ 1) :
    (∏ i ∈ a, q i) * (1 + ∑ i ∈ a, (1 - q i)) ≤ 1 := by
  classical
  induction a using Finset.induction_on with
  | empty => simp
  | @insert i a hi ih =>
    rw [forall_mem_insert] at h0 h1
    have s := sum_nonneg (fun j hj => sub_nonneg.mpr (h1.2 j hj))
    have h : q i * (1 + ((1 - q i) + ∑ j ∈ a, (1 - q j))) ≤ 1 + ∑ j ∈ a, (1 - q j) := by
      nlinarith [mul_nonneg (sub_nonneg.mpr h1.1) s, sq_nonneg (1 - q i)]
    rw [sum_insert hi, prod_insert hi, mul_comm (q i), mul_assoc]
    exact (mul_le_mul_of_nonneg_left h (prod_nonneg h0.2)).trans (ih h0.2 h1.2)

end
end Arci
