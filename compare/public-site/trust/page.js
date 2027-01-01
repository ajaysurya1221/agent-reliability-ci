// What a visitor can try on the page about trust: the six conditions, and single exams of two versions. Nothing is stored,
// and nothing is sent.
const $ = (id) => document.getElementById(id);

// ---------- the six conditions. The styles hide what can go wrong beside a ticked one.
const boxes = [...document.querySelectorAll("#conditions input")];
function add() {
  const n = boxes.filter((e) => e.checked).length,
    text = n === 6 ? "All six hold. Then the 1 in 40 holds for your test." : `${n} of 6 ${n === 1 ? "holds" : "hold"}. The 1 in 40 needs all six.`;
  if ($("sum").textContent !== text) $("sum").textContent = text;
}
for (const e of boxes) e.addEventListener("change", add);
addEventListener("pageshow", add); // after Back, the browser can tick boxes without saying so

// ---------- one exam of each version, drawn from the recordings
const count = [0, 0, 0],
  last = [],
  one = (list) => list[Math.floor(Math.random() * list.length)];
$("take").addEventListener("click", () => {
  const [tasks, before, after] = one(EXAMS),
    a = one(before),
    b = one(after),
    kind = b < a ? 0 : b > a ? 1 : 2,
    said = [
      `<b class="stop">It looks worse.</b> ${a} of ${tasks} tasks right before, ${b} after. That was luck.`,
      `<b>It looks better.</b> ${a} of ${tasks} tasks right before, ${b} after.`,
      `<b>It looks the same.</b> ${a} of ${tasks} tasks right, both times.`,
    ];
  count[kind]++;
  last.push(kind);
  const [worse, better, same] = count.map((n) => n.toLocaleString("en"));
  $("took").innerHTML = `${said[kind]}<span>${(count[0] + count[1] + count[2]).toLocaleString("en")} so far: ${worse} worse, ${better} better, ${same} the same.</span>`;
  if (last.length > 20) last.shift();
  [...$("mine").children].forEach((dot, i) => (dot.className = i < last.length ? (last[i] ? "even" : "worse") : ""));
});
window.arciReady?.();
