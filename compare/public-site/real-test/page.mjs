// One recorded test of an order desk agent, run by run, with its 26 failures. The recording comes from this repository.
// still.json (written by ../setup/still.mjs) holds what its script writes first, so the page reads the same without JavaScript.
import {filled} from "../setup/still.mjs";
import {page, read} from "../shell.mjs";
import {data} from "./record.mjs";

export const route = "/research/real-test/";
export const realTestPage = (still) => page({route, title:"One real AI agent test, run by run | ARCI",
  description:"An order desk agent moved to a smaller AI model. See each of its 96 recorded task runs, the 26 that broke and why, and how the answer changes with your limit.",
  main:filled("real-test", still), css:read("real-test/style.css"),
  script:["home/rule.js", "home/scene.js"].map(read).join("\n") + "\nconst DATA = " + JSON.stringify(data) + ";\n\n" + read("real-test/page.js")});
