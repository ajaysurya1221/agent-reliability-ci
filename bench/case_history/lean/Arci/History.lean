import Arci.Decisions

/-!
# Historical counts and the variance calculation

The variance expression contains a natural-number subtraction. For reachable
counts there is no truncation. Every change adds at most one in absolute value
to a case sum, and the number of changes is at most the number of rounds.
-/
set_option autoImplicit false

namespace Arci
variable {n : Nat}

def Counts.Valid (c : Counts) (t : Nat) : Prop :=
  c.old ≤ t ∧ c.new ≤ t ∧ c.S.natAbs ≤ c.changed ∧ c.changed ≤ t

theorem Counts.add_valid {c : Counts} {t : Nat} (hc : c.Valid t) (x : Pair) :
    (c.add x).Valid (t + 1) := by
  rcases x with ⟨a, b⟩
  cases a <;> cases b <;> simp [Valid, add, S] at hc ⊢ <;> omega

theorem advance_counts (p : Plan) (st : State n) (r : Observed n) (s : Side) (i : Fin n) :
    ((advance p st r).book s).counts i = ((st.book s).counts i).add (seen s r i) := by
  rw [advance_book]
  simp only [Book.counts, update, Vector.getElem_ofFn]

theorem advance_S (p : Plan) (st : State n) (r : Observed n) (s : Side) (i : Fin n) :
    ((advance p st r).book s).S i = (st.book s).S i + diff (seen s r i) := by
  unfold Book.S
  rw [advance_counts]
  unfold Counts.S Counts.add diff
  simp only [Int.ofNat_add]
  omega

theorem replay_counts (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) (i : Fin n) :
    (((replay p xs t).book s).counts i).Valid t := by
  induction t with
  | zero => simp [replay, initial, startBook, Book.counts, Counts.Valid, Counts.S]
  | succ t ih => rw [replay, advance_counts]; exact Counts.add_valid ih _

theorem replay_launches (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) :
    ((replay p xs t).book s).launches.length = t := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [replay, advance_book]
    simp only [update, List.length_cons, ih]

private theorem nsum_bound (f g : Fin n → Nat) (t : Nat) (le : ∀ i, f i ≤ t * g i) :
    nsum f ≤ t * nsum g := by
  induction n with
  | zero => simp [nsum]
  | succ n ih =>
    simp only [nsum, List.ofFn_succ, List.sum_cons, Nat.mul_add]
    exact Nat.add_le_add (le 0) (ih (fun i => f i.succ) (fun i => g i.succ) (fun i => le i.succ))

theorem squares_le (t : Nat) (z : Book n) (valid : ∀ i, (z.counts i).Valid t) :
    (nsum fun i => (z.S i * z.S i).toNat) ≤ t * z.D := by
  apply nsum_bound
  intro i
  have ha : (z.S i).natAbs ≤ (z.counts i).changed := (valid i).2.2.1
  have hb : (z.S i).natAbs ≤ t := Nat.le_trans ha (valid i).2.2.2
  have bound := Nat.mul_le_mul hb ha
  rw [← Int.natAbs_mul] at bound
  omega

theorem variance_pos {n : Nat} (hn : 0 < n) (t : Nat) (z : Book n) :
    0 < (variance t z).1 ∧ 0 < (variance t z).2 := by
  unfold variance
  split
  · decide
  · next ht =>
    split
    · exact ⟨Nat.add_pos_left hn _, Nat.mul_pos (by decide) hn⟩
    · have h := Nat.pos_of_ne_zero ht
      exact ⟨Nat.add_pos_left (Nat.mul_pos h hn) _,
        Nat.mul_pos (Nat.mul_pos (Nat.mul_pos (by decide) hn) h) h⟩

/-- The third branch agrees with the signed formula, including at t = 2. -/
theorem variance_late (p : Plan) (xs : Nat → Round n) (s : Side) (t : Nat) (ht : 2 ≤ t) :
    let z := (replay p xs t).book s
    ((variance t z).1 : Int) =
      (t : Int) * n + 10 * ((t : Int) * z.D - (nsum fun i => (z.S i * z.S i).toNat : Nat)) ∧
    (variance t z).2 = 10 * n * t * t := by
  intro z
  have hss := squares_le t z (replay_counts p xs s t)
  simp only [variance, if_neg (show t ≠ 0 by omega), if_neg (show t ≠ 1 by omega)]
  rw [Int.ofNat_add, Int.ofNat_mul, Int.ofNat_mul, Int.ofNat_sub hss, Int.ofNat_mul]
  exact ⟨rfl, trivial⟩

theorem lost_difference (r : Observed n) (i : Fin n) :
    diff (seen .block r i) - diff (seen .pass r i) = 2 * ((r i).isNone.toNat : Int) := by
  cases hx : r i <;> simp [seen, hx, Side.worst, diff]

end Arci
