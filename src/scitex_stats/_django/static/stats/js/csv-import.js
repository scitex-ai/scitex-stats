// SciTeX Statistics: the CSV/TSV import dialog (preview, separator, column pick).
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.csvImport = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var fmt = ctx['fmt'];
    var showError = ctx['showError'];
    var setGroups = ctx['setGroups'];
    var csvLines = ctx['csvLines'];
    var inspectFileSep = ctx['inspectFileSep'];
    var splitLine = ctx['splitLine'];
    var isHeaderRow = ctx['isHeaderRow'];
    var csvRowIntegrity = ctx['csvRowIntegrity'];

    function manualSep() {
      // Operator 2026-10-26: hard separator specification. "Auto" (default)
      // keeps the estimated delimiter; an explicit choice overrides it for
      // file imports only — paste boxes always use estimation.
      var sel = $("statsSep");
      var v = sel ? sel.value : "auto";
      return v === "auto" ? "" : v;
    }

    // Operator 2026-10-24: the selector always shows which separator is
    // being respected — the estimate or the hard choice.
    function updateSepState(sep, forced) {
      var line = $("statsSepState");
      if (!line) return;
      line.textContent = forced
        ? fmt(_("Using: %s (your choice)"), [SEP_NAMES[sep] || sep])
        : fmt(_("Using: %s (estimated)"), [SEP_NAMES[sep] || sep]);
    }

    var importReturnFocus = null;
    function openImportDialog() {
      var dialog = $("statsImportDialog");
      if (!dialog || dialog.open) return;
      importReturnFocus = document.activeElement;
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
      var first = dialog.querySelector("select");
      if (first) first.focus();
    }
    function closeImportDialog() {
      var dialog = $("statsImportDialog");
      if (!dialog) return;
      if (typeof dialog.close === "function") dialog.close();
      else { dialog.removeAttribute("open"); if (importReturnFocus) importReturnFocus.focus(); }
    }
    function csvError(message) {
      var line = $("statsImportError");
      line.textContent = message || ""; line.hidden = !message;
      if (message) showError(message);
    }

    var _lastImport = null;

    function loadCsvText(text, name) {
      var lines = csvLines(text);
      showError("");
      csvError("");
      openImportDialog();
      // Estimate from quote-aware record widths. An explicit separator wins;
      // the documented .tsv tab default is labeled separately from inference.
      var forced = manualSep();
      var detection = inspectFileSep(lines);
      var filenameTab = (name || "").toLowerCase().endsWith(".tsv");
      var sep = forced || (filenameTab ? "\t" : detection.sep);
      updateSepState(sep, Boolean(forced));
      if (!forced && filenameTab) {
        $("statsSepState").textContent = fmt(_("Using: %s (.tsv default)"), [SEP_NAMES[sep]]);
      } else if (!forced && detection.ambiguous) {
        $("statsSepState").textContent = fmt(_("Ambiguous separator: %s. Choose a separator to continue."), [detection.candidates.map(function (candidate) { return SEP_NAMES[candidate]; }).join(" / ")]);
      } else if (!forced && detection.alternatives && !filenameTab) {
        $("statsSepState").textContent += " " + _("Other separators also fit; Tab is the structured default.");
      } else if (!forced && detection.singleColumn && !filenameTab) {
        $("statsSepState").textContent = _("Single column — no separator detected.");
      } else if (!forced && detection.fewRows) {
        $("statsSepState").textContent += " " + _("Only one record; verify this choice.");
      } else if (!forced && detection.inconsistent) {
        $("statsSepState").textContent += " " + _("Column counts differ; review the preview.");
      }
      _lastImport = { text: String(text), name: name || "" };
      var rows = lines.map(function (l) { return splitLine(l, sep); });
      var cols = rows.reduce(function (m, r) { return Math.max(m, r.length); }, 0);
      // Operator 2026-10-24: the chooser lists real header names (sin_x),
      // not Column N, so the file-to-box mapping is explicit.
      var header = rows.length > 1 && rows[0].length === cols && isHeaderRow(rows[0]);
      renderPreview(name || "", sep, rows, cols);
      if (!forced && !filenameTab && detection.ambiguous) {
        hideColPick();
        csvError(_("The separator is ambiguous. Choose one explicitly before importing."));
        return;
      }
      var numeric = [];
      for (var c = 0; c < cols; c++) {
        var col = rows
          .map(function (r) {
            var cell = r[c] === undefined ? "" : String(r[c]).trim();
            // A missing observation is not zero. Keep explicit "0" values,
            // while matching the number boxes' existing empty-value handling.
            return cell === "" ? NaN : Number(cell);
          })
          .filter(function (n) { return Number.isFinite(n); });
        if (col.length) numeric.push({ column: c, label: fmt(header ? _("%s (%s values)") : _("Column %s (%s values)"), [header ? String(rows[0][c]).trim() : c + 1, col.length]), values: col });
      }
      if (!numeric.length) { hideColPick(); return csvError(_("No numeric columns found in this file.")); }
      // Every numeric-column selection waits for explicit confirmation,
      // including single-column files. Previewing never replaces group boxes.
      // Operator 2026-10-24: "Import selected" with every box checked is the
      // old import-everything, so the whole-file integrity snapshot travels
      // with it; a subset is manual input (decided in importColPick).
      renderColPick(numeric, csvRowIntegrity(text, sep, cols));
      var names = [];
      for (var n = 0; n < cols; n++) names.push(header ? String(rows[0][n]).trim() : fmt(_("Column %s"), [n + 1]));
      ctx.offerLong({
        names: names, rows: header ? rows.slice(1) : rows, headerRows: header ? 1 : 0,
        numeric: numeric.map(function (entry) { return entry.column; }),
      });
    }

    var SEP_NAMES = { "\t": "Tab", ",": "Comma", ";": "Semicolon", "|": "Pipe", " ": "Space" };
    var PREVIEW_ROWS = 5;
    var PREVIEW_COLS = 6;

    function hidePreview() {
      var panel = $("statsPreview");
      if (panel) panel.hidden = true;
    }

    // Operator 2026-10-24: CSV import preview — filename, detected
    // separator and first rows, so a wrong parse is visible before any
    // test runs. Built with textContent: file content is untrusted.
    function renderPreview(name, sep, rows, cols) {
      var panel = $("statsPreview");
      if (!panel) return;
      var header = rows.length > 1 && rows[0].length === cols && isHeaderRow(rows[0]);
      var bodyRows = header ? rows.slice(1) : rows;
      $("statsPreviewTitle").textContent = _("Preview") + (name ? ": " + name : "");
      $("statsPreviewMeta").textContent = fmt(_("Separator: %s · %s rows × %s columns"), [SEP_NAMES[sep] || sep, bodyRows.length, cols]);
      var table = $("statsPreviewTable");
      table.textContent = "";
      var el = document.createElement("table");
      if (header) {
        var head = document.createElement("thead");
        var hr = document.createElement("tr");
        rows[0].slice(0, PREVIEW_COLS).forEach(function (cell) {
          var th = document.createElement("th");
          th.textContent = String(cell).trim();
          hr.appendChild(th);
        });
        if (rows[0].length > PREVIEW_COLS) {
          var moreHead = document.createElement("th");
          moreHead.textContent = "…";
          hr.appendChild(moreHead);
        }
        head.appendChild(hr);
        el.appendChild(head);
      }
      var tb = document.createElement("tbody");
      bodyRows.slice(0, PREVIEW_ROWS).forEach(function (row) {
        var tr = document.createElement("tr");
        row.slice(0, PREVIEW_COLS).forEach(function (cell) {
          var td = document.createElement("td");
          td.textContent = String(cell).trim();
          tr.appendChild(td);
        });
        if (row.length > PREVIEW_COLS) {
          var moreCell = document.createElement("td");
          moreCell.textContent = "…";
          tr.appendChild(moreCell);
        }
        tb.appendChild(tr);
      });
      el.appendChild(tb);
      table.appendChild(el);
      panel.hidden = false;
    }

    var _colPickCols = [];
    var _colPickIntegrity = null;

    function hideColPick() {
      _colPickCols = [];
      _colPickIntegrity = null;
      var panel = $("statsColPick");
      if (panel) panel.hidden = true;
    }

    function renderColPick(numeric, integrity) {
      _colPickCols = numeric;
      _colPickIntegrity = integrity || null;
      var list = $("statsColPickList");
      list.textContent = "";
      numeric.forEach(function (entry, i) {
        var label = document.createElement("label");
        label.className = "stats-colpick__item";
        var box = document.createElement("input");
        box.type = "checkbox";
        box.checked = true;
        box.value = String(i);
        label.appendChild(box);
        label.appendChild(document.createTextNode(" " + entry.label));
        list.appendChild(label);
      });
      $("statsColPick").hidden = false;
    }

    function importColPick() {
      if (ctx.isLong()) return ctx.importLong();
      var picked = [];
      $("statsColPickList").querySelectorAll("input[type=checkbox]").forEach(function (box) {
        if (box.checked && _colPickCols[Number(box.value)]) picked.push(_colPickCols[Number(box.value)].values);
      });
      if (!picked.length) return csvError(_("Select at least one column to import."));
      // All columns checked = the old import-everything: the whole-file
      // row-integrity snapshot still describes the boxes. A hand-picked
      // subset is manual input instead. Snapshot before hideColPick clears.
      // A subset also hides the preview: the whole-file record no longer
      // describes a partial import.
      var full = picked.length === _colPickCols.length;
      var integrity = full ? _colPickIntegrity : undefined;
      if (!full) hidePreview();
      hideColPick();
      setGroups(picked, integrity);
      $("statsImportSummary").textContent = fmt(_("%s · %s columns imported · %s"), [_lastImport ? _lastImport.name : _("CSV"), picked.length, $("statsSepState").textContent]);
      closeImportDialog();
    }

    function loadCsv(file) {
      var reader = new FileReader();
      reader.onload = function () { loadCsvText(reader.result, file.name); };
      reader.readAsText(file);
    }

    function lastImport() { return _lastImport; }
    function returnFocus() { return importReturnFocus; }

    return { manualSep: manualSep, updateSepState: updateSepState, openImportDialog: openImportDialog, closeImportDialog: closeImportDialog, csvError: csvError, loadCsvText: loadCsvText, hidePreview: hidePreview, hideColPick: hideColPick, importColPick: importColPick, loadCsv: loadCsv, lastImport: lastImport, returnFocus: returnFocus };
  };
})();
