// SciTeX Statistics: result tables (label/value rows, descriptives).
// Classic script, loaded before app.js. DOM only, no innerHTML.

(function () {
  "use strict";

  var setSegments = window.stxStatsText.setSegments;
  var translated = window.stxStatsText.translated;
  var $ = function (id) { return document.getElementById(id); };

  // Cells are strings or segment arrays.
  function cell(el, v) {
    if (Array.isArray(v)) setSegments(el, v);
    else el.textContent = v;
  }

  function rows(tbody, pairs) {
    tbody.textContent = "";
    pairs.forEach(function (p) {
      if (p[1] === undefined || p[1] === null || p[1] === "") return;
      var tr = document.createElement("tr");
      var th = document.createElement("th");
      cell(th, p[0]);
      var td = document.createElement("td");
      cell(td, p[1]);
      tr.append(th, td);
      tbody.appendChild(tr);
    });
  }

  function descriptives(desc) {
    var table = $("statsDescTable");
    table.hidden = !desc;
    if (!desc) return;
    var head = $("statsDescHead");
    var body = $("statsDescRows");
    head.textContent = "";
    body.textContent = "";
    var hr = document.createElement("tr");
    desc.columns.forEach(function (segs) {
      var th = document.createElement("th");
      th.scope = "col";
      setSegments(th, translated(segs));
      hr.appendChild(th);
    });
    head.appendChild(hr);
    desc.rows.forEach(function (r) {
      var tr = document.createElement("tr");
      r.forEach(function (segs) {
        var td = document.createElement("td");
        setSegments(td, segs);
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  window.stxStatsTables = { cell: cell, rows: rows, descriptives: descriptives };
})();
