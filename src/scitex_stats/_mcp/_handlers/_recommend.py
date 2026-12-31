#!/usr/bin/env python3
# Timestamp: 2026-01-25
# File: src/scitex/stats/_mcp/_handlers/_recommend.py

"""Test recommendation handler."""

from __future__ import annotations

import asyncio
from datetime import datetime

__all__ = ["recommend_tests_handler"]


def _get_test_rationale(test_name: str, description: str) -> str:
    """Get rationale for recommending a specific test."""
    rationales = {
        "brunner_munzel": "Robust nonparametric test - no normality/equal variance assumptions",
        "ttest_welch": "Compares independent group means without assuming equal variances",
        "ttest_rel": "Parametric test for paired/matched samples",
        "ttest_1samp": "One-sample t-test for comparing to a population mean",
        "mannwhitneyu": "Nonparametric alternative to independent t-test",
        "wilcoxon": "Nonparametric alternative to paired t-test",
        "anova": "Parametric test for comparing 3+ groups",
        "welch_anova": "Parametric test for comparing 3+ groups whose variances may differ",
        "anova_rm": "Parametric test for 3+ conditions measured on the same subjects",
        "friedman": "Compares ranks across three or more conditions measured on the same subjects",
        "kruskal": "Nonparametric alternative to one-way ANOVA",
        "chi2": "Test for independence in contingency tables",
        "fisher_exact": "Exact test for small sample contingency tables",
        "mcnemar": "Compares paired binary outcomes using pairs whose outcomes differ",
        "pearson": "Parametric correlation coefficient",
        "spearman": "Nonparametric rank correlation",
        "kendall": "Robust nonparametric correlation for ordinal data",
    }
    return rationales.get(test_name, description)


async def recommend_tests_handler(
    n_groups: int = 2,
    sample_sizes: list[int] | None = None,
    outcome_type: str = "continuous",
    design: str | None = None,
    paired: bool | None = None,
    has_control_group: bool = False,
    top_k: int = 3,
) -> dict:
    """Recommend appropriate statistical tests based on data characteristics."""
    try:
        from scitex_stats.auto import StatContext, recommend_tests

        loop = asyncio.get_event_loop()
        effective_design = (
            design if design is not None else ("within" if paired else "between")
        )

        def do_recommend():
            ctx = StatContext(
                n_groups=n_groups,
                sample_sizes=sample_sizes or [30] * n_groups,
                outcome_type=outcome_type,
                design=effective_design,
                paired=paired,
                has_control_group=has_control_group,
                n_factors=1,
            )
            tests = recommend_tests(ctx, top_k=top_k)

            # Get details about each recommended test
            from scitex_stats.auto._recommendation import WELCH_RULE
            from scitex_stats.auto._rules import TEST_RULES

            from ._run_test import tool_name

            recommendations = []
            for test_name in tests:
                rule = (
                    WELCH_RULE
                    if test_name == WELCH_RULE.name
                    else TEST_RULES.get(test_name)
                )
                if rule:
                    name = tool_name(test_name)
                    recommendations.append(
                        {
                            "name": name,
                            "family": rule.family,
                            "priority": rule.priority,
                            "needs_normality": rule.needs_normality,
                            "needs_equal_variance": rule.needs_equal_variance,
                            "rationale": _get_test_rationale(name, rule.description),
                        }
                    )

            return ctx, recommendations

        ctx, recommendations = await loop.run_in_executor(None, do_recommend)

        return {
            "success": True,
            "context": {
                "n_groups": n_groups,
                "sample_sizes": sample_sizes,
                "outcome_type": outcome_type,
                "design": ctx.design,
                "paired": ctx.paired,
                "has_control_group": has_control_group,
            },
            "recommendations": recommendations,
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


def _decision_reason(row):
    """Keep every blocker for a rejection and every caveat for an eligible test."""
    status = "note" if row["applicable"] else "fail"
    messages = [
        item["text"] for item in row["reason_items"] if item["status"] == status
    ]
    return " | ".join(messages) or None


def _brief_results(out):
    """Keep the decision evidence and one reportable primary result."""
    if "applicability" in out:
        return {
            "applicability": [
                {
                    "test_id": row["test_id"],
                    "applicable": row["applicable"],
                    "reason": _decision_reason(row),
                }
                for row in out["applicability"]
            ]
        }
    fields = (
        "test_id",
        "role",
        "statistic",
        "df",
        "pvalue",
        "p_value_text",
        "significant",
        "error",
    )
    reporting = (
        "effect_size",
        "effect_size_metric",
        "effect_size_ci_lower",
        "effect_size_ci_upper",
        "ci_level",
        "effect_size_ci_method",
        "n_per_group",
        "apa_plain",
    )
    results = []
    for row in out["results"]:
        keys = fields + reporting if row["role"] == "primary" else fields
        results.append({key: row[key] for key in keys if key in row})
    hint = 'Set detail="full" for all results, assumptions and provenance.'
    if any(row.get("effect_size_ci_method") for row in results):
        hint += (
            " The normal approximation interval describes the standardized effect. "
            "It can disagree with the small-sample t-test of the mean difference."
        )
    return {
        "primary_test": out["primary_test"],
        "primary_source": out["primary_source"],
        "warning": out["warning"],
        "agreement": out["agreement"],
        "results": results,
        "hint": hint,
    }


def recommend_data_handler(fn_name: str, detail: str = "full", **kwargs) -> dict:
    """Run a data-driven recommendation and shape its requested detail."""
    import scitex_stats._recommend as rec

    if detail not in ("summary", "full"):
        return {"success": False, "error": "Choose detail='summary' or detail='full'."}
    try:
        out = getattr(rec, fn_name)(**kwargs)
    except (TypeError, ValueError) as exc:
        return {"success": False, "error": str(exc)}
    if isinstance(out, list):
        out = {"applicability": out}
    if detail == "summary":
        return {"success": True, **_brief_results(out), "detail": "summary"}
    return {"success": True, **out}


# EOF
