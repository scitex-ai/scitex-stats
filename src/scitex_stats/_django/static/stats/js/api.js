// SciTeX Statistics: HTTP helpers.
// Classic script, loaded before app.js.
//
// Two surfaces:
// * api(path)   — the app's own routes (project files, saves, plot, report,
//                 run-all), joined onto STX_MOUNT;
// * apiV1(path) — the SciTeX API at /api/v1/stats/: the same operations agents
//                 and scripts call. It is a site-level surface (the hub and the
//                 standalone server both serve it at the root), so it is NOT
//                 joined onto STX_MOUNT.

(function () {
  "use strict";

  var API_V1 = "/api/v1/stats";

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
  }

  function postOptions(payload) {
    return {
      method: "POST",
      credentials: "same-origin",
      // The app is CSRF-protected on writes: the page carries the token and
      // every POST sends it back, so a cross-site page cannot save into a
      // project on the user's behalf.
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
      body: JSON.stringify(payload),
    };
  }

  async function api(path, payload) {
    var options = payload === undefined ? { method: "GET" } : postOptions(payload);
    var res = await fetch(STX_MOUNT + path, options);
    var body = {};
    try { body = await res.json(); } catch (e) { /* non-JSON */ }
    return { ok: res.ok, status: res.status, body: body };
  }

  // A success answers {data: ...}; a failure is RFC 9457 problem+json. The
  // caller gets {ok, status, body} with body = data, or {error: detail}.
  async function apiV1(path, payload, project) {
    var options = payload === undefined
      ? { method: "GET", credentials: "same-origin" }
      : postOptions(payload);
    if (project && options.headers) {
      options.headers["X-SciTeX-Stats-Project"] = encodeURIComponent(project);
    }
    var res = await fetch(API_V1 + path, options);
    var body = {};
    try { body = await res.json(); } catch (e) { /* non-JSON */ }
    if (!res.ok) return { ok: false, status: res.status, body: { error: body.detail || body.title || "" } };
    return { ok: true, status: res.status, body: body.data };
  }

  // GET /api/v1/stats/tests says which fields each test reads. A run sends
  // only those, because the API refuses a field a test would ignore.
  var catalogue = {};

  function setCatalogue(entries) {
    catalogue = {};
    (entries || []).forEach(function (entry) { catalogue[entry.id] = entry; });
  }

  // The calculator's run payload ({test_name, data, data2, groups, alternative,
  // popmean, group_names}) as the body of POST /tests/{test_id}/run.
  function runBody(payload) {
    var entry = catalogue[payload.test_name];
    var allowed = entry
      ? entry.required.concat(entry.optional, entry.kind === "contingency" ? ["data", "data2"] : [])
      : ["data", "data2", "groups"];
    var body = {};
    allowed.forEach(function (key) {
      if (payload[key] === undefined) return;
      body[key] = key === "alternative" ? String(payload[key]).replace("-", "_") : payload[key];
    });
    // A one-sided choice is always sent: a test without a one-sided form must
    // refuse it, not answer with its ordinary p-value.
    if (payload.alternative && payload.alternative !== "two-sided")
      body.alternative = String(payload.alternative).replace("-", "_");
    if (body.group_names) {
      var n = body.groups ? body.groups.length : body.data2 ? 2 : 1;
      body.group_names = body.group_names.slice(0, n);
    }
    return body;
  }

  function runTest(payload, project) {
    return apiV1("/tests/" + encodeURIComponent(payload.test_name) + "/run", runBody(payload), project);
  }

  window.stxStatsApi = {
    csrfToken: csrfToken, api: api, apiV1: apiV1,
    setCatalogue: setCatalogue, runBody: runBody, runTest: runTest,
  };
})();
