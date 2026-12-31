// SciTeX Statistics: the test picker's catalogue and the sample data.
// Classic script, loaded before app.js.

(function () {
  "use strict";

  var _ = window.stxStatsText._;

  // kind: how the Data groups map onto run_test arguments; sym: italic in the label.
  var TESTS = [
    { cat: "Two independent groups", name: "ttest_ind", label: "Student's t-test", kind: "two", sym: "t" },
    { cat: "Two independent groups", name: "ttest_welch", label: "Welch's t-test", kind: "two", sym: "t" },
    { cat: "Two independent groups", name: "mannwhitneyu", label: "Mann–Whitney U", kind: "two", sym: "U" },
    { cat: "Two independent groups", name: "brunner_munzel", label: "Brunner–Munzel", kind: "two" },
    { cat: "Two independent groups", name: "ks_2samp", label: "Kolmogorov–Smirnov (2-sample)", kind: "two" },
    { cat: "Paired groups", name: "ttest_rel", label: "Paired t-test", kind: "paired", sym: "t" },
    { cat: "Paired groups", name: "wilcoxon", label: "Wilcoxon signed-rank", kind: "paired" },
    { cat: "Three or more groups", name: "anova", label: "One-way ANOVA", kind: "groups" },
    { cat: "Three or more groups", name: "welch_anova", label: "Welch's ANOVA", kind: "groups" },
    { cat: "Three or more groups", name: "kruskal", label: "Kruskal–Wallis", kind: "groups" },
    { cat: "Three or more groups", name: "friedman", label: "Friedman (repeated measures)", kind: "groups" },
    { cat: "Three or more groups", name: "anova_rm", label: "Repeated-measures ANOVA", kind: "groups" },
    { cat: "Correlation", name: "pearson", label: "Pearson r", kind: "two", sym: "r" },
    { cat: "Correlation", name: "spearman", label: "Spearman ρ", kind: "two" },
    { cat: "Correlation", name: "kendall", label: "Kendall τ", kind: "two" },
    { cat: "One sample", name: "ttest_1samp", label: "One-sample t-test", kind: "one", sym: "t" },
    { cat: "One sample", name: "shapiro", label: "Shapiro–Wilk normality", kind: "one" },
    { cat: "One sample", name: "ks_1samp", label: "Kolmogorov–Smirnov (1-sample)", kind: "one" },
    { cat: "Contingency table", name: "chi2", label: "Chi-square test", kind: "table" },
    { cat: "Contingency table", name: "fisher", label: "Fisher's exact test", kind: "table" },
    { cat: "Contingency table", name: "mcnemar", label: "McNemar's test (paired)", kind: "table" },
  ];
  // Literal msgids so extraction finds them.
  var CATEGORY_LABELS = {
    "Two independent groups": _("Two independent groups"),
    "Paired groups": _("Paired groups"),
    "Three or more groups": _("Three or more groups"),
    "Correlation": _("Correlation"),
    "One sample": _("One sample"),
    "Contingency table": _("Contingency table"),
  };
  var SAMPLE = [
    [5.1, 4.9, 5.6, 5.8, 6.0, 5.4, 5.2, 5.7],
    [6.3, 6.8, 6.1, 7.0, 6.6, 6.9, 6.4, 7.2],
  ];

  // Categorical twin of SAMPLE: one row of counts per box. Categorical tests
  // require non-negative integer counts, so the decimal SAMPLE above yields
  // zero applicable tests under the categorical scale (operator 2026-10-23:
  // the sample must fit the current scale to show results).
  var SAMPLE_COUNTS = [
    [12, 7, 14, 9],
    [8, 13, 6, 12],
  ];

  window.stxStatsData = { TESTS: TESTS, CATEGORY_LABELS: CATEGORY_LABELS, SAMPLE: SAMPLE, SAMPLE_COUNTS: SAMPLE_COUNTS };
})();
