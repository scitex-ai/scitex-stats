// The note about saved results of an older version (api/compute-again).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const leaf = path.resolve(__dirname, "../../../../../../src/scitex_stats/_django");
const script = fs.readFileSync(path.join(leaf, "static/stats/js/compute-again.js"), "utf8");
const FOUND = { results: [{ name: "result.json", version: "1.3.0", tests: ["Friedman test", "Repeated-measures ANOVA"] }] };

async function note(t, { project = "me/lab", answer = { ok: true, body: FOUND } } = {}) {
  const dom = new JSDOM('<div id="statsComputeAgain" hidden></div>', { runScripts: "outside-only" });
  t.after(() => dom.window.close());
  dom.window.eval(script);
  const asked = [];
  const box = dom.window.document.getElementById("statsComputeAgain");
  await dom.window.stxStatsModules.computeAgain({
    $: (id) => dom.window.document.getElementById(id),
    _: (text) => text,
    fmt: (text, values) => values.reduce((said, value) => said.replace("%s", value), text),
    api: async (url) => { asked.push(url); if (answer instanceof Error) throw answer; return answer; },
    projectId: () => project,
  }).showComputeAgain();
  return { box, asked };
}

test("the file, its version and the tests are named", async (t) => {
  const { box } = await note(t);
  assert.equal(box.hidden, false);
  assert.equal(box.textContent, "result.json was made with scitex-stats 1.3.0. Please compute again: Friedman test, Repeated-measures ANOVA.");
});

test("nothing is shown when nothing has to be computed again", async (t) => {
  const { box } = await note(t, { answer: { ok: true, body: { results: [] } } });
  assert.equal(box.hidden, true);
});

test("without a project nothing is asked", async (t) => {
  const { asked } = await note(t, { project: "" });
  assert.deepEqual(asked, []);
});

test("the page stands without the note when the answer does not come", async (t) => {
  const { box } = await note(t, { answer: new Error("offline") });
  assert.equal(box.hidden, true);
});

test("a file name is shown as text", async (t) => {
  const answer = { ok: true, body: { results: [{ name: "<b>x</b>", version: "1.3.0", tests: ["T"] }] } };
  const { box } = await note(t, { answer });
  assert.equal(box.querySelector("b"), null);
});

test("comparisons between groups have a line of their own", async (t) => {
  const { box } = await note(t, { answer: { ok: true, body: { results: [], pairs: true } } });
  assert.equal(box.hidden, false);
  assert.match(box.textContent, /Tukey, Games-Howell or Dunnett, were wrong\. Please make them again/);
});
