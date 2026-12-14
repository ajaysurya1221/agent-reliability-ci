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
      if (counted) unit *= trials;
      inputs.push({ requests, penalty, before, after, trials, critical: group.critical });
    }

    const saving = current - candidate;
    const rows = [];
    const amount = value => ratio(value, unit * priceUnit);
    let volume = 0n, oldSuccesses = 0n, newSuccesses = 0n;
    let oldTotal = 0n, newTotal = 0n, exposure = 0n;
    let critical = false;
    for (const group of inputs) {
      const { requests, penalty, trials } = group;
      const before = group.before * (unit / trials);
      const after = group.after * (unit / trials);
      const extra = requests * (before - after);
      const impact = penalty * extra;
      rows.push({
        volume: Number(requests), failure: ratio(penalty, priceUnit),
        oldRate: ratio(100n * before, unit), newRate: ratio(100n * after, unit), critical: group.critical,
        extra: ratio(extra, unit), impact: amount(impact),
        net: amount(requests * unit * saving - impact),
        breakEven: ratio(saving * 100n, penalty),
      });
      volume += requests;
      oldSuccesses += requests * before;
      newSuccesses += requests * after;
      oldTotal += requests * (unit * current + (unit - before) * penalty);
      newTotal += requests * (unit * candidate + (unit - after) * penalty);
      if (group.critical && after < unit) critical = true;
      // Each penalty varies independently. A worse case raises the cost of new
      // failures while lowering the value of failures avoided in other groups.
      exposure += impact < 0n ? -impact : impact;
    }

    const gross = volume * unit * saving;
    const net = oldTotal - newTotal;
    return {
      volume: Number(volume), oldRate: ratio(oldSuccesses * 100n, unit * volume),
      newRate: ratio(newSuccesses * 100n, unit * volume),
      current: ratio(current, priceUnit), candidate: ratio(candidate, priceUnit),
      oldTotal: amount(oldTotal), newTotal: amount(newTotal),
      gross: amount(gross), impact: amount(gross - net), net: amount(net),
      lowNet: amount(2n * net - exposure) / 2, highNet: amount(2n * net + exposure) / 2,
      critical, rows,
    };
  }

  return { compute };
})();
