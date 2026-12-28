import Arci.Evidence

/-!
# A signed, division-free specification of exact account rounding

The specification uses the integer numerators from the contract. No
nonnegative-part operation occurs in either bounding inequality.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat} {p : Plan}

/-- The result is exactly the floor of the full product times the previous balance. -/
def Rounded (p : Plan) (s : Side) (d : Design n) (ys : Results n) (q old new : Nat) : Prop :=
  let gross := (old : Int) * ∏ i, ((d.V p : Int) + (q : Int) * d.X p s i (ys i))
  let den := (d.V p : Int) ^ n
  (new : Int) * den ≤ gross ∧ gross < ((new : Int) + 1) * den

theorem grow_rounded (s : Side) (d : Design n) (ys : Results n) (q old : Nat)
    (hv : 0 < d.V p) (hq : Nonnegative p s d q) :
    Rounded p s d ys q old (grow p s d q old ys) := by
  have cut (j : Nat) : j ≤ grow p s d q old ys ↔
      (j : Int) * (d.V p : Int) ^ n ≤ (old : Int) * ∏ i, factor p s d q i (ys i) := by
    rw [grow_floor p s d q old ys hv, ← Int.ofNat_le, nprod_eq, Int.natCast_mul,
      Int.natCast_pow, Int.natCast_mul, Nat.cast_prod]
    simp only [Int.toNat_of_nonneg (hq _ _)]
  let x := grow p s d q old ys
  refine ⟨(cut x).mp le_rfl, ?_⟩
  have upper := lt_of_not_ge (mt (cut (x+1)).mpr (Nat.not_succ_le_self x))
  rw [Int.natCast_succ] at upper
  exact upper

/-- Both of the printed integers at every look obey the contract's floor bounds,
including a balance that is already zero or rounds down to zero. -/
theorem replay_rounded (valid : p.Valid n) (xs : Nat → Round n) (s : Side) (t : Nat) :
    let z := (replay p xs t).book s
    let d := design p t z
    let q := slopes p s t z d
    let ys := row s (xs t)
    let next := ((replay p xs (t+1)).book s).money
    Rounded p s d ys q.fast z.money.a next.a ∧ Rounded p s d ys q.goal z.money.b next.b := by
  intro z d q ys next
  have hm : next = settle p s d q z.money ys := by
    dsimp only [next]
    rw [replay, advance_book, replay_t]
    simp only [update, seen_eq_row, ys, d, q, z]
  rw [hm]
  exact ⟨grow_rounded _ _ _ _ _ (positive_V valid t z) (fast_nonneg p s t z d),
    grow_rounded _ _ _ _ _ (positive_V valid t z) (goal_nonneg p s t z d)⟩

end Arci
