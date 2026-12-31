const $ = (id) => document.getElementById(id), columns = [...document.querySelectorAll("#comb b")];
let draw = 0;
function show(number) {
  draw = number;
  const {oldFirst, rule, standard} = readDraw(DRAWS[draw]), sides = passed(oldFirst, FIRST, SECOND, TASKS);
  columns.forEach((column, i) => column.classList.toggle("turned", !oldFirst[i]));
  $("old").textContent = sides.old;
  $("fresh").textContent = sides.fresh;
  $("looks").textContent = looks(sides);
  $("ran").textContent = ran(oldFirst);
  $("big").textContent = BIG[rule.said];
  for (const id of ["big", "mark", "key"]) $(id).dataset.said = rule.said;
  $("after").textContent = after(rule);
  $("beside").textContent = beside(rule, standard);
  $("number").textContent = draw + 1;
  $("mark").style.setProperty("--at", rule.round);
}
$("again").hidden = false;
$("again").onclick = () => show((draw + 1) % DRAWS.length);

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
