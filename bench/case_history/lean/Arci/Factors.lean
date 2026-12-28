import Arci.Rule

/-!
# Bounds before taking expectations

All inequalities here are on integers. In particular, the cast of a factor
numerator to Nat in `grow` never clips a negative value at either actual slope.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

theorem le_imax (f : Fin n → Int) (i : Fin n) : f i ≤ imax f := by
  have hm : f i ∈ List.ofFn f := List.mem_ofFn.mpr ⟨i, rfl⟩
  unfold imax
  cases e : (List.ofFn f).max? with
  | none =>
    rw [List.max?_eq_none_iff.mp e] at hm
    contradiction
  | some a =>
    exact (List.max?_le_iff (fun _ _ _ => Int.max_le) e).mp (Int.le_refl a) _ hm

theorem worst_le (p : Plan) (s : Side) (d : Design n) (i : Fin n) (x : Pair) :
    d.X p s i s.worst ≤ d.X p s i x := by
  have hb := Int.mul_nonneg (Int.ofNat_nonneg p.b) (Int.ofNat_nonneg d.scale)
  rcases x with ⟨b, c⟩
  cases s <;> cases b <;> cases c <;>
    simp [Design.X, Side.sign, Side.worst, diff, Int.add_mul, Int.sub_mul, Int.neg_mul] <;>
    omega

theorem exposure_bound (p : Plan) (s : Side) (d : Design n) (i : Fin n) (x : Pair) :
    -(d.M p s : Int) ≤ d.X p s i x := by
  apply Int.le_trans _ (worst_le p s d i x)
  have hi := le_imax (fun j => s.sign * d.C j) i
  have hm := Int.self_le_toNat
    (((p.b : Int) - s.sign * p.a) * d.scale + imax (fun j => s.sign * d.C j))
  unfold Design.M Design.X
  cases s <;>
    simp [Side.sign, Side.worst, diff, Int.add_mul, Int.sub_mul, Int.neg_mul] at hi hm ⊢ <;>
    omega

theorem factor_loss_le (p : Plan) (s : Side) (d : Design n) (q : Nat)
    (i : Fin n) (x : Pair) :
    (d.V p : Int) - (q * d.M p s : Nat) ≤ factor p s d q i x := by
  have hl := Int.mul_le_mul_of_nonneg_left (exposure_bound p s d i x) (Int.ofNat_nonneg q)
  rw [Int.mul_neg, ← Int.ofNat_mul] at hl
  unfold factor
  omega

theorem seen_le (p : Plan) (s : Side) (d : Design n) (q : Nat)
    (r : Round n) (i : Fin n) :
    factor p s d q i (seen s (observed r) i) ≤ factor p s d q i (r.1 i) := by
  unfold factor
  apply Int.add_le_add_left
  apply Int.mul_le_mul_of_nonneg_left _ (Int.ofNat_nonneg q)
  unfold seen observed
  split
  · exact worst_le _ _ _ _ _
  · exact Int.le_refl _

theorem cap_bound {q V M a b : Nat} (le : q ≤ a * V / (b * M)) :
    b * (q * M) ≤ a * V := by
  rw [Nat.mul_left_comm]
  exact Nat.le_trans (Nat.mul_le_mul_right _ le) (Nat.div_mul_le_self _ _)

theorem fast_cap (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) :
    10 * ((slopes p s t z d).fast * d.M p s) ≤ 7 * d.V p :=
  cap_bound (Nat.min_le_right _ _)

theorem goal_cap (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) :
    20 * ((slopes p s t z d).goal * d.M p s) ≤ 19 * d.V p :=
  cap_bound (Nat.min_le_right _ _)

theorem fast_floor (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n)
    (i : Fin n) (x : Pair) :
    3 * (d.V p : Int) ≤ 10 * factor p s d (slopes p s t z d).fast i x := by
  have hc := fast_cap p s t z d
  have hl := factor_loss_le p s d (slopes p s t z d).fast i x
  omega

theorem goal_floor (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n)
    (i : Fin n) (x : Pair) :
    (d.V p : Int) ≤ 20 * factor p s d (slopes p s t z d).goal i x := by
  have hc := goal_cap p s t z d
  have hl := factor_loss_le p s d (slopes p s t z d).goal i x
  omega

def Nonnegative (p : Plan) (s : Side) (d : Design n) (q : Nat) : Prop :=
  ∀ i x, 0 ≤ factor p s d q i x

theorem fast_nonneg (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) :
    Nonnegative p s d (slopes p s t z d).fast := by
  intro i x
  have := fast_floor p s t z d i x
  omega

theorem goal_nonneg (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) :
    Nonnegative p s d (slopes p s t z d).goal := by
  intro i x
  have := goal_floor p s t z d i x
  omega

theorem positive_V {p : Plan} (valid : p.Valid n) (t : Nat) (z : Book n) :
    0 < (design p t z).V p := by
  have hb : 0 < p.b := Nat.lt_trans valid.positive valid.proper
  exact Nat.mul_pos (Nat.mul_pos (show 0 < grid by decide) hb)
    (Nat.mul_pos valid.cases (by omega))

theorem grow_floor (p : Plan) (s : Side) (d : Design n) (q m : Nat) (xs : Results n)
    (v : 0 < d.V p) (j : Nat) :
    j ≤ grow p s d q m xs ↔
    j * d.V p ^ n ≤ m * nprod (fun i => (factor p s d q i (xs i)).toNat) :=
  Nat.le_div_iff_mul_le (Nat.pow_pos v)

end Arci
