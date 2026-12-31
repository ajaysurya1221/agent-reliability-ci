const $ = (id) => document.getElementById(id), columns = [...document.querySelectorAll("#field i")];
let now = START;
function show(number) {
  now = number;
  const draw = readDraw(DRAWS[now]);
  columns.forEach((column, i) => column.style.setProperty("--n", draw.each[i]));
  for (const rule of ["cases", "plain", "order"]) $("runs-" + rule).textContent = count(draw.runs[rule]);
  for (const rule of ["plain", "order"]) $("field").style.setProperty("--" + rule, draw.rounds[rule]);
  $("field").setAttribute("aria-label", seen(draw));
  $("number").textContent = now + 1;
}
$("again").hidden = false;
$("again").onclick = () => show((now + 1) % DRAWS.length);

const copy = $("copy");
copy.hidden = false;
copy.onclick = async () => {
  try {
    await navigator.clipboard.writeText($("command").textContent);
    copy.textContent = "Copied";
  } catch {
    // Without the permission to copy, the text is marked, so that the keyboard can copy it.
    getSelection().selectAllChildren($("command"));
    copy.textContent = "Press Ctrl or ⌘ and C";
  }
  setTimeout(() => { copy.textContent = "Copy"; }, 4000);
};
