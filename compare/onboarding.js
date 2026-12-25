// These are fixed examples. No file names or input values enter a shell command.
const ArciOnboarding = (() => {
  "use strict";
  const recipes = {
    prompts: {
      hint: "Choose the two promptIdx values. The example uses 0 and 1 with the same provider.",
      args: ["promptfoo prompts.json --prompt 0", "promptfoo prompts.json --prompt 1"],
    },
    providers: {
      hint: "Replace old and new with provider labels (or IDs if labels are absent). Add --prompt to each command if the export has several prompts.",
      args: ["promptfoo providers.json --provider old", "promptfoo providers.json --provider new"],
    },
    separate: {
      hint: "Each file should contain one prompt and one provider. If it contains more, select one combination with --prompt and --provider.",
      args: ["promptfoo old.json", "promptfoo new.json"],
    },
    inspect: {
      hint: "Use the same scorer in both logs. Replace match with the scorer name from your results.",
      args: ["inspect old.json --score match", "inspect new.json --score match"],
    },
    harbor: {
      hint: "Point each command at a job folder. Write the output outside both job folders. Check the trial ordering.",
      args: ["harbor jobs/old", "harbor jobs/new"],
    },
    junit: {
      hint: "For one XML file per version, match tests by classname::name. Skips and setup errors count as errors.",
      command: "arci verdict-rule --tasks old.xml --out rule.yaml\n" +
        "arci verdict rule.yaml --baseline old.xml --candidate new.xml --json decision.json",
    },
  };

  function commands(recipe) {
    return recipe.command || recipe.args.map((args, i) =>
      "arci convert --from " + args + " --out " + (i ? "new" : "old") + ".jsonl").join("\n");
  }

  function init() {
    const $ = id => document.getElementById(id);
    const select = $("on-source");
    function showRecipe() {
      const recipe = recipes[select.value];
      $("on-guide").textContent = recipe.hint;
      $("on-example").hidden = recipe !== recipes.prompts;
      $("commands").replaceChildren(ArciShare.command(commands(recipe)));
      $("on-caution").hidden = !recipe.args?.[0].startsWith("promptfoo ");
      $("on-next").textContent = recipe === recipes.junit
        ? "Choose Decision JSON above and open decision.json. This retrospective verdict has no error bound. A decision alone cannot populate the cost worksheet or a recheck list."
        : "Read any notices. Above, choose old.jsonl as Old version and new.jsonl as New version. Select Compare locally.";
    }
    select.onchange = showRecipe;
    showRecipe();

    const {source, old, next} = Demo.promptfoo;
    const sample = ArciData.compare(old, next);
    for (const task of sample.tasks) {
      const row = $("on-scores").insertRow();
      const name = document.createElement("th");
      name.scope = "row";
      name.textContent = task.id.split(" #")[0];
      row.append(name);
      row.insertCell().textContent = task.oldPass + "/" + sample.roundCount;
      row.insertCell().textContent = task.newPass + "/" + sample.roundCount;
      if (task.newPass !== task.oldPass) row.className = "on-changed";
    }
    const files = {
      source: [source, "json", "prompts"],
      old: [old, "jsonl", "old"],
      next: [next, "jsonl", "new"],
    };
    for (const button of document.querySelectorAll("[data-on-file]")) {
      const [content, suffix, name] = files[button.dataset.onFile];
      button.onclick = () => ArciShare.download(new Blob([content], {
        type: suffix === "json" ? "application/json" : "application/x-ndjson"
      }), suffix, name);
    }
  }
  return {init};
})();
