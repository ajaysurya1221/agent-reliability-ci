const SwitchPlans = (() => {
  'use strict';

  // Economic starting points only. The interval rule accepts half-point
  // increments, 0 <= BLOCK < PASS < 100. Never round a tolerance up.
  function suggest(breakEven, gridLimit = Math.floor(2 * breakEven) / 2) {
    if (!Number.isFinite(breakEven) || breakEven >= 100) {
      return { error: 'Choose a PASS limit below 100 points yourself.' };
    }
    if (breakEven <= 0) return { error: 'No PASS limit fits, because PASS always accepts some loss.' };
    if (gridLimit < .5) {
      return { error: 'The smallest interval PASS limit is 0.5 points, above this break-even loss. Keep your tighter limit. Check the single-margin planner or design a fixed-size test before collecting results.' };
    }
    const pass = gridLimit;
    // Start BLOCK halfway to PASS, rounded down to the same grid.
    return { block: String(Math.floor(pass) / 2), pass: String(pass) };
  }

  function plan(input, gridLimit) {
    const fields = { budget: '', price: '', ...input };
    const keys = ['tasks', 'differ', 'loss', 'block', 'pass', 'target', 'caps', 'budget', 'price'];
    if (keys.some(key => typeof fields[key] !== 'string')) {
      return { error: 'Fill in the comparison settings for this group.' };
    }
    // Use the CLI even for grid matches. The browser only checks inputs and
    // budget. The interval planner checks feasibility and estimates power.
    const scenario = ArciPlan.handoff(fields, true);
    if (scenario.error) return scenario;
    // Compare the integer CLI units against an exact half-point floor. Even
    // a tiny setup cost can push a 0.5-point ceiling just below the grid.
    if (gridLimit !== undefined && !(scenario.pass <= gridLimit * 10000)) {
      return { error: 'PASS would allow more loss than this group can afford. Tighten the margin or choose a different quality test.' };
    }
    const spend = ArciPlan.budget(fields);
    if (spend?.error) return spend;
    if (spend) return { ...scenario, ...spend };

    // Discovery plus both arms for each round, even without a price estimate.
    const largest = Math.max(...fields.caps.split(',').map(Number));
    const runs = Number(fields.tasks) * (2 * largest + 1);
    return { ...scenario, runs, largest, cost: null, affordable: null };
  }

  function guidance(result) {
    return ArciPlan.interpretation(result) + (result.loss ?
      ' The CLI searches for losses that reach your BLOCK target. Inspect its row for your chosen loss separately.' : '');
  }

  const instructions = 'GitHub Actions template for a trusted Linux job after checkout and setup. Replace both commands with your own for the exact selected group, retaining {out}. Confirm the cap with the CLI first. Fresh runs can incur model charges.';
  function policy(result, caps, selection) {
    if (result.error || !selection || !caps.includes(selection) ||
        !Number.isSafeInteger(selection) || selection < 1 || selection > (result.affordable ?? result.largest)) return '';
    // v3.10.0. Only validated numerics are interpolated. Never include uploaded
    // task IDs, group labels, credentials or commands supplied by users.
    return [
      '- name: Check the selected group',
      '  uses: ajaysurya1221/agent-reliability-ci@0deae733bc848606a06abeb7fc09bc550abdad49',
      '  with:',
      '    mode: check-change',
      '    rule: interval',
      "    baseline: 'REPLACE_BASELINE_COMMAND {out}'",
      "    candidate: 'REPLACE_CANDIDATE_COMMAND {out}'",
      '    format: junit',
      "    max-rounds: '" + selection + "'",
      "    block-above: '" + ArciPlan.fraction(result.block) + "'",
      "    pass-below: '" + ArciPlan.fraction(result.pass) + "'",
      "    allow-inconclusive: 'false'",
      "    redact-task-ids: 'true'",
      "    upload-evidence: 'false'",
    ].join('\n');
  }
  return { plan, suggest, guidance, policy, instructions };
})();
