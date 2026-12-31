import Lean.Replay
import Lean.Util.CollectAxioms

/-! Give every declaration of the proof to Lean's kernel once more.

    lake env lean --run Recheck.lean

A Lean file can switch off the kernel or go around it, and `#print axioms` does not show that. So this
program reads the compiled modules, and none of their code runs here. It starts each time from what a
module imports, replays all declarations that the module adds, and looks at their axioms. -/
open Lean

unsafe def main : IO Unit := do
  initSearchPath (← findSysroot)
  let mut todo : Array Name := #[`Cases, `Main]
  let mut seen : NameSet := {}
  let mut number := 0
  while h : todo.size > 0 do
    let name := todo[todo.size - 1]
    todo := todo.pop
    if seen.contains name then continue
    seen := seen.insert name
    let (data, _) ← readModuleData (← findOLean name)
    for i in data.imports do
      unless #[`Cases, `Init, `Std, `Batteries, `Mathlib].contains i.module.getRoot do
        throw <| IO.userError s!"{name} imports {i.module}, which nobody has checked"
    let mut declarations : Std.HashMap Name ConstantInfo := {}
    for constant in data.constNames, info in data.constants do
      -- A theorem cannot use unsafe or partial code.
      unless info.isUnsafe || info.isPartial do
        declarations := declarations.insert constant info
    try
      withImportModules data.imports {} fun start => do
        let env ← start.replay declarations
        let (_, state) := ((declarations.keys.forM CollectAxioms.collect).run env).run {}
        for ax in state.axioms do
          unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
            throw <| IO.userError s!"it uses the axiom {ax}"
    catch error =>
      throw <| IO.userError s!"{name} is refused: {error}"
    number := number + declarations.size
    todo := todo ++ (data.imports.map (·.module)).filter (`Cases).isPrefixOf
  IO.println s!"The kernel accepts all {number} declarations of {seen.size} modules."
