import Arci.Factors
import Arci.History
import Mathlib.Data.Nat.Sqrt

/-!
# Zero-sum centres, positive denominators and exact floors

The two slope specifications characterize *all* integer lower bounds of the
chosen slope. In particular the floor of the quotient followed by the integer
square root has exactly the required cut points.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat} {p : Plan}

private theorem isum_affine (f : Fin n → Int) (u v : Int) :
    isum (fun i => u * f i - v) = u * isum f - (n : Int) * v := by
  induction n with
  | zero => simp [isum]
  | succ n ih =>
    have h := ih (fun i => f i.succ)
    simp only [isum, List.ofFn_succ, List.sum_cons, Int.natCast_succ, Int.add_mul,
      Int.mul_add, Int.one_mul] at h ⊢
    omega

theorem centers_zero (p : Plan) (t : Nat) (z : Book n) :
    isum (design p t z).C = 0 := by
  have hz := isum_affine z.S n (isum z.S)
  have hc := isum_affine (fun i => (n : Int) * z.S i - isum z.S) p.b 0
  change isum (fun i => (p.b : Int) * ((n : Int) * z.S i - isum z.S)) = 0
  simpa [hz] using hc

private theorem isum_le (f : Fin n → Int) (c : Int) (h : ∀ i, f i ≤ c) :
    isum f ≤ (n : Int) * c := by
  induction n with
  | zero => simp [isum]
  | succ n ih =>
    have h0 := h 0
    have he := ih (fun i => f i.succ) (fun i => h i.succ)
    simp only [isum, List.ofFn_succ, List.sum_cons, Int.natCast_succ, Int.add_mul,
      Int.one_mul] at he ⊢
    omega

theorem max_center_nonneg (hn : 0 < n) (s : Side) (d : Design n) (hz : isum d.C = 0) :
    0 ≤ imax (fun i => s.sign * d.C i) := by
  let f := fun i => s.sign * d.C i
  have hf : isum f = 0 := by simpa [f, hz] using isum_affine d.C s.sign 0
  have hm := isum_le f (imax f) (le_imax f)
  rw [hf] at hm
  exact Int.le_of_not_gt fun h => (Int.not_lt.mpr hm)
    (Int.mul_neg_of_pos_of_neg (Int.ofNat_pos.mpr hn) h)

theorem positive_M (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n) :
    0 < (design p t z).M p s := by
  have ha := valid.proper
  have hn : 0 < (design p t z).scale := Nat.mul_pos valid.cases (by omega)
  have hb : 0 < (p.b : Int) - s.sign * p.a := by
    cases s <;> simp [Side.sign] <;> omega
  have hp := Int.mul_pos hb (Int.ofNat_pos.mpr hn)
  have hm := max_center_nonneg valid.cases s _ (centers_zero p t z)
  unfold Design.M
  omega

theorem h_exact (m : Money) (j : Nat) :
    j < h m ↔ 2 ^ j * (max m.total (4 * 10 ^ 20)) ^ 64 ≤ threshold ^ 64 := by
  have hd : 0 < max m.total (4 * 10 ^ 20) :=
    Nat.lt_of_lt_of_le (by decide : 0 < 4 * 10 ^ 20) (Nat.le_max_right _ _)
  rw [← Nat.le_div_iff_mul_le (Nat.pow_pos hd)]
  change j < h m ↔ 2 ^ j ≤ missing m
  have := h_le_iff m j
  omega

/-- At the threshold the integer quotient is one, so it still has one digit. -/
theorem h_at_threshold (m : Money) (e : m.total = threshold) : h m = 1 := by
  have hc : 4 * 10 ^ 20 ≤ threshold := by decide
  have ht : 0 < threshold := by decide
  rw [h, missing, needed, e, max_eq_left hc, Nat.div_self (Nat.pow_pos ht)]
  have low := digits_le_iff 1 0
  have high := digits_le_iff 1 1
  omega

/-- The step count vanishes exactly when the current wealth strictly exceeds 40. -/
theorem h_zero_iff (m : Money) : h m = 0 ↔ threshold < m.total := by
  have hc : 4 * 10 ^ 20 ≤ threshold := by decide
  have he := h_exact m 0
  rw [Nat.pow_zero, Nat.one_mul, Nat.pow_le_pow_iff_left (by decide : 64 ≠ 0)] at he
  omega

theorem fast_exact (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n) (j : Nat) :
    let d := design p t z
    let v := variance t z
    j ≤ (slopes p s t z d).fast ↔
      j * (20 * v.1) ≤ grid * v.2 ∧ j * (10 * d.M p s) ≤ 7 * d.V p := by
  intro d v
  have ht := (variance_pos valid.cases t z).1
  have hm := positive_M valid s t z
  change j ≤ min (grid * v.2 / (20 * v.1)) (7 * d.V p / (10 * d.M p s)) ↔ _
  rw [Nat.le_min, Nat.le_div_iff_mul_le (Nat.mul_pos (by decide : 0 < 20) ht),
    Nat.le_div_iff_mul_le (Nat.mul_pos (by decide : 0 < 10) hm)]

theorem goal_exact (valid : p.Valid n) (s : Side) (t : Nat) (z : Book n) (ht : t < p.k)
    (j : Nat) :
    let d := design p t z
    let v := variance t z
    j ≤ (slopes p s t z d).goal ↔
      j ^ 2 * (600 * n * (p.k - t) * v.1) ≤ grid ^ 2 * 13 * h z.money * v.2 ∧
      j * (20 * d.M p s) ≤ 19 * d.V p := by
  intro d v
  have hm := positive_M valid s t z
  have hd : 0 < 600 * n * (p.k - t) * v.1 :=
    Nat.mul_pos (Nat.mul_pos (Nat.mul_pos (by decide) valid.cases)
      (Nat.sub_pos_of_lt ht)) (variance_pos valid.cases t z).1
  change j ≤ min (Nat.sqrt (grid ^ 2 * 13 * h z.money * v.2 /
    (600 * n * (p.k - t) * v.1))) (19 * d.V p / (20 * d.M p s)) ↔ _
  rw [Nat.le_min, Nat.le_sqrt', Nat.le_div_iff_mul_le hd,
    Nat.le_div_iff_mul_le (Nat.mul_pos (by decide : 0 < 20) hm)]

end Arci
