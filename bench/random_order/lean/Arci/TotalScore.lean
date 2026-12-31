import Arci.TotalCap

/-! Separate the outside no-loss indicator from each inside point. -/
set_option autoImplicit false
namespace Arci
noncomputable section
open Finset

variable {n : ℕ} {Ω : Type} [Fintype Ω]

theorem Trial.coordinate (T : Trial n Ω) (f : Fin n → Sign → ℝ) (i : Fin n) (g : Sign → ℝ)
    (hf : ∀ x, f i x = 1) :
    T.Q.E (fun ω => (∏ j, f j (T.X ω j)) * g (T.X ω i)) =
      (∏ j, T.Q.E (fun ω => f j (T.X ω j))) * T.Q.E (fun ω => g (T.X ω i)) := by
  let w := fun j x => f j x * (if j = i then g x else 1)
  have he (xs : Signs n) : ∏ j, w j (xs j) = (∏ j, f j (xs j)) * g (xs i) := by
    simp only [w, prod_mul_distrib, prod_ite_eq', mem_univ, if_true]
  have hm (j : Fin n) : T.Q.E (fun ω => w j (T.X ω j)) =
      T.Q.E (fun ω => f j (T.X ω j)) * (if j = i then T.Q.E (fun ω => g (T.X ω j)) else 1) := by
    by_cases h : j = i
    · subst j
      simp [w, hf]
    · simp [w, h]
  simpa only [he, hm, prod_mul_distrib, prod_ite_eq', mem_univ, if_true] using T.factorize w

namespace Total

def inside (g : Mask n) (i : Fin n) (x : Sign) : ℝ := if g i then 1 + val x else 0

def outside (g : Mask n) (i : Fin n) (x : Sign) : ℝ :=
  if g i = false ∧ x = .loss then 0 else 1

def points (g : Mask n) (xs : Signs n) := count g + hits g xs .win - hits g xs .loss

def q (g : Mask n) (T : Trial n Ω) (i : Fin n) := T.Q.E (fun ω => outside g i (T.X ω i))
def B (g : Mask n) (T : Trial n Ω) := ∑ i, T.Q.E (fun ω => inside g i (T.X ω i))

theorem q0 (g : Mask n) (T : Trial n Ω) (i : Fin n) : 0 ≤ q g T i :=
  T.Q.E_nonneg fun _ => by unfold outside; split <;> norm_num

theorem q1 (g : Mask n) (T : Trial n Ω) (i : Fin n) : q g T i ≤ 1 :=
  T.Q.E_le_const fun _ => by unfold outside; split <;> norm_num

theorem points_eq (g : Mask n) (xs : Signs n) :
    (points g xs : ℝ) = ∑ i, inside g i (xs i) := by
  have h := hits_le g xs .loss
  rw [points, Nat.cast_sub (by omega), Nat.cast_add, cast_count, cast_hits, cast_hits,
    ← sum_add_distrib, ← sum_sub_distrib]
  apply sum_congr rfl
  intro i _
  cases hg : g i <;> cases xs i <;> simp +decide [inside, val, Sign.value, hg]

theorem points_hide (g : Mask n) {xs ys : Signs n} (h : Hides ys xs) :
    points g ys ≤ points g xs := by
  have hw := hits_hide h g .win (by decide)
  have hl := losses_hide h g
  unfold points
  omega

theorem target (g : Mask n) (b : ℤ) (T : Trial n Ω) :
    ((Forecast.total g b).target : ℝ) - T.M ≤
      2 * (b : ℝ) - B g T + ∑ i, (1 - q g T i) := by
  have hs (i : Fin n) (x : Sign) :
      inside g i x - (1 - outside g i x) ≤ (if g i then 1 else 0) + val x := by
    cases h : g i <;> cases x <;> simp +decide [inside, outside, val, Sign.value, h]
  have h (i : Fin n) : T.Q.E (fun ω => inside g i (T.X ω i)) - (1 - q g T i) ≤
      (if g i then 1 else 0) + T.mean i := by
    have ha := T.Q.E_mono fun ω => hs i (T.X ω i)
    simpa only [Law.E_add, Law.E_sub, Law.E_const, q, Trial.mean] using ha
  have hall := sum_le_sum (s := univ) (fun i _ => h i)
  rw [sum_sub_distrib, sum_add_distrib, ← cast_count] at hall
  simp only [Forecast.target, Int.cast_sub, Int.cast_mul, Int.cast_ofNat, Int.cast_natCast,
    Trial.M, B]
  linarith only [hall]

theorem average (g : Mask n) (T : Trial n Ω) :
    T.Q.E (fun ω => (∏ i, outside g i (T.X ω i)) * (points g (T.X ω) : ℝ)) =
      (∏ i, q g T i) * B g T := by
  simp only [points_eq, B, mul_sum, Law.E_sum]
  apply sum_congr rfl
  intro i _
  by_cases hg : g i = true
  · exact T.coordinate (outside g) i (inside g i) (fun x => by simp [outside, hg])
  · simp [inside, hg]

end Total
end
end Arci
