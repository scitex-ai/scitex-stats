// SciTeX Statistics: applicable tests (✓/✗ + reasons), the primary recommendation,
// a figure slot, and "Run all applicable" sensitivity analyses.
// All decisions come from the package (/api/v1/stats/tests/recommend, /api/run-all).

(function () {
  "use strict";

  var app = window.stxStatsApp;
  if (!app) return;
  var _ = app._;
  var $ = function (id) { return document.getElementById(id); };

  // Italic Latin statistical symbols (APA) before a relation or in a test name ("t-test", "U test"); Greek stays upright.
  var SYM_RE = /(^|[^A-Za-zÀ-ɏ'’])(p|n|t|F|U|H|W|BM|OR|M|SD)(?=\s*[=<>≥≤]|-test|-value|\s+test|\s*検定|\s*値)/g;

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function symbolSegments(text) {
    var segs = [];
    var last = 0;
    String(text).replace(SYM_RE, function (m, pre, sym, at) {
      var start = at + pre.length;
      if (start > last) segs.push({ text: text.slice(last, start), kind: "text" });
      segs.push({ text: sym, kind: "sym" });
      last = start + sym.length;
      return m;
    });
    if (last < text.length) segs.push({ text: text.slice(last), kind: "text" });
    return segs;
  }

  // A reason item from the package: {msg, args, status}; msg is the gettext msgid.
  function itemText(item) {
    var args = (item.args || []).map(function (a) { return typeof a === "string" ? _(a) : a; });
    return args.length ? app.fmt(_(item.msg), args) : _(item.msg);
  }

  function itemNode(tag, item, cls) {
    var node = el(tag, cls);
    app.setSegments(node, symbolSegments(itemText(item)));
    return node;
  }

  function labelNode(tag, label, cls) {
    var node = el(tag, cls);
    app.setSegments(node, symbolSegments(_(label)));
    return node;
  }

  function currentPayload() {
    var raw = app.readGroups();
    var groups = [];
    var names = [];
    raw.forEach(function (g, i) {
      if (g.length) { groups.push(g); names.push(app.groupName(i)); }
    });
    if (groups.length < 1) return null;
    return { groups: groups, group_names: names, design: $("statsDesign").value, scale: $("statsScale").value };
  }

  var lastPayload = null;
  var lastRec = null;
  var generation = 0;

  function alignmentError(payload, testName) {
    if (!app.rowIntegrityError) return _("Could not verify source row alignment. Reload the application before continuing.");
    return app.rowIntegrityError(testName, payload.design === "paired" ? "within" : payload.design);
  }

  function resetPickerStates() {
    Array.prototype.forEach.call(document.querySelectorAll('input[name="statsTest"]'), function (radio) {
      var label = radio.closest("label.stats-test");
      radio.disabled = false;
      radio.setAttribute("aria-disabled", "false");
      if (label) {
        label.classList.remove("is-disabled");
        label.removeAttribute("title");
      }
    });
  }

  // The rec notes list lives inside the rec card (single verdict block), so
  // clearing the card must preserve it; renderNotes owns its content.
  function clearRecCard() {
    var card = $("statsRecCard");
    Array.prototype.slice.call(card.children).forEach(function (child) {
      if (child.id !== "statsRecNotes") card.removeChild(child);
    });
  }

  function invalidateRecommendation() {
    generation += 1;
    lastPayload = null;
    lastRec = null;
    resetPickerStates();
    renderNotes([]);
    // statsApplicRows was removed with the Applicable-tests rail (#147);
    // applicability survives only as picker dim/disable + hover tooltips.
    var applicRows = $("statsApplicRows");
    if (applicRows) applicRows.textContent = "";
    clearRecCard();
    $("statsAssumptions").textContent = "";
    $("statsRunAll").hidden = true;
    $("statsRunAllOut").hidden = true;
    $("statsRunAllOut").textContent = "";
    setVisible(false);
  }

  function refuseAlignment(message) {
    invalidateRecommendation();
    renderNotes([{ msg: message, args: [] }]);
    setVisible(true);
  }

  function setVisible(show) {
    $("statsSummary").hidden = !show;
    if (show) $("statsEmpty").hidden = true;
    else if ($("statsResult").hidden) $("statsEmpty").hidden = false;
  }

  function renderNotes(notes) {
    var ul = $("statsRecNotes");
    ul.textContent = "";
    (notes || []).forEach(function (n) { ul.appendChild(itemNode("li", n)); });
    ul.hidden = !ul.children.length;
  }

  function renderApplicability(rec) {
    // Operator 2026-10-18 (CCT4437): the rail is removed from the template.
    // Keep the function harmless for any lingering callers; the picker
    // states below remain the live surface.
    var body = $("statsApplicRows");
    if (!body) return;
    body.textContent = "";
    var primaryId = rec.primary && rec.primary.test_id;
    var rows = rec.applicability.slice().sort(function (a, b) {
      var ra = a.test_id === primaryId ? 0 : a.applicable ? 1 : 2;
      var rb = b.test_id === primaryId ? 0 : b.applicable ? 1 : 2;
      return ra - rb;
    });
    rows.forEach(function (row) {
      var tr = el("tr", "stats-applic__row" + (row.applicable ? " is-ok" : " is-no") + (row.test_id === primaryId ? " is-primary" : ""));
      var mark = el("td", "stats-applic__mark", row.applicable ? "✓" : "×"); // ✗ (U+2717) is missing from common phone UI fonts
      mark.setAttribute("aria-label", row.applicable ? _("Applicable") : _("Not applicable"));
      var name = el("td", "stats-applic__name");
      name.appendChild(labelNode("span", row.label));
      if (row.test_id === primaryId) name.appendChild(el("span", "stats-badge stats-badge--primary", _("Recommended")));
      var reasons = el("td", "stats-applic__reasons");
      // Operator 2026-10-18 (CCT4288/4292): no long-form reasons rail.
      // Reasons collapse into a closed details expander; the picker
      // tooltips (applyPickerStates) carry the same text on hover.
      var why = el("details", "stats-reasons-acc");
      why.appendChild(el("summary", "", _("Why")));
      var ul = el("ul", "stats-reasons");
      row.reason_items
        .filter(function (i) { return row.applicable ? i.status !== "fail" : i.status !== "ok"; })
        .forEach(function (i) { ul.appendChild(itemNode("li", i, "is-" + i.status)); });
      why.appendChild(ul);
      reasons.appendChild(why);
      tr.append(mark, name, reasons);
      body.appendChild(tr);
    });
  }

  function renderCard(rec) {
    var card = $("statsRecCard");
    clearRecCard();
    if (!rec.primary) {
      card.appendChild(el("p", "stats-rec__title", _("No test can be recommended for these data.")));
    } else {
      var title = el("p", "stats-rec__title");
      title.append(el("span", "stats-rec__kicker", _("Recommended primary test")), labelNode("strong", rec.primary.label));
      card.append(title, itemNode("p", rec.primary.reason_item, "stats-rec__reason"));
    }
    var path = el("ol", "stats-rec__path");
    rec.decision_path.forEach(function (i) { path.appendChild(itemNode("li", i, "is-" + i.status)); });
    var pathBox = el("details", "stx-acc stats-acc");
    // Closed by default (operator 2026-10-19 results-column cleanup): the
    // verdict is the title + reason; the path is reference one click away.
    pathBox.append(el("summary", "", _("Decision path")), path);
    card.appendChild(pathBox);
    if (rec.alternatives.length) {
      var alts = el("details", "stx-acc stats-acc");
      var list = el("ul", "stats-reasons");
      rec.alternatives.forEach(function (a) {
        var li = el("li");
        li.append(labelNode("strong", a.label), document.createTextNode(": "), itemNode("span", a.why_item));
        list.appendChild(li);
      });
      alts.append(el("summary", "", app.fmt(_("Alternatives (%s), secondary"), [rec.alternatives.length])), list);
      card.appendChild(alts);
    }
    // Notes read as a footnote to the verdict, not a second verdict block:
    // keep them inside the single card but after title/reason/evidence.
    var notes = $("statsRecNotes");
    if (notes) card.appendChild(notes);
  }

  function checkSegments(r) {
    var segs = [];
    if (r.symbol) {
      segs.push({ text: r.symbol, kind: "sym" });
      segs.push({ text: (r.df ? "(" + r.df.join(", ") + ")" : "") + " = " + (r.statistic_apa || ""), kind: "text" });
    } else {
      segs.push({ text: r.statistic_apa || "", kind: "text" });
    }
    if (r.p_apa) segs.push({ text: ", ", kind: "text" }, { text: "p", kind: "sym" }, { text: " " + r.p_apa, kind: "text" });
    if (r.symbol && (r.n || r.N)) segs.push({ text: ", ", kind: "text" }, { text: r.n ? "n" : "N", kind: "sym" }, { text: " = " + (r.n || r.N), kind: "text" });
    return segs;
  }

  var SVG = "http://www.w3.org/2000/svg";
  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG, tag);
    Object.keys(attrs).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    return node;
  }

  // Minimal normal Q-Q plot: points against the fitted reference line.
  function qqPlot(q) {
    var size = 120, pad = 14;
    var xs = q.theoretical, ys = q.observed;
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs);
    var lineY = function (x) { return q.line.slope * x + q.line.intercept; };
    var yv = ys.concat([lineY(x0), lineY(x1)]);
    var y0 = Math.min.apply(null, yv), y1 = Math.max.apply(null, yv);
    var sx = function (x) { return pad + (x - x0) / ((x1 - x0) || 1) * (size - 2 * pad); };
    var sy = function (y) { return size - pad - (y - y0) / ((y1 - y0) || 1) * (size - 2 * pad); };
    var svg = svgEl("svg", { viewBox: "0 0 " + size + " " + size, class: "stats-qq__svg", role: "img" });
    svg.appendChild(svgEl("rect", { x: 0.5, y: 0.5, width: size - 1, height: size - 1, class: "stats-qq__frame" }));
    svg.appendChild(svgEl("line", { x1: sx(x0), y1: sy(lineY(x0)), x2: sx(x1), y2: sy(lineY(x1)), class: "stats-qq__line" }));
    xs.forEach(function (x, i) { svg.appendChild(svgEl("circle", { cx: sx(x), cy: sy(ys[i]), r: 2.2, class: "stats-qq__pt" })); });
    var fig = el("figure", "stats-qq");
    svg.setAttribute("aria-label", app.fmt(_("Normal Q-Q plot: %s"), [_(q.sample)]));
    fig.append(svg, el("figcaption", "", _(q.sample)));
    return fig;
  }

  function renderAssumptions(rec) {
    var box = $("statsAssumptions");
    box.textContent = "";
    var sec = rec.assumption_checks;
    if (!sec || !sec.rows.length) return;
    var acc = el("details", "stx-acc stats-acc");
    // Closed by default (operator 2026-10-19 results-column cleanup): the
    // reason sentence carries the verdict; the table is evidence one click away.
    acc.appendChild(el("summary", "", _("Assumption checks")));
    var body = el("div", "stx-acc__body");
    var table = el("table", "stats-applic stats-applic--checks");
    var head = el("tr");
    [_("Check"), _("Sample"), _("Result"), _("Threshold"), _("Decision")].forEach(function (h) {
      var th = el("th", "", h); th.scope = "col"; head.appendChild(th);
    });
    var thead = el("thead");
    thead.appendChild(head);
    var tbody = el("tbody");
    sec.rows.forEach(function (r) {
      var tr = el("tr", "is-" + r.decision.replace(/\s+/g, "-"));
      var result = el("td", "stats-applic__stat");
      app.setSegments(result, checkSegments(r));
      tr.append(el("td", "", _(r.check)), el("td", "", _(r.sample)), result, itemNode("td", r.threshold), el("td", "stats-check__decision", _(r.decision)));
      tbody.appendChild(tr);
    });
    table.append(thead, tbody);
    var wrap = el("div", "stats-applic-wrap");
    wrap.appendChild(table);
    body.appendChild(wrap);
    sec.notes.forEach(function (n) { body.appendChild(itemNode("p", n, "stats-check-note")); });
    if (sec.qq.length) {
      var grid = el("div", "stats-qq-grid");
      sec.qq.forEach(function (q) { grid.appendChild(qqPlot(q)); });
      body.appendChild(grid);
    }
    acc.appendChild(body);
    box.appendChild(acc);
  }

  // Dim + disable inapplicable tests right in the picker; the failing
  // reason rides the native hover tooltip, so no panel trip is needed.
  function applyPickerStates(rec) {
    var states = {};
    (rec.applicability || []).forEach(function (a) { states[a.test_id] = a; });
    Array.prototype.forEach.call(document.querySelectorAll('input[name="statsTest"]'), function (radio) {
      var a = states[radio.value];
      var label = radio.closest("label.stats-test");
      var reasons = a && !a.applicable
        ? (a.reason_items || []).filter(function (i) { return i.status !== "ok"; })
        : [];
      var text = reasons.map(itemText).join(" · ");
      radio.disabled = !!(a && !a.applicable);
      radio.setAttribute("aria-disabled", radio.disabled ? "true" : "false");
      if (label) {
        label.classList.toggle("is-disabled", radio.disabled);
        if (text) label.setAttribute("title", text);
        else label.removeAttribute("title");
      }
    });
    // A manual pick survives while it still applies; otherwise — or until the
    // user has picked at all — the primary takes over. Either way the
    // checked, applicable test auto-calculates.
    var checked = document.querySelector('input[name="statsTest"]:checked');
    var primaryId = rec.primary && rec.primary.test_id;
    var primaryRadio = primaryId && document.querySelector('input[name="statsTest"][value="' + primaryId + '"]');
    app.manualTestPick = !!(app.manualTestPick && checked && !checked.disabled);
    if (!app.manualTestPick && primaryRadio && !primaryRadio.disabled) primaryRadio.checked = true;
    var sel = document.querySelector('input[name="statsTest"]:checked');
    if (sel && !sel.disabled) document.dispatchEvent(new CustomEvent("stats:auto-calculate"));
  }

  async function recommend(opts) {
    var payload = currentPayload();
    if (!payload) { invalidateRecommendation(); return; }
    var error = alignmentError(payload);
    if (error) { refuseAlignment(error); return; }
    var key = JSON.stringify(payload);
    if (key === lastPayload && !(opts && opts.force)) return;
    invalidateRecommendation();
    lastPayload = key;
    var requestGeneration = generation;
    // POST /api/v1/stats/tests/recommend (data form). include_qq returns the
    // Q-Q points once, under assumption_checks, for the assumption plots.
    var r = await app.apiV1("/tests/recommend", Object.assign({ include_qq: true }, payload));
    // Source provenance can change while compacted arrays remain identical.
    if (requestGeneration !== generation || JSON.stringify(currentPayload()) !== key) return;
    error = alignmentError(payload);
    if (error) { refuseAlignment(error); return; }
    if (!r.ok) {
      lastRec = null;
      renderNotes([{ msg: (r.body && r.body.error) || "Request failed (HTTP %s).", args: r.body && r.body.error ? [] : [r.status] }]);
      var applicRows = $("statsApplicRows");
      if (applicRows) applicRows.textContent = "";
      clearRecCard();
      $("statsAssumptions").textContent = "";
      $("statsRunAll").hidden = true;
      setVisible(true);
      return;
    }
    lastRec = r.body.recommendation;
    renderNotes(lastRec.notes);
    renderApplicability(lastRec);
    renderCard(lastRec);
    renderAssumptions(lastRec);
    applyPickerStates(lastRec);
    $("statsRunAll").hidden = !lastRec.applicability.some(function (t) { return t.applicable; });
    $("statsRunAllOut").hidden = true;
    setVisible(true);
    document.dispatchEvent(new CustomEvent("stats:recommendation", {
      detail: { payload: payload, recommendation: lastRec, slot: $("statsPlotSlot") },
    }));
  }

  function num(v) {
    if (v === null || v === undefined) return "";
    var x = Number(v);
    return Number.isInteger(x) ? String(x) : x.toFixed(2);
  }

  function statSegments(r) {
    if (r.error) return [{ text: r.error, kind: "text" }];
    var segs = [];
    if (r.statistic !== null) {
      var df = Array.isArray(r.df) ? r.df.map(num).join(", ") : num(r.df);
      segs.push({ text: r.stat_symbol, kind: /^[A-Za-z]+$/.test(r.stat_symbol) ? "sym" : "text" });
      segs.push({ text: (df ? "(" + df + ")" : "") + " = " + Number(r.statistic).toFixed(2).replace("-", "−") + ", ", kind: "text" });
    }
    segs.push({ text: "p", kind: "sym" });
    segs.push({ text: " " + (r.p_apa || "n/a"), kind: "text" });
    return segs;
  }

  async function runAll(primaryResult) {
    var payload = currentPayload();
    var out = $("statsRunAllOut");
    if (!payload) { invalidateRecommendation(); return; }
    var error = alignmentError(payload, lastRec && lastRec.primary && lastRec.primary.test_id);
    if (error) { refuseAlignment(error); return; }
    if (!lastRec) return;
    if (JSON.stringify(payload) !== lastPayload) { invalidateRecommendation(); return; }
    if (!app.beginRequest || !app.requestCurrent || !app.requestLatest) return;
    if (primaryResult && !app.requestCurrent(primaryResult.owner)) return;
    var resultOwner = primaryResult ? primaryResult.owner : app.resultOwner();
    var request = app.beginRequest("run-all");
    var requestGeneration = generation;
    var key = JSON.stringify(payload);
    function current() {
      return app.requestCurrent(request) && requestGeneration === generation &&
        (!primaryResult || app.requestCurrent(primaryResult.owner)) &&
        JSON.stringify(currentPayload()) === key;
    }
    var btn = $("statsRunAll");
    out.textContent = "";
    out.hidden = true;
    btn.disabled = true;
    try {
      payload.primary = lastRec.primary ? lastRec.primary.test_id : null;
      payload.alternative = primaryResult ? primaryResult.alternative : $("statsAlt").value;
      var r = await app.api("/api/run-all", payload);
      if (!current()) return;
      out.textContent = "";
      out.hidden = false;
      if (!r.ok) { out.appendChild(el("p", "stats-error", (r.body && r.body.error) || "HTTP " + r.status)); return; }
      var res = r.body;
      var acc = el("details", "stx-acc stats-acc");
      acc.open = true;
      acc.appendChild(el("summary", "", _("Sensitivity analyses")));
      var accBody = el("div", "stx-acc__body");
      var warn = itemNode("p", res.warning_item, "stats-warning");
      warn.setAttribute("role", "note");
      accBody.appendChild(warn);
      var table = el("table", "stats-applic stats-applic--results");
      var head = el("tr");
      [_("Role"), _("Test"), _("Result")].forEach(function (h) { var th = el("th", "", h); th.scope = "col"; head.appendChild(th); });
      var thead = el("thead");
      thead.appendChild(head);
      var tbody = el("tbody");
      res.results.forEach(function (row) {
        var tr = el("tr", row.role === "primary" ? "is-primary" : "");
        var role = el("td");
        role.appendChild(el("span", "stats-badge" + (row.role === "primary" ? " stats-badge--primary" : ""), row.role === "primary" ? _("Primary (pre-specified)") : _("Sensitivity")));
        var val = el("td", "stats-applic__stat");
        app.setSegments(val, statSegments(row));
        tr.append(role, labelNode("td", row.label), val);
        tbody.appendChild(tr);
      });
      table.append(thead, tbody);
      var wrap = el("div", "stats-applic-wrap");
      wrap.appendChild(table);
      accBody.append(wrap, itemNode("p", res.agreement.summary_item, "stats-agreement is-" + res.agreement.status));
      acc.appendChild(accBody);
      out.appendChild(acc);
      document.dispatchEvent(new CustomEvent("stats:sensitivity-result", {
        detail: {
          owner: resultOwner, primary: res.primary_test, alternative: res.alternative,
          tests: res.results.filter(function (row) {
            return row.role === "sensitivity" && Number.isFinite(row.pvalue);
          }).map(function (row) { return row.test_id; }),
        },
      }));
    } catch (e) {
      if (!current()) return;
      out.hidden = false;
      out.textContent = _("Could not reach the Statistics service.");
    } finally {
      if (app.requestLatest(request)) btn.disabled = false;
    }
  }

  function runSensitivityAfterPrimary(event) {
    var result = event.detail;
    var primary = lastRec && lastRec.primary;
    if (!result || !primary || result.test !== primary.test_id || !Number.isFinite(result.pvalue)) return;
    if (lastRec.applicability.some(function (row) {
      return row.applicable && row.test_id !== primary.test_id;
    })) runAll(result);
  }

  var timer = null;
  function soon() {
    invalidateRecommendation();
    clearTimeout(timer);
    timer = setTimeout(function () { recommend(); }, 500);
  }

  function init() {
    // No buttons: data and option input re-derives the recommendation
    // (debounced) and the checked test calculates automatically.
    $("statsRunAll").addEventListener("click", function () { runAll(); });
    document.addEventListener("stats:test-result", runSensitivityAfterPrimary);
    document.addEventListener("stats:data-change", soon);
    $("statsGroups").addEventListener("input", soon);
    new MutationObserver(soon).observe($("statsGroups"), { childList: true });
    $("statsDesign").addEventListener("change", soon);
    $("statsScale").addEventListener("change", soon);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
