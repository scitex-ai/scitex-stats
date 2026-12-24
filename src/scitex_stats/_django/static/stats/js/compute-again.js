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
      var found;
      try {
        var res = await api("/api/compute-again?project=" + encodeURIComponent(projectId()));
        if (!res.ok) return;
        found = (res.body && res.body.results) || [];
      } catch (e) { return; } // the page works without this note
      box.replaceChildren.apply(box, found.map(function (result) {
        var line = document.createElement("p");
        line.textContent = fmt(
          _("%s was made with scitex-stats %s. Please compute again: %s."),
          [result.name, result.version, result.tests.map(function (t) { return _(t); }).join(", ")]
        );
        return line;
      }));
      box.hidden = !found.length;
    }

    return { showComputeAgain: showComputeAgain };
  };
})();
