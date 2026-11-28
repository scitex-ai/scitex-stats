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
    var api = ctx['api'];
    var parseNumbers = ctx['parseNumbers'];

    async function correct() {
      var pvalues = parseNumbers($("statsCorrP").value);
      var out = $("statsCorrOut");
      if (!pvalues.length) return rows(out, [[_("Error"), _("Enter p-values.")]]);
      var request = beginRequest("correct");
      try {
        var r = await api("/api/correct", { pvalues: pvalues, method: $("statsCorrMethod").value });
        if (!requestCurrent(request)) return;
        if (!r.ok) return rows(out, [[_("Error"), (r.body && r.body.error) || "HTTP " + r.status]]);
        rows(out, (r.body.results || []).map(function (x) {
          return [[S("p"), T(" " + x.p_apa)], [T("→ "), S("p"), T(" " + x.p_adjusted_apa + (x.rejected ? " *" : ""))]];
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
        var r = await api("/api/posthoc", {
          groups: groups,
          method: $("statsPhMethod").value,
          group_names: groups.map(function (_g, i) { return groupName(i); }),
        });
        if (!requestCurrent(request)) return;
        if (!r.ok) return rows(out, [[_("Error"), (r.body && r.body.error) || "HTTP " + r.status]]);
        rows(out, (r.body.comparisons || []).map(function (c) {
          return [c.group_i + " – " + c.group_j, [S("p"), T(" " + c.p_apa + " " + (c.pstars || ""))]];
        }));
      } catch (e) {
        if (requestCurrent(request)) rows(out, [[_("Error"), _("Could not reach the Statistics service.")]]);
      }
    }

    return { correct: correct, posthoc: posthoc };
  };
})();
