// Project the active view onto an allowlist of aggregate values. File contents,
// labels, paths, digests, task IDs and planner inputs never enter this model.
const ArciShare = (() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const url = "https://arci-switch.pages.dev/";
  const reproduction = "cd compare/fixture/support\narci verdict rule.yaml --baseline baseline.jsonl --candidate candidate.jsonl --json replay.json";
  const plural = (n, unit, many = unit + "s") => n + " " + (n === 1 ? unit : many);
  const pairs = c => `${plural(c.losses, "loss", "losses")} · ${plural(c.wins, "gain")} · ${plural(c.ties, "tie")} · ${c.errors} incomplete`;
  function summary({comparison: c, record: r, local, counts, answer}) {
    if (local && answer) return ArciOpinion.summary(answer);
    if (!c) return {
      title: "Recorded answer · " + {PASS:"Ship", BLOCK:"Stop", INCONCLUSIVE:"Can’t tell yet", ERROR:"Error"}[r.verdict],
      score: `${plural(r.pairs, "pair")} evaluated · ${plural(r.taskCount, "task")}`,
      counts: pairs(r),
      detail: `Round ${r.roundCount} of ${r.suppliedRounds} supplied · ${r.maxRounds} registered · Exit ${r.exitCode}`,
      scope: r.descriptive ? "Descriptive record. No error bound." : "Imported record. Timing, seal and assumptions unverified.",
      notes: ["The browser did not compute this answer again or check where it comes from."]
    };
    const notes = c.errors ? [
      `Old version missing ${c.oldMissing}, errored ${c.oldErrors}. New version missing ${c.newMissing}, errored ${c.newErrors}.`
    ] : ["A loss is a pair where the old version passed and the new one failed. A gain is the reverse."];
    if (!local) notes.push(
      "Synthetic support example · Support A → Support B. Trial indices determine pairing.",
      "The separate recorded answer, ship, used the first 178 pairs and a limit of 10 points. After round two there were 11 losses, 10 gains and 157 ties. The other 267 pairs do not count in it.",
      "The rule was written after the runs. It has no error guarantee."
    );
    return {
      title: !local ? "Both passed 388 of 445. 20 task scores changed." : c.errors ? "Some grades are missing." :
        `${counts.changed} of ${c.taskCount} task scores changed`,
      score: c.errors ? `${c.pairs - c.errors} of ${plural(c.pairs, "pair")} complete · Rates withheld` :
        (local ? "Old version " : "Support A  ") + c.oldPass + "/" + c.pairs +
        (local ? "   →   New version " : "   →   Support B  ") + c.newPass + "/" + c.pairs,
      counts: `${counts.worse} lower · ${counts.better} higher · ${counts.same} unchanged` +
        (counts.errors ? " · " + counts.errors + " incomplete" : ""),
      detail: `${plural(c.pairs, "pair")} · ${pairs(c)}`,
      scope: c.errors ? "Incomplete tasks excluded from changes. Descriptive comparison." :
        "A single task can change by luck.",
      notes
    };
  }
  function download(blob, suffix, base = "arci-compare") {
    if (!blob) throw new Error("Export unavailable");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = base + "." + suffix;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  function command(text) {
    const box = document.createElement("div");
    box.className = "command";
    const code = document.createElement("code");
    code.textContent = text;
    const button = document.createElement("button");
    const status = document.createElement("span");
    status.setAttribute("role", "status");
    button.setAttribute("aria-label", "Copy " + text.split("\n")[0]);
    button.dataset.sign = "copy";
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(text);
        button.dataset.sign = "check";
        status.textContent = "Copied.";
        setTimeout(() => { button.dataset.sign = "copy"; }, 1800);
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = "Not copied. Copy the selected text manually and check it before sending.";
      }
    };
    box.append(code, button, status);
    return box;
  }
  function card(s, local) {
    const canvas = document.createElement("canvas");
    canvas.width = 1200;
    canvas.height = 630;
    const g = canvas.getContext("2d");
    const rect = (x, y, w, h, color, radius = 10) => {
      g.fillStyle = color;
      g.beginPath();
      g.roundRect(x, y, w, h, radius);
      g.fill();
    };
    const line = (text, x, y, size, weight, color, width = 1072) => {
      g.fillStyle = color;
      g.font = weight + " " + size + "px Inter, sans-serif";
      g.fillText(text, x, y, width);
    };
    const blue = "#135ad5", ink = "#101b33", quiet = "#475569", orange = "#b23e0b";
    g.fillStyle = "#f6f9ff";
    g.fillRect(0, 0, 1200, 630);
    // Use the geometry from docs/assets/mark.svg without fetching an image.
    rect(64, 46, 56, 56, "#0d1117", 14);
    rect(83, 56, 18, 15, "#4493f8", 3);
    rect(90.75, 72, 2.5, 7.5, "#3d444d", 1.25);
    g.beginPath();
    g.roundRect(84.25, 78.25, 15.5, 12.5, 2.5);
    g.strokeStyle = "#e0702a"; g.lineWidth = 2.5; g.stroke();
    line("ARCI", 135, 88, 38, 790, ink);
    g.textAlign = "right";
    line(local ? "LOCAL REPORT" : "SYNTHETIC  /  SUPPORT", 1136, 83, 22, 650, quiet);
    g.textAlign = "left";
    if (local) {
      line(s.title, 62, 215, 66, 750, ink);
      line(s.score, 65, 281, 34, 550, quiet);
      rect(64, 321, 1072, 91, "#e3edff");
      line(s.counts, 85, 380, 39, 700, blue, 1030);
      line(s.detail, 65, 475, 29, 600, ink);
      line(s.scope, 65, 535, 25, 480, quiet);
      return canvas;
    }
    // The public fixture is fixed at 89 tasks. Private exports omit the map.
    const tasks = Demo.comparison.tasks;
    const lower = tasks.filter(t => t.newPass < t.oldPass).length;
    const higher = tasks.filter(t => t.newPass > t.oldPass).length;
    line("Synthetic support", 61, 220, 71, 770, ink, 675);
    line(`${lower + higher} task scores changed.`, 62, 295, 57, 730, blue, 675);
    line(s.score, 65, 361, 27, 550, quiet, 675);
    line(lower + " lower", 65, 446, 32, 710, orange);
    line(higher + " higher", 259, 446, 32, 710, blue);
    line((tasks.length - lower - higher) + " unchanged", 467, 446, 32, 710, quiet);
    g.textAlign = "center";
    ArciInvestigation.changedFirst(tasks).forEach((task, i) => {
      const x = 782 + i % 10 * 36, y = 156 + Math.floor(i / 10) * 36;
      const change = Math.sign(task.newPass - task.oldPass);
      rect(x, y, 31, 31, change < 0 ? orange : change > 0 ? blue : "#dde5f0", 6);
      line(change < 0 ? "↓" : change > 0 ? "↑" : "–", x + 15.5, y + 22,
        20, 680, change ? "#ffffff" : "#64748b");
    });
    g.textAlign = "left";
    rect(64, 507, 1072, 2, "#d8e1ef", 1);
    line(s.detail, 65, 551, 24, 620, ink);
    line(s.scope, 65, 590, 21, 480, quiet, 733);
    g.textAlign = "right";
    line(url, 1136, 590, 21, 600, blue, 330);
    return canvas;
  }
  $("linkBox").append(command(url));
  $("sample").onclick = () => download(new Blob([Demo.review], {type: "text/markdown"}), "sample.md");
  $("reproBox").append(command(reproduction));
  $("getRecord").onclick = () => download(new Blob([JSON.stringify(Demo.decision, null, 2) + "\n"], {type: "application/json"}), "json");
  $("print").onclick = () => { $("exporter").close(); window.print(); };
  function prepare(state) {
    const s = summary(state);
    const local = state.local;
    $("exportStatus").textContent = "";
    $("publicTools").hidden = local;
    $("exportTitle").textContent = local ? "Export locally" : "Share the comparison";
    $("exportNote").textContent = local ?
      "Local exports include aggregate counts. Names, identifiers, file paths and links are omitted. Review the totals before sharing." :
      "Download an aggregate summary or copy the public example. Results are descriptive.";
    const lines = ["ARCI · Comparison report", s.title, s.score, s.counts, s.detail, s.scope, ...s.notes];
    if (!local) lines.push("Reproduce the example · " + url);
    $("printout").replaceChildren(...lines.map((line, i) => {
      const block = document.createElement(i === 1 ? "h2" : "p");
      block.textContent = line;
      return block;
    }));
    $("markdown").onclick = () => download(new Blob(["## " + lines.join("\n\n") + "\n"], {type: "text/markdown"}), "md");
    $("image").onclick = async () => {
      const fail = () => { $("exportStatus").textContent = "Could not create an image. Try the printable report."; };
      try {
        await document.fonts.ready;
        card(s, local).toBlob(blob => blob ? download(blob, "png") : fail());
      } catch { fail(); }
    };
  }
  return {command, download, prepare};
})();
