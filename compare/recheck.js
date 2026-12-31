// Cost ceilings and local CLI instructions only. The Python planner assesses
// each rule and cap. No comparison outcome enters its scenario parameters.
const ArciRecheck = (() => {
  'use strict';

  function workload(tasks) {
    if (!Number.isInteger(tasks) || tasks < 1 || tasks > 100_000) return null;
    // Standard, unclustered, 10-point rule only. Its all-ties minimum is
    // below 400 pairs. Discovery launches the baseline once without scoring.
    const cap = Math.ceil(400 / tasks);
    const launches = 1 + 2 * cap;
    return { tasks, cap, launches, runs: tasks * launches };
  }

  function pricePlans(all, sub, input) {
    const {cost, overhead, budget} = input;
    if (!cost.trim() && !budget.trim() && overhead.trim() === '0') return null;
    const p = ArciPlan.fixed(cost, 6);
    const h = ArciPlan.fixed(overhead, 6);
    const available = budget.trim() ? ArciPlan.fixed(budget, 6) : null;
    if (p === null || h === null || (budget.trim() && available === null)) {
      const error = 'Enter a task price and a launch overhead of 0 or more. All amounts, including the optional budget, accept up to six decimals.';
      const note = 'Use 0 or more, with up to six decimals.';
      return {error, faults: [['cost', p], ['overhead', h], ['budget', available]].filter(([, value]) => value === null).map(([field]) => ({field, note, error}))};
    }
    const total = plan => BigInt(plan.runs) * BigInt(p) + BigInt(plan.launches) * BigInt(h);
    return {all: total(all), sub: total(sub), budget: available === null ? null : BigInt(available)};
  }

  function amount(micro, unit) {
    const whole = (micro / 1_000_000n).toLocaleString(unit === 'USD' ? 'en-US' : 'en-IN');
    const fraction = String(micro % 1_000_000n).padStart(6, '0').replace(/0+$/, '');
    return (unit === 'USD' ? '$' : '₹') + whole + (fraction ? '.' + fraction : '');
  }

  function costMessage(prices, unit) {
    if (!prices) return '';
    if (prices.error) return prices.error;
    const {all, sub, budget} = prices;
    const describe = value => amount(value, unit) + (budget === null ? '' :
      value > budget ? ' (over budget)' : ' (within budget)');
    const change = sub > all ? amount(sub - all, unit) + ' more' :
      all > sub ? amount(all - sub, unit) + ' less' : 'the same amount';
    return 'Full suite ' + describe(all) + ' · Selected tasks ' + describe(sub) +
      '\nWith the default rule, testing the selection costs ' + change + ' including launch overhead.';
  }

  function standard(input) {
    const plan = ArciPlan.settings(input);
    const faults = plan.faults || [];
    const add = (field, note, error) => faults.push({field, note, error});
    const baseline = ArciPlan.fixed(input.baseline, 4);
    const candidate = ArciPlan.fixed(input.candidate, 4);
    const margin = ArciPlan.fixed(input.margin, 4);
    const unit = 1_000_000;
    if (!margin || margin >= unit) {
      add('margin', 'Use more than 0 and less than 100.', 'Enter a largest drop above 0 and below 100 points, with up to four decimals.');
    } else if (margin < 86) {
      // Lowest four-decimal margin the released CLI accepts within 100,000 pairs.
      add('margin', 'Use at least 0.0086.', 'Below 0.0086 points ARCI can never say ship, even with 100,000 pairs that all agree.');
    }
    for (const [field, value] of [['baseline', baseline], ['candidate', candidate]]) {
      if (value === null || value > unit) add(field, 'Use 0 to 100, with up to four decimals.', 'Enter both assumed pass rates from 0% to 100% with up to four decimals.');
    }
    const same = input.agreement.trim() ? ArciPlan.fixed(input.agreement, 4) : 0;
    const odd = 'Agreement must be a percentage compatible with both pass rates, with up to four decimals.';
    if (same === null || same > unit) add('agreement', 'Use 0 to 100, with up to four decimals.', odd);
    if (faults.length) return {error: faults[0].error, faults};
    const args = ['arci plan change --tasks', plan.tasks,
      '--baseline-rate', ArciPlan.fraction(baseline), '--candidate-rate', ArciPlan.fraction(candidate)];
    if (input.agreement.trim()) {
      // The implied joint proportions for both pass, both fail, gain and
      // loss must all be nonnegative, just as in homogeneous_suite_law.
      if (same < Math.abs(baseline + candidate - unit) || same > unit - Math.abs(baseline - candidate)) {
        const range = [Math.abs(baseline + candidate - unit), unit - Math.abs(baseline - candidate)].map(value => value / 10000);
        return {error: odd, faults: [{field: 'agreement', note: `With these pass rates, use ${range[0]} to ${range[1]}.`, error: odd}]};
      }
      args.push('--agreement', ArciPlan.fraction(same));
    }
    args.push('--margin', ArciPlan.fraction(margin), '--max-rounds', plan.caps.join(','));
    return {command: args.join(' ')};
  }

  const tasks = n => n + (n === 1 ? ' task' : ' tasks');
  function summary(c, count) {
    if (!c || c.errors || !workload(count) || count > c.taskCount) return '';
    const sub = workload(count);
    const {lower, higher, zero, sensitive} = ArciInvestigation.counts(c);
    const changed = lower + higher;
    return [
      '## ARCI investigation summary', '',
      tasks(c.taskCount) + ' compared. ' + changed + ' task ' + (changed === 1 ? 'score' : 'scores') + ' changed.',
      lower + ' declined, ' + higher + ' improved.', '',
      zero + ' previously successful ' + (zero === 1 ? 'task' : 'tasks') + ' never passed with the new version.',
      sensitive + ' observed ' + (sensitive === 1 ? 'difference is' : 'differences are') + ' sensitive to one grade correction.', '',
      '### Proposed investigation', '',
      '- Selected tasks: ' + count,
      '- Maximum command launches: ' + sub.launches,
      '- Maximum task runs: ' + sub.runs, '',
      'These maxima include discovery and assume the default unclustered 10-point rule and at most ' + sub.cap + (sub.cap === 1 ? ' round.' : ' rounds.'),
      'Early stopping can reduce the workload.', '',
      '### Interpretation', '',
      'The existing comparison is descriptive. A statistical decision requires a fresh campaign.',
      'The proposed investigation covers only the selected tasks.', ''
    ].join('\n');
  }

  const get = key => document.getElementById('rk-' + key);
  const fields = keys => Object.fromEntries(keys.map(key => [key, get(key).value]));
  const settings = ['baseline', 'candidate', 'agreement', 'margin', 'differ', 'loss', 'target', 'block', 'pass', 'caps'];
  const names = {...ArciPlan.names, baseline: 'how many tasks pass with the old version', candidate: 'how many tasks pass with the new version',
    margin: 'the largest drop you accept'};
  let comparison = null;
  let selected = new Set();

  function renderMoney() {
    const prices = pricePlans(workload(comparison.taskCount), workload(selected.size),
      fields(['cost', 'overhead', 'budget']));
    ArciFields.markAll(Object.fromEntries(['cost', 'overhead', 'budget'].map(key => [key, get(key)])), prices?.faults || []);
    get('money').textContent = costMessage(prices, get('unit').value);
    get('money').classList.toggle('rk-caution', !!prices &&
      (prices.error || prices.sub > prices.all || (prices.budget !== null && prices.sub > prices.budget)));
  }

  function renderCommand() {
    const interval = get('rule').value === 'interval';
    get('standard').hidden = interval;
    get('interval').hidden = !interval;
    const input = {...fields(settings), tasks: String(selected.size)};
    const result = interval ? ArciPlan.handoff(input, true) : standard(input);
    get('command').replaceChildren();
    if (!result.error) get('command').append(ArciShare.command(result.command));
    ArciFields.markAll(Object.fromEntries(settings.map(key => [key, get(key)])), result.faults || []);
    const wrong = result.faults?.find(({field}) => input[field].trim());
    const missing = [...new Set(result.faults?.map(({field}) => names[field]))];
    get('message').textContent = result.error ? wrong ? wrong.error : missing.length ? 'Still needed: ' + missing.join(', ') + '.' : result.error : (interval ? ArciPlan.interpretation(result) :
      'The command shows how often each answer comes, for each number of rounds.');
  }

  function renderList() {
    get('list').replaceChildren();
    if (!get('selection').open) return;
    const list = document.createDocumentFragment();
    for (const id of selected) {
      const item = document.createElement('li');
      item.dir = 'auto';
      item.textContent = id;
      list.append(item);
    }
    get('list').append(list);
  }

  function preview(open) {
    get('preview').setAttribute('aria-expanded', String(open));
    get('preview').textContent = open ? 'Hide preview' : 'Preview Markdown';
    get('export').hidden = !open;
    get('report').textContent = open ? summary(comparison, selected.size) : '';
    if (open) get('report').focus();
  }

  function update(c, ids) {
    if (c && c === comparison && selected.size === ids.size && [...ids].every(id => selected.has(id))) return;
    if (!c || c !== comparison) {
      for (const key of ['cost', 'budget', 'overhead']) get(key).value = get(key).defaultValue;
      get('unit').value = 'USD';
      get('rule').value = 'standard';
    }
    comparison = c;
    const matches = c && !c.errors ? c.tasks.filter(t => ids.has(t.id)) : [];
    selected = new Set(matches.length === ids.size ? matches.map(t => t.id) : []);
    // Any membership change invalidates assumptions, even at the same N.
    for (const key of settings) get(key).value = get(key).defaultValue;
    get('selection').open = false;
    renderList();
    preview(false);
    const n = selected.size;
    get('work').hidden = get('detail').hidden = !n;
    get('empty').hidden = !!n;
    get('title').textContent = n ? 'Recheck ' + n + ' of ' + tasks(c.taskCount) : 'Recheck selected tasks';
    get('back').hidden = !c;
    get('empty').textContent = !c ? 'Open two runs in Compare to choose tasks. A decision record alone cannot supply them.' :
      c.errors ? 'Resolve missing and errored observations in Compare before planning a recheck.' :
      'Select tasks in Compare to estimate a fresh run.';
    const all = n && workload(c.taskCount);
    const sub = n && workload(n);
    for (const key of ['tasks', 'cap', 'launches', 'runs']) {
      get('all-' + key).textContent = n ? all[key].toLocaleString('en-US') : '';
      get('sub-' + key).textContent = n ? sub[key].toLocaleString('en-US') : '';
    }
    get('command').replaceChildren();
    get('message').textContent = get('money').textContent = get('delta').textContent = '';
    if (!n) return;
    const pct = Math.abs(all.runs - sub.runs) * 100 / all.runs;
    const relative = pct === 0 ? 'the same number of' :
      (pct < 0.1 ? 'under 0.1' : pct.toFixed(1)) + '% ' + (all.runs > sub.runs ? 'fewer' : 'more');
    get('delta').textContent = 'If the test uses all its rounds, the selection needs ' + relative + ' task runs' +
      (sub.launches > all.launches ? ' but ' + (sub.launches - all.launches) + ' more command launches.' :
        ' with the same number of launches.');
    get('caps').value = String(sub.cap);
    renderMoney();
    renderCommand();
  }

  function init({back}) {
    get('back').onclick = back;
    get('selection').ontoggle = renderList;
    const costs = () => { if (selected.size) renderMoney(); };
    const plan = () => { if (selected.size) renderCommand(); };
    for (const key of ['cost', 'overhead', 'budget']) get(key).oninput = costs;
    for (const key of settings) get(key).oninput = plan;
    get('unit').onchange = costs;
    get('rule').onchange = plan;
    get('preview').onclick = () => preview(get('export').hidden);
    get('download').onclick = () => {
      const text = summary(comparison, selected.size);
      if (!text || get('export').hidden || text !== get('report').textContent) return;
      ArciShare.download(new Blob([text], {type: 'text/markdown'}), 'md', 'arci-investigation');
    };
  }

  return {init, update, workload, pricePlans, costMessage, standard, summary};
})();
