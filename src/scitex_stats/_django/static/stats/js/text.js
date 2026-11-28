// SciTeX Statistics: gettext and APA text segments (DOM only, no innerHTML).
// Classic script, loaded before app.js.

(function () {
  "use strict";

  // Django-compatible gettext over the {% scitex_js_catalog %} json_script.
  var CATALOG = {};
  document
    .querySelectorAll('script[type="application/json"][id^="scitex-i18n-catalog-"]')
    .forEach(function (el) {
      try {
        Object.assign(CATALOG, (JSON.parse(el.textContent || "{}") || {}).catalog || {});
      } catch (e) { /* no catalog: English */ }
    });
  function _(msgid) {
    var t = CATALOG[msgid];
    return typeof t === "string" && t ? t : Array.isArray(t) ? t[0] : msgid;
  }
  function fmt(template, args) {
    var i = 0;
    return template.replace(/%s/g, function () { return String(args[i++]); });
  }

  // ---- APA symbols ------------------------------------------------------
  // Segments {text, kind} come from the package's result["apa"]; kind is
  // text | sym (italic Latin) | greek (upright) | sub | sup. DOM only, no innerHTML.
  var SEG_TAGS = { sym: "i", greek: "span", sub: "sub", sup: "sup" };

  function segNode(seg) {
    var tag = SEG_TAGS[seg.kind];
    if (!tag) return document.createTextNode(String(seg.text));
    var el = document.createElement(tag);
    if (seg.kind === "sym") el.className = "stx-sym";
    if (seg.kind === "greek") el.className = "stx-sym stx-sym--greek";
    el.textContent = String(seg.text);
    return el;
  }

  function setSegments(el, segs) {
    el.textContent = "";
    segs.forEach(function (s) { el.appendChild(segNode(s)); });
  }

  function T(text) { return { text: text, kind: "text" }; }
  function S(text) { return { text: text, kind: "sym" }; }

  // Italicize the first standalone `sym` in an (already translated) string,
  // so "p-value" and "p値" both keep an italic p.
  function withSymbol(text, sym) {
    text = String(text);
    if (!sym) return [T(text)];
    var re = new RegExp("(^|[^A-Za-z])" + sym + "(?![A-Za-z])");
    var m = re.exec(text);
    if (!m) return [T(text)];
    var at = m.index + m[1].length;
    return [T(text.slice(0, at)), S(sym), T(text.slice(at + sym.length))].filter(function (s) { return s.text; });
  }

  // Library segments carry English label text; translate each text piece.
  function translated(segs) {
    return (segs || []).map(function (s) { return s.kind === "text" ? T(_(s.text)) : s; });
  }

  window.stxStatsText = { _: _, fmt: fmt, segNode: segNode, setSegments: setSegments, T: T, S: S, withSymbol: withSymbol, translated: translated };
})();
