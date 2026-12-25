#!/usr/bin/env python3
# File: src/scitex_stats/_rest/__init__.py

"""The stats REST API and MCP tools, declared once (scitex-sdk ``ApiPlugin``).

Published under the ``scitex.apis`` entry point as ``stats``; any SciTeX host
serves it at ``/api/v1/stats/`` through ``scitex_sdk.app.api_serve`` with no
stats-specific host code, and :func:`register_mcp` turns the same operations
into MCP tools named ``stats_<resource>_<verb>``.

==========================  =================================================  ========
operation                   REST                                               cost
==========================  =================================================  ========
stats.tests.list            GET  /api/v1/stats/tests                (public)   light
stats.tests.get             GET  /api/v1/stats/tests/{test_id}      (public)   light
stats.tests.run             POST /api/v1/stats/tests/{test_id}/run             standard
stats.tests.recommend       POST /api/v1/stats/tests/recommend                 light
stats.factorial-anovas.run  POST /api/v1/stats/factorial-anovas/run            standard
stats.repeated-measures.run POST /api/v1/stats/repeated-measures/run           standard
stats.paired-tables.run     POST /api/v1/stats/paired-tables/run               standard
stats.agreements.run        POST /api/v1/stats/agreements/run                  standard
stats.robust-regressions.run POST /api/v1/stats/robust-regressions/run        standard
stats.normality-checks.run  POST /api/v1/stats/normality-checks/run            standard
stats.descriptives.run      POST /api/v1/stats/descriptives/run                standard
stats.effect-sizes.run      POST /api/v1/stats/effect-sizes/run                standard
stats.power-analyses.run    POST /api/v1/stats/power-analyses/run              light
stats.corrections.run       POST /api/v1/stats/corrections/run                 light
stats.bootstrap-cis.run     POST /api/v1/stats/bootstrap-cis/run               standard
==========================  =================================================  ========

Every POST is a read-only calculation (scope ``stats:<resource>:read``, no
idempotency key) with ``exposure="public_eligible"``: a host may open it to
anonymous callers through its public-tier configuration. A public-class call
is held to that profile (``max_values``, ``max_n_boot``); every caller is held
to the hard caps in :mod:`._inputs` and :mod:`._compute`.

This module needs scitex-sdk (the ``server`` extra); nothing in
``scitex_stats`` imports it, so the plain package never does. A host loads it
through the entry point.
"""

from __future__ import annotations

try:
    from scitex_sdk.app.api_ops import ApiOperation, build_plugin
    from scitex_sdk.app.api_plugin import ApiError, ApiField
except ImportError as exc:  # PS-233: fail loudly with the extra to install
    raise ImportError(
        "scitex_stats._rest needs scitex-sdk, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

from ._compute import (
    BOOTSTRAP_METHODS,
    BOOTSTRAP_STATISTICS,
    CORRECTION_METHODS,
    EFFECT_SIZE_MEASURES,
    POWER_TEST_TYPES,
    RESAMPLING_TOO_LARGE,
)
from ._handlers import TEST_NOT_FOUND
from ._inputs import INVALID, TOO_MANY

NOT_FOUND = ApiError(TEST_NOT_FOUND, 404, "No test with this name")
BAD_INPUT = ApiError(INVALID, 400, "The inputs do not fit the calculation")
TOO_MANY_VALUES = ApiError(TOO_MANY, 413, "More numeric values than this call may send")
TOO_MUCH_RESAMPLING = ApiError(
    RESAMPLING_TOO_LARGE, 413, "More bootstrap work than this call may ask for"
)
DATA_ERRORS = (BAD_INPUT, TOO_MANY_VALUES)

DATA = ApiField("data", "array", False, "Numbers: the (first) sample")
DATA2 = ApiField("data2", "array", False, "Numbers: the second sample")
GROUPS = ApiField(
    "groups", "array", False, "Array of number arrays: one per group (or table row)"
)
GROUP_NAMES = ApiField("group_names", "array", False, "Labels, one per group")
ALPHA = ApiField("alpha", "number", False, "Significance level in (0, 1); default 0.05")

OPERATIONS = (
    ApiOperation(
        "stats",
        "tests",
        "list",
        "scitex_stats._rest._handlers:list_tests",
        summary=(
            "Statistical tests this host runs: id, aliases, description, and the "
            "fields each one reads"
        ),
        paginated=True,
        default_limit=50,
        max_limit=100,
        public=True,
    ),
    # Declared before tests.get on purpose: the SDK mounts routes in
    # declaration order, so the literal tests/recommend must precede the
    # tests/{test_id} pattern or POST tests/recommend answers 405.
    ApiOperation(
        "stats",
        "tests",
        "recommend",
        "scitex_stats._rest._handlers:recommend",
        summary=(
            "Recommend a test: from data (groups) with the decision path, or from "
            "a design description (n_groups, sample_sizes, outcome_type)"
        ),
        params=(
            ApiField("groups", "array", False, "Data form: one number array per group"),
            ApiField(
                "design",
                "string",
                False,
                "independent|between or paired|within; design form also mixed",
                enum=("independent", "between", "paired", "within", "mixed"),
            ),
            ApiField(
                "scale",
                "string",
                False,
                "Data form: measurement scale",
                enum=("continuous", "ordinal", "categorical"),
            ),
            GROUP_NAMES,
            ApiField(
                "assume_equal_variance",
                "boolean",
                False,
                "Data form: Student's instead of Welch's t when variances agree",
            ),
            ApiField(
                "include_qq",
                "boolean",
                False,
                "Data form: add the normal Q-Q points once, under "
                "assumption_checks.qq (at most 20000 values)",
            ),
            ApiField("n_groups", "integer", False, "Design form: number of groups"),
            ApiField("sample_sizes", "array", False, "Design form: size of each group"),
            ApiField(
                "outcome_type",
                "string",
                False,
                "Design form: outcome variable type",
                enum=("continuous", "ordinal", "binary", "categorical"),
            ),
            ApiField("paired", "boolean", False, "Design form: explicitly paired"),
            ApiField(
                "has_control_group",
                "boolean",
                False,
                "Design form: a control group exists",
            ),
            ApiField("n_factors", "integer", False, "Design form: number of factors"),
            ApiField("top_k", "integer", False, "Design form: how many tests (1-50)"),
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
    ApiOperation(
        "stats",
        "tests",
        "get",
        "scitex_stats._rest._handlers:get_test",
        summary="One statistical test (id or alias): description and the fields it reads",
        errors=(NOT_FOUND,),
        public=True,
    ),
    ApiOperation(
        "stats",
        "tests",
        "run",
        "scitex_stats._rest._handlers:run_test",
        summary=(
            "Run one test on inline data; returns statistic, p-value, effect size, "
            "descriptives and a provenance receipt (input hashes). Post-hoc ids "
            "(posthoc_tukey, posthoc_games_howell, posthoc_dunnett, posthoc_auto) "
            "return the pairwise comparisons"
        ),
        params=(
            DATA,
            DATA2,
            GROUPS,
            ApiField(
                "alternative",
                "string",
                False,
                "Alternative hypothesis (tests whose catalogue entry lists it); default two_sided",
                enum=("two_sided", "greater", "less"),
            ),
            ApiField("popmean", "number", False, "Hypothesised mean (ttest_1samp)"),
            ApiField(
                "control_group",
                "integer",
                False,
                "Index of the control group (posthoc_dunnett); default 0",
            ),
            ApiField(
                "omnibus",
                "string",
                False,
                "The omnibus test the post-hoc follows (posthoc_auto)",
                enum=("anova", "welch_anova", "kruskal", "friedman", "anova_rm"),
            ),
            ApiField(
                "equal_variances",
                "boolean",
                False,
                "Equal variances declared in advance (posthoc_auto after ANOVA: Tukey HSD)",
            ),
            ApiField(
                "design",
                "string",
                False,
                "How the data were taken (posthoc_auto): within for paired data, "
                "which are not compared after a test for independent groups",
                enum=("between", "within"),
            ),
            GROUP_NAMES,
        ),
        errors=(NOT_FOUND, BAD_INPUT, TOO_MANY_VALUES),
        item=True,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "factorial-anovas",
        "run",
        "scitex_stats._rest._direct:run_factorial_anovas",
        summary=(
            "Two-way ANOVA on long-form values with factor level labels "
            "(test_anova_2way); returns the ANOVA table and assumption notes"
        ),
        params=(
            ApiField("values", "array", True, "Numbers: the response values"),
            ApiField(
                "factor_a", "array", True, "Level label per value (first factor)"
            ),
            ApiField(
                "factor_b", "array", True, "Level label per value (second factor)"
            ),
            ApiField(
                "factor_a_name", "string", False, "Display name; default Factor A"
            ),
            ApiField(
                "factor_b_name", "string", False, "Display name; default Factor B"
            ),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "repeated-measures",
        "run",
        "scitex_stats._rest._direct:run_repeated_measures",
        summary=(
            "Repeated-measures ANOVA or Cochran's Q on a subjects x conditions "
            "matrix (rectangular; Cochran's Q takes 0/1 only)"
        ),
        params=(
            ApiField(
                "test", "string", False, "Test; default anova_rm",
                enum=("anova_rm", "cochran_q"),
            ),
            ApiField(
                "matrix",
                "array",
                True,
                "Numbers: subjects x conditions (Cochran's Q: 0/1 only)",
            ),
            ApiField(
                "condition_names", "array", False, "Labels, one per condition"
            ),
            ApiField(
                "correction",
                "string",
                False,
                "Sphericity correction (anova_rm); default auto",
                enum=("auto", "none", "gg"),
            ),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "paired-tables",
        "run",
        "scitex_stats._rest._direct:run_paired_tables",
        summary="McNemar's test on a 2x2 table or paired before/after outcomes",
        params=(
            ApiField(
                "table", "array", False, "2x2 counts [[a, b], [c, d]]"
            ),
            ApiField("before", "array", False, "Paired outcomes before (0/1)"),
            ApiField("after", "array", False, "Paired outcomes after (0/1)"),
            ApiField(
                "correction", "boolean", False, "Continuity correction; default true"
            ),
            ApiField(
                "var_before", "string", False, "Before label; default before"
            ),
            ApiField(
                "var_after", "string", False, "After label; default after"
            ),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "agreements",
        "run",
        "scitex_stats._rest._direct:run_agreements",
        summary=(
            "Inter-rater agreement on a subjects x raters matrix: "
            "ICC (Shrout & Fleiss) or Kendall's W"
        ),
        params=(
            ApiField(
                "test", "string", False, "Test; default icc",
                enum=("icc", "kendalls_w"),
            ),
            ApiField(
                "ratings", "array", True, "Numbers: subjects x raters"
            ),
            ApiField(
                "form",
                "string",
                False,
                "ICC form (icc): model_direction, k means the mean of k "
                "raters; default two_way_random_average",
                enum=(
                    "one_way_random_single",
                    "two_way_random_single",
                    "two_way_mixed_single",
                    "one_way_random_average",
                    "two_way_random_average",
                    "two_way_mixed_average",
                ),
            ),
            ApiField(
                "use_abs", "boolean", False, "Absolute scores (kendalls_w)"
            ),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "robust-regressions",
        "run",
        "scitex_stats._rest._direct:run_robust_regressions",
        summary="Theil-Sen robust regression of y on x",
        params=(
            ApiField("x", "array", True, "Numbers: the regressor"),
            ApiField("y", "array", True, "Numbers: the response"),
            ApiField("var_x", "string", False, "Regressor name; default x"),
            ApiField("var_y", "string", False, "Response name; default y"),
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "normality-checks",
        "run",
        "scitex_stats._rest._direct:run_normality_checks",
        summary="Shapiro-Wilk normality check of one sample per array",
        params=(
            ApiField("samples", "array", True, "Arrays: one sample per array"),
            ApiField("names", "array", False, "Labels, one per sample"),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
        compute_cost="standard",
    ),
    ApiOperation(
        "stats",
        "descriptives",
        "run",
        "scitex_stats._rest._compute:run_descriptives",
        summary="Descriptive statistics of one sample (mean, SD, quartiles, ...)",
        params=(
            ApiField("data", "array", True, "Numbers: the sample"),
            ApiField(
                "statistics",
                "array",
                False,
                "Subset of count, mean, std, var, min, q25, median, q75, max, "
                "skewness, kurtosis (default all)",
            ),
        ),
        errors=DATA_ERRORS,
        compute_cost="standard",
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
    ApiOperation(
        "stats",
        "effect-sizes",
        "run",
        "scitex_stats._rest._compute:run_effect_size",
        summary="Effect size of data versus data2, with interpretation (and 95% CI)",
        params=(
            ApiField("data", "array", True, "Numbers: the first group"),
            ApiField("data2", "array", True, "Numbers: the second group"),
            ApiField(
                "measure",
                "string",
                False,
                "Effect size measure",
                enum=EFFECT_SIZE_MEASURES,
            ),
        ),
        errors=DATA_ERRORS,
        compute_cost="standard",
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
    ApiOperation(
        "stats",
        "power-analyses",
        "run",
        "scitex_stats._rest._compute:run_power_analysis",
        summary="Statistical power (given n) or the required sample size (given power)",
        params=(
            ApiField("test_type", "string", False, "Design", enum=POWER_TEST_TYPES),
            ApiField(
                "effect_size",
                "number",
                True,
                "Cohen's d (ttest), f (anova), r (correlation) or w (chi2)",
            ),
            ALPHA,
            ApiField("power", "number", False, "Target power in (0, 1); default 0.8"),
            ApiField(
                "n", "integer", False, "Sample size per group; omit to solve for it"
            ),
            ApiField("n_groups", "integer", False, "Groups (anova) or cells (chi2)"),
            ApiField("ratio", "number", False, "n2 / n1 (ttest); default 1"),
        ),
        errors=(BAD_INPUT,),
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
    ApiOperation(
        "stats",
        "corrections",
        "run",
        "scitex_stats._rest._compute:run_correction",
        summary="Correct p-values for multiple comparisons",
        params=(
            ApiField("pvalues", "array", True, "Raw p-values in [0, 1]"),
            ApiField("method", "string", False, "Correction", enum=CORRECTION_METHODS),
            ALPHA,
        ),
        errors=DATA_ERRORS,
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
    ApiOperation(
        "stats",
        "bootstrap-cis",
        "run",
        "scitex_stats._rest._compute:run_bootstrap_ci",
        summary="Seeded bootstrap confidence interval of the median or mean",
        params=(
            ApiField("data", "array", True, "Numbers: the sample (at least 2)"),
            ApiField(
                "statistic", "string", False, "Statistic", enum=BOOTSTRAP_STATISTICS
            ),
            ApiField("confidence", "number", False, "Level in (0, 1); default 0.95"),
            ApiField(
                "n_resamples",
                "integer",
                False,
                "Resamples (default 10000; public calls at most 10000)",
            ),
            ApiField("method", "string", False, "Interval", enum=BOOTSTRAP_METHODS),
            ApiField("seed", "integer", False, "Seed in [0, 2^32 - 1]; default 42"),
        ),
        errors=(BAD_INPUT, TOO_MANY_VALUES, TOO_MUCH_RESAMPLING),
        compute_cost="standard",
        item=False,
        read_only=True,
        exposure="public_eligible",
    ),
)

PLUGIN = build_plugin("stats", "SciTeX Stats API", "1", OPERATIONS)


def register_mcp(mcp) -> list:
    """Register every operation as an MCP tool (``stats_<resource>_<verb>``)."""
    try:  # PS-233: scitex-sdk is the [server] extra
        from scitex_sdk.app.api_mcp import register_fastmcp
    except ImportError as exc:
        raise ImportError(
            "scitex_stats._rest.register_mcp needs scitex-sdk, which is not "
            "installed. Install the optional stack: pip install 'scitex-stats[server]'"
        ) from exc

    return register_fastmcp(mcp, PLUGIN)


__all__ = ["OPERATIONS", "PLUGIN", "register_mcp"]

# EOF
