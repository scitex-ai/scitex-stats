// SciTeX Statistics: the multiple-comparison correction and post-hoc panels.
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.tools = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var T = ctx['T'];
    var S = ctx['S'];
    var readGroups = ctx['readGroups'];
    var groupName = ctx['groupName'];
    var beginRequest = ctx['beginRequest'];
    var requestCurrent = ctx['requestCurrent'];
    var rows = ctx['rows'];
    var apiV1 = ctx['apiV1'];
    var parseNumbers = ctx['parseNumbers'];

    async function correct() {
      var pvalues = parseNumbers($("statsCorrP").value);
      var out = $("statsCorrOut");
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

    async function posthoc() {
      var groups = readGroups().filter(function (g) { return g.length; });
      var out = $("statsPhOut");
      if (groups.length < 2) return rows(out, [[_("Error"), _("This test needs at least two groups.")]]);
      var request = beginRequest("posthoc");
      try {
        // POST /api/v1/stats/tests/posthoc_<method>/run (tukey, games_howell, dunnett).
        var r = await apiV1("/tests/posthoc_" + encodeURIComponent($("statsPhMethod").value) + "/run", {
          groups: groups,
          group_names: groups.map(function (_g, i) { return groupName(i); }),
        });
        if (!requestCurrent(request)) return;
        if (!r.ok) return rows(out, [[_("Error"), (r.body && r.body.error) || "HTTP " + r.status]]);
        rows(out, (r.body.comparisons || []).map(function (c) {
          // Dunnett compares each treatment with the control; the others compare pairs.
          var pair = c.treatment !== undefined ? c.treatment + " – " + c.control : c.group_i + " – " + c.group_j;
          return [pair, [S("p"), T(" " + c.p_apa + " " + (c.pstars || ""))]];
        }));
      } catch (e) {
        if (requestCurrent(request)) rows(out, [[_("Error"), _("Could not reach the Statistics service.")]]);
      }
    }

    return { correct: correct, posthoc: posthoc };
  };
})();
