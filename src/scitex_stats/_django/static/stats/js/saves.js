// SciTeX Statistics: writing results, provenance, config and plots to the project.
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.saves = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var fmt = ctx['fmt'];
    var beginRequest = ctx['beginRequest'];
    var requestCurrent = ctx['requestCurrent'];
    var lastResult = ctx['lastResult'];
    var api = ctx['api'];
    var setSaveStatus = ctx['setSaveStatus'];
    var projectId = ctx['projectId'];
    var currentConfig = ctx['currentConfig'];
    var savedPlot = null;
    var savedReport = null;
    var calculation = null;

    function rememberCalculation(owner, proof) {
      calculation = typeof proof === "string" ? {owner: owner, proof: proof} : null;
    }

    function rememberReport(project, owner, reference) {
      if (project === projectId() && owner && ctx.resultOwner() === owner &&
          requestCurrent(owner) && typeof reference === "string") {
        savedReport = { owner: owner, project: project, reference: reference };
      }
    }

    async function saveArtifact(kind, name, payload, payloadBase64, owner, statusOwner) {
      if (owner && !requestCurrent(owner)) return;
      var project = projectId();
      if (!project) { setSaveStatus(_("No project is active.")); return; }
      var request = beginRequest("save");
      function ownsStatus() {
        return requestCurrent(request) && (!owner || requestCurrent(owner)) &&
          (!statusOwner || requestCurrent(statusOwner));
      }
      var body = { project: project, kind: kind, name: name, payload: payload };
      if (payloadBase64) body.payload_base64 = payloadBase64;
      // State the project in the URL as well as the body: the server binds the
      // write to the project the REQUEST resolves, so the request must be the
      // project's own URL rather than relying on ambient stored state.
      try {
        var res = await api("/api/project-save?project=" + encodeURIComponent(project), body);
        if (project !== projectId() || (owner && !requestCurrent(owner))) return;
        if (ownsStatus()) {
          setSaveStatus(res.ok ? fmt(_("Saved %s to the project"), [res.body.path || name]) : _("Save failed."));
        }
        if (res.ok) return res.body;
      } catch (e) {
        if (ownsStatus()) setSaveStatus(_("Save failed."));
      }
    }

    async function saveResults() {
      var result = lastResult();
      if (!result) { setSaveStatus(_("Run a test first.")); return; }
      await saveArtifact("results", "result.json", result, null, ctx.resultOwner());
    }

    async function saveAnalysis() {
      var result = lastResult();
      if (!result) { setSaveStatus(_("Run a test first.")); return; }
      result.sensitivity_results = ctx.lastSensitivity().map(function (row) {
        var receipt = row.provenance || {};
        return {
          test_id: row.test_id, pvalue: row.pvalue,
          statistic: row.statistic, stat_symbol: row.stat_symbol, df: row.df,
          significant: row.significant, effect_size: row.effect_size,
          effect_size_metric: row.effect_size_metric,
          provenance_ref: {
            input_sha256: receipt.input_sha256, receipt_sha256: receipt.receipt_sha256,
            result_sha256: receipt.result_sha256,
          },
        };
      });
      result.posthoc_results = ctx.lastPosthoc();
      var owner = ctx.resultOwner();
      if (calculation && calculation.owner === owner) {
        result.calculation_proof = calculation.proof;
      }
      var plot = window.stxStatsPlot;
      if (savedPlot && savedPlot.owner === owner && savedPlot.project === projectId() && plot.owner() === owner) {
        result.plot_path = savedPlot.path;
      }
      if (savedReport && savedReport.owner === owner && savedReport.project === projectId()) {
        result.report_ref = savedReport.reference;
      }
      await saveArtifact("analysis", "analysis.json", result, null, owner);
    }

    async function saveProvenance() {
      var result = lastResult();
      if (!result || !result.provenance) { setSaveStatus(_("No provenance in the current result.")); return; }
      await saveArtifact("provenance", "provenance.json", result.provenance, null, ctx.resultOwner());
    }

    function saveConfig() {
      return saveArtifact("config", "config.json", currentConfig());
    }

    async function saveRenderedPlot(owner, request) {
      var plot = window.stxStatsPlot;
      function ownsPlot() { return requestCurrent(owner) && plot.owner() === owner; }
      function current() { return requestCurrent(request) && ownsPlot(); }
      if (!current()) return false;
      var link = $("statsPlotPng");
      var href = link && !link.hidden ? link.getAttribute("href") : "";
      if (!href) return false;
      var response = await fetch(href);
      if (!current()) return false;
      if (!response.ok) return false;
      var view = new Uint8Array(await response.arrayBuffer());
      if (!current()) return false;
      var binary = "";
      for (var i = 0; i < view.length; i++) binary += String.fromCharCode(view[i]);
      var saved = await saveArtifact("plots", "plot.png", null, window.btoa(binary), owner, request);
      if (saved && saved.path && ownsPlot() && (!savedPlot || request.sequence > savedPlot.sequence)) {
        savedPlot = { owner: owner, project: saved.project, path: saved.path, sequence: request.sequence };
      }
      return true;
    }

    async function savePlot() {
      // Prefer the RENDERED plot: a project should get the figure, not only its
      // spec. The spec is the fallback when no image has been drawn yet.
      var request = beginRequest("save-plot");
      var plot = window.stxStatsPlot;
      var owner = plot && plot.owner ? plot.owner() : null;
      if (!owner) { setSaveStatus(_("Draw a plot first.")); return; }
      try {
        if (await saveRenderedPlot(owner, request)) return;
        if (!requestCurrent(request) || !requestCurrent(owner) || plot.owner() !== owner) return;
        var spec = plot.spec ? plot.spec() : null;
        if (!spec) { setSaveStatus(plot.drawing && plot.drawing() ? _("Drawing plot…") : _("Draw a plot first.")); return; }
        await saveArtifact("plots", "plot-spec.json", spec, null, owner, request);
      } catch (e) {
        if (requestCurrent(request) && requestCurrent(owner)) setSaveStatus(_("Save failed."));
      }
    }

    return { saveArtifact: saveArtifact, saveAnalysis: saveAnalysis, saveResults: saveResults, saveProvenance: saveProvenance, saveConfig: saveConfig, savePlot: savePlot, rememberReport: rememberReport, rememberCalculation: rememberCalculation };
  };
})();
