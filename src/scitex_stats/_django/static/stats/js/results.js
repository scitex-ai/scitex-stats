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
      lastSensitivity = [];
      lastPosthoc = null;
      methodsBody = null;
      initialMethodsBody = null;
      pendingMethodsBody = null;
      publishedMethodsBody = null;
      lastMethodsPlain = "";
      $("statsMethods").hidden = true;
      $("statsMethodsText").textContent = "";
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
    var lastSensitivity = [];
    var lastPosthoc = null;
    var methodsBody = null;
    var initialMethodsBody = null;
    var pendingMethodsBody = null;
    var publishedMethodsBody = null;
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

    function renderMethods(test, res, owner, alternative, manualSelection) {
      if (!test || !res) return;
      var groups = readGroups().filter(function (g) { return g.length; });
      methodsBody = {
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
      initialMethodsBody = methodsBody;
      publishMethods(methodsBody, owner);
    }

    async function publishMethods(body, owner) {
      pendingMethodsBody = body;
      try {
        var r = await api("/api/methods-text", body);
        var initialFallback = body === initialMethodsBody && !publishedMethodsBody;
        if (requestCurrent(owner) && (body === methodsBody || initialFallback) && r.ok && r.body && r.body.plain) {
          $("statsMethodsText").textContent = r.body.plain;
          lastMethodsPlain = r.body.plain;
          publishedMethodsBody = body;
          $("statsMethods").hidden = false;
        }
      } catch (e) { /* the result stands without the methods paragraph */ }
      finally {
        if (body === pendingMethodsBody) pendingMethodsBody = null;
      }
    }

    function ownsResult(result) {
      return methodsBody && resultOwner && result.owner === resultOwner &&
        requestCurrent(resultOwner) && methodsBody.primary === result.primary;
    }

    function updateMethods(field, value) {
      if (JSON.stringify(methodsBody[field]) !== JSON.stringify(value)) {
        methodsBody = Object.assign({}, methodsBody, { [field]: value });
      }
      if (methodsBody !== pendingMethodsBody && methodsBody !== publishedMethodsBody) {
        publishMethods(methodsBody, resultOwner);
      }
    }

    document.addEventListener("stats:sensitivity-result", function (event) {
      var result = event.detail;
      if (ownsResult(result) && methodsBody.alternative === result.alternative) {
        lastSensitivity = result.comparisons;
        updateMethods("sensitivity", lastSensitivity.map(function (row) { return row.test_id; }));
      }
    });

    document.addEventListener("stats:posthoc-result", function (event) {
      var result = event.detail;
      if (!ownsResult(result)) return;
      lastPosthoc = {
        method: result.method, alpha: result.alpha, exploratory: result.exploratory,
        comparisons: result.comparisons,
      };
      updateMethods("posthoc", { method: result.method, forced: result.exploratory });
    });

    return {
      clear: clearResult, render: renderResult,
      owner: function () { return resultOwner; },
      lastPlain: function () { return lastPlain; },
      lastApaHtml: function () { return lastApaHtml; },
      lastMethodsPlain: function () { return lastMethodsPlain; },
      lastSensitivity: function () { return lastSensitivity; },
      lastPosthoc: function () { return lastPosthoc; },
    };
  };
})();
