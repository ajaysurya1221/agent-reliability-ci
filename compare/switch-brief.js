const SwitchBrief = (() => {
  'use strict';

  // Rates in these examples are assumptions, independent of the benchmark.
  const row = (name, volume = '', failure = '', oldRate = '', newRate = '', critical = false) =>
    ({ name, volume, failure, oldRate, newRate, critical });

  function scenario(source) {
    switch (source) {
      case 'support':
        return { unit: 'USD', current: '2', candidate: '1', rows: [
          row('FAQ', 80000, 10, 95, 95.5),
          row('Billing', 20000, 500, 95, 93),
        ] };
      case 'invoices':
        return { unit: 'USD', current: '0.08', candidate: '0.03', rows: [
          row('Extraction', 48000, 2, 98, 98),
          row('Payment routing', 2000, 100, 100, 99.9, true),
        ] };
      case 'coding':
        return { unit: 'USD', current: '0.12', candidate: '0.05', rows: [
          row('Completions', 150000, .4, 92, 91),
          row('Refactors', 5000, 8, 91, 90.5),
        ] };
      case 'terminal':
        return { unit: 'USD', current: '2', candidate: '1', rows: [
          row('Other tasks', 44000, 10),
          row('Account recovery', 1000, 70, '', '', true),
        ] };
      default:
        return { unit: 'USD', current: '', candidate: '', rows: [row('Group 1')] };
    }
  }

  function groups(comparison, assignment, count) {
    if (!Number.isInteger(count) || count < 1 || count > 20 || !Array.isArray(assignment)) return null;
    const totals = Array.from({ length: count }, () => ({ oldPass: 0, newPass: 0, trials: 0 }));
    if (!comparison || comparison.errors || assignment.length !== comparison.tasks.length) return null;
    for (const [index, task] of comparison.tasks.entries()) {
      if (!Number.isInteger(assignment[index]) || assignment[index] < 0 || assignment[index] >= count) return null;
      const total = totals[assignment[index]];
      if (!total) return null;
      total.oldPass += task.oldPass;
      total.newPass += task.newPass;
      total.trials += comparison.roundCount;
    }
    return totals;
  }

  // The answer, its reason in a short sentence, and what to do about it. If the total decides, the amount is the reason.
  function decision(s, name = i => 'Group ' + (i + 1)) {
    const hold = 'Hold the switch';
    if (s.zero) return s.oldRate === 0
      ? [hold, 'Neither model succeeds on any case.', 'Check the grader and the task set before comparing savings.']
      : [hold, 'The new model never succeeds.', 'Investigate the failures before comparing savings.'];
    const required = s.rows.findIndex(row => row.critical && !row.newPerfect);
    if (required >= 0) return [hold, name(required) + (s.rows[required].zero ? ' fails' : ' sometimes fails') + ' with the new model.',
      'This group must succeed every time. Fix that first, even if the total looks profitable.'];
    if (s.zeroGroups.length) return [hold, name(s.zeroGroups[0]) + ' fails with the new model.',
      'It has no successes in this group. Recheck those cases before relying on any savings.'];
    if (s.net <= 0) return [hold, '', s.net === 0 ? 'The two options break even at these inputs.' :
      s.gross > 0 && !s.setup && !s.overhead ? 'Extra failure costs outweigh request savings.' : 'The replacement costs more overall at these inputs.'];
    if (s.lowNet <= 0) return ['Test the assumptions', '', 'The projected gain disappears in the cost stress test. Verify failure costs first.'];
    return ['Test the switch', '', s.gross > 0 ? 'Projected savings survive the cost stress test. Check quality on fresh trials before release.' :
      'Only quality gains pay for this switch. Confirm them on fresh trials before release.'];
  }

  const number = (x, digits = 4) => x !== 0 && Math.abs(x) < 10 ** -digits
    ? x.toExponential(2) : x.toLocaleString('en-US', { maximumFractionDigits: digits }).replace('-', '−');
  function money(unit, amount, precise = false) {
    const symbol = { INR: '₹', USD: '$', EUR: '€', GBP: '£' }[unit];
    const magnitude = Math.abs(amount);
    const digits = precise ? 8 : 2;
    // Whole amounts stay whole. All others show their cents.
    const value = magnitude && magnitude < 10 ** -digits ? '<' + 10 ** -digits :
      precise || Number.isInteger(+magnitude.toFixed(2)) ? number(magnitude, digits) : magnitude.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return (amount < 0 ? '−' : '') + symbol + value;
  }

  function rate(r, arm, digits = 2) {
    const value = r[arm + 'Rate'];
    if (r[arm + 'Perfect']) return '100%';
    if (value === 0) return '0%';
    if (value > 99.99999999) return '>99.99999999%';
    if (value < 1e-8) return '<0.00000001%';
    // Two decimals, and more where they would hide a last failure or a last success.
    const near = Math.min(value, 100 - value);
    return number(value, near < .0001 ? 8 : near < .01 ? 4 : digits) + '%';
  }
  function rates(r) {
    let before = rate(r, 'old'), after = rate(r, 'new');
    if (r.direction && before === after) [before, after] = [rate(r, 'old', 4), rate(r, 'new', 4)];
    const note = r.direction && before === after ? (r.direction < 0 ? ' (decrease)' : ' (increase)') : '';
    return before + ' → ' + after + note;
  }
  function quality(r) {
    const lines = [];
    if (r.trials) {
      lines.push(`Successes ${r.oldPass}/${r.trials} → ${r.newPass}/${r.trials}.`);
      if (r.newPerfect) lines.push(`No observed replacement failures in ${r.trials} trials.`);
    }
    if (r.zero) lines.push('No replacement successes.');
    if (r.critical) lines.push(r.newPerfect ? 'Must succeed. Check again on fresh trials.' : 'Must succeed. Hold.');
    return lines.join(' ');
  }
  function threshold(r) {
    if (r.breakEven <= 0) return 'This group cannot afford any drop.';
    if (r.gridLimit >= 100) return 'Savings cover even a 100-point loss in this cost model.';
    // Rounded down: a limit that is too high would promise savings that are not there.
    const limit = r.breakEven < .01 ? number(r.breakEven, 8) : number(Math.floor(r.breakEven * 100 + 1e-9) / 100, 2);
    const aboveGrid = r.gridLimit + .5;
    return 'Break-even: a drop ' + (Number(limit) >= aboveGrid ? 'below ' + aboveGrid : 'of ' + limit) + ' percentage points.';
  }

  // Smallest relative change in any single failure price to reach zero net.
  function tippingPoint(s, unit) {
    if (!s.pivot) return null;
    const {index, price} = s.pivot;
    const direction = s.rows[index].extra > 0 ? 'above' : 'below';
    const detail = `puts the whole switch at break-even at about ${money(unit, price, price < 1)} per failure, if nothing else changes. The switch costs more ${direction} that.`;
    return { index, detail: detail + (s.critical ? ' It stays on hold while a required group fails.' : '') };
  }

  function sensitivity(s, unit) {
    if (!s.rows.some(r => r.trials)) return ['Rates alone cannot show the effect of one grade. Use paired counts to check it.'];
    if (!s.edits.length) return ['No single observed grade can move the estimate toward break-even. Traffic and costs can still change.'];
    const lines = s.edits.map(edit => {
      const arm = edit.arm === 'old' ? 'current' : 'replacement';
      const group = s.rows[edit.index];
      const outcome = edit.reversal ? 'reverses the savings estimate' : edit.net === 0 ? 'reaches break-even' :
        s.net === 0 ? 'breaks the tie' : 'leaves the cost ranking unchanged';
      let hold = '';
      if (edit.critical !== s.critical) hold = edit.critical ? ' A required group would then fail, which puts the switch on hold.' :
        edit.net > 0 && !edit.zeroGroup ? ' The hold would then be lifted.' : ' The required group would then pass, but the switch stays on hold.';
      else if (s.critical) hold = ' The switch stays on hold, because a required group fails.';
      if (edit.zeroGroup && !edit.critical) hold += ' A group still needs evidence of success.';
      return `Group ${edit.index + 1} · Changing ${arm} successes from ${edit.before}/${edit.trials} to ${edit.after}/${edit.trials} ${outcome}. ` +
        `One grade shifts savings by ${money(unit, Math.abs(edit.delta))} (${number(group.volume)} × ${money(unit, group.failure, true)} ÷ ${edit.trials}), to ${money(unit, edit.net)} per month.` + hold;
    });
    lines.push('Among the groups with counts, no other single grade comes closer to changing the answer. Your results stay as they are.' +
      (s.net !== 0 && !s.edits[0].reversal ? ' Several edits or a change in traffic could still matter.' : ''));
    return lines;
  }

  function testCost(plan, unit) {
    if (plan.error) return plan.error;
    const prefix = `Up to ${number(plan.runs)} task runs with ${plan.largest} ${plan.largest === 1 ? 'round' : 'rounds'}, including one run to find the tasks.`;
    if (plan.cost === null) return prefix + ' Add a price and a budget to see what you can afford.';
    const fit = plan.affordable ? `The budget covers up to ${plan.affordable} ${plan.affordable === 1 ? 'round' : 'rounds'}.` : 'The budget covers none of the numbers of rounds you listed.';
    return `${prefix} Estimated cost ${money(unit, plan.cost)}. ${fit}`;
  }

  // Only normalized quantities enter the export. In particular, do not spread
  // a user row or copy the DOM, which can contain confidential names.
  function report(s, unit, origin, planning, deadline = '') {
    const cash = value => money(unit, value);
    const [title, reason, detail] = decision(s);
    const pivot = tippingPoint(s, unit);
    const required = s.rows.findIndex(r => r.critical && !r.newPerfect);
    const priority = required >= 0 ? required : (s.zeroGroups[0] ?? pivot?.index ?? s.edits[0]?.index ?? 0);
    const focus = 'Group ' + (priority + 1);
    const due = typeof deadline === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(deadline) &&
      Number.isFinite(Date.parse(deadline)) && new Date(deadline).toISOString().startsWith(deadline) ? deadline : 'unset';
    const oneCheck = s.rows[priority].trials
      ? 'Recheck the original grades independently, then rerun both systems on fresh matched cases.'
      : 'Collect matched pass counts for both systems. Manual percentages alone cannot establish uncertainty.';
    const costCheck = pivot ? 'Group ' + (pivot.index + 1) + ' ' + pivot.detail :
      'No single positive failure price can reverse the cost ranking with the other inputs fixed.';
    const shared = s.overhead || s.setup
      ? ` Deduct ${cash(s.overhead)} monthly overhead and ${cash(s.monthlySetup)} monthly setup (${cash(s.setup)} over ${s.months} months). Shared costs are spread evenly per request.`
      : ' No setup or overhead included.';
    const sections = [
      ['ARCI Switch · ' + title, (reason + ' ' + detail).trim(), origin,
        `Monthly net savings ${cash(s.net)} on ${number(s.volume)} requests (${unit}). Total cost ${cash(s.oldTotal)} → ${cash(s.newTotal)}. Weighted success ${rates(s)}.`,
        `Request savings ${cash(s.gross)} minus change in failure costs ${cash(s.impact)}.` + shared],
      ['What could change the decision?', costCheck, ...sensitivity(s, unit),
        `Savings span ${cash(s.lowNet)} to ${cash(s.highNet)} if each failure price is up to half lower or higher. The success rates stay as they are, and luck in the test is not included.`],
      ['Before release · deadline ' + due,
        `Check ${focus} first. ${oneCheck} Verify assumed traffic, prices and failure costs against production.`,
        s.rows.some(r => r.critical && !r.oldPerfect)
          ? 'The current system misses a requirement. Use a validated alternative or pause the affected work.'
          : 'Retain the current system only if it meets requirements. Otherwise use a validated alternative or manual review.',
        'This is not a statistical answer. Keep this report private. Counts, volumes and prices may be sensitive.'],
      ['Monthly impact by group',
        'Groups follow input order. Prices are per attempted request. Figures are rounded for display.',
        ...s.rows.map((r, i) =>
          `Group ${i+1} · ${number(r.volume)} requests at ${money(unit, r.current, true)} → ${money(unit, r.candidate, true)} · success ${rates(r)}. ` +
          `Change in failures ${number(r.extra)} × ${money(unit, r.failure, true)} per failure. Net savings ${cash(r.net)}. ${threshold(r)} ${quality(r)}`.trimEnd())],
    ];
    if (planning) {
      const { index, plan, price, budget } = planning;
      const lines = ['Fresh test · Group ' + (index + 1)];
      if (plan.error) lines.push('No complete plan. ' + plan.error);
      else {
        if (plan.cost !== null) lines.push(`Budget ${cash(budget)}, ${money(unit, price, true)} per task run.`);
        lines.push(testCost(plan, unit), plan.command, SwitchPlans.guidance(plan),
          'Use a separately measured same-version disagreement rate. The cost says nothing about the chance of an answer. This test uses the optional rule with two limits.');
        if (planning.step) lines.push(SwitchPlans.instructions, planning.step);
      }
      sections.push(lines);
    } else sections.push(['Fresh test', 'No test budget selected. Measure same-version disagreement before planning.']);
    sections.push(['Release policy',
      'Fix the task list, the grader, the group, both limits and one number of rounds that ARCI accepts before fresh paired trials. Run mandatory checks separately. Clear caches and state between attempts.',
      '`PASS` (exit code 0) means ship: go on to review if the mandatory checks succeed and the cost assumptions still hold. `BLOCK` (1) means stop: keep the current version. `INCONCLUSIVE` (2) means can’t tell yet: hold for review. `ERROR` (3) means that something went wrong: find out what. Never retry until it says ship.',
      'This is a business scenario, not a statistical answer for a release. It gives no joint guarantee across groups.']);
    return sections;
  }
  const markdown = sections => sections.map(([heading, ...lines], i) =>
    (i ? '## ' : '# ') + heading + '\n\n' + lines.map(line =>
      line.startsWith('arci plan ') || line.startsWith('- name:') ? line.replace(/^/gm, '    ') : line).join('\n\n')).join('\n\n') + '\n';

  return { row, scenario, groups, decision, number, money, rate, rates, quality, threshold,
    tippingPoint, sensitivity, testCost, report, markdown };
})();
