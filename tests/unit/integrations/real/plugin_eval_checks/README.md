# Checks that Claude Code can leave out of the score

Claude Code 2.1.322 and 2.1.358 wrote these files on 2 January 2027. No model answered: [stand_in.py](stand_in.py) took the place of the API on the same machine and gave fixed answers, so the files show the format and say nothing about a model. ARCI 3.17.0 refused all five.

The tiny plugin [yes-or-no](yes-or-no/) has three cases:

| Case | Checks |
| --- | --- |
| `prime-number` | `says-yes` and `judged` are ordinary checks. `skill-fired` wants Claude to use the skill, and `marked-with-only` has `arm: with-only`. |
| `skill-alone` | `skill-fired` and nothing else. |
| `small-talk` | `greets-back` is an ordinary check. `skill-not-used` wants Claude to leave the skill alone. It has `arm: both`. |

What Claude Code does with `skill-fired` and `marked-with-only`, the same in both versions:

| Export | With the plugin | Without the plugin |
| --- | --- | --- |
| `--ablation none` | They count like any other check, and `withOnly` is `false`. | There is no such run. |
| `--ablation with-without` | They do not count: `withOnly` is `true` and `scored` is `false`. | They are not in the list of results. |
| `--ablation with-without`, and the case has no other check | They count, and `withOnly` is `false`. | They count, and `withOnly` is `false`. |

The setting `arm` stands in the `config` of a check and nowhere else. 2.1.269, the first version with this command, did the same with another plugin.

`2.1.358-at-once.json` was written with `--ablation none --runs 2 -j 4`, so four runs went on at once. Its 6 runs have 3 different start times.

To write the files again, run `python stand_in.py` in one terminal and this in another one, with an empty folder as `HOME`. Then run [scrub.py](../claude_plugin_eval/scrub.py) on each file.

```sh
ANTHROPIC_API_KEY=none ANTHROPIC_BASE_URL=http://127.0.0.1:18766 \
  claude plugin eval ./yes-or-no --runs 1 --threshold 0 --model haiku --judge-model haiku \
  --no-publish --trust-plugin --ablation ABLATION --json OUTPUT.json
```
