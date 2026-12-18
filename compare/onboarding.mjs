// Bundle the captured, scrubbed export and the two outputs of ARCI 3.10.0.
// Preserve the original bytes after LF normalization, including the end of file.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const hash = value => createHash("sha256").update(value).digest("hex");

export function promptfooFixture() {
  const source = read("../tests/unit/integrations/real/promptfoo/two-prompts.json");
  const old = read("fixture/promptfoo-old.jsonl");
  const next = read("fixture/promptfoo-new.jsonl");
  assert.equal(hash(source), "5c1a9c0fe7fca73c819b9d02e5693224be25529c1f65a3f8f84573d6e5194057");
  assert.equal(hash(old), "a75029c6de9c8136456d7dc509ee7810645c6bd44a3a453fbbacc052d028bfd1");
  assert.equal(hash(next), "a580fe51a66f222f1581714a8f2f05596684ec7221588aa85c99fa7d7f45f680");
  const parser = runInNewContext(read("data.js") + "\nArciData");
  const c = parser.compare(old, next);
  assert.deepEqual([c.taskCount, c.roundCount, c.oldPass, c.newPass, c.losses, c.wins, c.ties, c.errors],
    [4, 3, 8, 8, 2, 2, 8, 0]);
  assert.equal(c.tasks.filter(t => t.oldPass !== t.newPass).length, 2);
  return {source, old, next};
}
