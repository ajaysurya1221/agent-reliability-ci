import Arci.Round

/-!
# Recovering the inputs to the arithmetic from a prefix

The reference uses growing counts and chronological launch totals. Here the
stored counts are compared to sums directly over the first t masked rows, and
Q is evaluated on those rows in time order. The executable stores the launch
list in reverse order.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

def row (s : Side) (r : Round n) : Results n :=
  fun i => if r.2 i then s.worst else r.1 i

theorem seen_eq_row (s : Side) (r : Round n) :
    seen s (observed r) = row s r := by
  funext i
  simp only [seen, observed, row]
  split <;> rfl

/-- Count old successes, new successes, and nonzero differences from the raw rows. -/
def tally (s : Side) (xs : Nat → Round n) (t : Nat) (i : Fin n) : Counts :=
  let x := fun j => row s (xs j) i
  ⟨((List.range t).map fun j => (x j).1.toNat).sum,
   ((List.range t).map fun j => (x j).2.toNat).sum,
   ((List.range t).map fun j => (diff (x j) != 0).toNat).sum⟩

private theorem changed_iff (x : Pair) : (x.1 != x.2) = (diff x != 0) := by
  rcases x with ⟨a,b⟩
  cases a <;> cases b <;> decide

theorem replay_tally (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) (i : Fin n) :
    ((replay p xs t).book s).counts i = tally s xs t i := by
  induction t with
  | zero => simp [replay, initial, Book.counts, startBook, tally]
  | succ t ih =>
    rw [replay, advance_counts, ih, seen_eq_row]
    simp [Counts.add, tally, List.range_succ, changed_iff]

theorem replay_S_sum (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) (i : Fin n) :
    ((replay p xs t).book s).S i = ((List.range t).map fun j => diff (row s (xs j) i)).sum := by
  induction t with
  | zero => simp [replay, initial, Book.S, Book.counts, Counts.S, startBook]
  | succ t ih =>
    rw [replay, advance_S, ih, seen_eq_row]
    simp [List.range_succ]

theorem replay_D_sum (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    ((replay p xs t).book s).D =
    nsum fun i => ((List.range t).map fun j => (diff (row s (xs j) i) != 0).toNat).sum := by
  simp only [Book.D, replay_tally, tally]

theorem replay_errors_sum (p : Plan) (xs : Nat → Round n) (t : Nat) :
    (replay p xs t).errors = ((List.range t).map fun j => nsum fun i => ((xs j).2 i).toNat).sum := by
  have h (r : Round n) : lost (observed r) = nsum fun i => (r.2 i).toNat := by
    unfold lost
    congr 1
    funext i
    cases hmask : r.2 i <;> simp [observed, hmask]
  induction t with
  | zero => rfl
  | succ t ih => rw [replay, advance_errors, ih, h]; simp [List.range_succ]

theorem replay_launch_totals (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    ((replay p xs t).book s).launches =
      ((List.range t).map fun j => launch (row s (xs j))).reverse := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [replay, advance_book]
    simp [update, ih, seen_eq_row, List.range_succ]

/-- Q of a time series in chronological order. -/
def Q (t : Nat) (f : Nat → Int) : Int :=
  (t : Int) * ((List.range t).map fun j => (f j) ^ 2).sum -
    ((List.range t).map f).sum ^ 2

private theorem spread_series (t : Nat) (f : Nat → Int × Int) (g : Int × Int → Int) :
    spread t (((List.range t).map f).reverse.map g) = Q t (fun j => g (f j)) := by
  simp [spread, Q, List.map_reverse, Function.comp_def, pow_two]

/-- The first-half switch is strict. At exactly half the rounds, use only Q(y-x). -/
theorem apart_eq_Q (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    let x := fun j => (launch (row s (xs j))).1
    let y := fun j => (launch (row s (xs j))).2
    let g := Q t fun j => y j - x j
    apart p t ((replay p xs t).book s) =
      if p.k - t ≤ t then g else max g (Q t x + Q t y) := by
  dsimp only [apart]
  rw [replay_launch_totals, spread_series, spread_series, spread_series]
  by_cases h : p.k - t ≤ t
  · rw [if_pos h, if_neg (Nat.not_lt.mpr h)]
  · rw [if_neg h, if_pos (Nat.lt_of_not_ge h)]

theorem alone_eq_tally (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    let term := fun k : Nat => (k : Int) * ((t : Int) - k)
    alone t ((replay p xs t).book s) =
      isum fun i => term (tally s xs t i).old + term (tally s xs t i).new := by
  simp only [alone, replay_tally]

end Arci
