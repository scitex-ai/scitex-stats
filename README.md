# SciTeX Stats (<code>scitex-stats</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX Stats" width="80">
  </a>
</p>

<p align="center"><b>Publication-ready statistical testing with 25 test functions, effect sizes, power analysis, and APA formatting</b></p>

<p align="center">
  <a href="https://scitex-stats.readthedocs.io/">Full Documentation</a> · <code>uv pip install "scitex-stats[all]"</code>
</p>

<!-- scitex-badges:start -->
<p align="center">
  <a href="https://pypi.org/project/scitex-stats/"><img src="https://img.shields.io/pypi/v/scitex-stats?label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/scitex-stats/"><img src="https://img.shields.io/pypi/pyversions/scitex-stats?label=python" alt="python"></a>
  <a href="https://scitex-stats.readthedocs.io/en/latest/"><img src="https://img.shields.io/readthedocs/scitex-stats?label=docs" alt="docs"></a>
</p>
<p align="center">
  <a href="https://github.com/scitex-ai/scitex-stats/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/scitex-ai/scitex-stats/ci.yml?branch=develop&label=tests" alt="tests"></a>
  <a href="https://codecov.io/gh/scitex-ai/scitex-stats"><img src="https://img.shields.io/codecov/c/github/scitex-ai/scitex-stats/develop?label=cov" alt="cov"></a>
</p>
<!-- scitex-badges:end -->

---

> **Results from 0.2.0 to 1.3.0 may need checking.** Several tests in these versions gave
> wrong p-values, among them Tukey HSD, Games–Howell and Dunnett, two-way ANOVA with
> unequal cells or missing values, and repeated-measures ANOVA. The ordinary t-tests,
> one-way ANOVA, Mann–Whitney, Kruskal–Wallis, chi-square and correlations were right.
> The [changelog](./CHANGELOG.md) names every function, what was wrong and in which
> direction.

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **Bare `scipy.stats` returns** `(statistic, p)` — effect size, CI, normality check, power each need manual follow-up calls. | **One call, one dict** — `ss.run_test("ttest_ind", g1, g2)` returns statistic, p, Cohen's d, power, and an APA string in a unified result dict. |
| 2 | **Test selection requires expertise** — parametric vs non-parametric, paired vs independent, one-way vs repeated-measures. | **Auto-recommend** — `ss.recommend_tests(StatContext(...))` ranks the appropriate tests from the design alone. |
| 3 | **APA formatting is manual** — every paper spells out `t(58) = 2.34, p = .021, d = 0.60` by hand. | **`result["apa"]`** — the APA rendering (`plain`, `html`, `latex`, italic-aware `segments`) lives on the same result dict every test returns; `result["formatted"]` is a compact one-line summary. |


## Quick Start

```python
import numpy as np
import scitex_stats as ss

rng = np.random.default_rng(42)
group1 = rng.normal(0.0, 1.0, 30)
group2 = rng.normal(0.5, 1.0, 30)

# Unified test API — the same dict shape for every name in ss.available_tests()
result = ss.run_test("ttest_ind", data=group1, data2=group2)

assert result["stat_symbol"] == "t"
assert result["effect_size_metric"] == "Cohen's d"
assert result["significant"] is True
print(result["apa"]["plain"])
# → t(58) = −2.92, p = .005, d = −0.75, 95% CI [−1.28, −0.23], n₁ = 30, n₂ = 30
print(result["formatted"])
# → t = -2.923, p = .005, Cohen's d = -0.755, **
```

<details>
<summary><b>Unified result dictionary (every test returns this shape)</b></summary>

<br>

```json
{
  "test_method": "Student's t-test (independent)",
  "statistic": -2.923,
  "stat_symbol": "t",
  "alternative": "two-sided",
  "n_x": 30,
  "n_y": 30,
  "pvalue": 0.0049,
  "stars": "**",
  "alpha": 0.05,
  "significant": true,
  "effect_size": -0.755,
  "effect_size_metric": "Cohen's d",
  "effect_size_interpretation": "medium",
  "power": 0.820,
  "H0": "μ(x) = μ(y)",
  "formatted": "t = -2.923, p = .005, Cohen's d = -0.755, **",
  "apa": {"plain": "t(58) = −2.92, p = .005, d = −0.75, 95% CI [−1.28, −0.23], n₁ = 30, n₂ = 30", "...": "html, latex, segments, table"},
  "provenance": {"...": "input hashes, versions; check with ss.verify(result)"}
}
```

</details>

CSV/TSV imports open a dialog to review the separator, preview and selected
columns before applying them; manual group boxes stay inline. See
[input separators and quoted cells](docs/csv-input.md).

## Installation

```bash
uv pip install "scitex-stats[all]"

# Plain pip also works
pip install "scitex-stats[all]"
```

The base install (`uv pip install scitex-stats`) already includes the MCP
server and the plotting helpers; `[all]` adds the Statistics GUI app, the REST
API, PDF reports, FigRecipe figures and SciTeX bundle I/O.

## How it works

### 1. Describe the design, recommend the test

`StatContext` captures the experimental design — number of groups, sample
sizes, outcome type, paired vs between. `recommend_tests` ranks the
appropriate tests from that context alone, before any data is touched.

```python
ctx = ss.StatContext(
    n_groups=2, sample_sizes=[30, 30],
    outcome_type="continuous", design="between", paired=False,
)
print(ss.recommend_tests(ctx, top_k=3))
# → ['brunner_munzel', 'ttest_ind', 'mannwhitneyu']
```

### 2. Run the test, get the unified result

`run_test` dispatches 17 of the 25 test functions by name: `available_tests()`
lists 22 names, aliases included (`ttest` and `ttest_ind`, `mann_whitney` and
`mannwhitneyu`, …). The other 8 take tables, factor designs or rating matrices
instead of samples — `test_anova_2way`, `test_anova_rm`, `test_cochran_q`,
`test_icc`, `test_kendalls_w`, `test_mcnemar`, `test_theilsen` and the
`test_normality` helper — and are called directly as `ss.test_*`. The same
result dict shape (`statistic`, `pvalue`, `effect_size`, `power`, `apa`,
`formatted`, …) makes the downstream code test-agnostic.

```mermaid
flowchart TB
    Data[Raw arrays / DataFrame] --> Ctx[StatContext]
    Ctx --> Rec[recommend_tests]
    Rec --> Run[run_test]
    Run --> ES[effect_sizes]
    Run --> Pw[power]
    Run --> Res[Unified result dict]
    Res --> Corr[correct: FDR/Bonferroni/Holm]
    Res --> Post[posthoc: Tukey/Dunn/Nemenyi]
    Res --> Fmt[format: APA text/HTML/LaTeX]
    Fmt --> Pub[Publication-ready string]

    subgraph Surfaces ["Four surfaces — same engine"]
        Py[Python API]
        Cli[CLI]
        Mcp[MCP server]
        Sk[Skills]
    end
    Py -.-> Run
    Cli -.-> Run
    Mcp -.-> Run
    Sk -.-> Run

    style Pub fill:#27ae60,stroke:#2c3e50,color:#fff
    style Res fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<p align="center"><sub><b>Figure 1.</b> Data flow and the four surfaces (Python, CLI, MCP, Skills) that share the same <code>run_test</code> engine. Every interface emits the unified result dict, which downstream formatters and corrections consume.</sub></p>

**p-values and stars.** Shown p-values follow APA 7: three decimals and no
leading zero (`p = .012`, `p < .001`, `p > .999`); the stored `pvalue` stays
the full float. For journals that want `0.012`, pass `leading_zero=True` to
`format_p` / `format_p_text` (`scitex_stats._utils._apa`). Significance stars
use a strict "less than", the same rule as "p < .05 is significant":

| p | stars |
|---|---|
| p < .001 | `***` |
| .001 ≤ p < .01 | `**` |
| .01 ≤ p < .05 | `*` |
| p ≥ .05 | `ns` |

So `ss.p_to_stars(0.05)` is `"ns"`, `ss.p_to_stars(0.01)` is `"*"` and
`ss.p_to_stars(0.001)` is `"**"`. Every star in the package (result dicts,
post-hoc and correction tables, plot brackets, the MCP tool) comes from one
function, `scitex_stats._utils.p2stars`, and every `significant` / `rejected`
flag uses `p < alpha`.

### 3. Effect sizes, power, corrections

Every numeric result is built from the same primitives. Use them
standalone when the dispatcher's defaults aren't quite right.

```python
from scitex_stats import effect_sizes, power, correct

effect_sizes.cohens_d(group1, group2)            # → -0.755
power.sample_size_ttest(effect_size=0.5,
                        alpha=0.05, power=0.8)   # → (64, 64): n per group
correct.correct_fdr(results, alpha=0.05,
                    method="bh")                 # BH adjusted p-values
```

### 4. Linter for migration and hooks

`scitex-stats` ships 6 stats-specific lint rules (`STX-ST001..006`, all
warnings). Each flags a raw `scipy.stats` call (`ttest_ind`, `mannwhitneyu`,
`pearsonr`, `f_oneway`, `wilcoxon`, `kruskal`) and points to the matching
`run_test(...)` name. Each rule declares `requires="scitex"`, so it runs only
where the `scitex` umbrella is importable. The rules are a plugin
([`_linter_plugin.py`](src/scitex_stats/_linter_plugin.py)) that
[`scitex-dev`](https://github.com/scitex-ai/scitex-dev)'s linter loads through
the `scitex_dev.linter.plugins` entry point; scitex-dev is already a hard
dependency.

```bash
scitex-dev linter validate-files src/             # lint a tree
```

### 5. Etc.

<details>
<summary><b>Descriptive statistics, post-hoc, normality checks</b></summary>

<br>

```python
from scitex_stats import describe

describe(data)                              # (values, names): mean, std, kurtosis, skewness, quartiles
ss.posthoc_test([g1, g2, g3], method="tukey")  # pairwise Tukey HSD, adjusted p
ss.run_test("shapiro", data=group1)         # normality check, same result dict shape
```

</details>

## Available Tests

```mermaid
flowchart LR
    All[25 test functions] --> P[Parametric]
    All --> N[Nonparametric]
    All --> C[Correlation]
    All --> Cat[Categorical]
    All --> Norm[Normality]
    All --> Agr[Agreement]

    P --> P1[t-test ind / paired / 1-samp]
    P --> P2[ANOVA 1-way / RM / 2-way]

    N --> N1[Mann-Whitney U]
    N --> N2[Wilcoxon]
    N --> N3[Kruskal-Wallis]
    N --> N4[Friedman]
    N --> N5[Brunner-Munzel]

    C --> C1[Pearson]
    C --> C2[Spearman]
    C --> C3[Kendall]
    C --> C4[Theil-Sen]

    Cat --> Cat1[Chi-squared]
    Cat --> Cat2[Fisher exact]
    Cat --> Cat3[McNemar]
    Cat --> Cat4[Cochran's Q]

    Norm --> Norm1[Shapiro-Wilk]
    Norm --> Norm2[Kolmogorov-Smirnov 1-samp]
    Norm --> Norm3[Kolmogorov-Smirnov 2-samp]

    Agr --> Agr1[Kendall's W]
    Agr --> Agr2[ICC]

    style All fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<p align="center"><sub><b>Figure 2.</b> The tests grouped by family. Every leaf is callable as <code>scitex_stats.test_*</code> and returns the unified result dict (Figure 1); <code>run_test(name, ...)</code> dispatches the sample-based ones by name — see <code>available_tests()</code> for the exact name list.</sub></p>

```mermaid
flowchart TB
    Start([Choose a test]) --> Outcome{Outcome type?}

    Outcome -->|Continuous| K{# groups?}
    Outcome -->|Ordinal / ranked| K
    Outcome -->|Categorical / counts| Cat{Design?}
    Outcome -->|Correlation| Corr{Variable types?}

    K -->|1| OneSamp{Normal?}
    OneSamp -->|Yes| OS1[t-test 1-sample]
    OneSamp -->|No| OS2[Wilcoxon signed-rank]

    K -->|2| Two{Paired?}
    Two -->|No| TwoInd{Normal + equal var?}
    Two -->|Yes| TwoP{Normal diffs?}
    TwoInd -->|Yes| TI1[t-test ind / Welch]
    TwoInd -->|No| TI2["Brunner-Munzel <b>★ default</b>"]
    TwoP -->|Yes| TP1[t-test paired]
    TwoP -->|No| TP2[Wilcoxon signed-rank]

    K -->|3+| Many{Design?}
    Many -->|Between| MB{Normal + equal var?}
    Many -->|Within| MW{Normal?}
    Many -->|2-factor| M2[ANOVA 2-way]
    MB -->|Yes| MB1[ANOVA 1-way]
    MB -->|No| MB2[Kruskal-Wallis]
    MW -->|Yes| MW1[ANOVA repeated-measures]
    MW -->|No| MW2[Friedman]

    Cat -->|"2×2 unpaired"| Cat1[Fisher exact]
    Cat -->|"larger contingency"| Cat2[Chi-squared]
    Cat -->|"2×2 paired"| Cat3[McNemar]
    Cat -->|"3+ repeated binary"| Cat4["Cochran's Q"]

    Corr -->|Continuous + linear| Co1[Pearson]
    Corr -->|Monotonic / ranks| Co2[Spearman]
    Corr -->|Small n, ties| Co3[Kendall τ]
    Corr -->|With outliers| Co4[Theil-Sen]

    style TI2 fill:#27ae60,stroke:#2c3e50,color:#fff
    style Start fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<p align="center"><sub><b>Figure 3.</b> Decision flowchart for choosing a statistical test. Start from outcome type, branch by number of groups and study design. Brunner-Munzel (★) is the recommended default for two-group continuous comparisons — robust to unequal variances and non-normality.</sub></p>

## Examples

Three runnable notebooks under [`examples/`](./examples/) — each one
executes end-to-end in CI and is the canonical reference for its
workflow.

| Notebook | Workflow |
|----------|----------|
| [`01_basic_ttest.ipynb`](./examples/01_basic_ttest.ipynb) | `run_test("ttest_ind", ...)` → unified result dict → APA string |
| [`02_test_recommendation.ipynb`](./examples/02_test_recommendation.ipynb) | `StatContext` → `recommend_tests` → top recommendation through `run_test` |
| [`03_multiple_comparison.ipynb`](./examples/03_multiple_comparison.ipynb) | Family of comparisons → `correct.correct_fdr` (Benjamini-Hochberg) |

<sub><b>Table 1.</b> Runnable example notebooks and the workflow each demonstrates.</sub>

```bash
# Re-execute every notebook in place (refreshes outputs)
bash examples/00_run_all.sh
```

## Five Interfaces

<details>
<summary><strong>Python API ⭐⭐⭐</strong></summary>

<br>

```python
import scitex_stats as ss
from scitex_stats import effect_sizes, power, correct

ss.run_test("ttest_ind", data=g1, data2=g2)             # one dispatcher: ss.available_tests()
ctx = ss.StatContext(
    n_groups=2, sample_sizes=[30, 30],
    outcome_type="continuous", design="between", paired=False,
)
ss.recommend_tests(ctx)                                # design-driven test selection
effect_sizes.cohens_d(g1, g2)                           # standalone effect size
power.sample_size_ttest(effect_size=0.5,
                        alpha=0.05, power=0.8)          # power / sample size
correct.correct_fdr(results, alpha=0.05, method="bh")   # multiple-comparison correction
ss.posthoc_test([g1, g2, g3], method="tukey")           # post-hoc pairwise tests
```

> **[Full API reference](https://scitex-stats.readthedocs.io/en/latest/api/index.html)**

</details>

<details>
<summary><strong>CLI Commands ⭐</strong></summary>

<br>

```bash
scitex-stats --help-recursive                # Show all commands
scitex-stats list-python-apis                # List Python API tree
scitex-stats list-python-apis -v             # With docstrings
scitex-stats mcp list-tools                  # List MCP tools
scitex-stats mcp doctor                      # Check server health
scitex-stats mcp start                       # Start MCP server
scitex-stats tests list                      # Test names run_test accepts
scitex-stats tests execute ttest_ind data.csv --x a --y b
```

> **[Full CLI reference](https://scitex-stats.readthedocs.io/en/latest/cli.html)**

</details>

<details>
<summary><strong>REST API ⭐</strong></summary>

<br>

With the `[all]` install, a SciTeX host serves the calculations at
`/api/v1/stats` (`scitex.apis` entry point `stats`). Every POST is a
read-only calculation with a typed JSON body. The 8 direct-call tests — the
ones `run_test` cannot route (samples only) — have their own operations:

| Operation | Functions |
|---|---|
| `POST /api/v1/stats/factorial-anovas/run` | `test_anova_2way` (`values` + `factor_a`/`factor_b` labels) |
| `POST /api/v1/stats/repeated-measures/run` | `test_anova_rm`, `test_cochran_q` (`matrix`: subjects × conditions; Cochran's Q takes 0/1) |
| `POST /api/v1/stats/paired-tables/run` | `test_mcnemar` (`table` [[a, b], [c, d]] or `before`/`after` 0/1 lists) |
| `POST /api/v1/stats/agreements/run` | `test_icc`, `test_kendalls_w` (`ratings`: subjects × raters) |
| `POST /api/v1/stats/robust-regressions/run` | `test_theilsen` (`x`, `y`) |
| `POST /api/v1/stats/normality-checks/run` | `test_normality` (`samples`, one array per sample) |

The same 6 operations are CLI commands
(`scitex-stats tests execute-factorial-anovas --body …`, …), and
`scitex_stats._rest.register_mcp` turns them into MCP tools
(`stats_factorial_anovas_run`, …) for a host's MCP server.

</details>

<details>
<summary><strong>MCP Server ⭐⭐</strong></summary>

<br>

AI agents can recommend and run tests, compute effect sizes, power and
corrections, and format or verify results through the same engine
(`run_test`, `recommend_tests`, `power_analysis`, `correct_pvalues`,
`format_results`, `verify_result`, …).

```bash
scitex-stats mcp list-tools                  # every tool, grouped by module
scitex-stats mcp install                     # print the client config snippet
scitex-stats mcp start
```

> **[Full MCP reference](https://scitex-stats.readthedocs.io/en/latest/mcp.html)**

</details>

<details>
<summary><strong>Skills ⭐⭐</strong></summary>

<br>

Skills are workflow-oriented guides AI agents query to discover
package capabilities and usage patterns.

```bash
scitex-stats skills list                     # list the bundled skill pages
scitex-stats skills get SKILL                # show the index page
scitex-stats skills install                  # copy them to an agent's skills dir
```

Also available via MCP: `skills_list` / `skills_get`.

</details>

## SciTeX Ecosystem

```mermaid
flowchart LR
    sdk["scitex-sdk"] -->|app shell, ApiPlugin<br/>for GUI + REST| stats["<b>scitex-stats</b>"]
    stats -->|STX-ST lint rules<br/>linter plugin| dev["scitex-dev"]
    stats -->|result dicts<br/>from_scitex_stats| fr["figrecipe"]
    stats <-->|.stats.zip bundles<br/>Stats schema| io["scitex-io"]
    clew["scitex-clew"] -.->|combine_hashes<br/>optional| stats
```

<p align="center"><sub><b>Figure 4.</b> scitex-stats and the packages it is most often used with. The dashed edge is an optional import.</sub></p>

- **scitex-sdk** owns the app and API contracts. The Statistics GUI and the `/api/v1/stats` operations are built on its app shell and `ApiPlugin` (`[all]` install).
- **scitex-dev** owns the linter, skills tooling and shared CLI helpers; scitex-stats contributes the `STX-ST` rules through the `scitex_dev.linter.plugins` entry point.
- **figrecipe** owns figures. Its `from_scitex_stats` turns scitex-stats result dicts into stat annotations, and `scitex_stats.plot` renders through figrecipe when it is installed (plain matplotlib otherwise).
- **scitex-io** owns file I/O and the bundle format. It dispatches `.stats.zip` bundles to `scitex_stats.io` and reuses the `Stats` schema that scitex-stats owns; scitex-stats reads and writes bundles through `scitex_io.bundle`. Neither is a hard dependency of the other.
- **scitex-clew** owns provenance hashing. When installed, the input digest in each result's `provenance` comes from its `combine_hashes`; otherwise scitex-stats uses its own SHA-256.

## Part of SciTeX

`scitex-stats` is part of [**SciTeX**](https://scitex.ai).

The SciTeX system follows the Four Freedoms for Scientific Research, inspired by [the Free Software Definition](https://www.gnu.org/philosophy/free-sw.en.html):

>Four Freedoms for Scientific Research
>
>0. The freedom to **run** your research anywhere — your machine, your terms.
>1. The freedom to **study** how every step works — from raw data to final manuscript.
>2. The freedom to **redistribute** your workflows, not just your papers.
>3. The freedom to **modify** any module and share improvements with the community.
>
>AGPL-3.0 — because we believe research infrastructure deserves the same freedoms as the software it runs on.

---

<p align="center">
  <a href="https://scitex.ai" target="_blank"><img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="40"/></a>
</p>
