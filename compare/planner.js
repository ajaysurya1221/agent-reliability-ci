const ArciPlan = (() => {
  'use strict';

  // The published calculator is a lookup table. Only hand it an exact match.
  const calculator = 'https://arci-switch.pages.dev/plan/calculator/';
  const grid = {
    tasks: [50, 96, 200, 500],
    differ: [5, 10, 20],
    loss: [0, 3, 5, 10],
    target: [80, 90, 95],
  };
  const gridCaps = '3,5,10,20,30';
  const rate = 92.7024; // INR per US dollar, FBIL, 11 December 2026.
  const unit = 1_000_000;

  function integer(input) {
    if (!/^[0-9]+$/.test(input.trim())) return null;
    const n = Number(input);
    return Number.isSafeInteger(n) && n > 0 ? n : null;
  }

  // Integer millionths of a rupee, or millionths of one for percent inputs.
  // Avoid treating a blank as zero or rounding an off-grid margin into a plan.
  function fixed(input, places) {
    const s = input.trim();
    if (!/^(?:[0-9]+|[0-9]*\.[0-9]+)$/.test(s)) return null;
    const [whole, decimals = ''] = s.split('.');
    if (decimals.length > places) return null;
    const n = Number(whole + decimals.padEnd(places, '0'));
    return Number.isSafeInteger(n) ? n : null;
  }

  function fraction(n) {
    let a = n, b = unit;
    while (b) [a, b] = [b, a % b];
    return a === unit ? String(n / unit) : (n / a) + '/' + (unit / a);
  }

  function settings(input) {
    const tasks = integer(input.tasks);
    const caps = input.caps.split(',').map(integer);
    if (!tasks || tasks > 100_000) return { error: 'Enter a whole task count from 1 to 100,000.' };
    if (caps.length > 8 || caps.includes(null) || new Set(caps).size !== caps.length) {
      return { error: 'Enter up to eight distinct positive round caps, separated by commas.' };
    }
    if (tasks * Math.max(...caps) > 100_000) {
      return { error: 'Each cap must fit 100,000 task pairs. Reduce the task count or largest cap.' };
    }
    return { tasks, caps };
  }

  function handoff(input, privateMode) {
    const plan = settings(input);
    if (plan.error) return plan;
    const { tasks, caps } = plan;
    const differ = fixed(input.differ, 4);
    const loss = fixed(input.loss, 4);
    const target = fixed(input.target, 4);
    const block = fixed(input.block, 4);
    const pass = fixed(input.pass, 4);
    if (differ === null || differ >= unit) {
      return { error: 'Enter same-version disagreement from 0% to under 100%, with up to four decimals.' };
    }
    if (loss === null || loss >= unit || loss + differ > unit) {
      return { error: 'Use a drop from 0 to under 100 points, with at most four decimals. Drop plus disagreement cannot exceed 100.' };
    }
    if (!target || target > unit) return { error: 'Use a target above 0% and at most 100%.' };
    if (block === null || pass === null || block % 5000 || pass % 5000 || block >= pass || pass >= unit) {
      return { error: 'Use half-point steps. BLOCK must be at least 0 and below PASS. PASS must be below 100.' };
    }

    const values = { tasks, differ: differ / 10000, loss: loss / 10000, target: target / 10000 };
    const matches = caps.join(',') === gridCaps && block === 20000 && pass === 50000 &&
      Object.entries(values).every(([name, value]) => grid[name].includes(value));
    const url = matches && !privateMode ? calculator + '?' + new URLSearchParams(values) : null;
    const args = [
      'arci plan change --rule interval', '--tasks', tasks, '--max-rounds', caps.join(','),
      '--differ', fraction(differ), '--loss', fraction(loss),
      '--block-above', fraction(block), '--pass-below', fraction(pass),
    ];
    // The CLI target is always for BLOCK, even when the web view targets PASS.
    if (loss) args.push('--target-probability', fraction(target));
    const simulations = Math.floor(2_000_000 / caps.reduce((sum, cap) => sum + cap, 0));
    if (simulations < 20_000) args.push('--simulations', simulations);
    return { command: args.join(' '), url, loss, target, block, pass };
  }

  function economics(input) {
    const old = fixed(input.old, 6);
    const next = fixed(input.next, 6);
    const failure = fixed(input.failure, 6);
    const volume = integer(input.volume);
    const loss = fixed(input.loss, 4);
    if (old === null || next === null || !volume || loss === null || loss > unit) {
      return { error: 'Enter nonnegative prices, a positive whole monthly volume and a drop in points.' };
    }
    if (!failure) return { error: 'A credible extra cost per failure above ₹0 is needed for break-even.' };
    const saving = old - next;
    const gross = saving * volume / unit;
    // Subtract in fixed point so a loss at break-even produces exactly zero.
    const net = BigInt(saving) * BigInt(unit) - BigInt(failure) * BigInt(loss);
    return {
      gross, net: Number(net) * volume / unit ** 2,
      points: saving > 0 ? saving * 100 / failure : null,
    };
  }

  function budget(input) {
    if (!input.budget.trim() && !input.price.trim()) return null;
    const plan = settings(input);
    if (plan.error) return plan;
    const price = fixed(input.price, 6);
    const available = fixed(input.budget, 6);
    if (!price || available === null) {
      return { error: 'Enter a nonnegative evaluation budget and a positive cost per task run. Use the same currency and up to six decimal places.' };
    }
    const runsAt = cap => plan.tasks * (2 * cap + 1);
    const costAt = cap => BigInt(runsAt(cap)) * BigInt(price);
    const largest = Math.max(...plan.caps);
    const affordable = Math.max(0, ...plan.caps.filter(cap => costAt(cap) <= BigInt(available)));
    return { runs: runsAt(largest), cost: Number(costAt(largest)) / unit, largest, affordable };
  }

  const amount = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 });
  const dollars = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
  function money(value) {
    const n = Math.abs(value);
    const rounded = (x, format) => x > 0 && x < .01 ? '<0.01' : format.format(x);
    return '₹' + rounded(n, amount) + ' / US$' + rounded(n / rate, dollars);
  }

  const get = id => document.getElementById('plan-' + id);
  let privateMode = false;
  let incomplete = false;
  let copyTimeout;
  const fields = ['tasks', 'differ', 'loss', 'target', 'caps', 'block', 'pass',
    'old', 'next', 'failure', 'volume', 'budget', 'price'];

  function interpretation(result) {
    if (!result.loss) return 'Check unchanged PASS against ' + result.target / 10000 + '%. The CLI’s detection target applies only to BLOCK.';
    if (result.loss <= result.block) return 'At or below the BLOCK limit, a BLOCK would be a wrong call under this rule.';
    if (result.loss < result.pass) return 'This drop is between the limits. Either PASS or BLOCK is allowed.';
    return 'At or above the PASS limit, a PASS would be a wrong call under this rule.';
  }

  function renderPlan(input) {
    const result = incomplete ? {error: 'Resolve missing and errored observations in Compare before planning a campaign.'}
      : handoff(input, privateMode);
    const tasks = integer(input.tasks);
    const offGrid = !privateMode && tasks && tasks <= 100000 && !grid.tasks.includes(tasks);
    get('offgrid').hidden = !offGrid;
    get('offgrid').textContent = offGrid ?
      'For ' + tasks + ' tasks, use the local command below. The preset calculator has no exact match.' : '';
    const sample = !privateMode && input.tasks === '89' && input.caps === gridCaps &&
      input.block === '2' && input.pass === '5' && input.loss === '3' && input.target === '80';
    get('try').hidden = !sample || input.differ !== '';
    get('forecast').hidden = !sample || input.differ !== '10';
    const link = get('calculator');
    if (result.url) link.href = result.url;
    else link.removeAttribute('href');
    link.hidden = !result.url;
    clearTimeout(copyTimeout);
    get('copy').textContent = 'Copy command';
    get('cli').hidden = !!result.error;
    get('command').textContent = result.command || '';
    if (result.error) {
      const custom = !grid.tasks.includes(integer(input.tasks));
      get('status').textContent = !incomplete && !input.differ.trim() && !settings(input).error
        ? (custom || privateMode ? 'Enter same-version disagreement to get the exact local command for ' +
          integer(input.tasks) + ' tasks.' : 'Enter same-version disagreement to generate your plan.')
        : result.error;
      return;
    }
    const note = [];
    if (privateMode) note.push('Private comparison. Run the command locally.');
    else if (!result.url) note.push('Outside the calculator grid. Use this exact CLI scenario.');
    else note.push('The calculator opens with these four inputs.');
    note.push(interpretation(result));
    get('status').textContent = note.join(' ');
  }

  function renderCosts(input) {
    const estimate = economics(input);
    const summary = get('savings');
    const caution = get('caution');
    if (estimate.error) {
      summary.textContent = estimate.error;
      caution.textContent = '';
    } else {
      const { gross, points, net } = estimate;
      const label = points === null ? 'No positive break-even loss' :
        points > 100 ? 'Break-even exceeds 100 points' :
        'Break-even at ' + (points < .0001 ? 'under 0.0001' : +points.toFixed(4)) + ' points';
      summary.textContent = label + '. With unchanged quality, ' +
        (gross > 0 ? 'save ' + money(gross) : gross < 0 ? 'lose ' + money(gross) : 'no savings') +
        ' per month. At a ' + Number(input.loss) + '-point drop, ' +
        (net > 0 ? 'save ' + money(net) : net < 0 ? 'lose ' + money(net) : 'break even') + ' per month.';
      const pass = fixed(input.pass, 4);
      caution.textContent = points === null ? 'The replacement has no unit-cost advantage at equal quality.' :
        pass !== null && pass < unit && pass / 10000 > points ?
          'The PASS limit allows losses that could erase the savings.' : '';
    }
    const check = budget(input);
    const spend = get('spend');
    if (!check || check.error) {
      spend.textContent = check?.error || '';
      return;
    }
    const { runs, cost, largest, affordable } = check;
    const limit = affordable === largest ? 'All listed caps fit the budget.' :
      affordable === 0 ? 'No listed cap fits the budget.' :
      'The largest listed cap within budget is ' + affordable + (affordable === 1 ? ' round.' : ' rounds.');
    spend.textContent = limit + ' At the ' + largest + '-round cap, ' +
      amount.format(runs) + ' task runs × your price = ' + money(cost) + '.';
  }

  function render() {
    const input = Object.fromEntries(fields.map(key => [key, get(key).value]));
    renderPlan(input);
    renderCosts(input);
  }

  // A view change never recomputes either plan or overwrites a verified CI cap.
  function scope(selected) {
    for (const name of ['all', 'workflow', 'selected']) {
      const active = name === selected;
      get(name).hidden = !active;
      get(name + '-button').setAttribute('aria-pressed', String(active));
    }
  }

  function setTasks(n, isPrivate, hasErrors = false) {
    privateMode = Boolean(isPrivate);
    incomplete = hasErrors;
    get('example').disabled = incomplete;
    scope('all');
    for (const key of fields) get(key).value = get(key).defaultValue;
    get('tasks').value = Number.isSafeInteger(n) && n > 0 ? String(n) : '';
    get('private').hidden = !privateMode;
    get('grid').hidden = privateMode;
    get('limits').open = false;
    get('economics').open = false;
    render();
  }

  async function copy() {
    const command = get('command').textContent;
    if (!command) return;
    let message;
    try {
      await navigator.clipboard.writeText(command);
      message = 'Copied';
    } catch {
      message = 'Select text to copy';
    }
    if (get('command').textContent !== command) return;
    clearTimeout(copyTimeout);
    get('copy').textContent = message;
    copyTimeout = setTimeout(() => { get('copy').textContent = 'Copy command'; }, 2500);
  }

  function init() {
    for (const name of ['all', 'workflow', 'selected']) {
      get(name + '-button').addEventListener('click', () => scope(name));
    }
    for (const key of fields) get(key).addEventListener('input', render);
    get('try').addEventListener('click', () => {
      get('differ').value = '10';
      render();
      get('differ').focus();
    });
    get('copy').addEventListener('click', copy);
    get('example').addEventListener('click', () => {
      const example = { tasks: '96', differ: '10', loss: '3', target: '80', block: '1', pass: '2', caps: '5,10,11' };
      for (const [key, value] of Object.entries(example)) get(key).value = value;
      get('limits').open = true;
      render();
      get('command').focus();
    });
    render();
  }

  return { init, setTasks, scope, handoff, budget, economics, interpretation, fraction, fixed, settings, integer };
})();
