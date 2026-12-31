"""Schema for the MCP run_test tool."""

import mcp.types as types


def run_test_tool_schema() -> types.Tool:
    """Describe the tests and inputs accepted by run_test."""
    from ._handlers._run_test import _TEST_DISPATCH

    return types.Tool(
        name="run_test",
        description=(
            "Run statistical tests on data — t-test (Student/Welch/"
            "paired/one-sample), Levene, ANOVA (one-way/Welch/repeated-measures/two-way), "
            "Mann-Whitney U, Wilcoxon signed-rank, Kruskal-Wallis, Friedman, "
            "Brunner-Munzel, Pearson/Spearman/Kendall/Theil-Sen correlation, "
            "chi-square, Fisher's exact, McNemar, Cochran's Q, Shapiro-Wilk, "
            "Kolmogorov-Smirnov. Drop-in replacement for `scipy.stats.ttest_ind`, "
            "`ttest_rel`, `mannwhitneyu`, `wilcoxon`, `f_oneway`, `kruskal`, "
            "`pearsonr`, `spearmanr`, `chi2_contingency`, `shapiro`, `kstest`, "
            "etc. Use whenever the user asks to 'run a t-test', 'compare two "
            "groups', 'test correlation', 'test normality', 'test independence', "
            "'do an ANOVA'. Accepts raw arrays or a CSV with named columns. "
            "For one row per value, pass group_col and value_col instead of columns. "
            "Returns test statistic, p-value, effect size, and confidence "
            "intervals in one call."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "test_name": {
                    "type": "string",
                    "description": "Name of test to run",
                    "enum": list(_TEST_DISPATCH),
                },
                "data": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": (
                        "Data arrays for each group (alternative to data_file+columns). "
                        "anova_2way: [values, level of factor A, level of factor B], "
                        "one entry per observation, levels as numeric codes"
                    ),
                },
                "data_file": {
                    "type": "string",
                    "description": "Path to a CSV file instead of data",
                },
                "columns": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Column names to extract from data_file",
                },
                "group_col": {
                    "type": "string",
                    "description": "Group column in a file with one row per value",
                },
                "value_col": {
                    "type": "string",
                    "description": "Numeric column in a file with one row per value",
                },
                "sep": {
                    "type": "string",
                    "description": "File separator. Omit to estimate it.",
                },
                "alternative": {
                    "type": "string",
                    "description": (
                        "Alternative hypothesis; a test without a one-sided form "
                        "(ANOVA, chi2, shapiro, theilsen, ...) refuses less/greater"
                    ),
                    "enum": ["two-sided", "less", "greater"],
                    "default": "two-sided",
                },
            },
            "required": ["test_name"],
        },
    )
