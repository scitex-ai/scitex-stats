// Serve the page's /api/v1/stats calls from a test's route table keyed by the
// app's calculation routes (`<mount>/api/run`, `/api/recommend-test`, ...).
//
// The jsdom suites test the page's request ownership and rendering, and keep
// their fixtures in one shape. This adapter does what the server does between
// the two shapes, so those fixtures stay valid:
//   request : POST /api/v1/stats/tests/{id}/run  -> <mount>/api/run {test_name: id, ...}
//             POST /api/v1/stats/tests/posthoc_{m}/run -> <mount>/api/posthoc {method: m, ...}
//             POST /api/v1/stats/tests/recommend -> <mount>/api/recommend-test (minus include_qq)
//             POST /api/v1/stats/corrections/run -> <mount>/api/correct
//             GET  /api/v1/stats/tests?...       -> <mount>/api/tests
//   response: ok -> {data: body} (recommend: {data: {mode, recommendation: body}};
//             correct: {results: [...]} -> {pvalues_apa, corrected_pvalues_apa, reject_null});
//             failure -> problem {detail: body.error}.
// The wire format itself is tested against the real API in tests/scitex_stats/_rest.

const V1 = "/api/v1/stats";

function toLegacy(url, options, mount) {
  const path = String(url).slice(String(url).indexOf(V1) + V1.length);
  const body = options.body ? JSON.parse(options.body) : undefined;
  const withBody = (route, extra) => ({
    url: mount + route,
    options: { ...options, body: JSON.stringify({ ...extra, ...body }) },
    route,
  });
  if (path.startsWith("/tests?")) return { url: mount + "/api/tests", options, route: "/api/tests" };
  if (path === "/tests/recommend") {
    delete body.include_qq;
    return withBody("/api/recommend-test", {});
  }
  if (path === "/corrections/run") return withBody("/api/correct", {});
  const run = /^\/tests\/([^/]+)\/run$/.exec(path);
  if (run) {
    const id = decodeURIComponent(run[1]);
    if (id.startsWith("posthoc_")) return withBody("/api/posthoc", { method: id.slice("posthoc_".length) });
    return withBody("/api/run", { test_name: id });
  }
  throw new Error(`v1_adapter: unmapped ${path}`);
}

function toV1(route, body) {
  if (route === "/api/recommend-test") return { data: { mode: "data", recommendation: body } };
  if (route === "/api/correct") {
    const rows = body.results || [];
    return { data: {
      pvalues_apa: rows.map((r) => r.p_apa),
      corrected_pvalues_apa: rows.map((r) => r.p_adjusted_apa),
      reject_null: rows.map((r) => !!r.rejected),
    } };
  }
  if (route === "/api/tests") {
    return { data: (body.tests || []).map((id) => ({ id, required: [], optional: [], kind: "" })) };
  }
  return { data: body };
}

function v1Fetch(win, legacyFetch) {
  return async (url, options = {}) => {
    if (!String(url).includes(V1)) return legacyFetch(url, options);
    const meta = win.document.querySelector('meta[name="stx-mount"]');
    const legacy = toLegacy(url, options, meta ? meta.content : "");
    const res = await legacyFetch(legacy.url, legacy.options);
    const body = await res.json();
    const out = res.ok ? toV1(legacy.route, body) : { detail: (body && body.error) || "" };
    return { ok: res.ok, status: res.status, json: async () => out };
  };
}

module.exports = { v1Fetch };
