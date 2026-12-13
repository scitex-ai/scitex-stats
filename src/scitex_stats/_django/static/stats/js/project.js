// SciTeX Statistics: project-default mode (header slot, project files, config).
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.project = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var fmt = ctx['fmt'];
    var selectedTest = ctx['selectedTest'];
    var readGroups = ctx['readGroups'];
    var currentRowIntegrity = ctx['currentRowIntegrity'];
    var api = ctx['api'];
    var csvError = ctx['csvError'];
    var loadCsvText = ctx['loadCsvText'];

    // ---- Project-default mode --------------------------------------------
    // The MODE IS THE URL, so the server can enforce it: project mode is
    // `?project=<id>` (server-resolved, and the only state in which persistence
    // is allowed), Quick analysis is the same page WITHOUT a project — the
    // stateless mode, where every write is refused server-side as well as hidden
    // here. Nothing about the mode depends on client-only state the server cannot
    // see.
    // The canonical SDK AppHeader renders its own row (title span, version
    // badge, project slot, actions) from the [data-stx-app-header] mount root.
    // The server-rendered project picker starts life INSIDE that root; mount the
    // header explicitly (the prebuilt bundle is an ES module, so it executes
    // before DOMContentLoaded while this file's init runs on it — calling
    // mount() here is deterministic and idempotent: already-mounted roots are
    // skipped) and move the picker into the canonical slot so the row matches
    // every other project-scoped app. When the module failed to load, the
    // picker stays where the server put it rather than vanishing.
    function adoptCanonicalHeaderSlot() {
      var picker = document.querySelector("[data-stx-project-picker]");
      if (!picker) return;
      var api = window.stxAppHeader;
      if (!api) return;
      if (typeof api.mount === "function") api.mount();
      var header = typeof api.get === "function" ? api.get() : null;
      if (header && header.projectSlot) header.projectSlot.appendChild(picker);
    }

    function projectId() {
      var root = document.querySelector("[data-stats-project]");
      var id = root ? root.getAttribute("data-stats-project") : "";
      return id && id !== "None" ? id : "";
    }

    function currentMode() {
      return projectId() ? "project" : "quick";
    }

    function applyMode() {
      var mode = currentMode();
      var hasProject = !!projectId();
      $("statsOpenImport").textContent = hasProject ? _("Project data…") : _("Import CSV…");
      var app = document.querySelector("[data-stats-app]");
      if (app) app.setAttribute("data-stats-mode", mode);
      var panel = $("statsProjectFiles");
      if (panel) panel.hidden = !hasProject;
      var manual = $("statsManualData");
      if (manual) manual.hidden = hasProject;
      var saves = $("statsSaveRow");
      if (saves) saves.hidden = !hasProject;
      var plotSave = $("statsSavePlot");
      if (plotSave) plotSave.hidden = !hasProject;
    }

    function setSaveStatus(message) {
      var line = $("statsSaveStatus");
      if (line) line.textContent = message || "";
    }

    async function importProjectFile(name) {
      var res = await api("/api/project-import?project=" + encodeURIComponent(projectId()) + "&name=" + encodeURIComponent(name));
      if (!res.ok) { csvError(_("That project file is not available.")); return; }
      loadCsvText(res.body.text, res.body.name);
      setSaveStatus(fmt(_("Previewing %s — choose columns to import."), [res.body.name]));
    }

    function currentConfig() {
      var test = selectedTest();
      return {
        project: projectId(),
        test: test ? test.name : null,
        design: $("statsDesign").value,
        scale: $("statsScale").value,
        alternative: $("statsAlt").value,
        popmean: $("statsPopmean") ? Number($("statsPopmean").value) : null,
        group_sizes: readGroups().map(function (g) { return g.length; }),
        // Metadata only; no persisted values or restore proof is claimed.
        row_integrity: currentRowIntegrity(),
      };
    }

    return { adoptCanonicalHeaderSlot: adoptCanonicalHeaderSlot, projectId: projectId, currentMode: currentMode, applyMode: applyMode, setSaveStatus: setSaveStatus, importProjectFile: importProjectFile, currentConfig: currentConfig };
  };
})();
