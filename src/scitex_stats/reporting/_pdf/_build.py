#!/usr/bin/env python3
# File: src/scitex_stats/reporting/_pdf/_build.py
"""Assemble the report model: ordered sections of typed blocks made of APA segments.

Renderers (HTML, Markdown, PDF) only lay the model out; every number and
word is decided here, so all formats say the same thing.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Sequence

from scitex_stats._utils._apa._segments import plain

from . import _analysis, _figure, _methods, _sections
from ._identity import primary_digest
from ._inputs import Prepared, prepare
from ._render import pdf_renderer

SECTIONS = (
    ("meta", "Report information"),
    ("data", "Data summary"),
    ("assumptions", "Assumption checks"),
    ("selection", "Test selection"),
    ("primary", "Primary result"),
    ("sensitivity", "Sensitivity analyses"),
    ("posthoc", "Post-hoc comparisons"),
    ("figures", "Figures"),
    ("methods", "Methods"),
    ("references", "References"),
)


def build_report(
    data: Any,
    design: Any = "between",
    *,
    group_names: Optional[Sequence[str]] = None,
    alpha: float = 0.05,
    seed: int = 42,
    posthoc: str = "auto",
    friedman_method: str = "nemenyi",
    equal_variances: Optional[bool] = None,
    title: str = "Statistical report",
    y_label: str = "Value",
    timestamp: Optional[str] = None,
) -> Dict[str, Any]:
    """Run the whole analysis and return the renderer-neutral report model.
    ``equal_variances`` is the caller's ADVANCE DECLARATION for the ANOVA path; it defaults to
    ``None`` ("not declared"), which keeps the post-hoc on Games-Howell. The report never infers
    it from the observed Brown-Forsythe result.
"""
    from scitex_stats import _provenance
    from scitex_stats.posthoc._shown import bracket_note, bracket_pairs, compare_pairs

    if posthoc not in ("auto", "always", "never"):
        raise ValueError("posthoc must be 'auto', 'always' or 'never'")
    prep = prepare(data, design, group_names)
    k = len(prep.groups)
    an = _analysis.analyse(prep, alpha)
    primary_test = an["primary"]["test"]
    primary = an["primary_result"]
    primary_receipt = primary["provenance"]
    primary_p = an["primary_summary"].get("pvalue")
    others = an["sensitivity"]
    agree = an["agreement"]

    ph = None
    if k >= 3 and posthoc != "never":
        ph = compare_pairs(prep.groups, primary_test, design=prep.design, group_names=prep.names, alpha=alpha,
                         omnibus_pvalue=primary_p,
                         # The caller's DECLARATION, never the observed check: passing
                         # an["equal_variances"] made Tukey a data-dependent choice.
                         equal_variances=equal_variances,
                         friedman_method=friedman_method, when="always" if posthoc == "always" else "significant", seed=seed)
        if ph.get("omnibus"):
            ph["omnibus"]["name"] = an["primary"]["label"]

    pairs = None if k < 3 else bracket_pairs(ph) if ph else []
    spec = _figure.plot_spec(primary, prep.names, prep.groups, pairs, y_label, seed=seed)
    svg = _figure.render_svg(spec)
    note = bracket_note(ph) if k >= 3 else "The bracket shows the primary test."

    versions = _provenance.library_versions()
    renderer = pdf_renderer() or "HTML/Markdown only (WeasyPrint not installed)"
    ctx = {"generated_at": timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "alpha": alpha,
           "seed": seed, "versions": versions, "renderer": renderer,
           "primary_sha256": (primary.get("provenance") or {}).get("result_sha256")}
    # The page and report share the same methods paragraph builder.
    methods = _methods.methods_text(
        primary=primary_test,
        design=prep.design,
        alpha=alpha,
        k=k,
        rationale_short=_short_rationale(an, prep),
        posthoc={"method": ph["method"], "forced": posthoc == "always"} if ph and ph.get("ran") else None,
        sensitivity=[o["test"] for o in others],
        seed=seed,
    )

    content = {
        "meta": _sections._meta(prep, ctx),
        "data": _sections._data(prep, primary_test),
        "assumptions": _sections._assumptions(an),
        "selection": _sections._selection(an),
        "primary": _sections._primary(an),
        "sensitivity": _sections._sensitivity(others, agree, alpha, an["warning"]),
        "posthoc": _sections._posthoc(ph, k),
        "figures": [{"type": "figure", "svg": svg, "spec": spec,
                     "caption": _sections._t(f"Figure 1. {y_label} by {'condition' if prep.design == 'within' else 'group'}: boxes show median and IQR, "
                                   f"points are observations{', dots with bars are means with 95% CIs' if _mean_ci(spec) else ''}. {note}")}],
        "methods": [_sections._para(methods["segments"], "methods")],
        "references": [{"type": "list", "items": [_sections._t(r) for r in _methods.references(
            primary_test, [o["test"] for o in others], (ph or {}).get("references", []), prep.design)]}],
    }
    sections = [{"id": sid, "title": stitle, "blocks": content[sid]} for sid, stitle in SECTIONS]
    model = {
        "schema": "scitex-stats/report/v1",
        "title": title,
        "subtitle": f"{an['primary']['label']} · {', '.join(prep.names)}",
        "generated_at": ctx["generated_at"],
        "sections": sections,
        "summary": {
            "design": prep.design, "groups": prep.names, "n": [int(g.size) for g in prep.groups],
            "input_sha256": prep.input_sha256, "primary_test": primary_test,
            "primary_pvalue": primary_p,
            "primary_digest": primary_digest(primary),
            "primary_provenance": {
                key: primary_receipt[key] for key in ("input_sha256", "result_sha256")
            },
            "primary_apa": (primary.get("apa") or {}).get("plain") or an["primary_summary"].get("apa_plain"),
            "sensitivity": [{"test": o["test"], "pvalue": o["result"].get("pvalue")} for o in others],
            "agreement": agree,
            "posthoc": None if ph is None else {
                "method": ph.get("method"), "correction": ph.get("correction"), "ran": ph.get("ran"),
                "omnibus_significant": (ph.get("omnibus") or {}).get("significant"), "flags": ph.get("flags", []),
                "comparisons": [{k2: c[k2] for k2 in ("group_i", "group_j", "p_adjusted", "p_apa", "effect_size",
                                                      "effect_size_metric", "significant")} for c in ph.get("comparisons", [])]},
            "seed": seed, "alpha": alpha,
        },
    }
    if prep.rows_without_group:
        model["summary"]["rows_without_group"] = prep.rows_without_group
    return model


def _mean_ci(spec: Dict[str, Any]) -> bool:
    return any(layer.get("type") == "center" and layer.get("estimator") == "mean_ci" for layer in spec.get("layers", []))


def _short_rationale(an: Dict[str, Any], prep: Prepared) -> str:
    basis = an["checks"]["normality"].get("basis") or "the data"
    normal = f"normality not rejected for {basis}" if an["normal"] else f"normality rejected or not assessable for {basis}"
    if prep.design == "within":
        return normal
    var = {True: "equal variances not rejected", False: "variances differ", None: "variance equality not assessable"}[an["equal_variances"]]
    return f"{normal}; {var}"


def model_text(model: Dict[str, Any]) -> str:
    """Plain text of every block, for determinism checks and search."""
    out = [model["title"], model["subtitle"]]
    for s in model["sections"]:
        out.append(s["title"])
        for b in s["blocks"]:
            if b["type"] == "paragraph":
                out.append(plain(b["segments"]))
            elif b["type"] == "table":
                out += [b.get("caption") or ""] + [" | ".join(plain(c) for c in row) for row in [b["columns"], *b["rows"]]]
                out += [plain(b["note"])] if b.get("note") else []
            elif b["type"] == "kv":
                out += [f"{plain(a)}: {plain(v)}" for a, v in b["rows"]]
            elif b["type"] == "list":
                out += [plain(i) for i in b["items"]]
            elif b["type"] == "figure":
                out.append(plain(b["caption"]))
    return "\n".join(out)


__all__ = ["SECTIONS", "build_report", "model_text"]

# EOF
