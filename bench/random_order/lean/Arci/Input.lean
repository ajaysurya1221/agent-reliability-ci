import Arci.Trace

/-!
Line protocol for the comparison. Case masks are nonnegative binary
integers with case 0 in the low bit. A result digit carries the old and new
grades in bits 1 and 0 and the loss flag in bit 2. All choice fields come
from the input. Neither balances nor payments are inputs.
-/
set_option autoImplicit false

namespace Arci.Input

abbrev Read := StateT (List String) (Except String)

def token : Read String := do
  let x :: xs ← get | throw "unexpected end of input"
  set xs
  return x

def natural : Read Nat := do
  let s ← token
  let some x := s.toNat? | throw s!"expected a natural number, got {s}"
  return x

def integer : Read Int := do
  let s ← token
  let some x := s.toInt? | throw s!"expected an integer, got {s}"
  return x

def bit : Read Bool := do
  match ← token with
  | "0" => return false
  | "1" => return true
  | _ => throw "expected 0 or 1"

def mask (n : Nat) : Read (Mask n) := do
  let x ← natural
  if x ≥ 2 ^ n then throw "case outside the plan"
  return fun i => x.testBit i.val

def row (n : Nat) : Read (Round n) := do
  let oldFirst ← bit
  let s ← token
  let xs ← s.toList.mapM fun c => do
    if c < '0' || c > '7' then throw "bad pair code"
    return c.toNat - '0'.toNat
  let a := xs.toArray
  if hn : a.size = n then
    let code := fun i : Fin n => a[i.val]'(hn.symm ▸ i.isLt)
    return ⟨oldFirst, fun i => ((code i).testBit 1, (code i).testBit 0),
      fun i => (code i).testBit 2⟩
  else throw s!"expected {n} cases, got {a.size}"

def plan : Read Plan := do
  let k ← natural
  let a ← natural
  let b ← natural
  if k < 6 || k > 40 || a = 0 || a ≥ b then throw "bad plan"
  return ⟨k, (a : Rat) / b⟩

def verdictText : Verdict → String
  | .running => "RUNNING"
  | .pass => "PASS"
  | .block => "BLOCK"
  | .inconclusive => "INCONCLUSIVE"
  | .error => "ERROR"

def formatReading (r : Reading) : String :=
  s!"{r.round} {r.lost} {r.pass} {r.block} {verdictText r.verdict}"

variable {n : Nat} {B : Type}

def choice (parse : Read B) : Read (Choice B) := do
  match ← token with
  | "K" => return .keep
  | "1" => return .bet (← integer) (← integer) (← parse) none
  | "2" => return .bet (← integer) (← integer) (← parse) (some (← parse))
  | _ => throw "bad choice tag"

def betTest (M : Menu n B) (parse : Read B) (p : Plan) : Read String := do
  let s := if ← bit then Side.pass else Side.block
  let b ← parse
  let a := observed (← row n)
  let r := offset n p.m s
  if M.legal r b then
    return s!"OK {M.pay r b a.order (seen s a)}"
  else return "ILLEGAL"

structure Play (n : Nat) (B : Type) where
  choices : Side → Choice B
  result : Round n

def play (n : Nat) (parse : Read B) : Read (Play n B) := do
  let u ← choice parse
  let v ← choice parse
  return ⟨fun s => if s = .pass then u else v, ← row n⟩

/-- Python supplies one fixed sequence of decisions and rows. To test that
path, use the earlier history length to select the two decisions. -/
def campaign (M : Menu n B) (parse : Read B) (p : Plan) : Read String := do
  let plays := (← (List.range p.k).mapM fun _ => play n parse).toArray
  if hk : plays.size = p.k then
    let choose : Strategy n B := fun past =>
      if h : past.length < plays.size then plays[past.length].choices else fun _ => .keep
    let xs : Path n p.k := fun i => plays[i.val]'(hk.symm ▸ i.isLt) |>.result
    let out := (trace p M choose (stream xs) p.k).2
    return String.intercalate " | " (out.map formatReading)
  else throw "wrong number of rounds"

def process {Bet : Nat → Type} (menu : ∀ n, Menu n (Bet n)) (parse : ∀ n, Read (Bet n)) :
    Read String := do
  let tag ← token
  let n ← natural
  if n = 0 then throw "need at least one case"
  let p ← plan
  match tag with
  | "B" => betTest (menu n) (parse n) p
  | "C" => campaign (menu n) (parse n) p
  | _ => throw "bad test tag"

def driver (reader : Read String) : IO Unit := do
  let input ← IO.getStdin
  let output ← IO.getStdout
  repeat
    let line ← input.getLine
    if line.isEmpty then break
    match reader.run (line.trim.splitOn " ") with
    | .error msg => throw (IO.userError msg)
    | .ok (result, []) => output.putStrLn result
    | .ok (_, _) => throw (IO.userError "unexpected tokens")
  output.flush

end Arci.Input
