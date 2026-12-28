import Arci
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
    if mod == `Main || (`Arci).isPrefixOf mod then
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
  for n in [`Arci.case_history, `Arci.known_while_open, `Arci.known_history,
      `Arci.coin_for_each_case, `Arci.OneCoin.one_coin_for_all_cases, `Arci.run, `main] do
    unless names.contains n do
      throwError "Missing theorem or executable from audit: {n}"
  let (_, state) := ((names.forM CollectAxioms.collect).run env).run {}
  for ax in state.axioms do
    unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
      throwError "Unexpected axiom {ax}"
  logInfo m!"Project modules {modules.toList}"
  logInfo m!"Audited {names.size} declarations from {modules.size} project modules. Axioms {state.axioms}"

#print axioms Arci.case_history
#print axioms Arci.at_margin
#print axioms Arci.known_while_open
#print axioms Arci.known_history
#print axioms Arci.case_history_from_known
#print axioms Arci.coin_for_each_case
#print axioms Arci.CoinRound.pairs_independent
#print axioms Arci.CoinRound.meanLoss_eq
#print axioms Arci.OneCoin.one_coin_for_all_cases
#print axioms Arci.OneCoin.verdict_eq
#print axioms Arci.OneCoin.knows_earlier
#print axioms Arci.Kernel.run_eq
#print axioms Arci.wrong_while_open
#print axioms Arci.ever_crossed
#print axioms Arci.wrong_verdict
#print axioms Arci.capital_bound
#print axioms Arci.conditional_step
#print axioms Arci.wealth_expectation
#print axioms Arci.account_expectation
#print axioms Arci.grow_le_latent
#print axioms Arci.expected_product
#print axioms Arci.Law.E_prod
#print axioms Arci.Law.total_le
#print axioms Arci.product_bound
#print axioms Arci.centers_zero
#print axioms Arci.positive_M
#print axioms Arci.variance_late
#print axioms Arci.replay_tally
#print axioms Arci.replay_S_sum
#print axioms Arci.replay_D_sum
#print axioms Arci.replay_errors_sum
#print axioms Arci.replay_launch_totals
#print axioms Arci.apart_eq_Q
#print axioms Arci.alone_eq_tally
#print axioms Arci.fast_exact
#print axioms Arci.goal_exact
#print axioms Arci.fast_floor
#print axioms Arci.goal_floor
#print axioms Arci.grow_floor
#print axioms Arci.grow_rounded
#print axioms Arci.replay_rounded
#print axioms Arci.grouped_grow
#print axioms Arci.h_exact
#print axioms Arci.h_at_threshold
#print axioms Arci.h_zero_iff
#print axioms Arci.seen_le
#print axioms Arci.same_margin
#print axioms Arci.errorLimit_ceil
#print axioms Arci.ready_conditions
#print axioms Arci.advance_error
#print axioms Arci.replay_locked
#print axioms Arci.claim_crossed
#print axioms Arci.crossed_iff
#print axioms Arci.leads_sum
#print axioms Arci.not_both_ready
#print axioms Arci.winning_look
#print axioms Arci.eligible_iff
#print axioms Arci.open_look_iff
#print axioms Arci.quiet_iff
#print axioms Arci.contract_verdict
#print axioms Arci.emitted_iff
#print axioms Arci.run_trace_at
#print axioms Arci.observed_only
#print axioms Arci.run_length
#print axioms Arci.run_last
#print axioms Arci.run
#print axioms main
