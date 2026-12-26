const ArciSwitch = (() => {
  'use strict';
  const id = key => document.getElementById(key);
  const el = key => id('sw-' + key);
  const text = (key, value) => { el(key).textContent = value; };
  const node = (tag, content, cls) => {
    const item = document.createElement(tag);
    if (content !== undefined) item.textContent = content;
    if (cls) item.className = cls;
    return item;
  };
  const { number, money, threshold } = SwitchBrief;
  const pageSize = 12;
  let comparison, local, rows, assignment, totals, page, summary, planning, manual;
  const fromRuns = () => el('source').value === 'runs';
  const counts = () => el('source').value === 'counts';
  const groupName = i => rows[i].name.trim() || 'Group ' + (i + 1);
  const keys = ['tasks','differ','loss','target','caps','block','pass','budget','price'];
  const setOptions = (menu, current) => {
    menu.replaceChildren(...rows.map((_, i) => new Option((i + 1) + ' · ' + groupName(i), String(i))));
    menu.value = String(current);
  };

  function showAssignments() {
    const query = el('search').value.toLowerCase();
    const indices = [];
    comparison.tasks.forEach(({id}, i) => {
      if (id.toLowerCase().includes(query)) indices.push(i);
    });
    const start = page * pageSize;
    el('mapping').replaceChildren(...indices.slice(start, start + pageSize).map(i => {
      const { id, oldPass, newPass } = comparison.tasks[i];
      const label = node('label');
      const menu = node('select');
      setOptions(menu, assignment[i]);
      menu.onchange = () => {
        assignment[i] = Number(menu.value);
        recount();
        resetPlan();
        update();
      };
      label.append(node('bdi', id), node('span', oldPass + ' → ' + newPass + ' successes'), menu);
      return label;
    }));
    text('page', indices.length ? `${start+1}–${Math.min(start+pageSize, indices.length)} of ${indices.length}` : 'No matches');
    el('prev').disabled = !page;
    el('next').disabled = start + pageSize >= indices.length;
  }

  function recount() {
    if (!fromRuns()) return;
    totals = SwitchBrief.groups(comparison, assignment, rows.length);
    if (!totals) return;
    totals.forEach(({ trials, oldPass, newPass }, i) => {
      const row = el('rows').children[i];
      for (const [key, passes] of [['oldRate', oldPass], ['newRate', newPass]]) {
        row.querySelector('[data-field=' + key + ']').value = trials ? passes + '/' + trials : '—';
      }
      row.querySelector('small').textContent = `${trials / comparison.roundCount} tasks · ${trials} pairs`;
      const remove = row.querySelector('button');
      remove.disabled = trials > 0;
      remove.title = trials ? 'Move these tasks before removing the group.' : '';
    });
  }

  function editor(row, index) {
    const box = node('div', undefined, counts() ? 'sw-row sw-counts' : 'sw-row');
    if (fromRuns()) box.classList.add('sw-runs');
    const prices = node('details', undefined, 'sw-overrides');
    const caption = node('summary');
    const extra = node('div', undefined, 'sw-line');
    prices.append(caption, extra);
    const showOverrides = () => {
      caption.textContent = row.current || row.candidate
        ? 'Custom request prices · ' + (row.current || 'default') + ' → ' + (row.candidate || 'default')
        : 'Set different request prices for this group';
    };
    showOverrides();
    function field(key, title, parent = box) {
      const label = node('label', title);
      const input = node('input');
      input.dataset.field = key;
      input.autocomplete = 'off';
      input.setAttribute('aria-label', 'Group ' + (index + 1) + ' · ' + title);
      if (key === 'critical') {
        input.type = 'checkbox';
        input.checked = row.critical;
        label.className = 'sw-check';
        label.prepend(input);
      } else {
        input.maxLength = key === 'name' ? 48 : 26;
        if (key !== 'name') input.inputMode = ['volume','trials','oldPass','newPass'].includes(key) ? 'numeric' : 'decimal';
        input.readOnly = fromRuns() && key.endsWith('Rate');
        input.value = row[key] ?? '';
        if (parent === extra) input.placeholder = 'Use default';
        label.append(input);
      }
      input.oninput = () => {
        if (input.readOnly) return;
        row[key] = key === 'critical' ? input.checked : input.value;
        if (parent === extra) showOverrides();
        if (key === 'name') {
          setOptions(el('group'), el('group').selectedIndex);
          if (fromRuns()) showAssignments();
        }
        update();
      };
      parent.append(label);
    }
    field('name', 'Group ' + (index + 1));
    field('volume', 'Requests / month');
    field('failure', 'Cost per failure');
    if (counts()) {
      field('trials', 'Trials each');
      field('oldPass', 'Current passes');
      field('newPass', 'New passes');
    } else {
      field('oldRate', fromRuns() ? 'Current passes' : 'Current pass %');
      field('newRate', fromRuns() ? 'New passes' : 'New pass %');
    }
    field('critical', 'Must succeed');
    field('current', 'Current per request', extra);
    field('candidate', 'Replacement per request', extra);
    const remove = node('button', '×');
    remove.setAttribute('aria-label', 'Remove group ' + (index + 1));
    remove.hidden = rows.length === 1;
    remove.onclick = () => {
      if (fromRuns() && assignment.includes(index)) return;
      assignment = assignment.map(i => i > index ? i - 1 : i);
      rows.splice(index, 1);
      rebuild();
      el('add').focus();
    };
    const detail = node('div', undefined, 'sw-effect');
    detail.append(node('small'), node('strong'), node('span'));
    box.append(remove, prices, detail);
    return box;
  }

  function rebuild() {
    el('rows').replaceChildren(...rows.map(editor));
    setOptions(el('group'), 0);
    el('add').disabled = rows.length >= (fromRuns() ? Math.min(comparison.taskCount, 20) : 20);
    if (fromRuns() && !comparison.errors) {
      recount();
      showAssignments();
    } else el('mapping').replaceChildren();
    resetPlan();
    update();
  }

  function resetPlan() {
    const index = el('group').selectedIndex;
    const initial = { target: '80', caps: '3,5,10,20,30', loss: '0',
      tasks: totals ? String(totals[index].trials / comparison.roundCount) : '' };
    for (const key of keys) el(key).value = initial[key] ?? '';
    el('tasks').readOnly = !!totals;
    verified = null;
  }
  let verified = null; // the cap that the reader checked, and the test that it was checked for
  const test = plan => plan.command + " " + plan.target;

  function showPolicy() {
    text('step', '');
    if (!planning || planning.plan.error) return;
    const {plan, caps} = planning;
    planning.step = SwitchPlans.policy(plan, caps, Number(el('cap').value));
    if (planning.step) el('step').append(node('p', SwitchPlans.instructions), ArciShare.command(planning.step));
    verified = {test: test(plan), cap: el('cap').value};
  }

  function planTest() {
    text('plan', '');
    text('threshold', '');
    el('ci').hidden = true;
    el('cap').replaceChildren(new Option('Choose after planning', ''));
    text('step', '');
    el('suggest').onclick = null;
    planning = null;
    if (!summary || summary.error) return;
    const index = el('group').selectedIndex;
    const row = summary.rows[index];
    const suggestion = SwitchPlans.suggest(row.breakEven, row.gridLimit);
    const fields = Object.fromEntries(keys.map(key => [key, el(key).value]));
    const advice = suggestion.error || `Suggested BLOCK ${suggestion.block} and PASS ${suggestion.pass} points. PASS rounds down to the half-point grid. BLOCK starts at half that limit, rounded down. Choose stricter limits if needed.`;
    text('threshold', 'Group ' + (index + 1) + ' alone, including its share of fixed costs. ' + threshold(row) + ' ' + advice);
    el('suggest').hidden = !!suggestion.error;
    el('suggest').onclick = () => {
      if (suggestion.error) return;
      el('block').value = suggestion.block;
      el('pass').value = suggestion.pass;
      planTest();
    };
    const plan = SwitchPlans.plan(fields, row.gridLimit);
    const caps = fields.caps.split(',').map(Number);
    if (!plan.error || fields.differ.trim() || fields.budget.trim() || fields.price.trim()) {
      planning = { index, plan, caps, price: Number(fields.price), budget: Number(fields.budget) };
    }
    el('plan').append(node('p', SwitchBrief.testCost(plan, el('unit').value)));
    if (!plan.error) {
      el('plan').append(node('p', SwitchPlans.guidance(plan)),
        node('p', 'Run this local simulation to check feasibility and power. A cap that fits your budget can still be refused. This command makes no model calls.'),
        ArciShare.command(plan.command));
      el('ci').hidden = false;
      for (const cap of caps) {
        const option = new Option(String(cap), String(cap));
        option.disabled = cap > (plan.affordable ?? plan.largest);
        el('cap').append(option);
      }
    }
    el('plan').classList.toggle('sw-warn', Boolean(planning && plan.error) || plan.affordable === 0);
    // A decision date or a price does not change the test, so the cap that was checked for it stays.
    if (planning && verified?.test === test(plan) &&
        [...el('cap').options].some(option => option.value === verified.cap && !option.disabled)) {
      el('cap').value = verified.cap;
      showPolicy();
    }
  }

  function update() {
    el('inspect').hidden = true;
    el('inspect').onclick = null;
    const incomplete = fromRuns() && comparison?.errors;
    let error = '';
    if (!comparison) error = 'A verdict alone cannot price a workflow. Open two complete runs in Compare to plan a group test.';
    else if (incomplete) error = `${incomplete} of ${comparison.pairs} pairs are incomplete. Resolve missing or errored observations before projecting costs.`;
    else if (fromRuns() && !totals) error = 'The assignment is incomplete. Reset inputs before continuing.';
    else if (totals?.some(t => !t.trials)) error = 'Assign at least one task to every group or remove empty groups.';
    else if (!el('deadline').validity.valid) error = 'Enter a complete decision date or leave it blank.';
    summary = error ? { error } : SwitchMath.compute({
      current: el('current').value, candidate: el('candidate').value,
      overhead: el('overhead').value, setup: el('setup').value, months: el('months').value,
      groups: rows.map(({volume, failure, critical, current, candidate, trials, oldPass, newPass, oldRate, newRate}, i) => {
        const scores = totals ? totals[i] : counts() ? { trials, oldPass, newPass } : { oldRate, newRate };
        return { volume, failure, critical, current, candidate, ...scores };
      }),
    });
    const invalid = !!summary.error;
    text('error', summary.error || '');
    el('error').hidden = !invalid;
    el('editor').hidden = !!incomplete;
    el('result').hidden = el('analysis').hidden = invalid;
    el('assign').hidden = !fromRuns() || !!incomplete;
    // A new data source or invalid edit must not leave a usable stale group plan.
    el('planning').hidden = invalid;
    el('unavailable').hidden = !invalid;
    text('unavailable', summary.error || '');
    text('plan-source', invalid ? '' : el('origin').textContent);
    for (const key of ['budget-unit', 'price-unit']) text(key, '(' + el('unit').value + ')');
    id('switchPrint').replaceChildren();
    id('briefPreview').replaceChildren();
    for (const detail of el('rows').querySelectorAll('.sw-effect')) {
      detail.querySelector('strong').textContent = '';
      detail.querySelector('span').textContent = '';
    }
    if (!id('switch').hidden) enableBrief();
    planTest();
    if (invalid) {
      for (const key of ['net','title','advice','driver','pivot','weight','range','gross','impact','balance','fixed','transition','sensitivity']) text(key, '');
      return;
    }
    const s = summary;
    const cash = n => money(el('unit').value, n);
    const [title, advice] = SwitchBrief.decision(s);
    text('title', title);
    text('advice', advice);
    const veto = s.rows.findIndex(row => row.critical && !row.newPerfect);
    if (veto >= 0 && fromRuns()) {
      const task = comparison.tasks.find((task, index) =>
        assignment[index] === veto && task.newPass < comparison.roundCount);
      if (task) {
        const rounds = comparison.roundCount;
        text('advice', groupName(veto) + ' is required. The replacement passed ' + task.newPass +
          '/' + rounds + ' attempts on ' + task.id + ', compared with ' + task.oldPass + '/' + rounds +
          ' for the baseline.' + (s.rows[veto].oldPerfect ? '' : ' Neither model passed every attempt.'));
        el('inspect').hidden = false;
        el('inspect').onclick = () => id('sw-inspect').dispatchEvent(new CustomEvent('inspect-task', {detail:task}));
      }
    }
    const pivot = SwitchBrief.tippingPoint(s, el('unit').value);
    const driver = s.rows.reduce((best, r, i) => Math.abs(r.impact) > Math.abs(s.rows[best].impact) ? i : best, 0);
    const change = s.rows[driver].impact;
    text('driver', change ? groupName(driver) + (change > 0 ? ' adds ' : ' avoids ') +
      cash(Math.abs(change)) + ' in failure costs per month.' : '');
    text('pivot', pivot ? groupName(pivot.index) + ' ' + pivot.detail :
      'Changing one failure cost alone cannot cross break-even at a positive price.');
    el('sensitivity').replaceChildren(...SwitchBrief.sensitivity(s, el('unit').value).map(line => node('p', line)));
    text('net', s.zero ? 'No replacement successes' : !s.net ? 'Break-even' :
      cash(Math.abs(s.net)) + (s.net < 0 ? ' more / month' : ' saved / month'));
    el('result').classList.toggle('sw-hold', s.critical || !!s.zeroGroups.length || s.net <= 0);
    text('gross', cash(s.gross));
    text('impact', cash(s.impact));
    text('fixed', cash(s.overhead));
    text('transition', cash(s.monthlySetup));
    text('balance', cash(s.net));
    text('weight', `Weighted success ${SwitchBrief.rates(s)} across ${number(s.volume)} monthly requests. ` +
      (fromRuns() ? 'This projection weights workflows by monthly traffic. Compare weights each task equally.' : 'Scenario only.'));
    text('range', `Monthly savings could range from ${cash(s.lowNet)} to ${cash(s.highNet)}. Total monthly cost at your inputs goes from ${cash(s.oldTotal)} to ${cash(s.newTotal)}.`);
    s.rows.forEach((r, i) => {
      const detail = el('rows').children[i].querySelector('.sw-effect');
      detail.querySelector('strong').textContent = cash(r.net) + ' net';
      detail.querySelector('strong').classList.toggle('sw-warn', r.net < 0);
      const info = detail.querySelector('span');
      const tight = r.breakEven > 0 && r.gridLimit < .5;
      info.textContent = SwitchBrief.rates(r) + ' · ' + number(Math.abs(r.extra)) +
        (r.extra < 0 ? ' fewer' : ' extra') + ' failures per month. ' + threshold(r) +
        (tight ? ' This is below the interval rule’s 0.5-point minimum.' : '') + ' ' + SwitchBrief.quality(r);
      info.classList.toggle('sw-warn', r.zero || (r.critical && !r.newPerfect));
    });
  }

  function describeSource() {
    manual = counts() || el('source').value === 'blank';
    text('origin', fromRuns() ? `${local ? 'Private runs' : 'Support A → Support B · fictional costs and traffic'} · ${comparison.taskCount} tasks × ${comparison.roundCount} rounds` :
      counts() ? 'Manual counts · local only' : manual ? 'Manual rates · local only' : 'Illustrative assumptions · editable');
    id('priceDemo').textContent = fromRuns() ? 'Estimate switch costs →' : 'Resume separate worksheet →';
    text('help', fromRuns() ? 'Success counts come from all supplied pairs. Enter the expected monthly volume for each group.' :
      counts() ? 'Use the same complete, graded cases for both systems. Enter trials per system and each success count. Include every failed case.' :
      'Enter success percentages for each group. Choose “Enter success counts” to test how much one grade matters.');
  }

  function load(prefill) {
    const source = el('source').value;
    const terminal = fromRuns() && !local;
    const scenario = SwitchBrief.scenario(terminal ? 'terminal' : source);
    rows = scenario.rows;
    rows[0].volume = prefill?.volume ?? rows[0].volume;
    rows[0].failure = prefill?.failure ?? rows[0].failure;
    for (const key of ['unit','current','candidate']) el(key).value = prefill?.[key] ?? scenario[key];
    for (const key of ['setup','overhead','months','deadline']) el(key).value = prefill?.[key] ??
      (key === 'months' ? '12' : key === 'deadline' ? '' : '0');
    page = 0;
    el('search').value = '';
    el('assign').open = el('costs').open = false;
    totals = null;
    assignment = fromRuns() ? comparison.tasks.map(task =>
      terminal && task.id === 'account-restore' ? 1 : 0) : [];
    describeSource();
    rebuild();
  }

  function start(input) {
    el('source').value = 'blank';
    load(input);
    el('rows').querySelector('[data-field=oldRate]').focus();
  }

  function reset(data, privateMode) {
    comparison = data;
    local = privateMode;
    const runs = el('source').querySelector('[value=runs]');
    runs.textContent = local ? 'My saved runs' : 'Synthetic support example';
    runs.disabled = !data;
    const support = document.body.dataset.start === 'switch' && location.hash !== '#switch-example';
    el('source').value = !data ? 'blank' : support && !local ? 'support' : 'runs';
    id('enquiry').open = true;
    id('reviewExample').open = false;
    for (const field of id('enquiry').querySelectorAll('select')) field.selectedIndex = 0;
    draft();
    load();
  }

  function enableBrief() {
    id('shareLabel').textContent = 'Brief';
    id('shareLabel').closest('button').disabled = !!summary.error;
  }

  function briefContent() {
    if (summary.error) return null;
    return SwitchBrief.report(summary, el('unit').value, el('origin').textContent, planning, el('deadline').value);
  }

  function present(target, sections) {
    target.replaceChildren();
    for (const [heading, ...lines] of sections) {
      target.append(node('h3', heading), ...lines.map(line =>
        node(line.startsWith('arci plan ') || line.startsWith('- name:') ? 'code' : 'p', line)));
    }
  }

  function preview() {
    const sections = briefContent();
    if (!sections) return;
    present(id('briefPreview'), sections);
    id('brief').showModal();
    id('brief').scrollTop = 0;
  }

  function openTerminal() {
    if (local) return;
    el('source').value = 'runs';
    load();
  }

  function draft() {
    const request = [
      'ARCI Switch — free model migration review request', '',
      'I would like a written second opinion on one model switch.',
      'Decision · ' + id('requestKind').value, 'Evidence · ' + id('requestData').value,
      'Decision window · ' + id('requestWindow').value, 'Time zone · ' + id('requestZone').value,
      'Please confirm whether I qualify, when a review could start and what to redact.',
    ].join('\n');
    const box = ArciShare.command(request);
    box.querySelector('button').setAttribute('aria-label', 'Copy private enquiry');
    id('draft').replaceChildren(box);
  }

  el('source').onchange = () => {
    // Keep worksheet assumptions when moving between rate and count entry.
    // Never turn rounded rates into invented sample counts.
    if (manual && (counts() || el('source').value === 'blank')) {
      describeSource();
      rebuild();
    } else load();
  };
  el('reset').onclick = () => load();
  el('add').onclick = () => {
    rows.push(SwitchBrief.row('Group ' + (rows.length + 1)));
    if (fromRuns()) el('assign').open = true;
    rebuild();
    el('rows').lastElementChild.querySelector('input').focus();
  };
  el('search').oninput = () => { page = 0; showAssignments(); };
  el('prev').onclick = () => { page--; showAssignments(); };
  el('next').onclick = () => { page++; showAssignments(); };
  el('group').onchange = () => { resetPlan(); planTest(); };
  for (const key of keys) el(key).oninput = planTest;
  el('cap').onchange = showPolicy;
  el('unit').onchange = update;
  for (const key of ['current','candidate','overhead','setup','months','deadline']) el(key).oninput = update;
  el('see').onclick = () => {
    el('title').tabIndex = -1;
    el('title').focus({preventScroll:true});
    el('result').scrollIntoView({block:'start'});
  };
  el('export').onclick = preview;
  id('enquiry').onchange = draft;
  id('saveBrief').onclick = () => {
    const report = SwitchBrief.markdown(briefContent());
    ArciShare.download(new Blob([report], { type: 'text/markdown;charset=utf-8' }), 'md', 'arci-switch');
  };
  id('printBrief').onclick = () => { id('brief').close(); window.print(); };
  window.addEventListener('beforeprint', () => {
    if (!id('switch').hidden) present(id('switchPrint'), briefContent() || [['Incomplete scenario', 'Check inputs before exporting.']]);
  });
  // A required workflow is meaningful before prices have been entered. Never
  // transfer requirements from a manual scenario to the active comparison.
  function requiredTasks(active) {
    const ids = new Set();
    if (active && active === comparison && fromRuns()) {
      comparison.tasks.forEach((task, i) => {
        if (rows[assignment[i]]?.critical) ids.add(task.id);
      });
    }
    return ids;
  }
  return { reset, enableBrief, preview, openTerminal, start, requiredTasks };
})();
