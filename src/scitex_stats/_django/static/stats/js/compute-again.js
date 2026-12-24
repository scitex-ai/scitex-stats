// SciTeX Statistics: saved results of an older version that have to be computed again.
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.computeAgain = function (ctx) {
    var $ = ctx["$"], _ = ctx["_"], fmt = ctx["fmt"], api = ctx["api"], projectId = ctx["projectId"];

    async function showComputeAgain() {
      var box = $("statsComputeAgain");
      if (!box || !projectId()) return;
      var found, pairs;
      try {
        var res = await api("/api/compute-again?project=" + encodeURIComponent(projectId()));
        if (!res.ok) return;
        found = (res.body && res.body.results) || [];
        pairs = !!(res.body && res.body.pairs);
      } catch (e) { return; } // the page works without this note
      var lines = found.map(function (result) {
        return fmt(
          _("%s was made with scitex-stats %s. Please compute again: %s."),
          [result.name, result.version, result.tests.map(function (t) { return _(t); }).join(", ")]
        );
      });
      if (pairs) lines.push(_("This project holds an analysis of three or more groups, or a figure, that was or may have been made with scitex-stats 1.3.0 or earlier. In that version the stars in figures of three or more groups, and comparisons between groups with Tukey, Games-Howell or Dunnett, were wrong. Please make them again. The comparisons of the automatic choice and of the PDF report did not have this error."));
      box.replaceChildren.apply(box, lines.map(function (text) {
        var line = document.createElement("p");
        line.textContent = text;
        return line;
      }));
      box.hidden = !lines.length;
    }

    return { showComputeAgain: showComputeAgain };
  };
})();
