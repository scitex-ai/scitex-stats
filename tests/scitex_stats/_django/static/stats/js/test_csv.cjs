const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.resolve(
  __dirname, "../../../../../../src/scitex_stats/_django/static/stats/js/csv.js",
), "utf8");

test("the CSV parser avoids lookbehind for older Safari", () => {
  assert.equal(/\(\?<[=!]/.test(source), false);
});

test("mixed record endings preserve carriage returns inside quoted cells", () => {
  const window = {};
  vm.runInNewContext(source, { window });
  const { csvLines } = window.stxStatsCsv;
  const csv = '"A\rB",1\r"C""D\rE",2\nF"G,3\rH,4\r\n';
  assert.deepEqual(Array.from(csvLines(csv)), [
    '"A\rB",1', '"C""D\rE",2', 'F"G,3', "H,4",
  ]);
});
