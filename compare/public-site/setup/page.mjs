// The page to set up a test: the example, the command for your own agent with its forecast, and what each answer means.
// still.json holds what its script writes first, so the page reads the same without JavaScript.
import {page, read} from "../shell.mjs";
import {filled} from "./still.mjs";

export const route = "/setup/";
export const setupPage = (still) => page({route, title:"Set up an AI agent regression test | ARCI",
  description:"Build the command that tests whether a change made your AI agent worse. Works with pytest, promptfoo, DeepEval or your own script. Free, no account.",
  main:filled("setup", still), css:read("setup/style.css"), script:["home/rule.js", "home/scene.js", "setup/page.js"].map(read).join("\n")});
