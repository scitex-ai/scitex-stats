// SciTeX Statistics: Data | Test | Results over the scitex-stats API.
// Classic script sharing STX_MOUNT with stx-mount.js (loaded first).

(function () {
  "use strict";

  // Helpers split into text.js, tests-data.js, csv.js and api.js (loaded first).
  var TXT = window.stxStatsText;
  var _ = TXT._, fmt = TXT.fmt, setSegments = TXT.setSegments, T = TXT.T, S = TXT.S;
  var withSymbol = TXT.withSymbol, translated = TXT.translated;
  var DATA = window.stxStatsData;
  var TESTS = DATA.TESTS, CATEGORY_LABELS = DATA.CATEGORY_LABELS;
  var SAMPLE = DATA.SAMPLE, SAMPLE_COUNTS = DATA.SAMPLE_COUNTS;
  var CSV = window.stxStatsCsv;
  var parseNumbers = CSV.parseNumbers, splitLine = CSV.splitLine;
  var API = window.stxStatsApi;
  var api = API.api, apiV1 = API.apiV1;
  var TABLES = window.stxStatsTables;
  var rows = TABLES.rows, descriptives = TABLES.descriptives;

  var $ = function (id) { return document.getElementById(id); };

  // ---- Data -------------------------------------------------------------
  // Import alignment is a property of the SOURCE rows, not equal array lengths.
  // No omission policy is chosen here: any discarded data cell is uncertain.
  var rowIntegrity = { status: "manual", reason: "new-manual-input", source: "manual" };
  var importedSnapshot = null;
  var ROW_DEPENDENT = { ttest_rel: 1, wilcoxon: 1, pearson: 1, spearman: 1, kendall: 1, friedman: 1, anova_rm: 1 };

  function boxTexts() {
    return Array.prototype.map.call(
      $("statsGroups").querySelectorAll(".stats-group__input"),
      function (area) { return area.value; }
    );
  }

  function groupSnapshot() { return JSON.stringify(boxTexts()); }

  function invalidateImportedRows() {
    if (rowIntegrity.source === "csv") {
      rowIntegrity = { status: "uncertain", reason: "edited-or-restored-data", source: "csv" };
      importedSnapshot = null;
    }
    // Operator 2026-10-24: the preview is the file's record — edited boxes
    // no longer match it, so it hides instead of describing stale data.
    hidePreview();
    document.dispatchEvent(new CustomEvent("stats:data-change"));
  }

  function currentRowIntegrity() {
    // Also catches form restoration/programmatic edits which emit no input event.
    if (importedSnapshot !== null && importedSnapshot !== groupSnapshot()) invalidateImportedRows();
    return { status: rowIntegrity.status, reason: rowIntegrity.reason, source: rowIntegrity.source };
  }

  function rowIntegrityError(testName, design) {
    var integrity = currentRowIntegrity();
    if ((ROW_DEPENDENT[testName] || design === "within") && integrity.status === "uncertain") {
      return _("This analysis needs matching source rows. Imported data contain missing or invalid cells, or have changed. Reload a complete CSV or TSV file with one observation per row.");
    }
    if ((ROW_DEPENDENT[testName] || design === "within") && boxTexts().some(function (text) { return CSV.leftOut(text).gap; })) {
      return _("This analysis compares the values pair by pair, and a box holds an empty place or a word instead of a number. Leaving it out would shift the pairs. Remove the whole pair from every box, or import the table as a file.");
    }
    return "";
  }

  // A long table brings the names of its groups; a box filled by hand is "Group n".
  function groupName(i) {
    var row = $("statsGroups").children[i];
    return (row && row.dataset.groupName) || fmt(_("Group %s"), [i + 1]);
  }

  // What the values are, from the header of an imported long table ("" = not known).
  var valueTitle = "";
  function valueName() { return valueTitle; }

  function addGroup(values, givenName) {
    var wrap = $("statsGroups");
    var i = wrap.children.length;
    var row = document.createElement("div");
    row.className = "stats-group";
    if (givenName) row.dataset.groupName = givenName;
    var label = document.createElement("label");
    label.className = "stats-group__label";
    var name = document.createElement("span");
    name.textContent = givenName || fmt(_("Group %s"), [i + 1]);
    var count = document.createElement("span");
    count.className = "stats-group__count";
    var area = document.createElement("textarea");
    area.rows = 3;
    area.className = "stats-group__input";
    area.placeholder = "1.2 3.4 5.6";
    area.value = values ? values.join(" ") : "";
    var remove = document.createElement("button");
    remove.type = "button";
    remove.className = "stats-btn stats-btn--ghost stats-group__remove";
    remove.setAttribute("aria-label", _("Remove group"));
    remove.textContent = "×";
    remove.addEventListener("click", function () {
      invalidateImportedRows();
      row.remove();
      renumber();
    });
    function updateCount() {
      var segments = withSymbol(fmt(_("n = %s"), [parseNumbers(area.value).length]), "n");
      var words = CSV.leftOut(area.value).words;
      // Say what is not counted; a long list is cut after three words.
      if (words.length) segments.push(T(" · " + fmt(_("not a number: %s"), [words.slice(0, 3).map(function (word) { return word.slice(0, 20); }).join(", ") + (words.length > 3 ? " …" : "")])));
      var apart = CSV.takenApart(area.value);
      if (apart) segments.push(T(" · " + fmt(_("%s counted as %s values"), [apart.word.slice(0, 20), apart.values])));
      setSegments(count, segments);
    }
    area.addEventListener("input", function () {
      invalidateImportedRows();
      updateCount();
    });
    label.append(name, count);
    row.append(label, remove, area);
    wrap.appendChild(row);
    updateCount();
  }

  function renumber() {
    Array.prototype.forEach.call($("statsGroups").children, function (row, i) {
      row.querySelector(".stats-group__label span").textContent = groupName(i);
    });
  }

  function readGroups() {
    return Array.prototype.map.call(
      $("statsGroups").querySelectorAll(".stats-group__input"),
      function (area) { return parseNumbers(area.value); }
    );
  }

  function setGroups(groups, integrity, names, title) {
    valueTitle = title || "";
    $("statsGroups").innerHTML = "";
    groups.forEach(function (g, i) { addGroup(g, names && names[i]); });
    if (groups.length < 2) addGroup();
    rowIntegrity = integrity || { status: "manual", reason: "new-manual-input", source: "manual" };
    importedSnapshot = integrity ? groupSnapshot() : null;
    document.dispatchEvent(new CustomEvent("stats:data-change"));
  }

  // True when the user has typed or loaded something the sample would replace.
  function hasUserData() {
    return Array.prototype.some.call(
      $("statsGroups").querySelectorAll(".stats-group__input"),
      function (area) { return area.value.trim() !== ""; }
    );
  }

  // Responses belong to the exact inputs that dispatched them, and to the
  // latest request for their output. This is page-local ownership, not stored
  // source-row proof. Raw values catch silent edits; events also catch ABA
  // imports/options even when the visible values return to their old state.
  var analysisGeneration = 0;
  var analysisKey = null;
  var requestSequences = Object.create(null);
  var resultOwner = null;

  function clearResult() {
    resultOwner = null;
    lastPlain = "";
    lastApaHtml = "";
    ["statsJson", "statsFormatted", "statsResultTitle", "statsResultRows", "statsDescHead", "statsDescRows"].forEach(function (id) {
      $(id).textContent = "";
    });
    $("statsResult").hidden = true;
    $("statsCopy").hidden = true;
    $("statsDescTable").hidden = true;
    $("statsEmpty").hidden = $("statsSummary") && !$("statsSummary").hidden;
    showCopyState("idle");
  }

  function invalidateAnalysis() {
    analysisGeneration += 1;
    analysisKey = null;
    clearResult();
    ["statsRunAllOut", "statsCorrOut", "statsPhOut"].forEach(function (id) { $(id).textContent = ""; });
    $("statsRunAllOut").hidden = true;
    showError("");
    setSaveStatus("");
    document.dispatchEvent(new CustomEvent("stats:analysis-change"));
  }

  function currentAnalysisKey() {
    var integrity = currentRowIntegrity();
    var checked = document.querySelector('input[name="statsTest"]:checked');
    var key = JSON.stringify({
      groups: groupSnapshot(), project: projectId(), test: checked ? checked.value : null,
      group_names: Array.prototype.map.call($("statsGroups").querySelectorAll(".stats-group__label span"), function (label) { return label.textContent; }),
      options: ["statsDesign", "statsScale", "statsAlt", "statsPopmean", "statsCorrP", "statsCorrMethod", "statsPhMethod"].map(function (id) {
        return $(id) ? $(id).value : null;
      }),
      row_integrity: integrity,
    });
    if (analysisKey !== null && analysisKey !== key) invalidateAnalysis();
    analysisKey = key;
    return key;
  }

  function beginRequest(lane) {
    var key = currentAnalysisKey();
    requestSequences[lane] = (requestSequences[lane] || 0) + 1;
    return { generation: analysisGeneration, key: key, lane: lane, sequence: requestSequences[lane] };
  }

  function requestLatest(owner) {
    return !!owner && requestSequences[owner.lane] === owner.sequence;
  }

  function requestCurrent(owner) {
    var key = currentAnalysisKey();
    return requestLatest(owner) && owner.generation === analysisGeneration && owner.key === key;
  }

  function lastResult() {
    if (!requestCurrent(resultOwner)) return null;
    var pre = $("statsJson");
    if (!pre || !pre.textContent.trim()) return null;
    try { return JSON.parse(pre.textContent); } catch (e) { return null; }
  }

  // ---- Test -------------------------------------------------------------
  function selectedTest() {
    var checked = document.querySelector('input[name="statsTest"]:checked');
    return checked ? TESTS.find(function (t) { return t.name === checked.value; }) : null;
  }

  function renderTests(available) {
    var box = $("statsTests");
    box.innerHTML = "";
    var lastCat = null;
    TESTS.forEach(function (t, i) {
      if (available && available.indexOf(t.name) < 0) return;
      if (t.cat !== lastCat) {
        var h = document.createElement("div");
        h.className = "stats-tests__cat";
        h.textContent = CATEGORY_LABELS[t.cat] || t.cat;
        box.appendChild(h);
        lastCat = t.cat;
      }
      var label = document.createElement("label");
      label.className = "stats-test";
      var input = document.createElement("input");
      input.type = "radio";
      input.name = "statsTest";
      input.value = t.name;
      if (i === 0) input.checked = true;
      input.addEventListener("change", syncOptions);
      var text = document.createElement("span");
      setSegments(text, withSymbol(t.label, t.sym));
      label.append(input, text);
      box.appendChild(label);
    });
    syncOptions();
  }

  function syncOptions() {
    var t = selectedTest();
    $("statsPopmeanWrap").hidden = !t || t.name !== "ttest_1samp";
  }

  function showError(message) {
    var el = $("statsError");
    el.textContent = message || "";
    el.hidden = !message;
    if (message && window.stxPanes) window.stxPanes.show("test", "stats");
  }

  function buildPayload(test, groups) {
    var alignmentError = rowIntegrityError(test.name);
    if (alignmentError) return alignmentError;
    var filled = groups.filter(function (g) { return g.length; });
    var payload = { test_name: test.name, alternative: $("statsAlt").value, group_names: [] };
    groups.forEach(function (g, i) { if (g.length) payload.group_names.push(groupName(i)); });
    if (test.kind === "one") {
      if (filled.length < 1) return _("Enter at least one group of numbers.");
      payload.data = filled[0];
      if (test.name === "ttest_1samp") payload.popmean = Number($("statsPopmean").value) || 0;
    } else if (test.kind === "two" || test.kind === "paired") {
      if (filled.length < 2) return _("This test needs two groups.");
      if (test.kind === "paired" && filled[0].length !== filled[1].length)
        return _("Paired tests need both groups to have the same number of values.");
      payload.data = filled[0];
      payload.data2 = filled[1];
    } else {
      if (filled.length < 2) return _("This test needs at least two groups.");
      payload.groups = filled;
    }
    return payload;
  }

  async function calculate() {
    var test = selectedTest();
    if (!test) return showError(_("Pick a test."));
    var payload = buildPayload(test, readGroups());
    if (typeof payload === "string") return showError(payload);
    var request = beginRequest("calculate");
    clearResult();
    if (window.stxStatsPlot && window.stxStatsPlot.invalidate) window.stxStatsPlot.invalidate();
    showError("");
    var btn = $("statsCalculate");
    if (btn) btn.disabled = true;
    try {
      var r = await API.runTest(payload);
      if (!requestCurrent(request)) return;
      if (!r.ok) return showError((r.body && r.body.error) || fmt(_("Request failed (HTTP %s)."), [r.status]));
      renderResult(test, r.body, request);
      // tools.js runs the post-hoc that fits this result (automatic mode).
      document.dispatchEvent(new CustomEvent("stats:test-result"));
      if (window.stxStatsPlot) window.stxStatsPlot.draw(payload, request);
      if (window.stxPanes) window.stxPanes.show("results", "stats");
    } catch (e) {
      if (requestCurrent(request)) showError(_("Could not reach the Statistics service."));
    } finally {
      if (btn && requestLatest(request)) btn.disabled = false;
    }
  }

  // ---- Results ----------------------------------------------------------
  // All formatting (rounding, symbols, labels) comes from the library's result["apa"].

  var lastPlain = "";
  var lastApaHtml = "";
  var lastRecommendation = null;
  var lastMethodsPlain = "";
  document.addEventListener("stats:recommendation", function (e) {
    lastRecommendation = e.detail && e.detail.recommendation;
  });

  function renderResult(test, res, owner) {
    resultOwner = owner;
    var apa = res.apa || null;
    $("statsEmpty").hidden = true;
    $("statsResult").hidden = false;
    $("statsCopy").hidden = false;
    $("statsResultTitle").textContent = res.test_method || test.label;
    if (apa) setSegments($("statsFormatted"), apa.segments);
    else $("statsFormatted").textContent = res.formatted || "";
    descriptives(apa && apa.descriptives);
    lastPlain = apa ? apa.plain + (apa.descriptives ? "\n" + apa.descriptives.plain : "") : res.formatted || "";
    lastApaHtml = apa ? apa.html + (apa.descriptives ? "<br>" + apa.descriptives.html : "") : "";
    rows($("statsResultRows"), apa ? apa.table.map(function (r) { return [translated(r.label), r.value]; }) : []);
    $("statsJson").textContent = JSON.stringify(res, null, 2);
    renderMethods(test, res, owner);
  }

  // ---- Methods ----------------------------------------------------------
  // Paste-ready methods paragraph: the same text build_report prints,
  // served by the page backend (/api/methods-text) so the two cannot drift.

  function designForMethods() {
    var raw = $("statsDesign").value;
    return raw === "paired" ? "within" : "between";
  }

  function rationaleForMethods() {
    if (lastRecommendation && lastRecommendation.summary) {
      return lastRecommendation.summary;
    }
    return "";
  }

  async function renderMethods(test, res, owner) {
    var section = $("statsMethods");
    var text = $("statsMethodsText");
    section.hidden = true;
    text.textContent = "";
    lastMethodsPlain = "";
    if (!test || !res) return;
    var groups = readGroups().filter(function (g) { return g.length; });
    var body = {
      primary: test.name,
      design: designForMethods(),
      alpha: typeof res.alpha === "number" ? res.alpha : 0.05,
      k: groups.length,
      rationale_short: rationaleForMethods(),
      posthoc: null,
      sensitivity: [],
    };
    try {
      var r = await api("/api/methods-text", body);
      if (!requestCurrent(owner) || !r.ok || !r.body || !r.body.plain) return;
      text.textContent = r.body.plain;
      lastMethodsPlain = r.body.plain;
      section.hidden = false;
    } catch (e) { /* the result stands without the methods paragraph */ }
  }

  // Sections split into their own files take the functions and state they use
  // from this context; app.js keeps the data, test and result logic.
  var ctx = {
    $: $, _: _, fmt: fmt, T: T, S: S, setSegments: setSegments, withSymbol: withSymbol,
    showError: showError, setGroups: setGroups, selectedTest: selectedTest,
    readGroups: readGroups, groupName: groupName, valueName: valueName, currentRowIntegrity: currentRowIntegrity,
    beginRequest: beginRequest, requestCurrent: requestCurrent, lastResult: lastResult,
    rows: rows, api: api, apiV1: apiV1, parseNumbers: parseNumbers, csvLines: CSV.csvLines,
    inspectFileSep: CSV.inspectFileSep, splitLine: CSV.splitLine,
    isHeaderRow: CSV.isHeaderRow, csvRowIntegrity: CSV.csvRowIntegrity,
    resultOwner: function () { return resultOwner; },
    lastPlain: function () { return lastPlain; },
    lastApaHtml: function () { return lastApaHtml; },
    lastMethodsPlain: function () { return lastMethodsPlain; },
  };
  var MODULES = window.stxStatsModules;
  Object.assign(ctx, MODULES.longTable(ctx));
  var IMPORT = MODULES.csvImport(ctx);
  Object.assign(ctx, IMPORT);
  var PROJECT = MODULES.project(ctx);
  Object.assign(ctx, PROJECT);
  var SAVES = MODULES.saves(ctx);
  var AGAIN = MODULES.computeAgain(ctx);
  var TOOLS = MODULES.tools(ctx);
  var COPY = MODULES.copy(ctx);
  var manualSep = IMPORT.manualSep, updateSepState = IMPORT.updateSepState;
  var openImportDialog = IMPORT.openImportDialog, closeImportDialog = IMPORT.closeImportDialog;
  var loadCsvText = IMPORT.loadCsvText, hidePreview = IMPORT.hidePreview;
  var hideColPick = IMPORT.hideColPick, importColPick = IMPORT.importColPick;
  var loadCsv = IMPORT.loadCsv, lastImport = IMPORT.lastImport, returnFocus = IMPORT.returnFocus;
  var adoptCanonicalHeaderSlot = PROJECT.adoptCanonicalHeaderSlot, projectId = PROJECT.projectId;
  var applyMode = PROJECT.applyMode, setSaveStatus = PROJECT.setSaveStatus;
  var importProjectFile = PROJECT.importProjectFile;
  var saveResults = SAVES.saveResults, saveProvenance = SAVES.saveProvenance;
  var saveConfig = SAVES.saveConfig, savePlot = SAVES.savePlot;
  var correct = TOOLS.correct, posthoc = TOOLS.posthoc;
  var showCopyState = COPY.showCopyState, copyResult = COPY.copyResult;

  // Shared with recommend.js (loaded next).
  window.stxStatsApp = { _: _, fmt: fmt, api: api, apiV1: apiV1, readGroups: readGroups, groupName: groupName, valueName: valueName, setSegments: setSegments,
    rowIntegrityError: rowIntegrityError, beginRequest: beginRequest, requestCurrent: requestCurrent, requestLatest: requestLatest,
    manualTestPick: false };

  // Auto-calculate lane: recommend.js dispatches this once it has checked the
  // test to run (primary, or the user's still-applicable manual pick).
  document.addEventListener("stats:auto-calculate", function () {
    syncOptions();
    calculate();
  });

  async function init() {
    adoptCanonicalHeaderSlot();
    $("statsOpenImport").addEventListener("click", function () {
      openImportDialog();
      if (lastImport() && $("statsColPick").hidden) loadCsvText(lastImport().text, lastImport().name);
    });
    $("statsImportClose").addEventListener("click", closeImportDialog);
    $("statsImportDialog").addEventListener("close", function () { if (returnFocus() && returnFocus().isConnected) returnFocus().focus(); });

    setGroups([[], []]);
    renderTests(null);
    document.addEventListener("stats:data-change", invalidateAnalysis);
    // A manual pick runs immediately; option changes re-derive the
    // recommendation (debounced) which auto-calculates on arrival.
    document.addEventListener("change", function (event) {
      if (event.target.name === "statsTest") {
        syncOptions();
        invalidateAnalysis();
        window.stxStatsApp.manualTestPick = true;
        calculate();
        return;
      }
      if (["statsDesign", "statsScale", "statsAlt", "statsPopmean", "statsCorrP", "statsCorrMethod", "statsPhMethod"].indexOf(event.target.id) !== -1) document.dispatchEvent(new CustomEvent("stats:data-change"));
    });
    document.addEventListener("input", function (event) {
      if (event.target.id === "statsPopmean") document.dispatchEvent(new CustomEvent("stats:data-change"));
      else if (event.target.id === "statsCorrP") invalidateAnalysis();
    });
    $("statsAddGroup").addEventListener("click", function () {
      invalidateImportedRows();
      addGroup();
    });
    $("statsClear").addEventListener("click", function () { hideColPick(); hidePreview(); setGroups([[], []]); });
    $("statsSample").addEventListener("click", function () {
      if (hasUserData() && !window.confirm(_("Replace the data in the boxes with the sample data?"))) return;
      hideColPick();
      hidePreview();
      // Operator 2026-10-23: the sample must fit the current measurement
      // scale so results show — categorical needs integer counts, the other
      // scales run on the default decimal sample. The design selector is
      // left untouched: two equal groups run under both designs.
      setGroups($("statsScale").value === "categorical" ? SAMPLE_COUNTS : SAMPLE);
    });
    $("statsColPickImport").addEventListener("click", importColPick);
    $("statsColPickCancel").addEventListener("click", closeImportDialog);
    // Operator 2026-10-24: a hard separator choice re-parses the last
    // import in place, so a wrong guess is one click to fix.
    var sepSel = $("statsSep");
    if (sepSel) sepSel.addEventListener("change", function () {
      if (lastImport()) loadCsvText(lastImport().text, lastImport().name);
      else if (manualSep()) updateSepState(manualSep(), true);
    });
    $("statsChooseFile").addEventListener("click", function () {
      // Project mode imports from the PROJECT; the manual picker is Quick
      // analysis' input, so it refuses here instead of offering a second path.
      if (projectId()) { showError(_("In project mode data comes from the project. Use Quick analysis to choose a file.")); return; }
      $("statsCsv").click();
    });
    $("statsCsv").addEventListener("change", function () {
      if (this.files && this.files[0]) loadCsv(this.files[0]);
      this.value = "";
    });
    var dropZone = $("statsImportDrop");
    ["dragenter", "dragover"].forEach(function (eventName) {
      dropZone.addEventListener(eventName, function (event) {
        event.preventDefault();
        dropZone.classList.add("stats-dropzone--active");
      });
    });
    dropZone.addEventListener("dragleave", function (event) {
      if (!dropZone.contains(event.relatedTarget)) {
        dropZone.classList.remove("stats-dropzone--active");
      }
    });
    function receiveDroppedFile(event) {
      event.preventDefault();
      dropZone.classList.remove("stats-dropzone--active");
      if (projectId()) { showError(_("In project mode data comes from the project. Use Quick analysis to drop a file.")); return; }
      var file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (!file) return;
      if (!/\.(csv|tsv|txt)$/i.test(file.name)) {
        showError(_("Choose a CSV or TSV file."));
        return;
      }
      loadCsv(file);
    }
    dropZone.addEventListener("drop", receiveDroppedFile);
    $("statsDataDrop").addEventListener("dragover", function (event) { event.preventDefault(); });
    $("statsDataDrop").addEventListener("drop", receiveDroppedFile);
    $("statsCorrect").addEventListener("click", correct);
    $("statsPosthoc").addEventListener("click", posthoc);
    // Copy sits inside the Raw-result summary row (operator 2026-10-19: next
    // to what it copies); preventDefault stops the click from toggling the
    // enclosing details.
    $("statsCopy").addEventListener("click", function (event) { if (event) event.preventDefault(); copyResult(); });
    applyMode();
    var filePanel = $("statsProjectFiles");
    if (filePanel) {
      filePanel.addEventListener("click", function (event) {
        var button = event.target.closest(".stats-project__import");
        if (button) importProjectFile(button.getAttribute("data-file"));
      });
    }
    $("statsSaveResults").addEventListener("click", saveResults);
    $("statsSaveProvenance").addEventListener("click", saveProvenance);
    $("statsSaveConfig").addEventListener("click", saveConfig);
    $("statsSavePlot").addEventListener("click", savePlot);
    // Readiness marker: every listener above is attached, so an automation
    // client may interact. Without it a browser test has to guess with a sleep,
    // and a click that lands in the gap between DOM-ready and this line is
    // silently dropped (measured: the e2e layer flaked exactly that way).
    var appRoot = document.querySelector("[data-stats-app]");
    if (appRoot) appRoot.setAttribute("data-stats-ready", "1");
    AGAIN.showComputeAgain();
    try {
      var t = await apiV1("/tests?limit=100");
      if (t.ok && Array.isArray(t.body)) {
        API.setCatalogue(t.body);
        var current = selectedTest();
        renderTests(t.body.map(function (entry) { return entry.id; }));
        if (current) {
          var again = document.querySelector('input[name="statsTest"][value="' + current.name + '"]');
          if (again) again.checked = true;
        }
      }
    } catch (e) { /* keep the static list */ }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
