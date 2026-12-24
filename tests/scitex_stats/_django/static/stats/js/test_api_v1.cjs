// api.js: the calculator's requests to /api/v1/stats (wire format).
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { JSDOM } = require("jsdom");

const leaf = path.resolve(__dirname, "../../../../../../src/scitex_stats/_django");
const source = fs.readFileSync(path.join(leaf, "static/stats/js/api.js"), "utf8");

function load(responses = {}) {
  const dom = new JSDOM("<!doctype html><meta name=\"csrf-token\" content=\"tok\">", {
    url: "https://example.invalid/apps/u/stats/", runScripts: "outside-only",
  });
  const requests = [];
  dom.window.STX_MOUNT = "/apps/u/stats";
  dom.window.fetch = async (url, options = {}) => {
    requests.push({ url: String(url), options });
    const [ok, status, body] = responses[String(url)] || [true, 200, { data: {} }];
    return { ok, status, json: async () => body };
  };
  dom.window.eval(source);
  return { api: dom.window.stxStatsApi, requests };
}

const ENTRY = { id: "ttest_ind", kind: "two_sample", required: ["data", "data2"], optional: ["alternative", "group_names"] };
const PAYLOAD = {
  test_name: "ttest_ind", alternative: "two-sided", popmean: 3, data: [1, 2], data2: [3, 4],
  group_names: ["A", "B", "C"],
};

test("a run goes to the site-level API, not under the app mount", async () => {
  // Arrange
  const { api, requests } = load();
  // Act
  await api.runTest(PAYLOAD);
  // Assert
  assert.equal(requests[0].url, "/api/v1/stats/tests/ttest_ind/run");
});

test("a run sends only the fields the test reads", async () => {
  // Arrange
  const { api } = load();
  api.setCatalogue([ENTRY]);
  // Act
  const body = api.runBody(PAYLOAD);
  // Assert
  assert.deepEqual(Object.keys(body).sort(), ["alternative", "data", "data2", "group_names"]);
});

test("the alternative uses the API's enum spelling", async () => {
  // Arrange
  const { api } = load();
  api.setCatalogue([ENTRY]);
  // Act
  const body = api.runBody(PAYLOAD);
  // Assert
  assert.equal(body.alternative, "two_sided");
});

test("a one-sided choice reaches a test that lacks it, so that the API refuses it", async () => {
  // Arrange: dropped up to 1.3.0, so the page showed a two-sided p-value under "less"
  const { api } = load();
  api.setCatalogue([{ id: "anova", kind: "groups", required: ["groups"], optional: ["group_names"] }]);
  const payload = { test_name: "anova", groups: [[1, 2], [3, 4]] };
  // Act
  const sent = ["less", "two-sided"].map((side) => api.runBody({ ...payload, alternative: side }).alternative);
  // Assert
  assert.deepEqual(sent, ["less", undefined]);
});

test("group names are trimmed to the samples sent", async () => {
  // Arrange
  const { api } = load();
  api.setCatalogue([ENTRY]);
  // Act
  const body = api.runBody(PAYLOAD);
  // Assert
  assert.deepEqual(body.group_names, ["A", "B"]);
});

test("a success unwraps data", async () => {
  // Arrange
  const { api } = load({ "/api/v1/stats/corrections/run": [true, 200, { data: { n_tests: 2 } }] });
  // Act
  const res = await api.apiV1("/corrections/run", { pvalues: [0.1, 0.2] });
  // Assert
  assert.deepEqual(res.body, { n_tests: 2 });
});

test("a problem becomes {error: detail}", async () => {
  // Arrange
  const problem = { code: "stats.invalid_input", detail: "pvalues must lie in [0, 1]" };
  const { api } = load({ "/api/v1/stats/corrections/run": [false, 400, problem] });
  // Act
  const res = await api.apiV1("/corrections/run", { pvalues: [2] });
  // Assert
  assert.equal(res.body.error, "pvalues must lie in [0, 1]");
});
