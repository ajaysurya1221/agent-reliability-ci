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
  let comparison, local, rows, assignment, totals, page, summary, planning;
  const fromRuns = () => el('source').value === 'runs';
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
        row.querySelector('[data-field=' + key + ']').value = trials ? number(100 * passes / trials) : '—';
      }
      row.querySelector('small').textContent = `${trials / comparison.roundCount} tasks · ${trials} pairs`;
      const remove = row.querySelector('button');
      remove.disabled = trials > 0;
      remove.title = trials ? 'Move these tasks before removing the group.' : '';
    });
  }

  function editor(row, index) {
    const box = node('div', undefined, 'sw-row');
    function field(key, title) {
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
        if (key !== 'name') input.inputMode = key === 'volume' ? 'numeric' : 'decimal';
        input.readOnly = fromRuns() && key.endsWith('Rate');
        input.value = row[key];
        label.append(input);
      }
      input.oninput = () => {
        if (input.readOnly) return;
        row[key] = key === 'critical' ? input.checked : input.value;
        if (key === 'name') {
          setOptions(el('group'), el('group').selectedIndex);
          if (fromRuns()) showAssignments();
        }
        update();
      };
      box.append(label);
    }
    field('name', 'Group ' + (index + 1));
    field('volume', 'Requests / month');
    field('failure', 'Cost per failure');
    field('oldRate', 'Current pass %');
    field('newRate', 'New pass %');
    field('critical', 'Must succeed');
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
    box.append(remove, detail);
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
  }

  function showPolicy() {
    text('step', '');
    if (!planning || planning.plan.error) return;
    const {plan, caps} = planning;
    planning.step = SwitchPlans.policy(plan, caps, Number(el('cap').value));
    if (planning.step) el('step').append(node('p', SwitchPlans.instructions), ArciShare.command(planning.step));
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
    const suggestion = SwitchPlans.suggest(row.breakEven);
    const fields = Object.fromEntries(keys.map(key => [key, el(key).value]));
    const advice = suggestion.error || `Suggested BLOCK ${suggestion.block} and PASS ${suggestion.pass} points. PASS rounds down to the half-point grid. BLOCK starts at half that limit, rounded down. Choose stricter limits if needed.`;
    text('threshold', threshold(row) + ' ' + advice);
    el('suggest').hidden = !!suggestion.error;
    el('suggest').onclick = () => {
      if (suggestion.error) return;
      el('block').value = suggestion.block;
      el('pass').value = suggestion.pass;
      planTest();
    };
    const plan = SwitchPlans.plan(fields);
    if (!plan.error && Number(fields.pass) > row.breakEven) {
      plan.error = 'PASS would allow more loss than this group can afford. Tighten the margin or choose a different quality test.';
    }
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
    el('plan').classList.toggle('sw-warn', !!plan.error || plan.affordable === 0);
  }

  function update() {
    const incomplete = fromRuns() && comparison.errors;
    let error = '';
    if (incomplete) error = `${incomplete} of ${comparison.pairs} pairs are incomplete. Resolve missing or errored observations before projecting costs.`;
    else if (fromRuns() && !totals) error = 'The assignment is incomplete. Reset inputs before continuing.';
    else if (totals?.some(t => !t.trials)) error = 'Assign at least one task to every group or remove empty groups.';
    summary = error ? { error } : SwitchMath.compute({
      current: el('current').value, candidate: el('candidate').value,
      groups: totals ? rows.map(({volume, failure, critical}, i) => ({ volume, failure, critical, ...totals[i] })) : rows,
    });
    const invalid = !!summary.error;
    text('error', summary.error || '');
    el('error').hidden = !invalid;
    el('editor').hidden = !!incomplete;
    el('result').hidden = el('analysis').hidden = invalid;
    el('assign').hidden = !fromRuns() || !!incomplete;
    id('switchPrint').replaceChildren();
    id('briefPreview').replaceChildren();
    for (const detail of el('rows').querySelectorAll('.sw-effect')) {
      detail.querySelector('strong').textContent = '';
      detail.querySelector('span').textContent = '';
    }
    if (!id('switch').hidden) enableBrief();
    planTest();
    if (invalid) {
      for (const key of ['net','title','advice','driver','pivot','weight','range','gross','impact','balance']) text(key, '');
      return;
    }
    const s = summary;
    const cash = n => money(el('unit').value, n);
    const [title, advice] = SwitchBrief.decision(s);
    text('title', title);
    text('advice', advice);
    const pivot = SwitchBrief.tippingPoint(s, el('unit').value);
    text('driver', pivot ?
      groupName(pivot.index) + ' adds ' + cash(s.rows[pivot.index].impact) + ' in failure costs per month.' : '');
    text('pivot', pivot ? groupName(pivot.index) + ' ' + pivot.detail : '');
    text('net', cash(Math.abs(s.net)) + (s.net < 0 ? ' more / month' : ' saved / month'));
    el('result').classList.toggle('sw-hold', s.critical || s.net <= 0);
    text('gross', cash(s.gross));
    text('impact', cash(s.impact));
    text('balance', cash(s.net));
    text('weight', `Weighted success ${number(s.oldRate)}% → ${number(s.newRate)}% across ${number(s.volume)} monthly requests. Scenario only.`);
    text('range', `Monthly savings could range from ${cash(s.lowNet)} to ${cash(s.highNet)}. Total monthly cost at your inputs goes from ${cash(s.oldTotal)} to ${cash(s.newTotal)}.`);
    s.rows.forEach((r, i) => {
      const detail = el('rows').children[i].querySelector('.sw-effect');
      detail.querySelector('strong').textContent = cash(r.net) + ' net';
      detail.querySelector('strong').classList.toggle('sw-warn', r.net < 0);
      detail.querySelector('span').textContent = number(Math.abs(r.extra)) +
        (r.extra < 0 ? ' fewer' : ' extra') + ' failures per month. ' + threshold(r);
    });
  }

  function load() {
    const source = el('source').value;
    const terminal = fromRuns() && !local;
    const scenario = SwitchBrief.scenario(terminal ? 'terminal' : source);
    rows = scenario.rows;
    for (const key of ['unit','current','candidate']) el(key).value = scenario[key];
    page = 0;
    el('search').value = '';
    el('planning').open = el('assign').open = false;
    totals = null;
    assignment = fromRuns() ? comparison.tasks.map(task =>
      terminal && task.id === 'install-windows-3.11' ? 1 : 0) : [];
    text('origin', fromRuns() ? `${local ? 'Private runs' : 'Terminal-Bench · fictional costs and traffic'} · ${comparison.taskCount} tasks × ${comparison.roundCount} rounds · all supplied trials` :
      source === 'blank' ? 'Manual scenario · local only' : 'Illustrative assumptions · editable');
    rebuild();
  }

  function reset(data, privateMode) {
    comparison = data;
    local = privateMode;
    el('source').querySelector('[value=runs]').textContent = local ? 'My saved runs' : 'Terminal-Bench comparison';
    el('source').value = local && data ? 'runs' : 'support';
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
    return SwitchBrief.report(summary, el('unit').value, el('origin').textContent, planning);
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
  }

  function openTerminal() {
    if (local) return;
    el('source').value = 'runs';
    load();
  }

  function draft() {
    const request = [
      'ARCI Switch — written review request', '',
      'I would like a written review for one agent and one suite.',
      'Change · ' + id('requestKind').value, 'Evidence · ' + id('requestData').value,
      'Quote currency · ' + id('requestMoney').value,
      'Please confirm availability, what to redact and how to pay privately. No call needed.',
    ].join('\n');
    const box = ArciShare.command(request);
    box.querySelector('button').setAttribute('aria-label', 'Copy private enquiry');
    id('draft').replaceChildren(box);
  }

  el('source').onchange = el('reset').onclick = load;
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
  el('unit').onchange = el('current').oninput = el('candidate').oninput = update;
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
  return { reset, enableBrief, preview, openTerminal };
})();
