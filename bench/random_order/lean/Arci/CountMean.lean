import Arci.Walk
import Arci.TotalScore

/-!
Computing a nonlinear expectation using just the product identity from C3.
The auxiliary weight is a product of nonnegative functions on uncounted
coordinates. A split adds a single-coordinate indicator to that weight.
-/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n : ℕ} {Ω : Type} [Fintype Ω]

def atSign (s x : Sign) : ℝ := if x = s then 1 else 0

theorem atSign_nonneg (s x : Sign) : 0 ≤ atSign s x := by unfold atSign; split <;> norm_num

def Trial.mass (T : Trial n Ω) (i : Fin n) (s : Sign) : ℝ :=
  T.Q.E (fun ω => atSign s (T.X ω i))

theorem Trial.mass_nonneg (T : Trial n Ω) (i : Fin n) (s : Sign) : 0 ≤ T.mass i s :=
  T.Q.E_nonneg fun _ => atSign_nonneg _ _

theorem Trial.mean_mass (T : Trial n Ω) (i : Fin n) :
    T.mean i = T.mass i .win - T.mass i .loss := by
  rw [mean, mass, mass, ← Law.E_sub]
  apply Law.E_congr
  intro ω
  cases T.X ω i <;> simp [atSign, val, Sign.value]

theorem Trial.tie_mass (T : Trial n Ω) (i : Fin n) :
    T.mass i .tie = 1 - T.mass i .win - T.mass i .loss := by
  have h : T.mass i .tie + T.mass i .win + T.mass i .loss = 1 := by
    rw [mass, mass, mass, ← Law.E_add, ← Law.E_add, ← T.Q.E_const 1]
    apply Law.E_congr
    intro ω
    cases T.X ω i <;> simp [atSign]
  linarith only [h]

def weight (f : Fin n → Sign → ℝ) (xs : Signs n) : ℝ := ∏ i, f i (xs i)

def Trial.avgWeight (T : Trial n Ω) (f : Fin n → Sign → ℝ) : ℝ :=
  ∏ i, T.Q.E (fun ω => f i (T.X ω i))

theorem Trial.avg_nonneg (T : Trial n Ω) {f : Fin n → Sign → ℝ}
    (hf : ∀ i s, 0 ≤ f i s) : 0 ≤ T.avgWeight f :=
  prod_nonneg fun _ _ => T.Q.E_nonneg fun _ => hf _ _

def markSite (f : Fin n → Sign → ℝ) (i : Fin n) (s : Sign) (j : Fin n) (x : Sign) : ℝ :=
  f j x * (if j = i then atSign s x else 1)

theorem weight_mark (f : Fin n → Sign → ℝ) (i : Fin n) (s : Sign) (xs : Signs n) :
    weight (markSite f i s) xs = weight f xs * atSign s (xs i) := by
  simp only [weight, markSite, prod_mul_distrib, prod_ite_eq', mem_univ, if_true]

theorem Trial.avg_mark (T : Trial n Ω) (f : Fin n → Sign → ℝ) (i : Fin n) (s : Sign)
    (h : ∀ x, f i x = 1) :
    T.avgWeight (markSite f i s) = T.avgWeight f * T.mass i s := by
  rw [avgWeight, ← T.factorize]
  change T.Q.E (fun ω => weight (markSite f i s) (T.X ω)) = _
  simp only [weight_mark]
  exact T.coordinate f i (atSign s) h

def tally (C : Finset (Fin n)) (a b : ℤ) (xs : Signs n) : ℝ :=
  payoff (a - ∑ i ∈ C, if xs i = .win then 1 else 0)
         (b - ∑ i ∈ C, if xs i = .loss then 1 else 0)

theorem tally_insert {C : Finset (Fin n)} {i : Fin n} (hi : i ∉ C) (a b : ℤ)
    (f : Fin n → Sign → ℝ) (xs : Signs n) :
    weight f xs * tally (insert i C) a b xs =
      weight (markSite f i .win) xs * tally C (a-1) b xs +
      weight (markSite f i .loss) xs * tally C a (b-1) xs +
      weight (markSite f i .tie) xs * tally C a b xs := by
  simp only [tally, sum_insert hi, weight_mark]
  cases xs i <;> simp [atSign, ← sub_sub]

theorem Trial.means_signed (T : Trial n Ω) (C : Finset (Fin n)) :
    Signed (C.toList.map T.mean) := by
  intro t ht
  obtain ⟨i,_,rfl⟩ := List.mem_map.mp ht
  exact ⟨T.le_mean i, T.mean_le i⟩

theorem Trial.tally_walk (T : Trial n Ω) (C : Finset (Fin n)) (a b : ℤ)
    (f : Fin n → Sign → ℝ) (hf : ∀ i s, 0 ≤ f i s) (hc : ∀ i ∈ C, ∀ s, f i s = 1) :
    T.Q.E (fun ω => weight f (T.X ω) * tally C a b (T.X ω)) ≤
      T.avgWeight f * walk (C.toList.map T.mean) a b := by
  induction C using Finset.induction_on generalizing a b f with
  | empty =>
    simp [tally, weight, Law.E_mul, T.factorize, avgWeight, walk]
  | @insert i C hi ih =>
    rw [forall_mem_insert] at hc
    have part (s : Sign) (u v : ℤ) :
        T.Q.E (fun ω => weight (markSite f i s) (T.X ω) * tally C u v (T.X ω)) ≤
          T.avgWeight f * T.mass i s * walk (C.toList.map T.mean) u v := by
      rw [← T.avg_mark f i s hc.1]
      apply ih
      · intro j x
        unfold markSite
        exact mul_nonneg (hf _ _) (by split; apply atSign_nonneg; exact zero_le_one)
      · intro j hj x
        have hji : j ≠ i := fun h => hi (h ▸ hj)
        simp [markSite, hc.2 j hj x, hji]
    simp only [tally_insert hi, Law.E_add]
    apply (add_le_add (add_le_add (part .win (a-1) b) (part .loss a (b-1))) (part .tie a b)).trans
    rw [walk_perm ((toList_insert hi).map T.mean), List.map_cons, walk, T.mean_mass, T.tie_mass]
    simp only [mul_assoc, ← mul_add]
    exact mul_le_mul_of_nonneg_left
      (squeeze_case (T.mass_nonneg i _) (T.mass_nonneg i _) (walk_super (T.means_signed C) a b))
      (T.avg_nonneg hf)


theorem hits_eq (C : Mask n) (xs : Signs n) (s : Sign) :
    (hits C xs s : ℤ) = ∑ i ∈ sites C, if xs i = s then 1 else 0 := by
  have he : (hits C xs s : ℝ) = ∑ i ∈ sites C, if xs i = s then (1 : ℝ) else 0 := by
    simp only [cast_hits, sites, sum_filter, ite_and]
  exact_mod_cast he

def countValue (C : Mask n) (a b : ℕ) (xs : Signs n) : ℝ :=
  payoff (a - hits C xs .win) (b - hits C xs .loss)

theorem countValue_nonneg (C : Mask n) (a b : ℕ) (xs : Signs n) : 0 ≤ countValue C a b xs :=
  payoff_nonneg _ _

theorem countValue_hide (C : Mask n) (a b : ℕ) {xs ys : Signs n} (h : Hides ys xs) :
    countValue C a b ys ≤ countValue C a b xs := by
  have hw := hits_hide h C .win (by decide)
  have hv := losses_hide h C
  unfold countValue
  exact (payoff_antitone _ (show (a : ℤ) - hits C xs .win ≤ a - hits C ys .win by omega)).trans
    (payoff_mono _ (by omega))

def Trial.subMean (T : Trial n Ω) (C : Mask n) : ℝ := ∑ i ∈ sites C, T.mean i

theorem Trial.subMean_bounds (T : Trial n Ω) (C : Mask n) {k : ℕ} (hk : count C ≤ k) :
    -(k : ℝ) ≤ T.subMean C ∧ T.subMean C ≤ k := by
  have h := signed_sum (T.means_signed (sites C)) (n := k) (by simpa)
  rwa [sum_map_toList] at h

/-- Step 3 with optional always-tied padding and independent outside factors. -/
theorem Trial.count_bound (T : Trial n Ω) (C : Mask n) {k b : ℕ} (hk : 0 < k)
    (hlen : count C ≤ k) (a : ℕ) (hb : 0 < b)
    (f : Fin n → Sign → ℝ) (hf : ∀ i s, 0 ≤ f i s) (hc : ∀ i, C i → ∀ s, f i s = 1) :
    T.Q.E (fun ω => weight f (T.X ω) * countValue C a b (T.X ω)) ≤
      T.avgWeight f * curve k a b (T.subMean C) := by
  have h := T.tally_walk (sites C) a b f hf (fun i hi => hc i (mem_sites.mp hi))
  have h' := walk_bound (T.means_signed (sites C)) hk (by simpa) a hb
  rw [sum_map_toList] at h'
  simpa only [countValue,hits_eq,tally] using
    h.trans (mul_le_mul_of_nonneg_left h' (T.avg_nonneg hf))

end
end Arci
