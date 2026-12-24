// SciTeX Statistics: a long table in the import dialog (one row for each value,
// and a column that names the group). The server splits it (api/split-groups).
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.longTable = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var fmt = ctx['fmt'];
    var api = ctx['api'];

    // More different entries than this do not name groups (a column of ids).
    var MAX_GROUPS = 30;
    var SHOWN_ROWS = 10;
    var REASONS = {
      "no-value": _("no value"),
      "not-a-number": _("not a number"),
      "no-group": _("no group"),
    };

    var table = null;  // {names, rows, numeric: [column index]}
    var split = null;  // the server's answer for the chosen columns
    var asked = 0;

    function cell(row, column) { return row[column] === undefined ? "" : String(row[column]).trim(); }

    function entries(column) {
      var seen = Object.create(null);
      table.rows.forEach(function (row) { if (cell(row, column)) seen[cell(row, column)] = (seen[cell(row, column)] || 0) + 1; });
      return seen;
    }

    // The column that most likely names the groups: text, at least two different
    // entries, each of them on more than one row. -1 when there is none.
    function likelyGroupColumn() {
      var best = -1;
      var fewest = Infinity;
      table.names.forEach(function (_name, column) {
        if (table.numeric.indexOf(column) >= 0) return;
        var seen = entries(column);
        var labels = Object.keys(seen);
        var repeated = labels.every(function (label) { return seen[label] > 1; });
        if (labels.length >= 2 && labels.length <= MAX_GROUPS && repeated && labels.length < fewest) {
          best = column;
          fewest = labels.length;
        }
      });
      return best;
    }

    function fill(select, columns, chosen) {
      select.textContent = "";
      columns.forEach(function (column) {
        var option = document.createElement("option");
        option.value = String(column);
        option.textContent = table.names[column];
        option.selected = column === chosen;
        select.appendChild(option);
      });
    }

    function isLong() {
      var choice = document.querySelector('input[name="statsLayout"]:checked');
      return !!table && !!choice && choice.value === "long";
    }

    function clearSplit() {
      split = null;
      $("statsLongGroups").textContent = "";
      $("statsLongLeft").textContent = "";
      $("statsLongLeft").hidden = true;
    }

    function showLayout() {
      $("statsLong").hidden = !isLong();
      $("statsColPickList").hidden = isLong();
      if (isLong()) ask(); else clearSplit();
    }

    // Called with every parsed file. One row per value is proposed only when the
    // table has one column of numbers and another column that repeats a few names.
    function offerLong(parsed) {
      table = parsed;
      clearSplit();
      var groupColumn = likelyGroupColumn();
      var columns = table.names.map(function (_name, column) { return column; });
      var possible = table.numeric.length > 0 && columns.length > 1;
      $("statsLayout").hidden = !possible;
      if (possible) {
        fill($("statsLongValue"), table.numeric, table.numeric[0]);
        fill($("statsLongGroup"), columns, groupColumn >= 0 ? groupColumn : columns.find(function (c) { return c !== table.numeric[0]; }));
      }
      var likely = possible && table.numeric.length < 2 && groupColumn >= 0;
      document.querySelectorAll('input[name="statsLayout"]').forEach(function (radio) {
        radio.checked = radio.value === (likely ? "long" : "wide");
      });
      showLayout();
    }

    function rowName(index) {
      // As the file counts: the header is row 1. The first column often names the row.
      var row = table.rows[index];
      var chosen = [Number($("statsLongValue").value), Number($("statsLongGroup").value)];
      var name = chosen.indexOf(0) < 0 ? cell(row, 0) : "";
      var number = fmt(_("row %s"), [index + 1 + table.headerRows]);
      return name ? number + " (" + name + ")" : number;
    }

    function render() {
      var list = $("statsLongGroups");
      list.textContent = "";
      split.groups.forEach(function (group) {
        var item = document.createElement("li");
        item.textContent = group.name + ": " + fmt(_("n = %s"), [group.values.length]);
        list.appendChild(item);
      });
      var left = split.left_out;
      var line = $("statsLongLeft");
      line.hidden = !left.length;
      if (!left.length) return;
      var named = left.slice(0, SHOWN_ROWS).map(function (entry) {
        return rowName(entry.row) + ": " + REASONS[entry.reason];
      });
      if (left.length > SHOWN_ROWS) named.push(fmt(_("and %s more"), [left.length - SHOWN_ROWS]));
      line.textContent = fmt(_("%s rows are not used: %s"), [left.length, named.join("; ")]);
    }

    async function ask() {
      var mine = ++asked;
      clearSplit();
      ctx.csvError("");
      var value = Number($("statsLongValue").value);
      var group = Number($("statsLongGroup").value);
      if (value === group) return ctx.csvError(_("Choose two different columns for the values and the groups."));
      var labels = Object.keys(entries(group)).length;
      if (labels > MAX_GROUPS) return ctx.csvError(fmt(_("“%s” has %s different entries, so it does not name groups. Choose another column."), [table.names[group], labels]));
      var reply;
      try {
        reply = await api("/api/split-groups", {
          values: table.rows.map(function (row) { return cell(row, value); }),
          groups: table.rows.map(function (row) { return cell(row, group); }),
        });
      } catch (e) {
        reply = { ok: false };
      }
      if (mine !== asked || !isLong()) return;
      if (!reply.ok) return ctx.csvError((reply.body && reply.body.error) || _("Could not reach the Statistics service."));
      split = reply.body;
      render();
    }

    function importLong() {
      if (!split) return;  // still being split, or the reason is shown above
      var filled = split.groups.filter(function (group) { return group.values.length; });
      if (!filled.length) return ctx.csvError(_("No group has a value."));
      var names = filled.map(function (group) { return group.name; });
      var title = table.names[Number($("statsLongValue").value)];
      var summary = fmt(_("%s · %s by %s: %s"), [
        ctx.lastImport() ? ctx.lastImport().name : _("CSV"), title,
        table.names[Number($("statsLongGroup").value)],
        filled.map(function (group) { return group.name + " (" + fmt(_("n = %s"), [group.values.length]) + ")"; }).join(", "),
      ]);
      ctx.hideColPick();
      // The rows of different groups do not belong together: no paired analysis.
      ctx.setGroups(
        filled.map(function (group) { return group.values; }),
        { status: "uncertain", reason: "long-table-split-by-group", source: "csv" },
        names, title
      );
      $("statsImportSummary").textContent = summary;
      ctx.closeImportDialog();
    }

    document.querySelectorAll('input[name="statsLayout"]').forEach(function (radio) {
      radio.addEventListener("change", showLayout);
    });
    ["statsLongValue", "statsLongGroup"].forEach(function (id) { $(id).addEventListener("change", ask); });

    return { offerLong: offerLong, isLong: isLong, importLong: importLong };
  };
})();
