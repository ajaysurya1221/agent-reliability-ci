// One recorded test of an order desk agent, run by run, with its 26 failures. The recording comes from this repository.
// still.json (written by ../setup/still.mjs) holds what its script writes first, so the page reads the same without JavaScript.
import {filled} from "../setup/still.mjs";
import {page, read} from "../shell.mjs";
import {data} from "./record.mjs";

export const route = "/research/real-test/";
export const realTestPage = (still, day = "") => page({route, type:"article", title:"A smaller AI model broke 26 of 96 agent test runs | ARCI",
  description:"We moved an order desk agent to a smaller AI model. The old version passed all 96 task runs, the new one 70. See each of the 26 failures, step by step.",
  main:filled("real-test", still).replace("{{day}}", () => day), css:read("real-test/style.css"),
  script:["home/rule.js", "home/scene.js"].map(read).join("\n") + "\nconst DATA = " + JSON.stringify(data) + ";\n\n" + read("real-test/page.js")});
