import Arci.Known
import Arci.Forecast
import Mathlib.Data.Rat.Floor
import Mathlib.Data.Real.Archimedean

/-! Relating the executable rational operations to real inequalities. -/
set_option autoImplicit false
namespace Arci
noncomputable section

@[simp, norm_cast] theorem cast_qpow (x : ℚ) (k : ℕ) : (qpow x k : ℝ) = (x : ℝ) ^ k := by
  unfold qpow
  push_cast
  rw [← div_pow, Rat.cast_def x]

@[simp, norm_cast] theorem cast_units (k : ℤ) : (units k : ℝ) = (k : ℝ) / S := by
  simp [units]

theorem floor_eq (x : ℚ) : x.floor = ⌊(x : ℝ)⌋ := by
  rw [Rat.floor_cast]
  rfl

theorem down_eq (x : ℚ) : down x = ⌊(x : ℝ)⌋.toNat := by rw [down, floor_eq]

theorem up_eq (x : ℚ) : up x = ⌈(x : ℝ)⌉.toNat := by
  rw [up, floor_eq, Rat.cast_neg, Int.floor_neg, neg_neg]

theorem cast_toNat {z : ℤ} (hz : 0 ≤ z) : (z.toNat : ℝ) = (z : ℝ) := by
  exact_mod_cast Int.toNat_of_nonneg hz

theorem down_le {x : ℚ} (h : (0 : ℝ) ≤ x) : (down x : ℝ) ≤ x := by
  rw [down_eq, cast_toNat (Int.floor_nonneg.mpr h)]
  exact Int.floor_le _

theorem down_spec {x : ℚ} (h : (0 : ℝ) ≤ x) (n : ℕ) : n ≤ down x ↔ (n : ℝ) ≤ x := by
  rw [down_eq, Int.le_toNat (Int.floor_nonneg.mpr h), Int.le_floor, Int.cast_natCast]

theorem le_up (x : ℚ) : (x : ℝ) ≤ up x := by
  rw [up_eq]
  refine (Int.le_ceil _).trans ?_
  exact_mod_cast (show ⌈(x : ℝ)⌉ ≤ (⌈(x : ℝ)⌉.toNat : ℤ) by omega)

theorem up_le {x : ℚ} {a : ℕ} (h : (x : ℝ) ≤ a) : up x ≤ a := by
  rw [up_eq, Int.toNat_le, Int.ceil_le, Int.cast_natCast]
  exact h

theorem div_money (a : ℕ) {b : ℕ} (hb : 0 < b) :
    ((a / b : ℕ) : ℝ) ≤ (a : ℝ) / b := by
  apply (le_div_iff₀ (by exact_mod_cast hb : (0 : ℝ) < b)).mpr
  exact_mod_cast Nat.div_mul_le_self a b

theorem offset_le (n : ℕ) (m : ℚ) (s : Side) :
    (offset n m s : ℝ) / S ≤ (s.sign : ℝ) * n * m := by
  apply (div_le_iff₀ S_real).mpr
  unfold offset
  rw [floor_eq]
  apply (Int.floor_le _).trans
  cases s <;> simp [Side.sign]

theorem offset_lt {p : Plan} {n : ℕ} (v : p.Valid n) (s : Side) :
    (offset n p.m s : ℝ) / S < n := by
  refine (offset_le n p.m s).trans_lt ?_
  have hn : (0 : ℝ) < n := by exact_mod_cast v.cases
  have hm : (0 : ℝ) < p.m := Rat.cast_pos.mpr v.positive
  have hh : (p.m : ℝ) < 1 := by exact_mod_cast v.proper
  cases s <;> simp [Side.sign] <;> nlinarith

end
end Arci
