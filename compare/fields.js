// Says at the field itself what is wrong with it: a sign, a short sentence, and the state for a screen reader.
const ArciFields = (() => {
  "use strict";
  let count = 0;

  // Common spellings of a number: 1,000 and 1,5 and 85% and $2. One field may ask for two numbers with a comma.
  const spells = input => input.matches?.("input[inputmode]:not([type=number])") && !input.placeholder.includes(",");
  function tidy(text) {
    const bare = text.trim().replace(/^[$€£₹]\s*|\s*[%$€£₹]$/g, "");
    if (/^\d{1,3}(,\d{3})+(\.\d*)?$/.test(bare)) return bare.replaceAll(",", "");
    return /^(\d+,\d*|\d+)$/.test(bare) ? bare.replace(/,$/, "").replace(",", ".") : bare;
  }
  // After the reader leaves the field. In the middle of typing, 1,0 can still become 1,000.
  if (typeof document === "object") document.addEventListener("change", ({target}) => {
    if (!spells(target) || tidy(target.value) === target.value.trim()) return;
    target.value = tidy(target.value);
    target.dispatchEvent(new Event("input", {bubbles: true}));
  }, true);

  function mark(input, message) {
    if (input === document.activeElement && spells(input) && tidy(input.value) !== input.value.trim()) message = "";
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
  return {mark, markAll, tidy};
})();
