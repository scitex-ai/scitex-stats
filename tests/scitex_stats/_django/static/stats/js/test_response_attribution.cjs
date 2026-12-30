// Actual shipped page scripts; every request and result is synthetic. No service/store.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const { pageScripts } = require("./page_scripts.cjs");
const { v1Fetch } = require("./v1_adapter.cjs");
const { JSDOM, VirtualConsole } = require("jsdom");
const leaf = process.env.STATS_TEST_LEAF || path.resolve(__dirname, "../../../../../../src/scitex_stats/_django");
const markup = fs.readFileSync(path.join(leaf, "templates/stats/stats.html"), "utf8")
  .replace(/\{% comment %\}[\s\S]*?\{% endcomment %\}/g, "")
  .replace(/\{%[\s\S]*?%\}/g, "").replace(/\{\{[\s\S]*?\}\}/g, "");
const scripts = pageScripts(leaf);
const complete = "a,b\n1,10\n2,20\n3,30\n";
const incompleteSameValues = "a,b\n1,10\n,\n2,20\n3,30\n";
const recommendation = {
  primary: { test_id: "ttest_rel", label: "Synthetic paired", reason_item: { msg: "Synthetic", args: [] } },
  applicability: [{ test_id: "ttest_rel", label: "Synthetic paired", applicable: true, reason_items: [] }],
  notes: [], decision_path: [], alternatives: [],
};
const result = (label) => ({ test_method: label, formatted: label, provenance: { synthetic: label } });
const runResult = (label) => ({ warning_item: { msg: label, args: [] }, results: [], agreement: { status: "ok", summary_item: { msg: label, args: [] } } });
const plotResult = (label) => ({ svg: `data:image/svg+xml,${label}`, png: `data:image/png,${label}`, plot_spec: { synthetic: label }, figrecipe: { available: false } });
function deferred() {
  let resolve, reject;
  const promise = new Promise((a, b) => { resolve = a; reject = b; });
  return { promise, resolve, reject };
}
function response(body, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => body, blob: async () => new Blob(["synthetic"]),
    arrayBuffer: async () => new Uint8Array([1, 2]).buffer, headers: { get: () => "" } };
}
async function tick() { for (let i = 0; i < 3; i++) await new Promise((r) => setImmediate(r)); }
async function page(t) {
  const navigationAttempts = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on("jsdomError", (error) => {
    if (/navigation/i.test(error.message)) navigationAttempts.push(error.message);
    else throw error;
  });
  const dom = new JSDOM(markup, { url: "https://example.invalid/apps/u/stats/", runScripts: "outside-only", virtualConsole });
  t.after(() => dom.window.close());
  const win = dom.window, document = win.document;
  document.querySelector('meta[name="stx-mount"]').content = "/apps/u/stats";
  document.querySelector("[data-stats-project]").setAttribute("data-stats-project", "synthetic-project");
  const requests = [], routes = new Map(), downloads = [], copies = [];
  win.confirm = () => true;
  win.URL.createObjectURL = () => "blob:synthetic";
  win.URL.revokeObjectURL = () => {};
  win.HTMLAnchorElement.prototype.click = function () { downloads.push({ href: this.href, download: this.download }); };
  document.execCommand = () => { copies.push(document.getElementById("statsJson").textContent); return true; };
  win.fetch = v1Fetch(win, async (url, options = {}) => {
    const key = String(url), request = { url: key, options };
    requests.push(request);
    const route = [...routes.entries()].find(([suffix]) => key.endsWith(suffix));
    if (route) return route[1](request);
    if (key.includes("/api/project-import?")) return response({ name: "synthetic.csv", text: complete });
    if (key.endsWith("/api/recommend-test")) return response(recommendation);
    if (key.endsWith("/api/report/capabilities")) return response({ pdf: true, save_to_files: true });
    if (key.includes("/api/project-save?")) return response({ path: "synthetic/saved.json" });
    return response({ error: "synthetic unavailable" }, false);
  });
  Object.defineProperty(document, "readyState", { value: "complete" });
  win.eval(scripts);
  await tick();
  const ui = { dom, win, document, requests, downloads, copies, routes, navigationAttempts,
    el: (id) => document.getElementById(id),
    sent: (suffix) => requests.filter((r) => r.url.includes(suffix)),
    click(id) { this.el(id).dispatchEvent(new win.Event("click", { bubbles: true })); },
    recalc() {
      // No Calculate button: a manual pick runs immediately, so re-dispatch
      // change on the checked test.
      const checked = document.querySelector('input[name="statsTest"]:checked');
      assert.ok(checked, "a test is checked before recalculation");
      checked.dispatchEvent(new win.Event("change", { bubbles: true }));
    },
    fire(button) { if (button === "statsCalculate") this.recalc(); else this.click(button); },
    change(id, value, event = true) { this.el(id).value = value; if (event) this.el(id).dispatchEvent(new win.Event("change", { bubbles: true })); },
    select(name, event = true) {
      const radio = document.querySelector(`input[name="statsTest"][value="${name}"]`);
      assert.ok(radio); radio.checked = true;
      if (event) radio.dispatchEvent(new win.Event("change", { bubbles: true }));
    },
    edit(event = true) {
      const area = document.querySelector(".stats-group__input"); area.value = "8 9 10";
      if (event) area.dispatchEvent(new win.Event("input", { bubbles: true }));
    },
    async file(text) {
      const file = new win.File([text], "synthetic.csv", { type: "text/csv" });
      const input = this.el("statsCsv");
      Object.defineProperty(input, "files", { configurable: true, value: [file] });
      const done = new Promise((resolve, reject) => {
        const read = win.FileReader.prototype.readAsText;
        win.FileReader.prototype.readAsText = function (...args) {
          win.FileReader.prototype.readAsText = read;
          this.addEventListener("load", resolve, { once: true });
          this.addEventListener("error", reject, { once: true });
          return read.apply(this, args);
        };
      });
      input.dispatchEvent(new win.Event("change")); await done; await tick();
      // Operator 2026-10-24: "Import selected" with every box checked is
      // the old import-everything in one click.
      { const pick = document.getElementById("statsColPick"); if (pick && !pick.hidden) document.getElementById("statsColPickImport").click(); }
    },
    async projectFile(text) {
      routes.set("/api/project-import?project=synthetic-project&name=synthetic.csv", () => response({ text, name: "synthetic.csv" }));
      const b = document.createElement("button"); b.className = "stats-project__import"; b.dataset.file = "synthetic.csv";
      this.el("statsProjectFiles").appendChild(b); b.click(); await tick();
      { const pick = document.getElementById("statsColPick"); if (pick && !pick.hidden) document.getElementById("statsColPickImport").click(); }
    },
    async prepared() {
      await this.file(complete); this.change("statsDesign", "paired"); this.select("ttest_rel");
      // No buttons: input re-derives the recommendation (debounced 500ms),
      // so wait past the debounce instead of clicking a removed button.
      await new Promise((r) => setTimeout(r, 800)); await tick();
      assert.equal(this.el("statsRunAll").hidden, false);
    },
  };
  await ui.prepared();
  // t=0 for request-count assertions: the auto-calculate traffic from the
  // button-free setup above is the product working, not the act under test.
  requests.length = 0;
  return ui;
}

const changes = {
  "input event": (ui) => ui.edit(),
  "silent input": (ui) => ui.edit(false),
  "same-values import/source generation": (ui) => ui.file(incompleteSameValues),
  "same-values complete reimport": (ui) => ui.file(complete),
  "project import": (ui) => ui.projectFile(incompleteSameValues),
  Clear: (ui) => ui.click("statsClear"),
  sample: (ui) => ui.click("statsSample"),
  "test change": (ui) => ui.select("wilcoxon"),
  "silent test change": (ui) => ui.select("wilcoxon", false),
  "design change": (ui) => ui.change("statsDesign", "independent"),
  "scale change": (ui) => ui.change("statsScale", "ordinal"),
  "alternative change": (ui) => ui.change("statsAlt", "less"),
  "population mean change": (ui) => ui.change("statsPopmean", "5"),
  "silent project change": (ui) => ui.document.querySelector("[data-stats-project]").setAttribute("data-stats-project", "other-project"),
  "silent raw formatting change": (ui) => { ui.document.querySelector(".stats-group__input").value += " "; },
  "silent correction method change": (ui) => ui.change("statsCorrMethod", "holm", false),
  "silent posthoc method change": (ui) => ui.change("statsPhMethod", "games_howell", false),
  "silent group label change": (ui) => { ui.document.querySelector(".stats-group__label span").textContent = "Different source group"; },
  "observed config ABA": (ui) => { ui.change("statsAlt", "less"); ui.change("statsAlt", "two-sided"); },
};

test("report save uses the explicitly supplied host Files URL", async (t) => {
  // Arrange
  const ui = await page(t);
  ui.routes.set("/api/report/save", () => response({ saved: "Downloads/fixture.pdf", files_url: "/portable/user-files/" }));
  // Act
  ui.click("statsReportSave"); await tick();
  // Assert
  const status = ui.el("statsReportStatus"), link = status.querySelector("a");
  assert.deepEqual([status.textContent, link?.getAttribute("href")], ["Saved to Files: Downloads/fixture.pdf Open Files", "/portable/user-files/"]);
});

for (const filesUrl of [undefined, null, ""]) {
  test(`report save omits navigation without a host Files URL (${String(filesUrl)})`, async (t) => {
    // Arrange
    const ui = await page(t);
    ui.routes.set("/api/report/save", () => response({ saved: "fixture.pdf", files_url: filesUrl }));
    // Act
    ui.click("statsReportSave"); await tick();
    // Assert
    const status = ui.el("statsReportStatus");
    assert.deepEqual([status.textContent, status.querySelector("a")], ["Saved to Files: fixture.pdf", null]);
  });
}

// Real template anchors and shipped scripts; availability/preventDefault are
// DOM observations, not a claim that JSDOM performs a native browser download.
const downloadActions = [
  ["ordinary click", "click", { button: 0 }],
  ["modifier click", "click", { button: 0, ctrlKey: true }],
  ["shift click", "click", { button: 0, shiftKey: true }],
  ["Enter", "keydown", { key: "Enter" }],
  ["middle auxclick", "auxclick", { button: 1 }],
  ["context menu", "contextmenu", { button: 2 }],
  ["touch pointerdown", "pointerdown", { pointerType: "touch" }],
  ["middle mousedown", "mousedown", { button: 1 }],
];
async function renderedDownload(t) {
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("CURRENT_DOWNLOAD")));
  ui.routes.set("/api/plot", () => response(plotResult("CURRENT_DOWNLOAD")));
  ui.recalc(); await tick();
  assert.ok(ui.el("statsPlotSvg").getAttribute("href"));
  return ui;
}
function activateDownload(ui, id, type, options) {
  const Event = type === "keydown" ? ui.win.KeyboardEvent : ui.win.MouseEvent;
  const event = new Event(type, { ...options, bubbles: true, cancelable: true });
  if (type === "pointerdown") Object.defineProperty(event, "pointerType", { value: options.pointerType });
  ui.el(id).dispatchEvent(event);
  return event;
}
for (const id of ["statsPlotSvg", "statsPlotPng"]) {
  for (const [action, type, options] of downloadActions) {
    test(`${id} permits current ${action} and preserves its rendered href`, async (t) => {
      // Arrange
      const ui = await renderedDownload(t), href = ui.el(id).getAttribute("href");
      // Act
      const event = activateDownload(ui, id, type, options);
      // Assert
      assert.deepEqual([event.defaultPrevented, ui.el(id).hidden, ui.el(id).getAttribute("href")], [false, false, href]);
    });
    test(`${id} blocks ${action} after silent changed raw input`, async (t) => {
      // Arrange
      const ui = await renderedDownload(t); ui.edit(false);
      // Act
      const event = activateDownload(ui, id, type, options);
      // Assert
      assert.deepEqual([event.defaultPrevented, ...["statsPlotSvg", "statsPlotPng"].map((link) => [ui.el(link).hidden, ui.el(link).getAttribute("href")])], [true, [true, null], [true, null]]);
    });
  }
  for (const change of ["silent project change", "alternative change"]) {
    test(`${id} blocks ordinary activation after ${change}`, async (t) => {
      // Arrange
      const ui = await renderedDownload(t);
      if (change === "alternative change") ui.change("statsAlt", "less", false);
      else await changes[change](ui);
      // Act
      const event = activateDownload(ui, id, "click", { button: 0 });
      // Assert
      assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href")], [true, null]);
    });
  }
  test(`${id} cannot relabel an old link as a newer same-context drawing request`, async (t) => {
    // Arrange
    const ui = await renderedDownload(t), pending = deferred();
    ui.routes.set("/api/plot", () => pending.promise);
    ui.recalc(); await tick();
    // Act
    const event = activateDownload(ui, id, "click", { button: 0 });
    // Assert
    assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href")], [true, null]);
  });
  test(`${id} rejects a href that differs from the exact rendered output`, async (t) => {
    // Arrange
    const ui = await renderedDownload(t); ui.el(id).href = "data:image/svg+xml,UNOWNED_OUTPUT";
    // Act
    const event = activateDownload(ui, id, "click", { button: 0 });
    // Assert
    assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href")], [true, null]);
  });
  test(`${id} rejects a superseded Calculate owner before its successor responds`, async (t) => {
    // Arrange
    const ui = await renderedDownload(t), pending = deferred();
    ui.routes.set("/api/run", () => pending.promise); ui.recalc(); await tick();
    // Act
    const event = activateDownload(ui, id, "click", { button: 0 });
    // Assert
    assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href")], [true, null]);
  });
  test(`${id} fails closed if its application owner check is unavailable`, async (t) => {
    // Arrange
    const ui = await renderedDownload(t); ui.win.stxStatsApp.requestCurrent = undefined;
    // Act
    const event = activateDownload(ui, id, "click", { button: 0 });
    // Assert
    assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href")], [true, null]);
  });
  for (const unavailable of ["not callable", "throws", "unknown", "source fields removed"]) {
    test(`${id} prevents default download when ownership ${unavailable}`, async (t) => {
      // Arrange
      const ui = await renderedDownload(t);
      if (unavailable === "not callable") ui.win.stxStatsApp.requestCurrent = "unknown";
      else if (unavailable === "throws") ui.win.stxStatsApp.requestCurrent = () => { throw new Error("unknown owner"); };
      else if (unavailable === "unknown") ui.win.stxStatsApp.requestCurrent = () => "unknown";
      else ui.el("statsGroups").remove();
      // Act
      const event = activateDownload(ui, id, "click", { button: 0 });
      // Assert
      assert.deepEqual([event.defaultPrevented, ui.el(id).getAttribute("href"), ui.el(id).hidden], [true, null, true]);
    });
  }
  test(`${id} permits the fresh replacement after an old download was blocked`, async (t) => {
    // Arrange
    const ui = await renderedDownload(t); ui.edit(false);
    activateDownload(ui, id, "click", { button: 0 });
    await ui.file(complete);
    ui.recalc(); await tick();
    // Act
    const event = activateDownload(ui, id, "click", { button: 0 });
    // Assert
    assert.deepEqual([event.defaultPrevented, ui.el(id).hidden, ui.el(id).getAttribute("href")?.includes("CURRENT_DOWNLOAD")], [false, false, true]);
  });
}

for (const [lane, button, route, sink, body] of [
  ["Calculate", "statsCalculate", "/api/run", "statsJson", result],
  ["Run all", "statsRunAll", "/api/run-all", "statsRunAllOut", runResult],
]) {
  for (const [name, change] of Object.entries(changes)) {
    test(`${lane} discards late success after ${name}`, async (t) => {
      if (lane === "Calculate" && name === "test change") {
        // A manual pick runs immediately, so the change itself opens a newer
        // request: the late first response is still discarded, the newer wins.
        const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
        ui.routes.set(route, () => (++count === 1 ? first : second).promise);
        ui.fire(button); await tick(); assert.equal(count, 1);
        await change(ui); await tick(); assert.equal(count, 2, "manual pick recalculates immediately");
        first.resolve(response(body("OLD_SYNTHETIC_RESULT"))); await tick();
        assert.equal(ui.el(sink).textContent, "", "old result must never repopulate the current sink");
        assert.equal(ui.el("statsResult").hidden, true);
        second.resolve(response(body("CURRENT_SYNTHETIC_RESULT"))); await tick();
        assert.match(ui.el(sink).textContent, /CURRENT_SYNTHETIC_RESULT/);
        return;
      }
      const ui = await page(t), pending = deferred();
      ui.routes.set(route, () => pending.promise);
      ui.fire(button); await tick(); assert.equal(ui.sent(route).length, 1);
      await change(ui); pending.resolve(response(body("OLD_SYNTHETIC_RESULT"))); await tick();
      assert.equal(ui.el(sink).textContent, "", "old result must never repopulate the current sink");
      if (lane === "Calculate") assert.equal(ui.el("statsResult").hidden, true);
      else assert.equal(ui.el(sink).hidden, true);
    });
  }
  for (const failure of ["http", "network"]) {
    test(`${lane} discards late ${failure} error after edit`, async (t) => {
      const ui = await page(t), pending = deferred(); ui.routes.set(route, () => pending.promise);
      ui.fire(button); await tick(); ui.edit();
      if (failure === "http") pending.resolve(response({ error: "OLD_ERROR" }, false));
      else pending.reject(new Error("synthetic failure"));
      await tick(); assert.equal(ui.el(lane === "Calculate" ? "statsError" : sink).textContent, "");
    });
  }
  test(`${lane} accepts unchanged response`, async (t) => {
    const ui = await page(t); ui.routes.set(route, () => response(body("CURRENT_SYNTHETIC_RESULT")));
    ui.fire(button); await tick(); assert.match(ui.el(sink).textContent, /CURRENT_SYNTHETIC_RESULT/);
  });
  test(`${lane} discards stale deferred JSON body`, async (t) => {
    const ui = await page(t), pending = deferred(), res = response({});
    res.json = () => pending.promise; ui.routes.set(route, () => res);
    ui.fire(button); await tick(); ui.change("statsAlt", "greater");
    pending.resolve(body("OLD_BODY")); await tick(); assert.equal(ui.el(sink).textContent, "");
    if (lane === "Run all") assert.equal(ui.el(button).disabled, false, "context invalidation must not leave the sole request busy");
    else {
      // No Calculate button remains, so no busy control can leak; prove the
      // lane is not wedged instead: a fresh request still renders.
      ui.routes.set(route, () => response(body("CURRENT_SYNTHETIC_RESULT")));
      ui.recalc(); await tick();
      assert.match(ui.el(sink).textContent, /CURRENT_SYNTHETIC_RESULT/);
    }
  });
  test(`${lane} competing requests retain newest response and busy ownership`, async (t) => {
    const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
    ui.routes.set(route, () => (++count === 1 ? first : second).promise);
    ui.fire(button); ui.fire(button); await tick(); assert.equal(count, 2);
    first.resolve(response(body("OLD_RESULT"))); await tick();
    if (lane === "Run all") assert.equal(ui.el(button).disabled, true, "older request cannot release newer busy controls");
    assert.equal(ui.el(sink).textContent, "");
    second.resolve(response(body("NEW_RESULT"))); await tick(); assert.match(ui.el(sink).textContent, /NEW_RESULT/);
    if (lane === "Run all") assert.equal(ui.el(button).disabled, false);
  });
  test(`${lane} late older error cannot replace newest success`, async (t) => {
    const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
    ui.routes.set(route, () => (++count === 1 ? first : second).promise);
    ui.fire(button); ui.fire(button); await tick(); second.resolve(response(body("NEW_RESULT"))); await tick();
    first.resolve(response({ error: "OLD_ERROR" }, false)); await tick();
    assert.match(ui.el(sink).textContent, /NEW_RESULT/);
    if (lane === "Calculate") assert.equal(ui.el("statsError").textContent, "");
  });
}

for (const action of ["statsSaveResults", "statsSaveProvenance", "statsCopy"]) {
  for (const silent of [false, true]) {
    test(`${action} refuses rendered old result after ${silent ? "silent" : "observed"} edit`, async (t) => {
      const ui = await page(t); ui.routes.set("/api/run", () => response(result("OLD_RESULT")));
      ui.recalc(); await tick(); assert.match(ui.el("statsJson").textContent, /OLD_RESULT/);
      ui.edit(!silent); ui.click(action); await tick();
      assert.equal(ui.sent("/api/project-save?").length, 0); assert.equal(ui.copies.length, 0);
      assert.equal(ui.el("statsJson").textContent, "");
    });
  }
}

for (const action of ["statsReportPdf", "statsReportSave"]) {
  const route = action === "statsReportPdf" ? "/api/report/pdf" : "/api/report/save";
  for (const stage of ["fetch", "body"]) {
    test(`${action} discards stale ${stage} response without download/saved link`, async (t) => {
      const ui = await page(t), pending = deferred();
      const res = response({ saved: "OLD_REPORT", files_url: "/old-files/" });
      if (stage === "body") res[action === "statsReportPdf" ? "blob" : "json"] = () => pending.promise;
      ui.routes.set(route, () => stage === "fetch" ? pending.promise : res);
      ui.click(action); await tick(); ui.edit();
      pending.resolve(stage === "fetch" ? res : action === "statsReportPdf" ? new Blob(["old"]) : { saved: "OLD_REPORT", files_url: "/old-files/" });
      await tick(); assert.equal(ui.downloads.length, 0); assert.equal(ui.el("statsReportStatus").textContent, "");
      assert.equal(ui.el("statsReportStatus").querySelector("a"), null);
    });
  }
  test(`${action} accepts unchanged response`, async (t) => {
    const ui = await page(t); ui.routes.set(route, () => response({ saved: "CURRENT_REPORT", files_url: "/current-files/" }));
    ui.click(action); await tick();
    if (action === "statsReportPdf") assert.equal(ui.downloads.length, 1);
    else assert.match(ui.el("statsReportStatus").textContent, /CURRENT_REPORT/);
  });
  for (const [failure, stage] of [["http", "fetch"], ["http", "body"], ["network", "fetch"]]) {
    test(`${action} discards late ${failure}/${stage} error and releases controls`, async (t) => {
      const ui = await page(t), pending = deferred(), res = response({ error: "OLD_REPORT_ERROR" }, false);
      if (stage === "body") res.json = () => pending.promise;
      ui.routes.set(route, () => stage === "fetch" ? pending.promise : res);
      ui.click(action); await tick(); ui.change("statsPhMethod", "games_howell");
      if (failure === "network") pending.reject(new Error("synthetic failure"));
      else pending.resolve(stage === "body" ? { error: "OLD_REPORT_ERROR" } : res);
      await tick(); assert.equal(ui.el("statsReportStatus").textContent, "");
      assert.equal(ui.el("statsReportPdf").disabled, false); assert.equal(ui.el("statsReportSave").disabled, false);
    });
  }
  test(`${action} competing requests keep newest response and busy controls`, async (t) => {
    const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
    ui.routes.set(route, () => (++count === 1 ? first : second).promise);
    ui.click(action); ui.click(action); await tick();
    first.resolve(response({ saved: "OLD_REPORT" })); await tick();
    assert.equal(ui.el(action).disabled, true); assert.equal(ui.downloads.length, 0);
    assert.doesNotMatch(ui.el("statsReportStatus").textContent, /OLD_REPORT/);
    second.resolve(response({ saved: "NEW_REPORT" })); await tick(); assert.equal(ui.el(action).disabled, false);
    if (action === "statsReportPdf") assert.equal(ui.downloads.length, 1);
    else assert.match(ui.el("statsReportStatus").textContent, /NEW_REPORT/);
  });
}

for (const [button, route, sink, option, body] of [
  ["statsCorrect", "/api/correct", "statsCorrOut", "statsCorrMethod", { results: [{ p_apa: "OLD", p_adjusted_apa: "OLD", rejected: false }] }],
  ["statsPosthoc", "/api/posthoc", "statsPhOut", "statsPhMethod", { comparisons: [{ group_i: "OLD", group_j: "OLD", p_apa: "OLD" }] }],
]) {
  for (const failure of [false, true]) {
    test(`${button} discards stale ${failure ? "error" : "success"} after method change`, async (t) => {
      const ui = await page(t), pending = deferred(); ui.change("statsCorrP", "0.01 0.2");
      // A named method: the automatic one waits for a three-group test.
      if (option === "statsPhMethod") ui.change(option, "tukey");
      ui.routes.set(route, () => pending.promise); ui.fire(button); await tick(); assert.equal(ui.sent(route).length, 1);
      ui.change(option, option === "statsCorrMethod" ? "holm" : "games_howell");
      if (failure) pending.reject(new Error("synthetic")); else pending.resolve(response(body));
      await tick(); assert.equal(ui.el(sink).textContent, "");
    });
  }
}

for (const action of ["statsSaveResults", "statsSaveProvenance", "statsSaveConfig"]) {
  for (const failure of [false, true]) {
    test(`${action} suppresses delayed ${failure ? "error" : "acknowledgement"} after project change`, async (t) => {
      const ui = await page(t), pending = deferred(); ui.routes.set("/api/run", () => response(result("CURRENT_RESULT")));
      ui.recalc(); await tick();
      ui.routes.set("/api/project-save?project=synthetic-project", () => pending.promise);
      ui.click(action); await tick(); assert.equal(ui.sent("/api/project-save?").length, 1, "valid source save was already dispatched");
      ui.document.querySelector("[data-stats-project]").setAttribute("data-stats-project", "other-project");
      if (failure) pending.reject(new Error("synthetic")); else pending.resolve(response({ path: "OLD_PATH" }));
      await tick(); assert.equal(ui.el("statsSaveStatus").textContent, "");
      assert.equal(ui.sent("/api/project-save?").length, 1, "no replacement write is issued");
    });
  }
}

test("copy fallback cannot copy old output after deferred clipboard failure and edit", async (t) => {
  const ui = await page(t), pending = deferred();
  Object.defineProperty(ui.win, "isSecureContext", { value: true });
  ui.win.ClipboardItem = class { constructor(value) { this.value = value; } };
  Object.defineProperty(ui.win.navigator, "clipboard", { value: { write: () => pending.promise } });
  ui.routes.set("/api/run", () => response(result("OLD_RESULT"))); ui.recalc(); await tick();
  ui.click("statsCopy"); await tick(); ui.edit(); pending.reject(new Error("synthetic clipboard failure")); await tick();
  assert.equal(ui.copies.length, 0); assert.equal(ui.el("statsCopyStatus").textContent, "");
});

test("late plot response cannot create savable old plot after edit", async (t) => {
  const ui = await page(t), pending = deferred();
  ui.routes.set("/api/run", () => response(result("OLD_RESULT")));
  ui.routes.set("/api/plot", () => pending.promise);
  ui.recalc(); await tick(); assert.equal(ui.sent("/api/plot").length, 1);
  ui.edit(); pending.resolve(response(plotResult("OLD_PLOT"))); await tick();
  assert.equal(ui.el("statsPlotImg").hidden, true); assert.equal(ui.win.stxStatsPlot.spec(), null);
  ui.click("statsSavePlot"); await tick(); assert.equal(ui.sent("/api/project-save?").length, 0);
});

test("competing plots discard older success without replacing newer spec", async (t) => {
  const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
  ui.routes.set("/api/plot", () => (++count === 1 ? first : second).promise);
  ui.win.stxStatsPlot.draw({ groups: [[1], [2]] }); ui.win.stxStatsPlot.draw({ groups: [[1], [2]] }); await tick();
  second.resolve(response(plotResult("NEW_PLOT"))); await tick(); first.resolve(response(plotResult("OLD_PLOT"))); await tick();
  assert.equal(ui.win.stxStatsPlot.spec().synthetic, "NEW_PLOT"); assert.match(ui.el("statsPlotImg").src, /NEW_PLOT/);
});

for (const failure of [false, true]) {
  test(`FigRecipe old plot ${failure ? "error" : "success"} cannot affect newer same-context plot`, async (t) => {
    const ui = await page(t), pending = deferred(); let count = 0;
    ui.routes.set("/api/run", () => response(result("CURRENT_RESULT")));
    ui.routes.set("/api/plot", () => response({ ...plotResult(++count === 1 ? "PLOT_A" : "PLOT_B"),
      figrecipe: { available: true, import_url: "/synthetic-figrecipe-import", open_url: "/synthetic-figrecipe-open" } }));
    ui.routes.set("/synthetic-figrecipe-import", () => pending.promise);
    ui.recalc(); await tick(); assert.equal(ui.win.stxStatsPlot.spec().synthetic, "PLOT_A");
    ui.click("statsOpenFigrecipe"); await tick();
    assert.equal(JSON.parse(ui.sent("synthetic-figrecipe-import")[0].options.body).spec.synthetic, "PLOT_A");
    ui.recalc(); await tick(); assert.equal(ui.win.stxStatsPlot.spec().synthetic, "PLOT_B");
    if (failure) pending.reject(new Error("synthetic old import failure"));
    else pending.resolve(response({ recipe_path: "old-plot-a.yaml" }));
    await tick(); assert.equal(ui.navigationAttempts.length, 0, "old import cannot navigate using a newer plot's ownership");
    assert.equal(ui.el("statsPlotStatus").textContent, "", "old error cannot replace newer plot status");
    assert.equal(ui.el("statsOpenFigrecipe").disabled, false);
  });
}

test("FigRecipe unchanged current plot import can navigate", async (t) => {
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("CURRENT_RESULT")));
  ui.routes.set("/api/plot", () => response({ ...plotResult("CURRENT_PLOT"),
    figrecipe: { available: true, import_url: "/synthetic-figrecipe-import", open_url: "/synthetic-figrecipe-open" } }));
  ui.routes.set("/synthetic-figrecipe-import", () => response({ recipe_path: "current.yaml" }));
  ui.recalc(); await tick(); ui.click("statsOpenFigrecipe"); await tick();
  assert.equal(ui.navigationAttempts.length, 1, "JSDOM observes the actual current navigation attempt");
});

test("old image save cannot fall back to a newer plot after data/context replacement", async (t) => {
  const ui = await page(t), pending = deferred();
  ui.routes.set("/api/run", () => response(result("OLD_RESULT"))); ui.routes.set("/api/plot", () => response(plotResult("OLD_PLOT")));
  ui.recalc(); await tick();
  ui.routes.set("data:image/png,OLD_PLOT", () => pending.promise); ui.click("statsSavePlot"); await tick();
  await ui.file(complete);
  ui.routes.set("/api/run", () => response(result("NEW_RESULT"))); ui.routes.set("/api/plot", () => response(plotResult("NEW_PLOT")));
  ui.recalc(); await tick(); assert.equal(ui.win.stxStatsPlot.spec().synthetic, "NEW_PLOT");
  pending.resolve(response({})); await tick(); assert.equal(ui.sent("/api/project-save?").length, 0);
});

test("Save plot says that the plot is still being drawn, and asks for one after a failure", async (t) => {
  const ui = await page(t), pending = deferred();
  ui.routes.set("/api/run", () => response(result("CURRENT_RESULT"))); ui.routes.set("/api/plot", () => pending.promise);
  ui.recalc(); await tick(); ui.click("statsSavePlot"); await tick();
  assert.equal(ui.el("statsSaveStatus").textContent, "Drawing plot…");
  pending.reject(new Error("synthetic plot failure")); await tick(); ui.click("statsSavePlot"); await tick();
  assert.equal(ui.el("statsSaveStatus").textContent, "Draw a plot first.");
});

test("newer Save plot request prevents older image await dispatch", async (t) => {
  const ui = await page(t), first = deferred(), second = deferred(); let count = 0;
  ui.routes.set("/api/run", () => response(result("CURRENT_RESULT"))); ui.routes.set("/api/plot", () => response(plotResult("CURRENT_PLOT")));
  ui.recalc(); await tick();
  ui.routes.set("data:image/png,CURRENT_PLOT", () => (++count === 1 ? first : second).promise);
  ui.click("statsSavePlot"); ui.click("statsSavePlot"); await tick();
  second.resolve(response({})); await tick(); assert.equal(ui.sent("/api/project-save?").length, 1);
  first.resolve(response({})); await tick(); assert.equal(ui.sent("/api/project-save?").length, 1);
});

for (const stage of ["fetch", "body"]) {
  test(`Save plot refuses old bytes after ${stage} await and project change`, async (t) => {
    const ui = await page(t), pending = deferred();
    ui.routes.set("/api/run", () => response(result("CURRENT_RESULT")));
    ui.routes.set("/api/plot", () => response(plotResult("CURRENT_PLOT")));
    ui.recalc(); await tick(); assert.equal(ui.el("statsPlotPng").hidden, false);
    const res = response({}); if (stage === "body") res.arrayBuffer = () => pending.promise;
    ui.routes.set("data:image/png,CURRENT_PLOT", () => stage === "fetch" ? pending.promise : res);
    ui.click("statsSavePlot"); await tick();
    ui.document.querySelector("[data-stats-project]").setAttribute("data-stats-project", "other-project");
    pending.resolve(stage === "fetch" ? res : new Uint8Array([1, 2]).buffer); await tick();
    assert.equal(ui.sent("/api/project-save?").length, 0, "old image cannot be assigned to changed project");
  });
}

// ---- automatic post-hoc (operator 2026-11-29) ------------------------------
const autoPosthoc = {
  ran: true, method: "games_howell", label: "Games–Howell", correction: "SYNTHETIC_CORRECTION",
  reason: "SYNTHETIC_REASON", comparisons: [{ group_i: "Group 1", group_j: "Group 2", p_apa: "< .001", significant: true }],
};

async function threeGroups(ui) {
  ui.click("statsClear"); ui.click("statsAddGroup");
  const boxes = ui.document.querySelectorAll(".stats-group__input");
  ["1 2 3 4", "5 6 7 8", "9 10 11 12"].forEach((values, i) => {
    boxes[i].value = values; boxes[i].dispatchEvent(new ui.win.Event("input", { bubbles: true }));
  });
  ui.change("statsDesign", "independent"); await tick();
}

test("a three-group ANOVA result runs the automatic post-hoc", async (t) => {
  const ui = await page(t);
  await threeGroups(ui);
  ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
  ui.routes.set("/api/posthoc", () => response(autoPosthoc));
  ui.select("anova"); await tick(); await tick();
  const sent = ui.sent("/api/posthoc");
  assert.equal(sent.length, 1);
  assert.deepEqual(JSON.parse(sent[0].options.body).method, "auto");
});

test("the automatic post-hoc tells the omnibus test it follows", async (t) => {
  const ui = await page(t);
  await threeGroups(ui);
  ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
  ui.routes.set("/api/posthoc", () => response(autoPosthoc));
  ui.select("kruskal"); await tick(); await tick();
  assert.equal(JSON.parse(ui.sent("/api/posthoc")[0].options.body).omnibus, "kruskal");
});

test("the automatic post-hoc shows its method, correction and comparisons", async (t) => {
  const ui = await page(t);
  await threeGroups(ui);
  ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
  ui.routes.set("/api/posthoc", () => response(autoPosthoc));
  ui.select("anova"); await tick(); await tick();
  assert.match(ui.el("statsPhInfo").textContent, /Games–Howell.*SYNTHETIC_CORRECTION/);
  assert.match(ui.el("statsPhOut").textContent, /Group 1 – Group 2/);
});

test("a two-group test requests no post-hoc", async (t) => {
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("PAIRED_RESULT")));
  ui.recalc(); await tick(); await tick();
  assert.equal(ui.sent("/api/posthoc").length, 0);
});

test("a stale automatic post-hoc is discarded after a data change", async (t) => {
  const ui = await page(t), pending = deferred();
  await threeGroups(ui);
  ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
  ui.routes.set("/api/posthoc", () => pending.promise);
  ui.select("anova"); await tick(); await tick();
  ui.change("statsAlt", "less");
  pending.resolve(response(autoPosthoc)); await tick();
  assert.equal(ui.el("statsPhOut").textContent, "");
});

test("the methods paragraph renders for the current result", async (t) => {
  // Arrange
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("METHODS_RESULT")));
  ui.routes.set("/api/methods-text", () => response({ plain: "METHODS_PARAGRAPH", segments: [], html: "METHODS_PARAGRAPH" }));
  // Act
  ui.recalc(); await tick(); await tick(); await tick();
  // Assert
  assert.equal(ui.el("statsMethodsText").textContent, "METHODS_PARAGRAPH");
  assert.equal(ui.el("statsMethods").hidden, false);
});

test("the methods request names the primary test and design", async (t) => {
  // Arrange
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("METHODS_REQUEST")));
  ui.routes.set("/api/methods-text", () => response({ plain: "ok", segments: [], html: "ok" }));
  // Act
  ui.select("wilcoxon"); await tick(); await tick(); await tick();
  // Assert
  const sent = ui.sent("/api/methods-text");
  assert.equal(sent.length, 1);
  assert.deepEqual(JSON.parse(sent[0].options.body).primary, "wilcoxon");
  assert.equal(JSON.parse(sent[0].options.body).design, "within");
});

test("a methods failure leaves the result standing", async (t) => {
  // Arrange
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("METHODS_STANDING")));
  // Act: no /api/methods-text route, so the adapter answers synthetic-unavailable
  ui.recalc(); await tick(); await tick(); await tick();
  // Assert
  assert.equal(ui.el("statsMethods").hidden, true);
  assert.match(ui.el("statsResultTitle").textContent, /METHODS_STANDING/);
});

test("the methods copy button copies the paragraph", async (t) => {
  // Arrange
  const ui = await page(t);
  ui.routes.set("/api/run", () => response(result("METHODS_COPY")));
  ui.routes.set("/api/methods-text", () => response({ plain: "METHODS_COPY_TEXT", segments: [], html: "METHODS_COPY_TEXT" }));
  ui.recalc(); await tick(); await tick(); await tick();
  const written = [];
  ui.win.navigator.clipboard = { writeText: async (text) => { written.push(text); } };
  Object.defineProperty(ui.win, "isSecureContext", { value: true, configurable: true });
  // Act
  ui.click("statsMethodsCopy"); await tick();
  // Assert
  assert.deepEqual(written, ["METHODS_COPY_TEXT"]);
  assert.equal(ui.el("statsMethodsCopyStatus").textContent, "Copied");
});

for (const [design, sent] of [["paired", "within"], ["independent", "between"]]) {
  test(`the figure is asked for with the design, and leaves the method to the server (${design})`, async (t) => {
    const ui = await page(t);
    await threeGroups(ui);
    ui.change("statsDesign", design); await tick();
    ui.routes.set("/api/run", () => response(result("FRIEDMAN_RESULT")));
    ui.routes.set("/api/plot", () => response(plotResult("PLOT")));
    ui.select("friedman"); await tick(); await tick();
    const body = JSON.parse(ui.sent("/api/plot").at(-1).options.body);
    assert.deepEqual([body.design, body.posthoc], [sent, "auto"]);
  });
}

for (const [design, sent] of [["paired", "within"], ["independent", "between"]]) {
  test(`the automatic post-hoc is asked for with the design (${design})`, async (t) => {
    const ui = await page(t);
    await threeGroups(ui);
    ui.change("statsDesign", design); await tick();
    ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
    ui.routes.set("/api/posthoc", () => response({ ran: false, reason: "SYNTHETIC_REASON", comparisons: [] }));
    ui.select("anova"); await tick(); await tick();
    const body = JSON.parse(ui.sent("/api/posthoc").at(-1).options.body);
    assert.deepEqual([body.design, ui.el("statsPhInfo").textContent], [sent, "SYNTHETIC_REASON"]);
  });
}

for (const [test_name, method, said] of [
  ["anova", "tukey", "The figure shows this comparison. The report keeps the one that fits the test by rule."],
  ["kruskal", "tukey", "This comparison does not fit the selected test: figure and report show the one that does."],
]) {
  test(`a comparison chosen by hand after ${test_name} is sent with the figure, and the page says what shows it`, async (t) => {
    const ui = await page(t);
    await threeGroups(ui);
    ui.routes.set("/api/run", () => response(result("RESULT")));
    ui.routes.set("/api/posthoc", () => response({ comparisons: [] }));
    ui.select(test_name); await tick(); await tick();
    ui.change("statsPhMethod", method); await tick(); await tick();
    ui.select(test_name); await tick(); await tick();
    ui.click("statsPosthoc"); await tick(); await tick();
    const body = JSON.parse(ui.sent("/api/plot").at(-1).options.body);
    assert.deepEqual([body.posthoc, ui.el("statsPhInfo").textContent], [method, said]);
  });
}

test("the table shows the stars of a pair once", async (t) => {
  const ui = await page(t);
  await threeGroups(ui);
  ui.routes.set("/api/run", () => response(result("ANOVA_RESULT")));
  ui.routes.set("/api/posthoc", () => response({ comparisons: [
    { group_i: "a", group_j: "b", p_apa: "< .001", pstars: "***", significant: true },
    { group_i: "a", group_j: "c", p_apa: "= .020", significant: true },
  ] }));
  ui.select("anova"); await tick(); await tick();
  const cells = [...ui.el("statsPhOut").querySelectorAll("td")].map((c) => c.textContent.trim());
  assert.deepEqual(cells.filter((c) => c.startsWith("p")), ["p < .001 ***", "p = .020 *"]);
});
