// The strip: 100 pairs of real exams of one and the same version. Up means that the second exam was better.
{
  const pairs = exams.flatMap(({tasks, passed}) => Array.from({length: 15}, (_, i) => ((passed[2 * i + 1] - passed[2 * i]) / tasks) * 100));
  const marks = $("strip").children;
  $("again").onclick = () => {
    const now = draw(pairs, 100);
    now.forEach((d, i) => {
      const e = marks[i];
      e.className = d < 0 ? "down" : d ? "" : "same";
      e.style.cssText = `--d:${Math.min(15, Math.abs(d)).toFixed(1)};--i:${i}`;
    });
    $("strip").classList.remove("draw");
    void $("strip").offsetWidth;
    $("strip").classList.add("draw");
    const [worse, better] = [now.filter((d) => d < 0).length, now.filter((d) => d > 0).length];
    $("drawn").textContent = `These 100: ${worse} worse, ${better} better, ${100 - worse - better} the same.`;
    say($("drawn").textContent);
  };
}
