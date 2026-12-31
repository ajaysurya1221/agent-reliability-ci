// Descriptive inspection of complete, equally sized task histories only.
// Sorting this derived list must never reorder Switch's index-based assignments.
const ArciInvestigation = (() => {
  "use strict";

  function counts(comparison) {
    const result = {lower: 0, higher: 0, zero: 0, sensitive: 0};
    for (const t of comparison.tasks) {
      if (t.errors) continue;
      const drop = t.oldPass - t.newPass;
      if (drop > 0) result.lower++;
      if (drop < 0) result.higher++;
      if (drop > 0 && !t.newPass) result.zero++;
      if (Math.abs(drop) === 1) result.sensitive++;
    }
    return result;
  }

  function rank(comparison, required = new Set()) {
    const list = [];
    for (const task of comparison.tasks) {
      const {id, oldPass, newPass} = task;
      const reasons = [];
      const drop = task.errors ? 0 : oldPass - newPass;
      if (task.errors) {
        reasons.push("Resolve missing results or errors");
      } else {
        if (required.has(id) && newPass < comparison.roundCount) {
          reasons.push("Required workflow failed");
        }
        if (drop > 0 && !newPass) reasons.push("New version never passed");
        if (drop > 0) reasons.push(drop + " fewer " + (drop === 1 ? "pass" : "passes"));
        if (Math.abs(drop) === 1) reasons.push("One grade could tie it");
      }
      if (!reasons.length) continue;
      const priority = task.errors ? 1 :
        required.has(id) && newPass < comparison.roundCount ? 2 :
        drop > 0 && !newPass ? 3 : drop > 0 ? 4 : 5;
      list.push({task, priority, reasons, drop});
    }
    return list.sort((a,b) => a.priority - b.priority || b.drop - a.drop ||
      (a.task.id < b.task.id ? -1 : a.task.id > b.task.id ? 1 : 0));
  }

  // The map shows what changed first. The files keep their own order.
  const group = t => t.errors ? "errors" : t.newPass === t.oldPass ? "same" : t.newPass < t.oldPass ? "worse" : "better";
  const order = ["worse", "better", "errors", "same"];
  const changedFirst = tasks => order.flatMap(kind => tasks.filter(t => group(t) === kind));

  function selection(comparison, demo) {
    const allowed = new Set(), ids = new Set();
    if (comparison && !comparison.errors) {
      for (const t of comparison.tasks) {
        allowed.add(t.id);
        if (demo && t.oldPass > 0 && t.newPass === 0) ids.add(t.id);
      }
    }
    return {
      get size() { return ids.size; },
      has: id => ids.has(id),
      snapshot: () => new Set(ids),
      clear: () => ids.clear(),
      set(id, checked) {
        if (!allowed.has(id)) return;
        if (checked) ids.add(id);
        else ids.delete(id);
      },
    };
  }
  return {counts, rank, selection, group, changedFirst};
})();
