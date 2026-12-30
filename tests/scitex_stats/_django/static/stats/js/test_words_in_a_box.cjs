// A word or an empty place in a box must not shift the pairs of a paired
// analysis. Synthetic DOM tests of the shipped leaf scripts, no server.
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
const scripts = pageScripts(leaf);
const tick = () => new Promise((resolve) => setImmediate(resolve));

async function page(t, texts, { testName, design = "independent" }) {
  const dom = new JSDOM(markup, { url: "https://example.invalid/", runScripts: "outside-only" });
  t.after(() => dom.window.close());
  const { document } = dom.window;
  document.querySelector(`meta[name="stx-mount"]`).content = "";
  const requests = [];
  const bodies = [];
  dom.window.fetch = v1Fetch(dom.window, async (url, options = {}) => {
    requests.push(String(url));
    bodies.push(options.body);
    if (String(url).endsWith("/api/report/capabilities")) return { ok: true, status: 200, json: async () => ({ pdf: true, save_to_files: true }) };
    return { ok: false, status: 503, json: async () => ({ error: "synthetic service unavailable" }) };
  });
  Object.defineProperty(document, "readyState", { value: "complete" });
  dom.window.eval(scripts);
  await tick();
  const Event = dom.window.Event;
  const areas = [...document.querySelectorAll(".stats-group__input")];
  areas.forEach((area, i) => {
    area.value = texts[i] || "";
    area.dispatchEvent(new Event("input", { bubbles: true }));
  });
  document.getElementById("statsDesign").value = design;
  const radio = document.querySelector(`input[name="statsTest"][value="${testName}"]`);
  radio.checked = true;
  requests.length = 0;
  radio.dispatchEvent(new Event("change", { bubbles: true }));
  await tick();
  await tick();
  return {
    window: dom.window,
    requests,
    bodies,
    ran: () => requests.some((url) => url.endsWith("/api/run")),
    error: () => document.getElementById("statsError").textContent,
    counts: () => [...document.querySelectorAll(".stats-group__count")].map((el) => el.textContent),
  };
}

for (const testName of ["ttest_rel", "wilcoxon", "pearson", "spearman", "kendall"]) {
  test(`${testName} refuses boxes with a word between the numbers`, async (t) => {
    // Arrange: three numbers in each box, but of different pairs
    const ui = await page(t, ["1 NA 3 0", "10 20 NA 40"], { testName });
    // Act
    const answer = [ui.ran(), /pair by pair/.test(ui.error())];
    // Assert
    assert.deepEqual(answer, [false, true]);
  });
}

test("a paired test runs on complete boxes", async (t) => {
  // Arrange
  const ui = await page(t, ["1 2 3 0", "10 20 30 40"], { testName: "ttest_rel" });
  // Act
  const answer = [ui.ran(), ui.counts()[0]];
  // Assert
  assert.deepEqual(answer, [true, "n = 4"]);
});

test("a test of independent groups still runs and says what it leaves out", async (t) => {
  // Arrange
  const ui = await page(t, ["1 NA 3 0", "10 20 30 40"], { testName: "ttest_ind" });
  // Act
  const answer = [ui.ran(), ui.counts()[0]];
  // Assert
  assert.deepEqual(answer, [true, "n = 3 · not a number: NA"]);
});

test("a figure of pairs is refused like the test", async (t) => {
  // Arrange
  const ui = await page(t, ["1 NA 3 0", "10 20 NA 40"], { testName: "ttest_ind", design: "paired" });
  ui.requests.length = 0;
  // Act
  await ui.window.stxStatsPlot.draw({ test_name: "ttest_ind", groups: [[1, 3, 0], [10, 20, 40]] });
  // Assert
  assert.equal(ui.requests.some((url) => url.endsWith("/api/plot")), false);
});

async function correct(t, text) {
  const ui = await page(t, ["1 2 3 0", "10 20 30 40"], { testName: "ttest_ind" });
  const { document } = ui.window;
  document.getElementById("statsCorrP").value = text;
  ui.requests.length = 0;
  document.getElementById("statsCorrect").click();
  await tick();
  return [ui.requests.some((url) => /correct/.test(url)), document.getElementById("statsCorrOut").textContent];
}

test("the correction refuses a list with a p-value that is no number and names it", async (t) => {
  // Arrange
  const text = "0.04 <.001 0.02";
  // Act
  const [asked, answer] = await correct(t, text);
  // Assert
  assert.deepEqual([asked, answer.includes("Not a number: <.001.")], [false, true]);
});

test("the correction asks the server for a list of numbers", async (t) => {
  // Arrange
  const text = "0.04, 0.0004, 0.02";
  // Act
  const [asked] = await correct(t, text);
  // Assert
  assert.equal(asked, true);
});

test("the report holds the numbers the page has counted", async (t) => {
  // Arrange
  const ui = await page(t, ["1|2|3", "10|20|40"], { testName: "ttest_ind" });
  ui.bodies.length = ui.requests.length = 0;
  // Act
  ui.window.document.getElementById("statsReportPdf").click();
  await tick();
  // Assert
  assert.deepEqual(JSON.parse(ui.bodies[ui.requests.findIndex((url) => url.endsWith("/api/report/pdf"))]).groups, [[1, 2, 3], [10, 20, 40]]);
});

const leftOut = (() => {
  const window = {};
  new Function("window", fs.readFileSync(path.join(leaf, "static/stats/js/csv.js"), "utf8"))(window);
  return window.stxStatsCsv.leftOut;
})();

for (const [name, text, words, gap] of [
  ["numbers by spaces", "1 2 3", [], false],
  ["numbers by commas and spaces", "1, 2, 3", [], false],
  ["one number per line with a last line end", "1\n2\n3\n", [], false],
  ["rows of numbers with a blank line between them", "1 2 3\n\n4 5 6", [], false],
  ["an empty box", "", [], false],
  ["minus, exponent and point", "-1 2.5e-3 .5", [], false],
  ["a label before the numbers", "height (cm)\n1\n2", ["height", "(cm)"], false],
  ["a word between the numbers", "1 NA 3", ["NA"], true],
  ["a missing value at the start", "NA 2 3", ["NA"], true],
  ["a dash for a missing value at the start", "- 2 3", ["-"], true],
  ["a missing value in Japanese at the start", "欠損 2 3", ["欠損"], true],
  ["two commas", "1,,3", [], true],
  ["two tabs", "1\t\t3", [], true],
  ["a blank cell in a pasted column", "1\n\n3", [], true],
  ["a blank first cell in a pasted column", "\n2\n3", [], true],
  ["a value with its unit", "1 2kg 3", ["2kg"], true],
]) {
  test(`what a box leaves out: ${name}`, () => {
    // Arrange
    const expected = { words, gap };
    // Act
    const found = leftOut(text);
    // Assert
    assert.deepEqual({ words: [...found.words], gap: found.gap }, expected);
  });
}

// A column copied from a spreadsheet keeps its thousands commas: 1,234 is then
// two values, and nothing but the count could show it.
for (const [name, text, count] of [
  ["a column with thousands commas", "1,234\n1,250\n1,301", "n = 6 · 1,234 counted as 2 values"],
  ["thousands commas beside small numbers", "980 1,234 1,250", "n = 5 · 1,234 counted as 2 values"],
  ["millions", "1,234,567 2,345,678", "n = 6 · 1,234,567 counted as 3 values"],
  ["decimal commas", "1,5\n2,3\n-0,7", "n = 6 · 1,5 counted as 2 values"],
  ["a list by commas", "1,2,3", "n = 3"],
  ["a list by commas and spaces", "1200, 1300, 1400", "n = 3"],
  ["rows of a list", "1,2,3,4\n5,6,7,8", "n = 8"],
  ["points", "1.5 2.3", "n = 2"],
]) {
  test(`the count beside a box: ${name}`, async (t) => {
    // Arrange
    const texts = [text];
    // Act
    const ui = await page(t, texts, { testName: "ttest_ind" });
    // Assert
    assert.equal(ui.counts()[0], count);
  });
}
