// SciTeX Statistics: copy the result (HTML keeps italics in Word/Docs).
// Classic script: registers a factory that app.js calls with its context.

(function () {
  "use strict";

  window.stxStatsModules = window.stxStatsModules || {};
  window.stxStatsModules.copy = function (ctx) {
    var $ = ctx['$'];
    var _ = ctx['_'];
    var requestCurrent = ctx['requestCurrent'];
    var lastResult = ctx['lastResult'];

    function escapeHtml(text) {
      var div = document.createElement("div");
      div.textContent = String(text);
      return div.innerHTML;
    }

    // Title, APA summary, methods paragraph and table, as HTML
    // (keeps <i>/<sub> in Word/Docs) and plain text.
    function resultClip() {
      var title = $("statsResultTitle").textContent;
      var table = $("statsResultRows").closest("table");
      var rowsText = Array.prototype.map.call(table.rows, function (tr) {
        return Array.prototype.map.call(tr.cells, function (c) { return c.textContent; }).join("\t");
      }).join("\n");
      var summaryHtml = ctx.lastApaHtml() || escapeHtml(ctx.lastPlain());
      var desc = $("statsDescTable");
      var descHtml = desc.hidden ? "" : '<table border="1" cellpadding="4" style="border-collapse:collapse">' +
        desc.tHead.innerHTML + desc.tBodies[0].innerHTML + "</table><br>";
      var tableHtml = descHtml + '<table border="1" cellpadding="4" style="border-collapse:collapse">' +
        table.tBodies[0].innerHTML + "</table>";
      var methods = ctx.lastMethodsPlain ? ctx.lastMethodsPlain() : "";
      var methodsHtml = methods ? "<p><b>" + _("Methods") + "</b></p><p>" + escapeHtml(methods) + "</p>" : "";
      var methodsText = methods ? "\n\nMethods\n" + methods : "";
      return {
        html: "<p><b>" + escapeHtml(title) + "</b></p><p>" + summaryHtml + "</p>" + methodsHtml + tableHtml,
        text: title + "\n" + ctx.lastPlain() + methodsText + (rowsText ? "\n\n" + rowsText : ""),
      };
    }

    // No ClipboardItem or plain http: copying a selected rendered element still carries formatting.
    function legacyCopy(clip) {
      var holder = document.createElement("div");
      holder.contentEditable = "true";
      holder.innerHTML = clip.html;
      holder.style.cssText = "position:fixed;top:0;left:-9999px;opacity:0;pointer-events:none;white-space:pre-wrap";
      document.body.appendChild(holder);
      var sel = window.getSelection();
      var range = document.createRange();
      range.selectNodeContents(holder);
      sel.removeAllRanges();
      sel.addRange(range);
      // Set the data ourselves: the browser's own serialization inlines the page's (dark) theme colours.
      function onCopy(e) {
        if (!e.clipboardData) return;
        e.clipboardData.setData("text/html", clip.html);
        e.clipboardData.setData("text/plain", clip.text);
        e.preventDefault();
      }
      document.addEventListener("copy", onCopy, true);
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.removeEventListener("copy", onCopy, true);
      sel.removeAllRanges();
      holder.remove();
      return ok;
    }

    function selectResultText() {
      var range = document.createRange();
      range.selectNodeContents($("statsFormatted"));
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    }

    var copyTimer = null;

    function showCopyState(state) {
      var btn = $("statsCopy");
      var label = btn.querySelector(".stats-copy__label");
      var message = state === "copied" ? _("Copied") : state === "failed" ? _("Copy failed") : _("Copy");
      label.textContent = message;
      btn.dataset.state = state;
      $("statsCopyStatus").textContent = state === "idle" ? "" : message;
      clearTimeout(copyTimer);
      if (state !== "idle") copyTimer = setTimeout(function () { showCopyState("idle"); }, 1500);
    }

    function copyText(text, statusEl) {
      function done(ok) {
        if (statusEl) statusEl.textContent = ok ? _("Copied") : _("Copy failed");
      }
      if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
        return;
      }
      var holder = document.createElement("textarea");
      holder.value = text;
      holder.style.cssText = "position:fixed;top:0;left:-9999px;opacity:0";
      document.body.appendChild(holder);
      holder.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      holder.remove();
      done(ok);
    }

    function copyMethods() {
      if (ctx.lastMethodsPlain) copyText(ctx.lastMethodsPlain(), $("statsMethodsCopyStatus"));
    }

    async function copyResult() {
      if (!lastResult()) return;
      var owner = ctx.resultOwner();
      var clip = resultClip();
      var ok = false;
      if (window.isSecureContext && navigator.clipboard && navigator.clipboard.write && window.ClipboardItem) {
        try {
          await navigator.clipboard.write([new ClipboardItem({
            "text/html": new Blob([clip.html], { type: "text/html" }),
            "text/plain": new Blob([clip.text], { type: "text/plain" }),
          })]);
          ok = true;
        } catch (e) { ok = false; }
      }
      if (!requestCurrent(owner)) return;
      if (!ok) ok = legacyCopy(clip);
      if (!ok) selectResultText();
      if (!requestCurrent(owner)) return;
      showCopyState(ok ? "copied" : "failed");
    }

    var methodsBtn = $("statsMethodsCopy");
    if (methodsBtn) methodsBtn.addEventListener("click", copyMethods);

    return { showCopyState: showCopyState, copyResult: copyResult, copyMethods: copyMethods };
  };
})();
