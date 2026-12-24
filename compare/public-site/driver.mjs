// Reuse the pinned local headless driver from this repository's history. No checkout, download or HTTP server.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";

const driver = execFileSync("git", ["show", "e6128e197d66edfaae823a00af3dce7919d8cc77:dev/cdp.mjs"], {
  cwd:new URL("../../", import.meta.url), windowsHide:true,
  env:{...process.env, GIT_NO_LAZY_FETCH:"1", GIT_NO_REPLACE_OBJECTS:"1"}
});
assert.equal(createHash("sha256").update(driver).digest("hex"),
  "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
export const {launchChrome} = await import("data:text/javascript;base64," + driver.toString("base64"));
