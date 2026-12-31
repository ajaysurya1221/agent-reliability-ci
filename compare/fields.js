// Says at the field itself what is wrong with it: a sign, a short sentence, and the state for a screen reader.
const ArciFields = (() => {
  "use strict";
  let count = 0;

  function mark(input, message) {
    const label = input.closest("label");
    let note = label.querySelector(".wrong");
    if (!note) {
      if (!message) return;
      note = document.createElement("small");
      note.className = "wrong";
      note.id = "wrong-" + ++count;
      note.setAttribute("aria-hidden", "true"); // it describes the field and is no part of its name
      input.after(note);
    }
    note.textContent = message || "";
    note.hidden = !message;
    input.setAttribute("aria-invalid", String(!!message));
    const others = (input.getAttribute("aria-describedby") || "").split(" ").filter(id => id && id !== note.id);
    if (message) others.unshift(note.id);
    if (others.length) input.setAttribute("aria-describedby", others.join(" "));
    else input.removeAttribute("aria-describedby");
  }

  // A whole form at once. An empty field is not wrong. It only waits for a value.
  function markAll(inputs, faults) {
    for (const [field, input] of Object.entries(inputs)) {
      mark(input, (input.value.trim() || input.validity.badInput) && faults.find(fault => fault.field === field)?.note);
    }
  }
  return {mark, markAll};
})();
