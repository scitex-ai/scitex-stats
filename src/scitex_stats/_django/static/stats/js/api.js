// SciTeX Statistics: HTTP helpers (app routes under STX_MOUNT).
// Classic script, loaded before app.js.

(function () {
  "use strict";

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  async function api(path, payload) {
    var options = payload === undefined
      ? { method: "GET" }
      : {
          method: "POST",
          // The app is CSRF-protected on writes: the page carries the token and
          // every POST sends it back, so a cross-site page cannot save into a
          // project on the user's behalf.
          headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
          body: JSON.stringify(payload),
        };
    var res = await fetch(STX_MOUNT + path, options);
    var body = {};
    try { body = await res.json(); } catch (e) { /* non-JSON */ }
    return { ok: res.ok, status: res.status, body: body };
  }

  window.stxStatsApi = { csrfToken: csrfToken, api: api };
})();
