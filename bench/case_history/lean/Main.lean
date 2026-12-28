import Arci.Campaign

/-!
A line-oriented driver. Each input line is one campaign,
`N K a b row₁ ... rowₖ`. Each row contains N digits.
Bits 1 and 0 are the old and new grade. Bit 2 indicates loss.
-/

open Arci
set_option autoImplicit false

private def number (s : String) : Except String Nat :=
  match s.toNat? with
  | some n => .ok n
  | none => .error s!"expected a natural number, got {s}"

private def parseRow (n : Nat) (s : String) : Except String (Round n) := do
  let codes ← s.toList.mapM fun c => do
    if c < '0' || c > '7' then throw "bad pair code"
    return c.toNat - '0'.toNat
  let a := codes.toArray
  if hn : a.size = n then
    let code := fun i : Fin n => a[i.val]'(hn.symm ▸ i.isLt)
    return (fun i => ((code i).testBit 1, (code i).testBit 0), fun i => (code i).testBit 2)
  else
    throw s!"expected {n} cases, got {a.size}"

private def process (line : String) : Except String (List Look) := do
  let ns :: ks :: as' :: bs :: rows := line.trim.splitOn " "
    | throw "expected N K a b followed by K rows"
  let n ← number ns
  let p : Plan := ⟨← number ks, ← number as', ← number bs⟩
  if n = 0 || p.k < 6 || p.k > 40 || p.a = 0 || p.a ≥ p.b then
    throw "requires N > 0, 6 ≤ K ≤ 40 and 0 < a < b"
  let a := (← rows.mapM (parseRow n)).toArray
  if hk : a.size = p.k then
    let xs : Path n p.k := fun i => a[i.val]'(hk.symm ▸ i.isLt)
    return (run p xs).trace.reverse
  else
    throw s!"expected {p.k} rounds, got {a.size}"

private def verdictText : Verdict → String
  | .pass => "PASS"
  | .block => "BLOCK"
  | .inconclusive => "INCONCLUSIVE"
  | .error => "ERROR"

private def holdText : Option Hold → String
  | none => "-"
  | some .round => "round"
  | some .lead => "lead"
  | some .spread => "spread"

private def fields (r : Reading) : String :=
  s!"{r.slopes.fast} {r.slopes.goal} {r.money.a} {r.money.b} {r.crossed.toNat} {holdText r.hold}"

private def formatLook (l : Look) : String :=
  s!"{l.round} {l.errors} {fields l.pass} {fields l.block} {verdictText l.verdict} {l.done.toNat}"

def main : IO Unit := do
  let input ← IO.getStdin
  let output ← IO.getStdout
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    match process line with
    | .error msg => throw (IO.userError msg)
    | .ok looks =>
      for look in looks do
        output.putStrLn (formatLook look)
      output.flush
