// Your browser tosses the coins and draws the tickets.
const below = (most) => Math.floor(Math.random() * most), at = (id) => document.getElementById(id);
const tosses = [...document.querySelectorAll("#coins b")], often = [...document.querySelectorAll("#often i")], counts = [...document.querySelectorAll("#counts i")];
let thrown = FIRST_COINS.slice(), drawn = FIRST_DRAWS.slice(), tries = 1;
at("toss").onclick = () => {
  let coins;
  for (let i = 0; i < 100; i++) thrown.push(...(coins = tosses.map(() => below(2) === 0)));
  tries += 100;
  tosses.forEach((round, i) => round.classList.toggle("turned", !coins[i]));
  at("coin-gap").textContent = apart(gap(coins));
  at("coin-all").innerHTML = `<span class="sr">In the last try, the new version looks ${apart(gap(coins))}. </span>Average of all ${tries} tries: ${apart(gap(thrown))}`;
};
at("draw").onclick = () => {
  for (let i = 0; i < 1000; i++) drawn[owner(below(ALL))]++;
  const share = shares(drawn);
  often.forEach((bar, i) => bar.style.setProperty("--share", share.often[i].toFixed(2)));
  counts.forEach((bar, i) => bar.style.setProperty("--share", share.counts[i].toFixed(2)));
  at("draw-all").textContent = `${drawn.reduce((sum, one) => sum + one, 0).toLocaleString("en")} draws so far`;
};
for (const id of ["toss", "draw"]) at(id).parentNode.hidden = false;
