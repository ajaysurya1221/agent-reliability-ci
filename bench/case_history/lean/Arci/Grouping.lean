import Arci.Round

/-!
# The product grouped by case history and current difference

The runner uses one factor per case. This algebraic identity relates that
literal product to the grouped powers used by Python's Counter optimization.
-/
set_option autoImplicit false

namespace Arci
open Finset
variable {n : Nat}

/-- A finite product over a list of keys equals the product of powers over its support. -/
private theorem group_by_key {α : Type} [DecidableEq α] (key : Fin n → α) (f : α → Nat) :
    nprod (fun i => f (key i)) =
      ∏ j ∈ univ.image key, f j ^ (univ.filter fun i => key i = j).card := by
  rw [nprod_eq]
  rw [← prod_fiberwise_of_maps_to (g := key) (t := univ.image key)
    (fun i hi => mem_image_of_mem key hi)]
  apply prod_congr rfl
  intro j _
  rw [← prod_const]
  exact prod_congr rfl fun i hi => congrArg f (mem_filter.mp hi).2

/-- Each key consists of Sᵢ and the current new-minus-old result. The power is
the number of cases with that key. Division still occurs only at round end. -/
theorem grouped_grow (p : Plan) (s : Side) (t : Nat) (z : Book n)
    (q money : Nat) (xs : Results n) :
    let key := fun i => (z.S i, diff (xs i))
    let scale := n * (t + 2)
    let whole := grid * p.b * scale
    let gain := fun k : Int × Int =>
      s.sign * (((p.b : Int) * k.2 + p.a) * scale - (p.b : Int) * ((n : Int) * k.1 - isum z.S))
    grow p s (design p t z) q money xs =
      money * (∏ k ∈ univ.image key,
        ((whole : Int) + (q : Int) * gain k).toNat ^
          (univ.filter fun i => key i = k).card) / whole ^ n := by
  intro key scale whole gain
  rw [← group_by_key key (fun k => ((whole : Int) + (q : Int) * gain k).toNat)]
  rfl

end Arci
