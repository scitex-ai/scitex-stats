// SciTeX Statistics: the displayed result, its methods paragraph and copy text.
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.results = function (ctx) {
    var $ = ctx.$, setSegments = ctx.setSegments, rows = ctx.rows;
    var readGroups = ctx.readGroups, api = ctx.api, requestCurrent = ctx.requestCurrent;
    var translated = window.stxStatsText.translated;
    var descriptives = window.stxStatsTables.descriptives;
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
      ctx.showCopyState("idle");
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

    function renderResult(test, res, owner, alternative, manualSelection) {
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
      renderMethods(test, res, owner, alternative, manualSelection);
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

    async function renderMethods(test, res, owner, alternative, manualSelection) {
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
        alternative: alternative,
        k: groups.length,
        rationale_short: manualSelection ? "" : rationaleForMethods(),
        manual_selection: manualSelection,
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

    return {
      clear: clearResult, render: renderResult,
      owner: function () { return resultOwner; },
      lastPlain: function () { return lastPlain; },
      lastApaHtml: function () { return lastApaHtml; },
      lastMethodsPlain: function () { return lastMethodsPlain; },
    };
  };
})();
