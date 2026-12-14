const SwitchMath = (() => {
  'use strict';

  // Keep decimal inputs exact through subtraction and aggregation. In particular,
  // a break-even scenario must not acquire a sign from floating-point rounding.
  const pricePlaces = 8;
  const ratePlaces = 20;
  const priceUnit = 10n ** BigInt(pricePlaces);
  const full = 100n * 10n ** BigInt(ratePlaces); // 100 percentage points
  const maxPrice = 1_000_000n * priceUnit;

  function fixed(input, places, max) {
    let text;
    if (typeof input === 'string') {
      text = input.trim();
    } else if (Number.isFinite(input) && input >= 0) {
      text = String(input);
      // JS prints small numeric values (e.g. 0.00000001) in scientific notation.
      if (text.includes('e-')) {
        text = input.toFixed(places);
        if (Number(text) !== input) return null;
      }
    } else {
      return null;
    }
    if (text.length > 64 || !/^(?:[0-9]+|[0-9]*\.[0-9]+)$/.test(text)) return null;
    const [whole, fraction = ''] = text.split('.');
    if (fraction.length > places) return null;
    const value = BigInt(whole + fraction.padEnd(places, '0'));
    return value <= max ? value : null;
  }

  // Round only at the presentation boundary. Keep at least 18 significant
  // digits before converting, even when the numerator is just one.
  function ratio(value, unit) {
    const places = unit.toString().length + 18;
    return Number((value * 10n ** BigInt(places) / unit) + 'e-' + places);
  }

  // No quality or mix data here. Solve the uniform-penalty inequality only,
  // distinguishing exact break-even from the first integer loss.
  function quick(input) {
    const volume = fixed(input?.volume, 0, 1_000_000_000n);
    const current = fixed(input?.current, pricePlaces, maxPrice);
    const candidate = fixed(input?.candidate, pricePlaces, maxPrice);
    const penalty = fixed(input?.failure, pricePlaces, maxPrice);
    if (!volume) return { error: 'Enter 1 to 1,000,000,000 whole requests per month.' };
    if (current === null || candidate === null || !penalty) {
      return { error: 'Enter nonnegative prices and a positive failure cost, up to 1,000,000 each with up to eight decimal places.' };
    }
    const discount = volume * (current - candidate);
    const first = discount < 0n ? 0n : discount / penalty + 1n;
    return {
      discount: ratio(discount, priceUnit), loss: ratio((current - candidate) * 100n, penalty),
      positive: discount > 0n, first: first <= volume ? Number(first) : null,
      tie: discount >= 0n && discount <= volume * penalty && discount % penalty === 0n
        ? Number(discount / penalty) : null,
    };
  }

  // Preserve the endpoints even when converting a non-perfect rate to a
  // Number would yield 100. Decisions always use the original fractions.
  function rates(before, after, unit) {
    return {
      oldRate: ratio(100n * before, unit), newRate: ratio(100n * after, unit),
      oldPerfect: before === unit, newPerfect: after === unit, zero: after === 0n,
      direction: after > before ? 1 : after < before ? -1 : 0,
    };
  }

  // Hold the task set and all costs fixed. A better baseline reduces the
  // switch's benefit. Only consider changes supported by observed counts.
  // Strict > preserves ties by group order, then by baseline before candidate.
  function gradeEdits(inputs, unit, net, amount) {
    const edits = [];
    for (const direction of net === 0n ? [-1n, 1n] : [net > 0n ? -1n : 1n]) {
      let largest = 0n, best;
      for (const [index, row] of inputs.entries()) {
        if (!row.counted) continue;
        const impact = row.requests * row.penalty * (unit / row.trials);
        if (impact <= largest) continue;
        for (const arm of ['old', 'new']) {
          const before = arm === 'old' ? row.before : row.after;
          const after = before + (arm === 'old' ? -direction : direction);
          if (after < 0n || after > row.trials) continue;
          const delta = direction * impact;
          const updated = net + delta;
          const proposed = (g, i) => i === index && arm === 'new' ? after : g.after;
          best = {
            index, arm, before: Number(before), after: Number(after), trials: Number(row.trials),
            delta: amount(delta), net: amount(updated), reversal: net * updated < 0n,
            critical: inputs.some((g, i) => g.critical && proposed(g, i) < g.trials),
            zeroGroup: inputs.some((g, i) => proposed(g, i) === 0n),
          };
          largest = impact;
          break;
        }
      }
      if (best) edits.push(best);
    }
    return edits;
  }

  function compute(input) {
    const current = fixed(input?.current, pricePlaces, maxPrice);
    const candidate = fixed(input?.candidate, pricePlaces, maxPrice);
    if (current === null || candidate === null) {
      return { error: 'Enter both request prices from 0 to 1,000,000 with up to eight decimal places.' };
    }
    const groups = input.groups;
    if (!Array.isArray(groups) || groups.length < 1 || groups.length > 20) {
      return { error: 'Use between 1 and 20 groups.' };
    }
    const blank = x => x === undefined || x === '';
    const fee = x => blank(x) ? 0n : fixed(x, pricePlaces, priceUnit * 1_000_000_000n);
    const overhead = fee(input.overhead);
    const setup = fee(input.setup);
    if (overhead === null || setup === null) {
      return { error: 'Overhead and setup costs must be 0 to 1,000,000,000 with up to eight decimal places.' };
    }
    const months = !setup && blank(input.months) ? 12n : fixed(input.months, 0, 1200n);
    if (!months) return { error: 'Choose a whole horizon from 1 to 1,200 months to spread setup costs.' };

    // One common denominator for all success fractions. Retain original
    // counts for imported results (1/3 and 2/3 must sum to exactly one).
    const inputs = [];
    let unit = full;
    for (const [index, group] of groups.entries()) {
      const label = 'Group ' + (index + 1);
      const requests = fixed(group?.volume, 0, 1_000_000_000n);
      const penalty = fixed(group?.failure, pricePlaces, maxPrice);
      if (!requests) {
        return { error: label + ' needs a whole monthly volume from 1 to 1,000,000,000.' };
      }
      if (!penalty) {
        return { error: label + ' needs a cost per failure above 0 and up to 1,000,000 with up to eight decimal places.' };
      }
      if (typeof group.critical !== 'boolean') {
        return { error: label + ' needs a true or false critical flag.' };
      }
      const counted = ['oldPass', 'newPass', 'trials'].some(key => Object.hasOwn(group, key));
      if (counted && (Object.hasOwn(group, 'oldRate') || Object.hasOwn(group, 'newRate'))) {
        return { error: label + ' needs either trial counts or success rates. Use only one format.' };
      }
      const trials = counted ? fixed(group.trials, 0, 100_000n) : full;
      if (!trials) return { error: label + ' needs a whole trial count from 1 to 100,000.' };
      const before = counted ? fixed(group.oldPass, 0, trials) : fixed(group.oldRate, ratePlaces, full);
      const after = counted ? fixed(group.newPass, 0, trials) : fixed(group.newRate, ratePlaces, full);
      if (before === null || after === null) {
        return { error: label + (counted
          ? ' needs two whole success counts from zero to the trial count.'
          : ' needs two success rates from 0% to 100% with up to 20 decimal places.') };
      }
      const oldPrice = blank(group.current) ? current : fixed(group.current, pricePlaces, maxPrice);
      const newPrice = blank(group.candidate) ? candidate : fixed(group.candidate, pricePlaces, maxPrice);
      if (oldPrice === null || newPrice === null) {
        return { error: label + ' needs valid request prices, or leave blank for the defaults.' };
      }
      if (counted) unit *= trials;
      inputs.push({ requests, penalty, before, after, counted, trials, oldPrice, newPrice, critical: group.critical });
    }

    const volume = inputs.reduce((sum, g) => sum + g.requests, 0n);
    // Spread the recurring and one-time fees across requests. The extra
    // denominator keeps even a fractional fee per request exact.
    unit *= months * volume;
    const shared = overhead * unit + setup * (unit / months);
    const rows = [];
    const amount = value => ratio(value, unit * priceUnit);
    let oldSuccesses = 0n, newSuccesses = 0n;
    let oldTotal = 0n, newTotal = shared, exposure = 0n, gross = 0n;
    let critical = false;
    for (const group of inputs) {
      const { requests, penalty, trials, counted, oldPrice, newPrice } = group;
      const before = group.before * (unit / trials);
      const after = group.after * (unit / trials);
      const extra = requests * (before - after);
      const impact = penalty * extra;
      const saving = (oldPrice - newPrice) * unit - shared / volume;
      const ceiling = penalty * unit;
      const scaled = saving * 200n;
      const halfSteps = scaled / ceiling - (scaled % ceiling < 0n ? 1n : 0n);
      rows.push({
        volume: Number(requests), failure: ratio(penalty, priceUnit),
        current: ratio(oldPrice, priceUnit), candidate: ratio(newPrice, priceUnit),
        ...rates(before, after, unit), critical: group.critical,
        oldPass: counted ? Number(group.before) : null, newPass: counted ? Number(group.after) : null,
        trials: counted ? Number(trials) : null,
        extra: ratio(extra, unit), impact: amount(impact),
        net: amount(requests * saving - impact),
        breakEven: ratio(saving * 100n, ceiling), gridLimit: Number(halfSteps) / 2,
      });
      gross += requests * unit * (oldPrice - newPrice);
      oldSuccesses += requests * before;
      newSuccesses += requests * after;
      oldTotal += requests * (unit * oldPrice + (unit - before) * penalty);
      newTotal += requests * (unit * newPrice + (unit - after) * penalty);
      if (group.critical && after < unit) critical = true;
      // Each penalty varies independently. A worse case raises the cost of new
      // failures while lowering the value of failures avoided in other groups.
      exposure += impact < 0n ? -impact : impact;
    }

    const net = oldTotal - newTotal;
    let pivot = null, largest = 0n;
    for (const [index, g] of inputs.entries()) {
      const extra = g.requests * (g.before - g.after) * (unit / g.trials);
      const impact = extra * g.penalty;
      const residual = net + impact;
      rows[index].portfolioLimit = ratio(100n * residual, g.requests * g.penalty * unit);
      // p* = penalty + net / extra. Negative extra means fewer failures.
      // Minimize |net / impact| among strictly positive crossing prices.
      const valid = residual * extra > 0n;
      rows[index].pivot = valid ? ratio(residual, extra * priceUnit) : null;
      const magnitude = impact < 0n ? -impact : impact;
      if (valid && (!pivot || (net !== 0n && magnitude > largest))) {
        pivot = { index, price: rows[index].pivot };
        largest = magnitude;
      }
    }
    return {
      volume: Number(volume), ...rates(oldSuccesses, newSuccesses, unit * volume),
      current: ratio(current, priceUnit), candidate: ratio(candidate, priceUnit),
      overhead: ratio(overhead, priceUnit), setup: ratio(setup, priceUnit),
      months: Number(months), monthlySetup: ratio(setup, months * priceUnit),
      oldTotal: amount(oldTotal), newTotal: amount(newTotal),
      gross: amount(gross), impact: amount(gross - net - shared), net: amount(net),
      lowNet: amount(2n * net - exposure) / 2, highNet: amount(2n * net + exposure) / 2,
      critical, rows, zeroGroups: rows.flatMap((r, i) => r.zero ? [i] : []),
      pivot, edits: gradeEdits(inputs, unit, net, amount),
    };
  }

  return { compute, quick };
})();
