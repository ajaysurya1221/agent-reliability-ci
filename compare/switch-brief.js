const SwitchBrief = (() => {
  'use strict';

  // Rates in these examples are assumptions, independent of the benchmark.
  const row = (name, volume = '', failure = '', oldRate = '', newRate = '', critical = false) =>
    ({ name, volume, failure, oldRate, newRate, critical });

  function scenario(source) {
    switch (source) {
      case 'support':
        return { unit: 'INR', current: '2', candidate: '1', rows: [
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
        return { unit: 'INR', current: '2', candidate: '1', rows: [
          row('Other tasks', 44000, 10),
          row('Windows install', 1000, 70, '', '', true),
        ] };
      default:
        return { unit: 'INR', current: '', candidate: '', rows: [row('Group 1')] };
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

  function decision(s) {
    if (s.critical) return ['Hold the switch', 'A must-succeed group has candidate failures. Resolve those first, even if the total looks profitable.'];
    if (s.net <= 0) return ['Hold the switch', s.net === 0 ? 'The two options break even before migration costs.' :
      s.gross > 0 ? 'Extra failure costs outweigh the lower request price.' : 'The replacement costs at least as much per request and increases total costs.'];
    if (s.lowNet <= 0) return ['Test the assumptions', 'The projected gain disappears under plausible changes to failure costs. Verify those costs first.'];
    return ['Test the switch', s.gross > 0 ? 'Projected savings survive the cost stress test. Check quality on fresh trials before release.' :
      'Only quality gains pay for this switch. Confirm them on fresh trials before release.'];
  }

  const number = (x, digits = 4) => x !== 0 && Math.abs(x) < 10 ** -digits
    ? x.toExponential(2) : x.toLocaleString('en-US', { maximumFractionDigits: digits });
  function money(unit, amount, precise = false) {
    const symbol = { INR: '₹', USD: '$', EUR: '€', GBP: '£' }[unit];
    const magnitude = Math.abs(amount);
    const digits = precise ? 8 : 2;
    const value = magnitude && magnitude < 10 ** -digits ? '<' + 10 ** -digits : number(magnitude, digits);
    return (amount < 0 ? '−' : '') + symbol + value;
  }

  function threshold(r) {
    if (r.breakEven <= 0) return 'No positive loss is affordable at this request price.';
    if (r.breakEven >= 100) return 'Price savings cover even a 100-point loss in this cost model.';
    return 'Break-even loss ' + number(r.breakEven) + ' percentage points.';
  }

  // Solve net = 0 for the recovery cost in the largest source of new
  // failure spend, holding all other costs and success rates fixed.
  function tippingPoint(s, unit) {
    const index = s.rows.reduce((i, r, j) => r.impact > s.rows[i].impact ? j : i, 0);
    const r = s.rows[index];
    if (r.extra <= 0) return null;
    const price = r.failure + s.net / r.extra;
    const condition = price > 0
      ? 'reaches the break-even point for the whole switch at about ' + money(unit, price) + ' per failure, keeping other inputs fixed.'
      : 'cannot make the switch profitable even if those failures cost nothing.';
    return { index, detail: condition + (s.critical ? ' The mandatory check still applies.' : '') };
  }

  function testCost(plan, unit) {
    if (plan.error) return plan.error;
    const prefix = `Up to ${number(plan.runs)} task runs at ${plan.largest} rounds including discovery.`;
    if (plan.cost === null) return prefix + ' Add a price and budget to check affordability.';
    const fit = plan.affordable ? `Largest affordable listed cap: ${plan.affordable} rounds.` : 'No listed cap fits this budget.';
    return `${prefix} Estimated cost ${money(unit, plan.cost)}. ${fit}`;
  }

  // Only normalized quantities enter the export. In particular, do not spread
  // a user row or copy the DOM, which can contain confidential names.
  function report(s, unit, origin, planning) {
    const cash = value => money(unit, value);
    const [title, reason] = decision(s);
    const sections = [
      ['ARCI Switch · ' + title, reason, origin,
        `${cash(s.net)} monthly net savings on ${number(s.volume)} requests (${unit}).`,
        `Current monthly cost ${cash(s.oldTotal)} → replacement ${cash(s.newTotal)}, including failures. Request prices ${money(unit, s.current, true)} → ${money(unit, s.candidate, true)}.`,
        `Model savings ${cash(s.gross)} minus change in failure costs ${cash(s.impact)}. Volume-weighted success ${number(s.oldRate)}% → ${number(s.newRate)}%.`],
      ['Monthly impact by group', ...s.rows.map((r, i) =>
        `Group ${i+1} · ${number(r.volume)} requests · ${money(unit, r.failure, true)} per failure · success ${number(r.oldRate)}% → ${number(r.newRate)}%. ` +
        `Change in failures ${number(r.extra)}, net savings ${cash(r.net)}. ${threshold(r)}` +
        (r.critical ? ' Must succeed.' : ''))],
      ['Sensitivity and limits',
        `Savings range from ${cash(s.lowNet)} to ${cash(s.highNet)} when each failure cost varies independently by ±50%. Rates stay fixed. This range is a scenario, not a confidence interval.`,
        'Estimates assume the supplied traffic mix and representative success rates. They exclude migration costs and sampling uncertainty. Group labels follow input order. Values are rounded for display.'],
    ];
    const pivot = tippingPoint(s, unit);
    if (pivot) sections[2].splice(1, 0, 'Group ' + (pivot.index + 1) + ' ' + pivot.detail);
    if (planning) {
      const { index, plan, price, budget } = planning;
      const lines = ['Fresh test · Group ' + (index + 1)];
      if (plan.error) lines.push('No complete plan. ' + plan.error);
      else {
        if (plan.cost !== null) lines.push(`Budget ${cash(budget)}, ${money(unit, price, true)} per task run.`);
        lines.push(testCost(plan, unit), plan.command, SwitchPlans.guidance(plan),
          'Use a separately measured same-version disagreement rate. The funding estimate cannot establish power. The interval rule is opt-in.');
        if (planning.step) lines.push(SwitchPlans.instructions, planning.step);
      }
      sections.push(lines);
    } else sections.push(['Fresh test', 'No test budget selected. Measure same-version disagreement before planning.']);
    sections.push(['Release policy',
      'Freeze the task list, grader, group, interval limits and one feasible cap before fresh paired trials. Run mandatory checks separately. Clear caches and state between attempts.',
      'PASS (0) allows review only if mandatory checks succeed and the cost assumptions still hold. BLOCK (1) keeps the baseline. INCONCLUSIVE (2) holds for review. ERROR (3) requires diagnosis. Never retry until a pass.',
      'This is a business scenario. It gives no statistical release verdict or joint guarantee across groups.']);
    return sections;
  }
  const markdown = sections => sections.map(([heading, ...lines], i) =>
    (i ? '## ' : '# ') + heading + '\n\n' + lines.map(line =>
      line.startsWith('arci plan ') || line.startsWith('- name:') ? line.replace(/^/gm, '    ') : line).join('\n\n')).join('\n\n') + '\n';

  return { row, scenario, groups, decision, number, money, threshold, tippingPoint, testCost, report, markdown };
})();
