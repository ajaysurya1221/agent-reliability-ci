// The Copy button of a code box. Without this script it stays hidden.
for (const button of document.querySelectorAll(".code button")) {
  const code = button.parentNode.querySelector("pre");
  let later;
  button.hidden = false;
  button.onclick = async () => {
    clearTimeout(later);
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = "Copied";
    } catch {
      // The browser refused. The text is selected, so the keys can do it.
      getSelection().selectAllChildren(code);
      button.textContent = "Press Ctrl or ⌘ and C";
    }
    later = setTimeout(() => { button.textContent = "Copy"; }, 4000);
  };
}
