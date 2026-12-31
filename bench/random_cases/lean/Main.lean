import Std
import Cases.Rule

/-!
# The rule as a program

It plays campaigns with the definitions of Cases/Rule.lean, so that compare.py can put them next to
the Python program. It only reads numbers and prints numbers. No formula of the rule is here.

Each line of the input is one request. Its words have single spaces between them.

    B N p q  ACCOUNTS ACCOUNTS  TICKETS  i x          one pair, paid from any balances
    C N T allowed p q  ACCOUNTS ACCOUNTS  ITEM ...    a campaign from its start

`p/q` is the margin, and `T` the most pairs. ACCOUNTS are first those of PASS and then those of
BLOCK: how many there are, then for each one its stake and its weight. In a request `B`, the balance
before the pair stands in the place of the weight.

TICKETS are `r(1) ... r(N)`, then `c(1) ... c(N)` for each account, first for those of PASS.

An ITEM is `T TICKETS`, new tickets for all pairs that follow, or `P e o i f x`, a pair:

* `e` is 1 if a group ends after this pair, and otherwise 0,
* `o` is 0 if there is no sign of an outage after this pair, 1 for a suspicion, 2 for a sure one,
* `i` is the case, from 0. `f` is 1 if the old version ran first, and otherwise 0,
* `x` is 2 old + new, where a pass is 1 and a fail is 0. It is 4 for a lost pair.

The answer to `B` has the balances after the pair. The answer to `C` has a reading for each pair, with
a vertical bar between two of them: the pairs that were played, the lost ones, the verdict, and all
balances. After a verdict nothing changes any more. The answer to a plan or to tickets that the
contract does not allow is `refused`.
-/
set_option autoImplicit false
open Cases

namespace Main

/-! ## The campaign -/

section
variable {n : Nat} {rule : Rule n}

/-- The same state with its balances in two tables. Without them, each pair would work out all
earlier ones again. -/
def save (now : State rule) : State rule :=
  let pass := Array.ofFn (now.balance .pass)
  let block := Array.ofFn (now.balance .block)
  { now with
    balance := fun
      | .pass => fun h => pass[h.val]'(by simp [pass])
      | .block => fun h => block[h.val]'(by simp [block]) }

theorem save_eq (now : State rule) : save now = now := by
  cases now
  simp only [save, State.mk.injEq, true_and, and_true]
  funext s h
  cases s <;> simp

/-- The states after each of these pairs. -/
def trace (now : State rule) : List (Report n) → List (State rule)
  | [] => []
  | a :: rest =>
    let next := save (play now a)
    next :: trace next rest

/-- What the program prints are the states that the theorems are about: number j is the campaign
after at most j + 1 pairs. -/
theorem trace_eq (pairs : Nat → Report n) (t : Nat) :
    trace (start rule) ((List.range t).map pairs) =
      (List.range t).map fun j => run rule pairs (j + 1) := by
  have from_any (t : Nat) : ∀ k, trace (run rule pairs k) ((List.range' k t).map pairs) =
      (List.range' k t).map fun j => run rule pairs (j + 1) := by
    induction t with
    | zero => intro k; rfl
    | succ t more =>
      intro k
      simp only [List.range'_succ, List.map_cons, trace, save_eq]
      exact congrArg _ (more (k + 1))
  simpa only [List.range_eq_range'] using from_any t 0

/-- Whether the contract allows these numbers. -/
instance : Decidable rule.Valid :=
  decidable_of_iff
    ((0 < rule.margin ∧ rule.margin < 1) ∧
      ((∀ h, 1 ≤ rule.stake .pass h ∧ rule.stake .pass h ≤ S - 1) ∧
        ∀ h, 1 ≤ rule.stake .block h ∧ rule.stake .block h ≤ S - 1) ∧
      0 < total (rule.weight .pass) ∧ 0 < total (rule.weight .block))
    ⟨fun ⟨m, b, w⟩ => ⟨m.1, m.2, fun | .pass => b.1 | .block => b.2,
        fun | .pass => w.1 | .block => w.2⟩,
      fun v => ⟨⟨v.margin_pos, v.margin_lt⟩, ⟨v.stakes .pass, v.stakes .block⟩,
        v.weights .pass, v.weights .block⟩⟩

end

/-! ## Reading -/

abbrev Read := StateT (List String) (Except String)

def word : Read String := do
  match ← get with
  | [] => throw "the line is too short"
  | a :: rest => set rest; return a

def number : Read Nat := do
  let a ← word
  match a.toNat? with
  | some v => return v
  | none => throw s!"{a} is no whole number"

def many {α : Type} (k : Nat) (one : Read α) : Read (Array α) := do
  let mut found := Array.mkEmpty k
  for _ in [0:k] do found := found.push (← one)
  return found

/-- A stake and its weight, or its balance. -/
abbrev Account := Nat × Nat

/-- The accounts of both sides. -/
structure Table where
  pass : Array Account
  block : Array Account

def Table.side (a : Table) : Side → Array Account
  | .pass => a.pass
  | .block => a.block

abbrev Table.size (a : Table) (s : Side) : Nat := (a.side s).size

def accounts : Read Table := do
  let one : Read (Array Account) := do many (← number) (return (← number, ← number))
  return ⟨← one, ← one⟩

/-- The tickets of all cases, or nothing if one of them is below 1. -/
def tickets (n : Nat) (a : Table) : Read (Option (Tickets n a.size)) := do
  let draw ← many n number
  let pass ← many a.pass.size (many n number)
  let block ← many a.block.size (many n number)
  let cash : Side → Array (Array Nat)
    | .pass => pass
    | .block => block
  let r : Fin n → Nat := fun i => draw[i.val]!
  let c : (s : Side) → Fin (a.size s) → Fin n → Nat := fun s h i => (cash s)[h.val]![i.val]!
  if ok : (∀ i, 1 ≤ r i) ∧ (∀ h i, 1 ≤ c .pass h i) ∧ ∀ h i, 1 ≤ c .block h i then
    return some ⟨r, c, ok.1, fun | .pass => ok.2.1 | .block => ok.2.2⟩
  else return none

def result : Read Result := do
  match ← number with
  | 0 => return some (false, false)
  | 1 => return some (false, true)
  | 2 => return some (true, false)
  | 3 => return some (true, true)
  | 4 => return none
  | x => throw s!"{x} is no result"

def caseOf (n : Nat) : Read (Fin n) := do
  let i ← number
  if h : i < n then return ⟨i, h⟩ else throw s!"there is no case {i}"

def flag : Read Bool := do
  match ← number with
  | 0 => return false
  | 1 => return true
  | x => throw s!"{x} is not 0 or 1"

def outage : Read Outage := do
  match ← number with
  | 0 => return .none
  | 1 => return .suspected
  | 2 => return .sure
  | x => throw s!"{x} is no outage"

/-! ## Answering -/

def balances {a : Table} (V : Balances a.size) : String :=
  " ".intercalate ((List.ofFn (V .pass) ++ List.ofFn (V .block)).map toString)

def verdict : Verdict → String
  | .running => "running"
  | .error => "error"
  | .block => "block"
  | .pass => "pass"
  | .inconclusive => "inconclusive"

def onePair : Read String := do
  let n ← number
  let margin := mkRat (← number) (← number)
  let a ← accounts
  let t ← tickets n a
  let i ← caseOf n
  let x ← result
  let some t := t | return "refused"
  let rule : Rule n :=
    { margin
      most := 1
      allowed := 0
      accounts := a.size
      stake := fun s h => ((a.side s)[h.val]!).1
      weight := fun _ _ => 1
      tickets := fun _ => t
      groupEnds := fun _ => true
      outage := fun _ => .none }
  unless rule.Valid do return "refused"
  return balances (a := a) (rule.pay t (fun s h => ((a.side s)[h.val]!).2) ⟨i, true, x⟩)

/-- What the rule knows before and after one pair. -/
structure Row (n : Nat) (a : Table) where
  tickets : Tickets n a.size
  ends : Bool
  outage : Outage

def campaign : Read String := do
  let n ← number
  let most ← number
  let allowed ← number
  let margin := mkRat (← number) (← number)
  let a ← accounts
  let mut rows : Array (Row n a) := #[]
  let mut pairs : Array (Report n) := #[]
  let mut last : Option (Tickets n a.size) := none
  while !(← get).isEmpty do
    match ← word with
    | "T" =>
      last ← tickets n a
      if last.isNone then set ([] : List String)
    | "P" =>
      let some t := last | throw "a pair without tickets"
      rows := rows.push ⟨t, ← flag, ← outage⟩
      pairs := pairs.push ⟨← caseOf n, ← flag, ← result⟩
    | a => throw s!"{a} is no item"
  let some t := last | return "refused"
  let table := rows
  let rule : Rule n :=
    { margin, most, allowed
      accounts := a.size
      stake := fun s h => ((a.side s)[h.val]!).1
      weight := fun s h => ((a.side s)[h.val]!).2
      -- Three functions of the earlier pairs that look only at how many there are.
      tickets := fun seen => (table[seen.length]?.map (·.tickets)).getD t
      groupEnds := fun seen => table[seen.length - 1]?.any (·.ends)
      outage := fun seen => (table[seen.length - 1]?.map (·.outage)).getD .none }
  unless rule.Valid do return "refused"
  let reading (now : State rule) : String :=
    s!"{now.seen.length} {now.seen.countP Report.lost} {verdict now.verdict} \
      {balances (a := a) now.balance}"
  return " | ".intercalate ((trace (start rule) pairs.toList).map reading)

def request : Read String := do
  match ← word with
  | "B" => onePair
  | "C" => campaign
  | a => throw s!"{a} is no request"

end Main

def main : IO Unit := do
  let input ← IO.getStdin
  let output ← IO.getStdout
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    match Main.request.run (line.trimRight.splitOn " ") with
    | .ok (text, []) => output.putStrLn text
    | .ok _ => throw (IO.userError "the line is too long")
    | .error reason => throw (IO.userError reason)
