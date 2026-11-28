// The leaf's page scripts, in the order stats.html loads them, as one source.
// Tests read the template instead of a hand-kept list, so a new script file
// cannot be missing from the synthetic page.
const fs = require("node:fs");
const path = require("node:path");

function pageScripts(leaf, { exclude = [] } = {}) {
  const html = fs.readFileSync(path.join(leaf, "templates/stats/stats.html"), "utf8");
  const names = [...html.matchAll(/app_static 'stats\/js\/([\w.-]+\.js)'/g)]
    .map((match) => match[1])
    .filter((name) => !exclude.includes(name));
  return names
    .map((name) => fs.readFileSync(path.join(leaf, "static/stats/js", name), "utf8"))
    .join("\n");
}

module.exports = { pageScripts };
