// Test the published examples through the DOM, independently of their implementation.
import assert from "node:assert/strict";

const story = "#journal-opening, #journal-proof, #journal-compare, .journal-rule";
export async function checkNoStory(page, label) {
  assert.deepEqual(await page.evaluate(selector => [...document.querySelectorAll(selector)]
    .filter(el => el.getClientRects().length).map(el => el.id || el.className), story), [],
    "Public example still visible on " + label);
}

async function activate(page, id, key) {
  const focused = await page.evaluate(id => {
    const button = document.getElementById(id);
    button.focus();
    return document.activeElement === button && button.tabIndex >= 0;
  }, id);
  assert(focused, id + " requires a reachable control");
  await page.key(key);
}

async function checkVerdict(page, verdict, score) {
  await page.waitFor((verdict, score) => {
    const panel = document.querySelector("#journal-result .journal-outcome:not([hidden])");
    return panel?.getClientRects().length && panel.querySelector("svg").textContent.includes(score) &&
      document.querySelector(".journal-copy strong")?.textContent === verdict;
  }, {args:[verdict,score]});
  assert(await page.evaluate(() => document.activeElement.id === "journal-title" &&
    !document.querySelector("dialog[open]") && document.documentElement.scrollWidth <= innerWidth), "Unexpected overlay or overflow after " + verdict);
}

export async function checkReveal(page, width, results) {
  const errors = results.structure.errors_by_round;
  const attempts = results.source.selected_trials.toLocaleString("en-US");
  assert(await page.evaluate(attempts => document.getElementById("journal-proof")
    .innerText.includes(attempts + " attempts"), attempts), "Use the analysis sample on the homepage");
  assert(await page.evaluate(() => document.querySelectorAll(".cov-matrix i").length === 500 &&
    document.querySelector('.cov input[value="added"]').labels[0].textContent.trim() === "48 June-only submissions" &&
    document.querySelector('.cov-study a[href="/case-studies/evaluation-coverage/"]').offsetHeight &&
    document.querySelector(".cov-readout .cov-shared").offsetHeight && !document.querySelector(".cov-readout .cov-added").offsetHeight &&
    document.querySelector('a[href^="mailto:"]').getClientRects().length));
  await page.click('.cov input[value="added"]');
  assert(await page.evaluate(() => document.querySelector(".cov-readout .cov-added").offsetHeight &&
    !document.querySelector(".cov-readout .cov-shared").offsetHeight && document.querySelector(".cov-readout .cov-added").textContent.includes("37 resolved")));
  await page.key("ArrowLeft");
  assert(await page.evaluate(() => document.querySelector(".cov-readout .cov-shared").offsetHeight > 0));
  const art = await page.evaluate(async () => {
    const pictures = [...document.querySelectorAll(".press img")];
    await Promise.all(pictures.map(picture => picture.decode()));
    await document.fonts.ready;
    const title = document.getElementById("journal-title").getBoundingClientRect();
    const drawing = document.querySelector(".press").getBoundingClientRect();
    return pictures.length === 3 && pictures.every(p => p.naturalWidth && p.alt === "") &&
      (title.right <= drawing.left + 1 || title.bottom <= drawing.top) &&
      [...document.fonts].some(font => font.family === "Newsreader" && font.status === "loaded");
  });
  assert(art, "Verify illustrated opening, headline separation and local typography at " + width);
  const reduced = width !== 1440 && width !== 390;
  assert.equal(await page.evaluate(() => matchMedia("(prefers-reduced-motion: reduce)").matches),reduced);
  assert.deepEqual(await page.evaluate(selector => [...document.querySelectorAll(selector)]
    .filter(el => el.getClientRects().length).map(el => el.id || el.className).sort(), story),
    ["journal-compare","journal-opening","journal-proof","journal-rule"], "Incomplete public story at " + width);
  assert(await page.evaluate(() => {
    const opening = document.getElementById("journal-opening");
    const next = document.getElementById("journal-next");
    return opening.innerText.toLowerCase().includes("ship") && next.innerText.includes("11") &&
      document.getElementById("journal-import").getClientRects().length &&
      !!document.querySelector('#journal-proof a[href^="/research/agent-evaluation-audit/"]');
  }), "Missing hero controls or working paper at " + width);

  await activate(page,"journal-next","Enter");
  await checkVerdict(page,"BLOCK","57.37");
  if (reduced) {
    assert(await page.evaluate(() => !document.getElementById("journal-opening")
      .getAnimations({subtree:true}).some(a => a.playState === "running" && a.effect.getTiming().duration > 1)),
      "Reduced-motion reveal should be immediate");
  }
  await activate(page,"journal-alternate","Space");
  await checkVerdict(page,"INCONCLUSIVE","33.55");
  await page.click("#journal-restart");
  await page.waitFor(() => document.getElementById("journal-next").offsetHeight > 0 &&
    !document.getElementById("journal-result")?.offsetHeight);
  assert.equal(await page.evaluate(() => document.activeElement.id), "journal-next");

  await page.click("#journal-import");
  assert(await page.evaluate(() => document.getElementById("importer").open));
  await page.key("Escape");
  assert(await page.evaluate(() => !document.querySelector("dialog[open]")));
  await page.click("#journal-breakdown");
  assert(await page.evaluate(() => document.querySelector(".journal-dots").classList.contains("unfolded") &&
    document.activeElement === document.querySelector("#overview .mapPanel") &&
    document.querySelector("#map .tile").offsetWidth > 0));
  if (reduced) assert.equal(await page.evaluate(() => document.getElementById("map")
    .getAnimations({subtree:true}).filter(a => a.effect.getTiming().duration > 1).length),0);
  else await page.waitFor(() => document.getElementById("map").getAnimations({subtree:true})
    .every(a => a.playState !== "running"));
  await page.emulate({reducedMotion:"reduce"});
  assert.deepEqual(await page.evaluate(() => ["worse","better","same"].map(kind =>
    document.querySelectorAll("#map .tile."+kind).length)), [11,9,69]);
  await page.evaluate(() => document.querySelector("#map .tile").focus());
  await page.key("ArrowRight");
  assert(await page.evaluate(() => document.activeElement === document.querySelectorAll("#map .tile")[1]));
  await page.key("Enter");
  assert(await page.evaluate(() => document.querySelector("#inspectTask").open &&
    document.querySelectorAll("#trialDetail tbody tr").length === 5));
  await page.key("Escape");
  for (const [index,verdict] of ["PASS","BLOCK","INCONCLUSIVE"].entries()) {
    await page.click(".journal-rule button:nth-child(" + (index+1) + ")");
    assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(
      ".journal-rule [aria-pressed=true], .journal-rule p:not([hidden]) strong"
    )].map(el => el.innerText)), [verdict,verdict]);
  }
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#journal-proof .journal-bars span")]
    .map(el => Number(el.textContent))), errors);
}

export async function checkStatic(page, origin, audit, lab) {
  // Test the parser's <noscript> path with script execution off before navigation.
  await page.setJavaScriptEnabled(false);
  try {
    for (const route of [lab,audit,"/"]) {
      await page.goto(origin+route);
      const {nodes} = await page.send("Accessibility.getFullAXTree");
      const words = nodes.filter(n => n.role?.value === "StaticText").map(n => n.name?.value).join(" ");
      const links = nodes.filter(n => n.role?.value === "link")
        .flatMap(n => n.properties.filter(p => p.name === "url").map(p => p.value.value));
      if (route === "/") {
        assert.match(words,/ship/i);
        assert.match(words,/371/);
        assert.match(words,/408/);
        assert.match(words,/452/);
        assert(links.some(url => url.startsWith(origin+lab)), "Missing static research link");
        assert(links.some(url => url.startsWith(origin+audit)), "Missing static paper link");
        assert(!nodes.some(n => n.role?.value === "button" && /reveal round/i.test(n.name?.value)),
          "JavaScript-only reveal is exposed without scripting");
      } else if (route === lab) {
        assert.match(words,/57\.37/);
        assert.match(words,/INCONCLUSIVE/);
      } else {
        assert.match(words,/2,556/);
        assert(links.includes(origin+audit+"paper.pdf"));
      }
    }
  } finally {
    await page.setJavaScriptEnabled(true);
  }
  console.log("Verified no-script introduction, evidence and paper links.");
}
