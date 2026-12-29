"""Schema for the MCP run_test tool."""

import mcp.types as types


def run_test_tool_schema() -> types.Tool:
    """Describe the tests and inputs accepted by run_test."""
    return types.Tool(
        name="run_test",
        description=(
            "Run statistical tests on data — t-test (independent/Welch/"
            "paired/one-sample), ANOVA (one-way/repeated-measures/two-way), "
            "Mann-Whitney U, Wilcoxon signed-rank, Kruskal-Wallis, Friedman, "
            "Brunner-Munzel, Pearson/Spearman/Kendall/Theil-Sen correlation, "
            "chi-square, Fisher's exact, McNemar, Cochran's Q, Shapiro-Wilk, "
            "Kolmogorov-Smirnov. Drop-in replacement for `scipy.stats.ttest_ind`, "
            "`ttest_rel`, `mannwhitneyu`, `wilcoxon`, `f_oneway`, `kruskal`, "
            "`pearsonr`, `spearmanr`, `chi2_contingency`, `shapiro`, `kstest`, "
            "etc. Use whenever the user asks to 'run a t-test', 'compare two "
            "groups', 'test correlation', 'test normality', 'test independence', "
            "'do an ANOVA'. Accepts raw arrays OR a CSV path + column names. "
            "Returns test statistic, p-value, effect size, and confidence "
            "intervals in one call."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "test_name": {
                    "type": "string",
                    "description": "Name of test to run",
                    "enum": [
                        # Parametric
                        "ttest_ind",
                        "ttest_welch",
                        "ttest_paired",
                        "ttest_rel",
                        "ttest_1samp",
                        "anova",
                        "anova_rm",
                        "welch_anova",
                        "anova_2way",
                        # Nonparametric (5)
                        "brunner_munzel",
                        "mannwhitneyu",
                        "wilcoxon",
                        "kruskal",
                        "friedman",
                        # Correlation (4)
                        "pearson",
                        "spearman",
                        "kendall",
                        "theilsen",
                        # Categorical (4)
                        "chi2",
                        "fisher_exact",
                        "mcnemar",
                        "cochran_q",
                        # Normality (4)
                        "shapiro",
                        "normality",
                        "ks_1samp",
                        "ks_2samp",
                    ],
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
                    "description": "Path to CSV file (use with columns instead of data)",
                },
                "columns": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Column names to extract from data_file",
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
