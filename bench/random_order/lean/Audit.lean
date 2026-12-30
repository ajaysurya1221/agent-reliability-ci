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
  for n in [`Arci.random_order,
      `Arci.at_margin,
      `Arci.not_before_round_six,
      `Arci.random_order_counts,
      `Arci.random_order_plainCounts,
      `Arci.random_order_everyCase,
      `Arci.random_order_forecasts,
      `Arci.not_empty,
      `Arci.frame,
      `Arci.frame_at_margin,
      `Arci.frame_not_before_round_six,
      `Arci.run,
      `main] do
    unless names.contains n do
      throwError "Missing theorem or executable from audit: {n}"
  let (_, state) := ((names.forM CollectAxioms.collect).run env).run {}
  for ax in state.axioms do
    unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
      throwError "Unexpected axiom {ax}"
  logInfo m!"Project modules {modules.toList}"
  logInfo m!"Audited {names.size} declarations from {modules.size} project modules. Axioms {state.axioms}"

#print axioms Arci.random_order
#print axioms Arci.at_margin
#print axioms Arci.not_before_round_six
#print axioms Arci.random_order_counts
#print axioms Arci.random_order_plainCounts
#print axioms Arci.random_order_everyCase
#print axioms Arci.random_order_forecasts
#print axioms Arci.not_empty
#print axioms Arci.frame
#print axioms Arci.frame_at_margin
#print axioms Arci.frame_not_before_round_six
#print axioms Arci.run
#print axioms main
#print axioms Arci.random_order_while_open
#print axioms Arci.frame_while_open
#print axioms Arci.Draws.while_open
#print axioms Arci.history_prefix
#print axioms Arci.live_history
#print axioms Arci.open_step
#print axioms Arci.open_balance_mean
#print axioms Arci.Double.simultaneous
#print axioms Arci.Double.final_reading
#print axioms Arci.Double.both_iff
#print axioms Arci.scaled_join
#print axioms Arci.one_case_join
#print axioms Arci.Witness.sameBoundary_paid
#print axioms Arci.Witness.sameBoundary_mean
#print axioms Arci.zero_baseline_example
#print axioms Arci.even_bracket
#print axioms Arci.quarter_bracket
#print axioms Arci.losses_second_exact
#print axioms Arci.offset_exact
#print axioms Arci.mix_floor
#print axioms Arci.reserve_floor
#print axioms Arci.grow_floor
#print axioms Arci.ceiling_total_signed
#print axioms Arci.step_signed
#print axioms Arci.search_signed
#print axioms Arci.cap_signed
#print axioms Arci.menu_bounded
#print axioms Arci.menu_fair
#print axioms Arci.local_bounds
#print axioms Arci.run_not_before_round_six
#print axioms Arci.slack_bounded
#print axioms Arci.slack_paired
#print axioms Arci.allowance_largest
#print axioms Arci.CaseList.miss_value
#print axioms Arci.CaseList.misses_mean
#print axioms Arci.slackPrice_total
#print axioms Arci.counts_bounded
#print axioms Arci.counts_paired
#print axioms Arci.protect_floor
#print axioms Arci.CountBet.pay_price
#print axioms Arci.CountBet.marked_mean
#print axioms Arci.CountBet.required_pair
#print axioms Arci.plainCounts_bounded
#print axioms Arci.plainCounts_paired
#print axioms Arci.CountBet.weighted_count
#print axioms Arci.Omitted.grid
#print axioms Arci.split_largest
#print axioms Arci.cut_largest
#print axioms Arci.straight_integer
#print axioms Arci.curve_ratio
#print axioms Arci.Omitted.dominates
#print axioms Arci.Omitted.shape
#print axioms Arci.everyCase_bounded
#print axioms Arci.everyCase_paired
#print axioms Arci.Trial.count_bound
#print axioms Arci.walk_bound
#print axioms Arci.equalize
#print axioms Arci.curve_shape
#print axioms Arci.cast_h
#print axioms Arci.Grid.search_ok
#print axioms Arci.price_pair
#print axioms Arci.cancellation
#print axioms Arci.forecasts_bounded
#print axioms Arci.forecasts_paired
#print axioms Arci.listPay_mean
#print axioms Arci.totalPay_mean
#print axioms Arci.Witness.verdict
#print axioms Arci.Witness.chance
#print axioms Arci.check_bet
#print axioms Arci.strategy_input
#print axioms Arci.error_first
#print axioms Arci.block_next
#print axioms Arci.pass_last
#print axioms Arci.grade_value
#print axioms Arci.seen_hides
#print axioms Arci.balance_mean
#print axioms Arci.advance_mean
#print axioms Arci.known_step
#print axioms Arci.saveBalances_eq
#print axioms Arci.trace_exact
#print axioms Arci.trace_run
#print axioms Arci.run_terminal
#print axioms Arci.bad_choice
#print axioms Arci.errorLimit_ceil
#print axioms Arci.replay_invariant
#print axioms Arci.settle_locked
#print axioms Arci.judge_claim
#print axioms Arci.Law.E_prod
#print axioms Arci.Law.total_le_image
