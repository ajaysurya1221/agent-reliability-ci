// Project the active view onto an allowlist of aggregate values. File contents,
// labels, paths, digests, task IDs and planner inputs never enter this model.
const ArciShare = (() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const url = "https://ajaysurya1221.github.io/agent-reliability-ci/compare/";
  const reproduction = "cd examples/terminal_bench\narci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl --json decision.json";
  const pairs = c => `${c.losses} losses · ${c.wins} gains · ${c.ties} ties · ${c.errors} incomplete`;
  function summary({comparison: c, record: r, local, counts}) {
    if (!c) return {
      title: "Recorded verdict · " + r.verdict,
      score: `${r.pairs} pairs evaluated · ${r.taskCount} tasks`,
      counts: pairs(r),
      detail: `Round ${r.roundCount} of ${r.suppliedRounds} supplied · ${r.maxRounds} registered · Exit ${r.exitCode}`,
      scope: r.descriptive ? "Descriptive record. No error bound." : "Imported record. Timing, seal and assumptions unverified.",
      notes: ["The browser did not recompute the verdict or check its provenance."]
    };
    const notes = c.errors ? [
      `Baseline missing ${c.oldMissing}, errored ${c.oldErrors}. Candidate missing ${c.newMissing}, errored ${c.newErrors}.`
    ] : ["A loss pairs a baseline success with a candidate failure. A gain reverses those outcomes."];
    if (!local) notes.push(
      "ForgeCode · Terminal-Bench 2.0 · Claude Opus 4.6 → GPT-5.4. Trial indices determine pairing.",
      "The separate descriptive PASS used the first 178 pairs at a 10-point margin. Round two had cumulative totals of 11 losses, 10 gains and 157 ties. The remaining 267 pairs are excluded from that decision.",
      "The rule was written after the runs. No error bound applies."
    );
    return {
      title: !local ? "Both models scored 81.8%." : c.errors ? "Coverage is incomplete." :
        `${counts.changed} of ${c.taskCount} task scores changed`,
      score: c.errors ? `${c.pairs - c.errors} of ${c.pairs} pairs complete · Rates withheld` :
        (local ? "Baseline " : "Claude Opus 4.6  ") + c.oldPass + "/" + c.pairs +
        (local ? "   →   Candidate " : "   →   GPT-5.4  ") + c.newPass + "/" + c.pairs,
      counts: `${counts.worse} worse · ${counts.better} better · ${counts.same} unchanged` +
        (counts.errors ? " · " + counts.errors + " incomplete" : ""),
      detail: `${c.pairs} pairs · ${pairs(c)}`,
      scope: c.errors ? "Incomplete tasks excluded from changes. Descriptive comparison." :
        "Observed differences alone do not establish a regression.",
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
    button.textContent = "⧉";
    button.onclick = async () => {
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = "✓";
        status.textContent = "Copied.";
        setTimeout(() => { button.textContent = "⧉"; }, 1800);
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
    const rect = (x, y, w, h, color) => {
      g.fillStyle = color;
      g.beginPath();
      g.roundRect(x, y, w, h, 10);
      g.fill();
    };
    const line = (text, x, y, size, weight, color) => {
      g.fillStyle = color;
      g.font = weight + " " + size + "px Inter, sans-serif";
      g.fillText(text, x, y, 1060);
    };
    const blue = "#135ad5", ink = "#10161d", quiet = "#475569";
    g.fillStyle = "#f6f9ff";
    g.fillRect(0, 0, 1200, 630);
    rect(65, 57, 50, 50, blue);
    g.beginPath();
    g.moveTo(75,94); g.lineTo(90,69); g.lineTo(105,94);
    g.moveTo(84,90); g.lineTo(96,90);
    g.strokeStyle = "white"; g.lineWidth = 4.6; g.stroke();
    line("ARCI Compare", 131, 94, 34, 720, ink);
    if (!local) line("FORGECODE  /  TERMINAL-BENCH 2.0", 702, 89, 22, 680, quiet);
    line(s.title, 62, 215, 69, 750, ink);
    line(s.score, 67, 282, 34, 550, quiet);
    rect(63, 327, 1074, 91, "#e3edff");
    line((local ? "" : "24 changed   /   ") + s.counts, 84, 386, 39, 700, blue);
    line(s.detail, 67, 474, 29, 600, ink);
    line(s.scope, 67, 522, 25, 480, quiet);
    line(local ? "ARCI Compare  /  Local report" : url, 67, 588, 21, 550, blue);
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
    const lines = ["ARCI Compare", s.title, s.score, s.counts, s.detail, s.scope, ...s.notes];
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
