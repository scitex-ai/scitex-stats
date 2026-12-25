// A long table in the import dialog: one row for each value, one column that names
// the group. Synthetic DOM tests of the shipped scripts; the split itself is the
// server's (test__long_table_view.py), answered here from the posted columns.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { pageScripts } = require("./page_scripts.cjs");
const { v1Fetch } = require("./v1_adapter.cjs");
const { JSDOM } = require("jsdom");

const leaf = path.resolve(__dirname, "../../../../../../src/scitex_stats/_django");
const markup = fs.readFileSync(path.join(leaf, "templates/stats/stats.html"), "utf8")
  .replace(/\{% comment %\}[\s\S]*?\{% endcomment %\}/g, "")
  .replace(/\{%[\s\S]*?%\}/g, "")
  .replace(/\{\{[\s\S]*?\}\}/g, "");
const scripts = pageScripts(leaf, { exclude: ["plot.js"] });
const tick = () => new Promise((resolve) => setImmediate(resolve));

// The engineer's table: a name for each specimen, the alloy, the strength, a note.
const TENSILE = "﻿試験片,合金,引張強さ (MPa),備考\n" +
  "A-01,A,425.0,\nA-02,A,427.4,\nA-03,A,,破断\nB-01,B,430.1,\nB-02,B,n/a,\nB-03,B,441.9,\n";

function split({ values, groups }) {
  const found = {};
  const left = [];
  values.forEach((cell, row) => {
    if (!cell) left.push({ row, reason: "no-value" });
    else if (!Number.isFinite(Number(cell))) left.push({ row, reason: "not-a-number" });
    else if (!groups[row]) left.push({ row, reason: "no-group" });
    else (found[groups[row]] ||= []).push(Number(cell));
  });
  return { groups: Object.keys(found).sort().map((name) => ({ name, values: found[name] })), left_out: left };
}

async function page(t, { answer = split } = {}) {
  const dom = new JSDOM(markup, { url: "https://example.invalid/", runScripts: "outside-only" });
  t.after(() => dom.window.close());
  const { document } = dom.window;
  document.querySelector('meta[name="stx-mount"]').content = "";
  document.querySelector("[data-stats-project]").setAttribute("data-stats-project", "");
  const requests = [];
  dom.window.fetch = v1Fetch(dom.window, async (url, options = {}) => {
    requests.push({ url: String(url), body: options.body ? JSON.parse(options.body) : null });
    if (String(url) === "/api/split-groups") {
      const body = answer(JSON.parse(options.body));
      return body ? { ok: true, status: 200, json: async () => body }
        : { ok: false, status: 503, json: async () => ({ error: "" }) };
    }
    return { ok: false, status: 503, json: async () => ({ error: "synthetic service unavailable" }) };
  });
  Object.defineProperty(document, "readyState", { value: "complete" });
  dom.window.eval(scripts);
  await tick();
  const $ = (id) => document.getElementById(id);
  return {
    document, requests, $, app: dom.window.stxStatsApp,
    layout: () => document.querySelector('input[name="statsLayout"]:checked').value,
    groups: () => [...document.querySelectorAll(".stats-group__input")].map((el) => el.value),
    names: () => [...document.querySelectorAll(".stats-group__label span:first-child")].map((el) => el.textContent),
    async choose(id, text) {
      const option = [...$(id).options].find((o) => o.textContent === text);
      $(id).value = option.value;
      $(id).dispatchEvent(new dom.window.Event("change"));
      await tick(); await tick();
    },
    async pick(name, value) {
      const radio = document.querySelector(`input[name="${name}"][value="${value}"]`);
      radio.checked = true;
      radio.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
      await tick(); await tick();
    },
    async file(text, name = "tensile.csv") {
      let read;
      const readAsText = dom.window.FileReader.prototype.readAsText;
      dom.window.FileReader.prototype.readAsText = function (...args) {
        read = new Promise((resolve) => this.addEventListener("load", resolve, { once: true }));
        return readAsText.apply(this, args);
      };
      Object.defineProperty($("statsCsv"), "files", { configurable: true, value: [new dom.window.File([text], name)] });
      $("statsCsv").dispatchEvent(new dom.window.Event("change"));
      await read;
      await tick(); await tick();
    },
  };
}

test("a table with one value column and a column that repeats a few names is proposed as long", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  assert.equal(ui.layout(), "long");
  assert.equal(ui.$("statsLong").hidden, false);
  assert.equal(ui.$("statsColPickList").hidden, true);
  assert.equal(ui.$("statsLongValue").selectedOptions[0].textContent, "引張強さ (MPa)");
  assert.equal(ui.$("statsLongGroup").selectedOptions[0].textContent, "合金");
});

test("the groups are listed with their n, and the rows without a value are named", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  assert.deepEqual([...ui.$("statsLongGroups").children].map((li) => li.textContent), ["A: n = 2", "B: n = 2"]);
  assert.equal(ui.$("statsLongLeft").textContent, "2 rows are not used: row 4 (A-03): no value; row 6 (B-02): not a number");
});

test("the import keeps the names of the groups, in the boxes and in the calculation", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  ui.$("statsColPickImport").click();
  assert.deepEqual(ui.groups(), ["425 427.4", "430.1 441.9"]);
  assert.deepEqual(ui.names(), ["A", "B"]);
  assert.equal(ui.$("statsImportSummary").textContent, "tensile.csv · 引張強さ (MPa) by 合金: A (n = 2), B (n = 2)");
  await ui.pick("statsTest", "ttest_ind");
  const run = ui.requests.find((r) => r.url === "/api/run").body;
  assert.deepEqual([run.data, run.data2], [[425, 427.4], [430.1, 441.9]]);
  // What the figure, the post-hoc table and the report call the groups and the axis.
  assert.deepEqual([ui.app.groupName(0), ui.app.groupName(1), ui.app.valueName()], ["A", "B", "引張強さ (MPa)"]);
});

test("the rows of different groups are not paired", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  ui.$("statsColPickImport").click();
  await ui.pick("statsTest", "ttest_rel");
  assert.equal(ui.requests.filter((r) => r.url === "/api/run").length, 0);
  assert.match(ui.$("statsError").textContent, /source rows/);
});

test("a wide table stays wide, and its columns are imported as before", async (t) => {
  const ui = await page(t);
  await ui.file("a,b\n1,10\n2,20\n");
  assert.equal(ui.layout(), "wide");
  ui.$("statsColPickImport").click();
  assert.deepEqual([ui.groups(), ui.names()], [["1 2", "10 20"], ["Group 1", "Group 2"]]);
});

test("groups written as numbers can be chosen by hand", async (t) => {
  const ui = await page(t);
  await ui.file("dose,score\n0,1\n0,2\n10,3\n10,4\n");
  assert.equal(ui.layout(), "wide");
  await ui.pick("statsLayout", "long");
  await ui.choose("statsLongValue", "score");
  await ui.choose("statsLongGroup", "dose");
  ui.$("statsColPickImport").click();
  assert.deepEqual([ui.names(), ui.groups()], [["0", "10"], ["1 2", "3 4"]]);
});

test("one column cannot be both the values and the groups", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  const before = ui.groups();
  await ui.choose("statsLongGroup", "引張強さ (MPa)");
  ui.$("statsColPickImport").click();
  assert.match(ui.$("statsImportError").textContent, /two different columns/);
  assert.deepEqual(ui.groups(), before);
});

test("a column of names for every row is refused as the group column", async (t) => {
  const ui = await page(t);
  const rows = Array.from({ length: 31 }, (_x, i) => `id-${i},${i % 2 ? "x" : "y"},${i}`).join("\n");
  await ui.file(`id,arm,score\n${rows}\n`);
  await ui.choose("statsLongGroup", "id");
  assert.match(ui.$("statsImportError").textContent, /“id” has 31 different entries/);
});

test("without the server nothing is imported, and the reason is shown", async (t) => {
  const ui = await page(t, { answer: () => null });
  await ui.file(TENSILE);
  const before = ui.groups();
  ui.$("statsColPickImport").click();
  assert.match(ui.$("statsImportError").textContent, /Could not reach/);
  assert.deepEqual(ui.groups(), before);
});

test("typing in a box afterwards keeps its name, a new box has a number", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  ui.$("statsColPickImport").click();
  ui.$("statsAddGroup").click();
  assert.deepEqual(ui.names(), ["A", "B", "Group 3"]);
});

test("Clear forgets the names and the axis", async (t) => {
  const ui = await page(t);
  await ui.file(TENSILE);
  ui.$("statsColPickImport").click();
  ui.$("statsClear").click();
  assert.deepEqual([ui.names(), ui.app.valueName()], [["Group 1", "Group 2"], ""]);
});
