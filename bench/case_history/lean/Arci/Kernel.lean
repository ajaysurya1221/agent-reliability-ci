import Arci.Campaign
import Mathlib.Data.Nat.Sqrt

/-!
# The same rule, written so that Lean's kernel can compute it

The kernel is the small part of Lean that checks every proof. It can compute with whole numbers,
but it gets stuck at `Nat.sqrt` and `Nat.log2`, and the rule needs both for its bets. The copy of
the rule in this file differs from `Arci.run` only there. Each new function checks its own result
and falls back to the old one if the check fails, so it is easy to prove that both are equal.
`Kernel.run_eq` says that the copy and `Arci.run` agree for every plan and every path.

`Arci/OneCoin.lean` uses this file to compute verdicts inside a proof.
-/
set_option autoImplicit false

namespace Arci.Kernel
variable {n : Nat}

/-- Newton's steps for the square root of `x`, from a guess that is not too small. -/
def newton : Nat → Nat → Nat → Nat
  | 0, _, guess => guess
  | steps + 1, x, guess =>
    let next := (guess + x / guess) / 2
    if next < guess then newton steps x next else guess

/-- The square root of `x`, rounded down. -/
def sqrt (x : Nat) : Nat :=
  let r := newton 200 x (x / 2)
  if r * r ≤ x ∧ x < (r + 1) * (r + 1) then r else Nat.sqrt x

theorem sqrt_eq (x : Nat) : sqrt x = Nat.sqrt x := by
  unfold sqrt
  dsimp only
  split
  · next h => exact Nat.eq_sqrt.mpr h
  · rfl

/-- The logarithm of `x` for base 2, rounded down, for `x` below `2 ^ 2 ^ steps`. -/
def log2 : Nat → Nat → Nat
  | 0, _ => 0
  | steps + 1, x =>
    if 2 ^ 2 ^ steps ≤ x then 2 ^ steps + log2 steps (x / 2 ^ 2 ^ steps) else log2 steps x

/-- The number of binary digits of `x`. -/
def digits (x : Nat) : Nat :=
  if x = 0 then 0 else
    let r := log2 16 x
    if 2 ^ r ≤ x ∧ x < 2 ^ (r + 1) then r + 1 else x.log2 + 1

theorem digits_eq (x : Nat) : digits x = Arci.digits x := by
  unfold digits Arci.digits
  split
  · rfl
  · next hx =>
    dsimp only
    split
    · next h =>
      have low := (Nat.le_log2 hx).mpr h.1
      have high := (Nat.log2_lt hx).mpr h.2
      omega
    · rfl

/-- `Arci.slopes` with the two new functions. -/
def slopes (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) : Slopes :=
  let (top, low) := variance t z
  let fast := grid * low / (20 * top)
  let goal := sqrt (grid ^ 2 * 13 * digits (missing z.money) * low / (600 * n * (p.k - t) * top))
  let V := d.V p
  let M := d.M p s
  ⟨min fast (7 * V / (10 * M)), min goal (19 * V / (20 * M))⟩

theorem slopes_eq (p : Plan) (s : Side) (t : Nat) (z : Book n) (d : Design n) :
    slopes p s t z d = Arci.slopes p s t z d := by
  simp only [slopes, Arci.slopes, sqrt_eq, digits_eq, h]

/-- `Arci.update` with the slopes from above. -/
def update (p : Plan) (s : Side) (t : Nat) (z : Book n) (r : Observed n) : Book n × Slopes :=
  let d := design p t z
  let q := slopes p s t z d
  let xs := seen s r
  let m := settle p s d q z.money xs
  let counts := Vector.ofFn fun i => (z.counts i).add (xs i)
  (⟨counts, launch xs :: z.launches, m, z.crossed || decide (threshold ≤ m.total)⟩, q)

theorem update_eq (p : Plan) (s : Side) (t : Nat) (z : Book n) (r : Observed n) :
    update p s t z r = Arci.update p s t z r := by
  simp only [update, Arci.update, slopes_eq]

/-- `Arci.advance` with the update from above. -/
def advance (p : Plan) (st : State n) (r : Observed n) : State n :=
  let t := st.t + 1
  let errors := st.errors + lost r
  let up := update p .pass st.t (st.book .pass) r
  let down := update p .block st.t (st.book .block) r
  let pass := readBook p .pass t up
  let block := readBook p .block t down
  let v := resolve st.verdict errors (errorLimit p n) pass block
  let look : Look := ⟨t, errors, pass, block, v, done p t v⟩
  let books := fun | Side.pass => up.1 | Side.block => down.1
  ⟨t, errors, books, v, look :: st.trace⟩

theorem advance_eq (p : Plan) (st : State n) (r : Observed n) :
    advance p st r = Arci.advance p st r := by
  simp only [advance, Arci.advance, update_eq]
  rfl

/-- `Arci.replay` with the step from above. -/
def replay (p : Plan) (xs : Nat → Round n) : Nat → State n
  | 0 => initial n
  | t + 1 => advance p (replay p xs t) (observed (xs t))

theorem replay_eq (p : Plan) (xs : Nat → Round n) (t : Nat) :
    replay p xs t = Arci.replay p xs t := by
  induction t with
  | zero => rfl
  | succ t ih => rw [replay, Arci.replay, ih, advance_eq]

/-- `Arci.run` for the kernel. -/
def run (p : Plan) (xs : Path n p.k) : State n := replay p (stream xs) p.k

theorem run_eq (p : Plan) (xs : Path n p.k) : run p xs = Arci.run p xs :=
  replay_eq p (stream xs) p.k

end Arci.Kernel
