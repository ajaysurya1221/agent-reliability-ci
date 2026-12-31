import Cases
import Main
import Lean.Compiler.ExternAttr
import Lean.Compiler.ImplementedByAttr
import Lean.Util.CollectAxioms

/-! Audit all project declarations in the imported environment, including
private helpers and the executable driver. Share the visited set across roots. -/
open Lean in
run_cmd do
  let env ← getEnv
  let mut names : Array Name := #[]
  let mut modules : Array Name := #[]
  for mod in env.header.moduleNames, data in env.header.moduleData do
    if mod == `Main || (`Cases).isPrefixOf mod then
      modules := modules.push mod
      for decl in data.constants do
        let n := decl.name
        -- The compiled program has to run what the theorems are about.
        if isExtern env n || (Compiler.getImplementedBy? env n).isSome then
          throwError "Disallowed implementation override {n}"
        -- Compiler stages and specialized code are distinct from source declarations.
        if (privateToUserName n).isInternal then continue
        -- Lean stores a partial function as an opaque constant.
        if decl.isAxiom || decl.isUnsafe || decl.isPartial || decl matches .opaqueInfo _ then
          throwError "Disallowed declaration {n}"
        names := names.push n
  for n in [`Cases.random_cases_while_played,
      `Cases.random_cases,
      `Cases.cut_off,
      `Cases.every_pair,
      `Cases.steady,
      `Cases.Example.not_empty,
      `Cases.Example.uneven,
      `Cases.Changing.balance_rises,
      `Cases.Changing.wrong_for_sure,
      `Cases.Changing.same_payment,
      `Cases.run,
      `Main.trace_eq,
      `main] do
    unless names.contains n do
      throwError "Missing theorem or executable from audit: {n}"
  let (_, state) := ((names.forM CollectAxioms.collect).run env).run {}
  for ax in state.axioms do
    unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
      throwError "Unexpected axiom {ax}"
  logInfo m!"Project modules {modules.toList}"
  logInfo m!"Audited {names.size} declarations from {modules.size} project modules. Axioms {state.axioms}"

#print axioms Cases.random_cases_while_played
#print axioms Cases.random_cases
#print axioms Cases.cut_off
#print axioms Cases.every_pair
#print axioms Cases.steady
#print axioms Cases.Example.not_empty
#print axioms Cases.Example.uneven
#print axioms Cases.Changing.balance_rises
#print axioms Cases.Changing.wrong_for_sure
#print axioms Cases.Changing.same_payment
#print axioms Cases.run
#print axioms Main.trace_eq
#print axioms main
#print axioms Cases.one_side
#print axioms Cases.price_ge
#print axioms Cases.gain_eq
#print axioms Cases.pay_le
#print axioms Cases.one_sub_loss_nonneg
#print axioms Cases.one_pair
#print axioms Cases.bound_pos
#print axioms Cases.same_campaign
#print axioms Cases.divided_step
#print axioms Cases.divided_mean
#print axioms Cases.prod_le_mean_pow
#print axioms Cases.bounds_le_one
#print axioms Cases.divided_large
#print axioms Cases.Law.mean_le_of_classes
#print axioms Cases.Law.markov
#print axioms Cases.run_frozen
#print axioms Cases.run_played
#print axioms Cases.run_claim
#print axioms Cases.judge_claim
#print axioms Cases.fair_always
#print axioms Cases.fair_loss
#print axioms Cases.Example.chance_of_wrong
