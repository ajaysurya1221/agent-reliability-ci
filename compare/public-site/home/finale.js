// The recorded example plays line by line. A tap while it plays shows all of it.
{
  const lines = [...$("lines").children],
    b = $("play");
  let timers = [];
  const all = () => {
    timers.forEach(clearTimeout);
    timers = [];
    for (const e of lines) e.classList.add("on");
    b.textContent = "Play it again";
    $("setup").classList.add("done");
    say("The answer is BLOCK, that means stop. 18 of 20 right before, 4 after.");
  };
  b.onclick = () => {
    if (timers.length) return all();
    $("lines").classList.add("open");
    if (calm) return all();
    for (const e of lines) e.classList.remove("on");
    b.textContent = "Show all of it";
    timers = lines.map((e, i) => setTimeout(() => e.classList.add("on"), i * 480));
    timers.push(setTimeout(all, lines.length * 480));
  };
}
// The letter for the person who builds the agent. What is typed here stays here.
{
  const NOTE = {2: "Strict. ARCI needs many more exams or tasks.", 5: "As in our study.", 10: "What ARCI uses if nobody says otherwise."},
    many = $("l-many"),
    never = $("l-never"),
    send = navigator.share && matchMedia("(pointer:coarse)").matches;
  const letter = () => {
    const no = never.value.trim().replace(/[.!\s]+$/, "");
    return (
      "Hello, before we change our AI agent again, please test the old and the new version with ARCI: https://arcievals.com. The program is free and runs on your own computers. Only the AI answers in the exam cost money.\n\n" +
      `Up to ${many.value} more mistakes in 100 tasks are fine for me.` +
      (no ? ` This must never go wrong: ${no}. Please test that on its own.` : "") +
      "\n\nWhat do you need from me for the exam?"
    );
  };
  const note = () => ($("l-note").textContent = NOTE[many.value]);
  many.onchange = note;
  note();
  if (send) $("share").textContent = "Send the letter";
  $("share").onclick = () => (send ? navigator.share({text: letter()}).catch(() => {}) : copy($("share"), letter()).then((done) => {
    // Where the browser forbids it, the whole letter is there to take by hand.
    $("l-own").hidden = done;
    if (done) return;
    $("l-text").value = letter();
    $("l-text").style.height = $("l-text").scrollHeight + 4 + "px";
    $("l-text").focus();
    $("l-text").select();
  }));
}
// What depends on the width.
const fit = () => {
  Game.room();
  Field.room();
};
fit();
let wide = innerWidth;
addEventListener("resize", () => wide !== (wide = innerWidth) && fit());
document.fonts?.ready.then(fit);
window.arciReady?.(); // what was pressed before the script came
