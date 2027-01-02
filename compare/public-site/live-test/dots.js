// The dots of the live test answer to the mouse and the finger, here and on the home page. The nearest dot counts, because on a
// phone a dot is smaller than a finger. take(i) runs on a click, and tip(i) gives the words when the mouse comes near. A finger finds
// the dots that are at most `reach` pixels away.
function answering({tip, take, reach = 44, fits = () => true}) {
  const label = document.createElement("p");
  label.className = "lane-tip";
  label.hidden = true;
  label.setAttribute("aria-hidden", "true");
  // Every dot of a picture: one circle each, or many in one shape.
  const places = (svg) =>
    (svg.places ??= [...svg.querySelectorAll("[data-i]")].flatMap((g) => {
      const c = g.querySelector("circle");
      return c
        ? {i: +g.dataset.i, x: +c.getAttribute("cx"), y: +c.getAttribute("cy")}
        : g.dataset.i.split(" ").map((i, k) => {
            const [x, y] = g.firstChild.getAttribute("d").slice(1).split("h0M")[k].split(" ").map(parseFloat);
            return {i: +i, x, y};
          });
    }));
  for (const lane of document.querySelectorAll(".lane-field")) {
    const near = (e) => {
      const svg = [...lane.querySelectorAll("svg")].find((one) => one.getBoundingClientRect().width),
        box = svg?.getBoundingClientRect();
      if (!box) return null;
      const scale = box.width / svg.viewBox.baseVal.width;
      let best = null,
        far = e.pointerType === "mouse" ? 26 : reach;
      for (const dot of places(svg)) {
        const x = box.left + dot.x * scale,
          y = box.top + dot.y * scale,
          away = Math.hypot(x - e.clientX, y - e.clientY);
        if (away < far && fits(dot.i)) [best, far] = [{i: dot.i, x, y: y - svg.dataset.r * scale}, away];
      }
      return best;
    };
    lane.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse") return;
      const dot = near(e),
        box = lane.getBoundingClientRect();
      lane.style.cursor = dot ? "pointer" : "";
      label.hidden = !dot;
      if (!dot) return;
      if (label.parentNode !== lane) lane.append(label);
      if (label.dataset.i !== "" + dot.i) {
        label.dataset.i = dot.i;
        label.textContent = tip(dot.i);
      }
      const half = label.offsetWidth / 2 + 8;
      label.style.left = Math.min(box.width - half, Math.max(half, dot.x - box.left)) + "px";
      label.style.top = dot.y - box.top - 8 + "px";
    });
    lane.addEventListener("pointerleave", () => (label.hidden = true));
    lane.addEventListener("click", (e) => {
      const dot = near(e);
      if (dot) take(dot.i);
    });
  }
}
