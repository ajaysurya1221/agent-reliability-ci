import Arci.Stopping

/-!
Single-pass trace for the comparison driver. The proof below identifies every
entry, including the constant suffix after the first verdict, with replay.
-/
set_option autoImplicit false
namespace Arci
variable {n : Nat} {B : Type}

structure Reading where
  round : Nat
  lost : Nat
  pass : Nat
  block : Nat
  verdict : Verdict
  deriving DecidableEq, Repr

def reading (st : State n) : Reading :=
  ⟨st.round, st.lost, st.balance .pass, st.balance .block, st.verdict⟩

/-- Save both balances as integers. Otherwise the function stored in a
state can retain a call to the previous round's payment on each side. -/
def saveBalances (st : State n) : State n :=
  let a := st.balance .pass
  let b := st.balance .block
  { st with balance := fun s => match s with
    | .pass => a
    | .block => b }

theorem saveBalances_eq (st : State n) : saveBalances st = st := by
  have eq : (fun s => match s with
      | Side.pass => st.balance .pass
      | Side.block => st.balance .block) = st.balance := by
    funext s
    cases s <;> rfl
  unfold saveBalances
  dsimp only
  rw [eq]

def trace (p : Plan) (M : Menu n B) (choose : Strategy n B) (rs : Nat → Observed n) :
    Nat → State n × List Reading
  | 0 => (initial n, [])
  | t + 1 =>
    let prev := trace p M choose rs t
    let st := saveBalances (advance p M choose prev.1 (rs t))
    (st, prev.2 ++ [reading st])

theorem trace_exact (p : Plan) (M : Menu n B) (choose : Strategy n B) (rs : Nat → Observed n)
    (t : Nat) :
    trace p M choose rs t =
      (replay p M choose rs t,
       (List.range t).map fun j => reading (replay p M choose rs (j + 1))) := by
  induction t with
  | zero => rfl
  | succ t ih => simp only [trace, ih, saveBalances_eq, List.range_succ, List.map_append,
    List.map_singleton, replay]

theorem trace_run (p : Plan) (M : Menu n B) (choose : Strategy n B) (xs : Path n p.k) :
    (trace p M choose (stream xs) p.k).1 = run p M choose xs := by
  rw [trace_exact]; rfl

theorem judge_running {k t lost : Nat} {w : Side → Nat}
    (h : judge n k t lost w = .running) : t < k := by
  simp only [judge] at h
  split at h <;> try contradiction
  split at h <;> try contradiction
  split at h <;> try contradiction
  split at h <;> simp_all

theorem replay_running (p : Plan) (M : Menu n B) (choose : Strategy n B)
    (rs : Nat → Observed n) (t : Nat) (h : (replay p M choose rs t).verdict = .running) :
    (replay p M choose rs t).round = t ∧ (t = 0 ∨ t < p.k) := by
  induction t with
  | zero => exact ⟨rfl, Or.inl rfl⟩
  | succ t ih =>
    rw [replay, advance, settle] at h ⊢
    split at h
    · next active =>
      rw [if_pos active]
      split at h
      · next ok =>
        rw [if_pos ok]
        have he := (ih active).1
        exact ⟨congrArg Nat.succ he, Or.inr (by simpa only [he] using judge_running h)⟩
      · contradiction
    · contradiction

theorem run_terminal (p : Plan) (hk : 0 < p.k) (M : Menu n B) (choose : Strategy n B)
    (xs : Path n p.k) : (run p M choose xs).verdict ≠ .running := by
  intro h
  exact (replay_running p M choose (stream xs) p.k h).2.elim (Nat.ne_of_gt hk) (Nat.lt_irrefl _)

/-- Exactly the ordered, complete earlier reports are passed to the strategy
at the start of any live round. -/
theorem strategy_input (p : Plan) (M : Menu n B) (choose : Strategy n B)
    (rs : Nat → Observed n) (t : Nat) (h : (replay p M choose rs t).verdict = .running) :
    (replay p M choose rs t).history = (List.range t).map rs := by
  induction t with
  | zero => rfl
  | succ t ih =>
    rw [replay, advance, settle] at h ⊢
    split at h
    · next active =>
      rw [if_pos active]
      split at h
      · next ok =>
        rw [if_pos ok]
        simp only [ih active, List.range_succ, List.map_append, List.map_singleton]
      · contradiction
    · contradiction

/-- A missing second leg is allowed only at zero share. Any supplied second
leg is checked, including at zero share. -/
theorem check_bet (M : Menu n B) (r c t : Int) (b : B) (v : Option B) :
    checked M r (.bet c t b v) = true ↔
      (0 ≤ c ∧ c ≤ P ∧ 0 ≤ t ∧ t ≤ P) ∧ M.legal r b = true ∧
      (match v with | none => t = 0 | some d => M.legal r d = true) := by
  cases v <;> simp [checked, and_assoc]

theorem error_first {k t lost : Nat} {w : Side → Nat} :
    judge n k t lost w = .error ↔ errorLimit n k < lost := by
  unfold judge
  repeat' first | split | simp_all | omega

theorem block_next {k t lost : Nat} {w : Side → Nat} :
    judge n k t lost w = .block ↔ lost ≤ errorLimit n k ∧ threshold ≤ w .block := by
  unfold judge
  repeat' first | split | simp_all | omega

theorem pass_last {k t lost : Nat} {w : Side → Nat} :
    judge n k t lost w = .pass ↔
      lost ≤ errorLimit n k ∧ w .block < threshold ∧ threshold ≤ w .pass := by
  unfold judge
  repeat' first | split | simp_all | omega

end Arci
