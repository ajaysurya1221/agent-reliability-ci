const SwitchPlans = (() => {
  'use strict';

  // Economic starting points only. The interval rule accepts half-point
  // increments, 0 <= BLOCK < PASS < 100. Never round a tolerance up.
  function suggest(breakEven, gridLimit = Math.floor(2 * breakEven) / 2) {
    if (!Number.isFinite(breakEven) || breakEven >= 100) {
      return { error: 'Choose a limit for ship below 100 points yourself.' };
    }
    if (breakEven <= 0) return { error: 'No limit for ship fits, because ship always accepts some loss.' };
    if (gridLimit < .5) {
      return { error: 'The smallest limit for ship is 0.5 points, and this group breaks even below that. Keep your tighter limit. Try the default rule with one limit, or plan a test with a fixed size before you collect results.' };
    }
    const pass = gridLimit;
    // Start the limit for stop halfway to the limit for ship, rounded down to the same grid.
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
    const scenario = ArciPlan.handoff(fields, true), spend = ArciPlan.budget(fields);
    if (scenario.error) {
      const priced = (spend?.faults || []).filter(({ field }) => field === 'budget' || field === 'price');
      return { ...scenario, faults: [...scenario.faults, ...priced] };
    }
    // Compare the integer CLI units against an exact half-point floor. Even
    // a tiny setup cost can push a 0.5-point ceiling just below the grid.
    if (gridLimit !== undefined && !(scenario.pass <= gridLimit * 10000)) {
      const error = 'With this limit, ship would allow more loss than this group can afford. Use a tighter limit or a different test.';
      const note = gridLimit >= .5 ? `This group can afford at most ${gridLimit}.` : 'This group cannot afford any limit for ship.';
      return { error, faults: [{ field: 'pass', note, error }] };
    }
    if (spend?.error) return spend;
    if (spend) return { ...scenario, ...spend };

    // Discovery plus both arms for each round, even without a price estimate.
    const largest = Math.max(...fields.caps.split(',').map(Number));
    const runs = Number(fields.tasks) * (2 * largest + 1);
    return { ...scenario, runs, largest, cost: null, affordable: null };
  }

  function guidance(result) {
    return ArciPlan.interpretation(result) + (result.loss ?
      ' The command also looks for the drops that reach your target for stop. Read the row for your own drop separately.' : '');
  }

  const instructions = 'GitHub Actions template for a trusted Linux job after checkout and setup. Replace both commands with your own for the exact selected group, keeping {out}. Check the number of rounds with the planning command first. New runs can cost money.';
  function policy(result, caps, selection) {
    if (result.error || !selection || !caps.includes(selection) ||
        !Number.isSafeInteger(selection) || selection < 1 || selection > (result.affordable ?? result.largest)) return '';
    // v3.16.0. Only validated numerics are interpolated. Never include uploaded
    // task IDs, group labels, credentials or commands supplied by users.
    return [
      '- name: Check the selected group',
      '  uses: ajaysurya1221/agent-reliability-ci@3168df3e8ac63ee61bd729a51c7c7debb6f82767 # v3.16.0',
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
