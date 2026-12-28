import Lean.Replay

/-! Give every declaration of the proof to Lean's kernel once more.

    lake env lean --run Recheck.lean

A Lean file can switch off the kernel or go around it, and `#print axioms` does not show that. So this
program reads the compiled modules, and none of their code runs here. It starts each time from what a
module imports, and replays all declarations that the module adds. -/
open Lean

unsafe def main : IO Unit := do
  initSearchPath (← findSysroot)
  let mut todo : Array Name := #[`Arci, `Main]
  let mut seen : NameSet := {}
  let mut number := 0
  while h : todo.size > 0 do
    let name := todo[todo.size - 1]
    todo := todo.pop
    if seen.contains name then continue
    seen := seen.insert name
    let (data, _) ← readModuleData (← findOLean name)
    let mut declarations : Std.HashMap Name ConstantInfo := {}
    for constant in data.constNames, info in data.constants do
      -- Lean proves nothing about unsafe and partial code. Audit.lean refuses it in our sources.
      unless info.isUnsafe || info.isPartial do
        declarations := declarations.insert constant info
    try
      withImportModules data.imports {} fun env => discard (env.replay declarations)
    catch error =>
      throw <| IO.userError s!"The kernel refuses {name}: {error}"
    number := number + declarations.size
    todo := todo ++ (data.imports.map (·.module)).filter (`Arci).isPrefixOf
  IO.println s!"The kernel accepts all {number} declarations of {seen.size} modules."
