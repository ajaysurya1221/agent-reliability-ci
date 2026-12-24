// The pictures in the README are drawn from the recorded tests. Keep the files and the recordings in step.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {pictures} from "../../docs/assets/src/front_page.mjs";

test("the README pictures match the recordings and the drawing code", () => {
  assert.deepEqual(Object.keys(pictures).sort(), ["answers-dark.svg","answers-light.svg","front-dark.svg","front-light.svg","runs-dark.svg","runs-light.svg"]);
  for (const [name, picture] of Object.entries(pictures)) {
    assert.equal(readFileSync(new URL("../../docs/assets/" + name, import.meta.url), "utf8").replaceAll("\r\n", "\n"), picture, "Run node docs/assets/src/front_page.mjs --write");
    assert(picture.length < 70_000, name + " is too heavy");
  }
  // 26 lost task runs, and they appear one by one unless the reader asked for less motion.
  const front = pictures["front-light.svg"];
  assert.equal(front.split("animation-delay").length - 1, 26);
  assert(front.includes("prefers-reduced-motion:no-preference"));
});
