// SciTeX Statistics: the multiple-comparison correction and post-hoc panels.
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.tools = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var fmt = window.stxStatsText.fmt;
    var T = ctx['T'];
    var S = ctx['S'];
    var readGroups = ctx['readGroups'];
    var groupName = ctx['groupName'];
    var beginRequest = ctx['beginRequest'];
    var requestCurrent = ctx['requestCurrent'];
    var rows = ctx['rows'];
    var apiV1 = ctx['apiV1'];
    var parseNumbers = ctx['parseNumbers'];
    var selectedTest = ctx['selectedTest'];

    async function correct() {
      var pvalues = parseNumbers($("statsCorrP").value);
      var out = $("statsCorrOut");
      // A p-value left out (such as "<.001") would correct for too few tests.
      var words = window.stxStatsCsv.leftOut($("statsCorrP").value).words;
      if (words.length) return rows(out, [[_("Error"), fmt(_("Not a number: %s. The correction needs every p-value as a number, for example 0.0004."), [words.slice(0, 3).join(", ") + (words.length > 3 ? " …" : "")])]]);
      if (!pvalues.length) return rows(out, [[_("Error"), _("Enter p-values.")]]);
      var request = beginRequest("correct");
      try {
        var r = await apiV1("/corrections/run", { pvalues: pvalues, method: $("statsCorrMethod").value });
        if (!requestCurrent(request)) return;
        if (!r.ok) return rows(out, [[_("Error"), (r.body && r.body.error) || "HTTP " + r.status]]);
        var res = r.body;
        rows(out, (res.pvalues_apa || []).map(function (raw, i) {
          var adjusted = res.corrected_pvalues_apa[i] + (res.reject_null[i] ? " *" : "");
          return [[S("p"), T(" " + raw)], [T("→ "), S("p"), T(" " + adjusted)]];
        }));
      } catch (e) {
        if (requestCurrent(request)) rows(out, [[_("Error"), _("Could not reach the Statistics service.")]]);
      }
    }

    // The omnibus tests a post-hoc follows (scitex_stats.posthoc.run_posthoc);
    // the package chooses the procedure and its correction, not this page.
    var OMNIBUS = { anova: "anova", welch_anova: "welch_anova", anova_rm: "anova_rm", kruskal: "kruskal", friedman: "friedman" };

    function setInfo(text) { $("statsPhInfo").textContent = text; }

    function pairLabel(c) {
      // Dunnett compares each treatment with the control; the others compare pairs.
      return c.treatment !== undefined ? c.treatment + " – " + c.control : c.group_i + " – " + c.group_j;
    }

    async function posthoc() {
      var names = [];
      var groups = readGroups().filter(function (g, i) { if (g.length) names.push(groupName(i)); return g.length; });
      var out = $("statsPhOut");
      var method = $("statsPhMethod").value;
      var test = selectedTest();
      var omnibus = test && OMNIBUS[test.name];
      var owner = ctx.resultOwner();
      out.textContent = "";
      if (method === "auto" && (!omnibus || groups.length < 3)) {
        return setInfo(_("Runs after a test of three or more groups (ANOVA, Kruskal–Wallis, Friedman)."));
      }
      if (groups.length < 2) return rows(out, [[_("Error"), _("This test needs at least two groups.")]]);
      var body = { groups: groups, group_names: names };
      if (method === "auto") {
        body.omnibus = omnibus;
        body.design = $("statsDesign").value === "paired" ? "within" : "between";
        var alignmentError = window.stxStatsApp.rowIntegrityError(null, body.design);
        if (alignmentError) return rows(out, [[_("Error"), alignmentError]]);
      }
      var request = beginRequest("posthoc");
      try {
        // POST /api/v1/stats/tests/posthoc_<method>/run (auto, tukey, games_howell, dunnett).
        var r = await apiV1("/tests/posthoc_" + encodeURIComponent(method) + "/run", body);
        if (!requestCurrent(request)) return;
        if (!r.ok) return rows(out, [[_("Error"), (r.body && r.body.error) || "HTTP " + r.status]]);
        var res = r.body;
        if (method === "auto") {
          // ran=false: the omnibus test was not significant (the reason says so).
          setInfo(res.ran ? res.label + " · " + _("correction") + ": " + res.correction + ". " + res.reason : _(res.reason));
        } else {
          var shown = omnibus === "anova" && groups.length > 2 && $("statsDesign").value !== "paired";
          setInfo(!omnibus || groups.length < 3 ? "" : shown
            ? _("The figure shows this comparison. The report keeps the one that fits the test by rule.")
            : _("This comparison does not fit the selected test: figure and report show the one that does."));
        }
        rows(out, (res.comparisons || []).map(function (c) {
          return [pairLabel(c), [S("p"), T(" " + c.p_apa + " " + (c.pstars || (c.significant ? "*" : "")))]];
        }));
        var completed = method === "auto" && res.ran ? res.comparisons.filter(function (c) {
          return Number.isFinite(c.p_adjusted);
        }) : [];
        if (completed.length) {
          document.dispatchEvent(new CustomEvent("stats:posthoc-result", {
            detail: {
              owner: owner, primary: omnibus, method: res.method, alpha: res.alpha,
              exploratory: !res.omnibus || !res.omnibus.significant,
              comparisons: completed,
            },
          }));
        }
      } catch (e) {
        if (requestCurrent(request)) rows(out, [[_("Error"), _("Could not reach the Statistics service.")]]);
      }
    }

    // A data or option change clears the comparisons (app.js); the method
    // line describing them goes with them.
    document.addEventListener("stats:analysis-change", function () {
      setInfo(_("Runs after a test of three or more groups (ANOVA, Kruskal–Wallis, Friedman)."));
    });

    // After every test result: run the post-hoc that fits it (automatic mode).
    document.addEventListener("stats:test-result", function () {
      if ($("statsPhMethod").value === "auto") posthoc();
    });

    return { correct: correct, posthoc: posthoc };
  };
})();
