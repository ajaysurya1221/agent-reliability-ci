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
  const unit = 1_000_000;

  function integer(input) {
    if (!/^[0-9]+$/.test(input.trim())) return null;
    const n = Number(input);
    return Number.isSafeInteger(n) && n > 0 ? n : null;
  }

  // Integer millionths of a currency unit, or millionths of one for percent inputs.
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

  // Every wrong field with two texts: `error` stands alone, `note` stands at the field.
  const failed = faults => ({ error: faults[0].error, faults });

  function settings(input) {
    const tasks = integer(input.tasks);
    const caps = input.caps.split(',').map(integer);
    const faults = [];
    const validTasks = tasks && tasks <= 100_000;
    if (!validTasks) {
      faults.push({ field: 'tasks', note: 'Use a whole number from 1 to 100,000.', error: 'Enter a whole task count from 1 to 100,000.' });
    }
    if (caps.length > 8 || caps.includes(null) || new Set(caps).size !== caps.length) {
      faults.push({ field: 'caps', note: 'Use up to eight whole numbers, such as 5,10,20.',
        error: 'Enter up to eight different numbers of rounds, separated by commas.' });
    } else if (validTasks && tasks * Math.max(...caps) > 100_000) {
      const most = Math.floor(100_000 / tasks);
      faults.push({ field: 'caps', note: `With ${tasks.toLocaleString('en-US')} ${tasks === 1 ? 'task' : 'tasks'}, use at most ${most.toLocaleString('en-US')} ${most === 1 ? 'round' : 'rounds'}.`,
        error: 'ARCI takes at most 100,000 pairs of runs. Use fewer tasks or fewer rounds.' });
    }
    return faults.length ? failed(faults) : { tasks, caps };
  }

  function handoff(input, privateMode) {
    const plan = settings(input);
    const faults = plan.faults || [];
    const add = (field, note, error) => faults.push({ field, note, error });
    const differ = fixed(input.differ, 4);
    const loss = fixed(input.loss, 4);
    const target = fixed(input.target, 4);
    const block = fixed(input.block, 4);
    const pass = fixed(input.pass, 4);
    if (differ === null || differ >= unit) {
      add('differ', 'Use 0 to under 100, with up to four decimals.', 'Enter same-version disagreement from 0% to under 100%, with up to four decimals.');
    }
    if (loss === null || loss >= unit) {
      add('loss', 'Use 0 to under 100, with up to four decimals.', 'Use a drop from 0 to under 100 points, with at most four decimals.');
    } else if (differ !== null && differ < unit && loss + differ > unit) {
      add('loss', 'Drop and disagreement together can be at most 100.', 'Drop plus disagreement cannot exceed 100.');
    }
    if (!target || target > unit) add('target', 'Use more than 0 and at most 100.', 'Use a target above 0% and at most 100%.');
    const limits = 'Use half-point steps. The limit for stop is at least 0 and below the limit for ship. The limit for ship is below 100.';
    if (block === null || block % 5000 || block >= unit) add('block', 'Use half-point steps from 0, such as 1.5.', limits);
    if (pass === null || pass % 5000 || !pass || pass >= unit) add('pass', 'Use half-point steps below 100, such as 4.5.', limits);
    else if (block !== null && block >= pass) add('pass', 'Use more than the limit for stop.', limits);
    if (faults.length) return failed(faults);

    const { tasks, caps } = plan;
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
    const faults = [];
    const wrong = 'Enter prices from 0, a whole number of tasks per month and a drop in points.';
    for (const [field, value] of [['old', old], ['next', next]]) {
      if (value === null) faults.push({ field, note: 'Use 0 or more, with up to six decimals.', error: wrong });
    }
    if (!volume) faults.push({ field: 'volume', note: 'Use a whole number from 1.', error: wrong });
    if (loss === null || loss > unit) faults.push({ field: 'loss', note: '', error: wrong });
    if (!failure) {
      faults.push({ field: 'failure', note: 'Use more than 0, with up to six decimals.',
        error: 'A credible extra cost per failure above $0 is needed for break-even.' });
    }
    if (faults.length) return failed(faults);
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
    const price = fixed(input.price, 6);
    const available = fixed(input.budget, 6);
    const faults = [];
    const wrong = 'Enter a budget of 0 or more and a cost per task run above 0. Use the same currency and up to six decimal places.';
    if (available === null) faults.push({ field: 'budget', note: 'Use 0 or more, with up to six decimals.', error: wrong });
    if (!price) faults.push({ field: 'price', note: 'Use more than 0, with up to six decimals.', error: wrong });
    if (plan.error) return { ...plan, faults: [...plan.faults, ...faults] };
    if (faults.length) return failed(faults);
    const runsAt = cap => plan.tasks * (2 * cap + 1);
    const costAt = cap => BigInt(runsAt(cap)) * BigInt(price);
    const largest = Math.max(...plan.caps);
    const affordable = Math.max(0, ...plan.caps.filter(cap => costAt(cap) <= BigInt(available)));
    return { runs: runsAt(largest), cost: Number(costAt(largest)) / unit, largest, affordable };
  }

  const plain = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
  const cents = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function money(value) {
    const n = Math.abs(value);
    // Whole amounts stay whole. All others show their cents.
    return '$' + (n > 0 && n < .01 ? '<0.01' : Number.isInteger(+n.toFixed(2)) ? plain.format(n) : cents.format(n));
  }

  const get = id => document.getElementById('plan-' + id);
  let privateMode = false;
  let incomplete = false;
  let copyTimeout;
  const fields = ['tasks', 'differ', 'loss', 'target', 'caps', 'block', 'pass',
    'old', 'next', 'failure', 'volume', 'budget', 'price'];

  function interpretation(result) {
    if (!result.loss) return 'With a drop of 0, compare how often it says ship with your ' + result.target / 10000 + '%. The target in the command counts only for stop.';
    if (result.loss <= result.block) return 'A drop at or below the limit for stop: here, stop would be a wrong answer.';
    if (result.loss < result.pass) return 'This drop lies between the two limits, so ship and stop are both allowed.';
    return 'A drop at or above the limit for ship: here, ship would be a wrong answer.';
  }
  const names = { tasks: 'the number of tasks', differ: 'the same-version disagreement', loss: 'the drop to test',
    target: 'the target probability', caps: 'the rounds', block: 'the limit for stop', pass: 'the limit for ship', budget: 'the budget', price: 'the cost per task run' };
  const points = n => n / 10000 + (n === 10000 ? ' point' : ' points');
  const mark = (keys, faults) => ArciFields.markAll(Object.fromEntries(keys.map(key => [key, get(key)])), faults);

  function renderPlan(input) {
    const result = incomplete ? { error: 'Some grades are missing. Complete them in Compare before you plan a test.' }
      : handoff(input, privateMode);
    mark(['tasks', 'differ', 'loss', 'target', 'caps', 'block', 'pass'], result.faults || []);
    if (!result.error) {
      get('stop-at').textContent = points(result.block);
      get('ship-at').textContent = points(result.pass);
    }
    const example = !privateMode && input.tasks === '89' && input.caps === gridCaps && input.differ === '10' &&
      input.block === '2' && input.pass === '5' && input.loss === '3' && input.target === '80';
    get('forecast').hidden = !example;
    const link = get('calculator');
    if (result.url) link.href = result.url;
    else link.removeAttribute('href');
    link.hidden = !result.url;
    clearTimeout(copyTimeout);
    get('copy').textContent = 'Copy command';
    get('run').hidden = !!result.error;
    get('command').textContent = result.command || '';
    const wrong = result.faults?.find(({ field }) => input[field].trim());
    const missing = result.faults?.map(({ field }) => names[field]);
    get('status').textContent = incomplete ? result.error : wrong ? wrong.error :
      missing ? 'Still needed: ' + missing.join(', ') + '. Then the command for this plan appears here.' :
      (example ? 'An example with 89 tasks and 10% disagreement. Change the numbers to yours. ' : '') + interpretation(result);
  }

  function renderCosts(input) {
    const estimate = economics(input);
    mark(['old', 'next', 'failure', 'volume'], estimate.faults || []);
    const summary = get('savings');
    const caution = get('caution');
    if (estimate.error) {
      summary.textContent = estimate.error;
      caution.textContent = '';
    } else {
      const { gross, points, net } = estimate;
      const label = points === null ? 'No positive break-even drop' :
        points > 100 ? 'Break-even exceeds 100 points' :
        'Break-even at ' + (points < .0001 ? 'under 0.0001' : +points.toFixed(4)) + ' points';
      summary.textContent = label + '. With unchanged quality, ' +
        (gross > 0 ? 'save ' + money(gross) : gross < 0 ? 'lose ' + money(gross) : 'no savings') +
        ' per month. At a ' + Number(input.loss) + '-point drop, ' +
        (net > 0 ? 'save ' + money(net) : net < 0 ? 'lose ' + money(net) : 'break even') + ' per month.';
      const pass = fixed(input.pass, 4);
      caution.textContent = points === null ? 'The replacement has no unit-cost advantage at equal quality.' :
        pass !== null && pass < unit && pass / 10000 > points ?
          'Your limit for ship allows losses that could erase the savings.' : '';
    }
    const check = budget(input);
    mark(['budget', 'price'], check?.faults || []);
    const spend = get('spend');
    if (!check || check.error) {
      spend.textContent = check?.error || '';
      return;
    }
    const { runs, cost, largest, affordable } = check;
    const limit = affordable === largest ? 'The budget covers every number of rounds you listed.' :
      affordable === 0 ? 'The budget covers none of the numbers of rounds you listed.' :
      'The budget covers up to ' + affordable + (affordable === 1 ? ' round.' : ' rounds.');
    spend.textContent = limit + ' With ' + largest + (largest === 1 ? ' round, ' : ' rounds, ') +
      plain.format(runs) + ' task runs × your price = ' + money(cost) + '.';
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
    // The example shows a finished plan at once. A rate for the reader's own tests must come from the reader.
    if (!privateMode) get('differ').value = '10';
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

  // Whoever comes with a selection or a workflow lands on its plan, below the choice of plans.
  function reveal(name) {
    scope(name);
    const title = get(name).querySelector('h2, h3');
    title.tabIndex = -1;
    title.focus({preventScroll: true});
    get(name + '-button').parentElement.scrollIntoView({block: 'start'});
  }

  return { init, setTasks, scope, reveal, handoff, budget, economics, interpretation, fraction, fixed, settings, integer, names };
})();
