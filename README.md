# SciTeX Stats (<code>scitex-stats</code>)

<p align="center">
  <a href="https://scitex.ai">
    <img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX Stats" width="80">
  </a>
</p>

<p align="center"><b>Publication-ready statistical testing with 26 test functions, effect sizes, power analysis, and APA formatting</b></p>

<p align="center">
  <a href="https://scitex-stats.readthedocs.io/">Full Documentation</a> · <code>uv pip install scitex-stats</code>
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
| 1 | A **test statistic and p-value** often need follow-up calculations for effect size, confidence intervals and power. | One call returns a **result dictionary** with those values where the test supports them. |
| 2 | **Test selection** depends on the outcome, pairing and study design. | **Recommendations** rank candidate tests from the design. |
| 3 | Formatting a result by hand requires applying **APA style** to each value. | Dispatched tests include **APA output** as text, HTML, LaTeX and structured segments. |


## Quick Start

```python
import numpy as np
import scitex_stats as ss

rng = np.random.default_rng(42)
group1 = rng.normal(0.0, 1.0, 30)
group2 = rng.normal(0.5, 1.0, 30)

# Run an independent t-test and inspect its result.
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
<summary><b>Selected fields from the independent t-test result</b></summary>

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
  "apa": {"plain": "t(58) = −2.92, p = .005, d = −0.75, 95% CI [−1.28, −0.23], n₁ = 30, n₂ = 30"}
}
```

</details>

In the Statistics GUI, CSV/TSV imports open a dialog to review the separator,
preview and selected columns before applying them. See
[input separators and quoted cells](docs/csv-input.md).

## Installation

```bash
uv pip install scitex-stats
```

Run the install in an activated virtual environment. Use
`pip install scitex-stats` if you use pip, or `uv pip install .` from the
root of a source checkout. The base install includes the Python API, CLI,
MCP server and Matplotlib plots.

Install `"scitex-stats[server]"` for the Statistics GUI or REST host integration.
The `[report]`, `[figrecipe]` and `[bundle]` extras enable PDF reports, editable
FigRecipe figures and SciTeX bundle I/O, respectively.

## How it works

### 1. Describe the design, recommend the test

`StatContext` captures the experimental design — number of groups, sample
sizes, outcome type, paired vs between. `recommend_tests` ranks the
appropriate tests from that context alone, before any data is touched.

```python
import scitex_stats as ss

ctx = ss.StatContext(
    n_groups=2, sample_sizes=[30, 30],
    outcome_type="continuous", design="between", paired=False,
)
print(ss.recommend_tests(ctx, top_k=3))
# → ['ttest_welch', 'brunner_munzel', 'mannwhitneyu']
```

For two independent continuous groups, Welch's t-test is the first candidate
when normality is met or unknown. Use `ss.recommend_test(groups, design="independent")`
to check assumptions from the observations and get the report's primary test.

### 2. Run the test, get the unified result

The counts below describe this checkout. For PyPI v1.7.1, see the
[v1.7.1 README](https://github.com/scitex-ai/scitex-stats/blob/v1.7.1/README.md).
Run `scitex-stats tests list` to see the names accepted by your installation.

`run_test` dispatches 20 of the 26 test functions by name. `available_tests()`
lists 25 names, aliases included (`ttest` and `ttest_ind`, `mann_whitney` and
`mannwhitneyu`, …). Call `test_anova_2way`, `test_cochran_q`, `test_icc`,
`test_kendalls_w`, `test_theilsen` and the `test_normality` helper directly
as `ss.test_*`. Dispatched results share fields such as `statistic`, `pvalue`,
`apa` and `formatted`. Effect size, confidence intervals and power depend on
the test and input. Use `ss.verify(result)` to check the result's provenance.

```mermaid
flowchart TB
    Data[Raw arrays / DataFrame] --> Ctx[StatContext]
    Ctx --> Rec[recommend_tests]
    Rec --> Run[run_test]
    Run --> Tests[Statistical test functions]
    Tests --> ES[effect_sizes]
    Tests --> Pw[power]
    Run --> Res[Dispatcher result dict]
    Res --> Corr[correct: FDR/Bonferroni/Holm]
    Data --> Post[posthoc: Tukey/Dunn/Nemenyi]
    Res --> Fmt[format: APA text/HTML/LaTeX]
    Fmt --> Pub[Publication-ready string]

    subgraph Surfaces ["Interfaces"]
        Py[Python API]
        Cli[CLI]
        Mcp[MCP server]
        Http[REST API]
        Sk[Skills guides]
    end
    Py -.-> Run
    Cli -.-> Run
    Mcp -.-> Tests
    Http -.-> Run
    Sk -.-> Py

    style Pub fill:#27ae60,stroke:#2c3e50,color:#fff
    style Res fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<p align="center"><sub><b>Figure 1.</b> Python, CLI and REST use the dispatcher for sample-based tests. The standalone MCP server calls the same test functions through its own handler. Skills describe how to use the interfaces.</sub></p>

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

<sub><b>Table 1.</b> Significance stars at the package's default cutoffs.</sub>

So `ss.p_to_stars(0.05)` is `"ns"`, `ss.p_to_stars(0.01)` is `"*"` and
`ss.p_to_stars(0.001)` is `"**"`. A test's `significant` flag uses `p < alpha`.
Correction results report `rejected` according to the correction procedure.

### 3. Effect sizes, power, corrections

Use the standalone helpers for effect size, prospective sample size and
adjusting a family of p-values.

```python
import numpy as np
from scitex_stats import effect_sizes, power, correct

rng = np.random.default_rng(42)
group1 = rng.normal(0, 1, 30)
group2 = rng.normal(0.5, 1, 30)
print(round(effect_sizes.cohens_d(group1, group2), 3))
# → -0.755
print(power.sample_size_ttest(effect_size=0.5, alpha=0.05, power=0.8))
# → (64, 64)

results = [{"pvalue": p} for p in (0.01, 0.04, 0.20)]
adjusted = correct.correct_fdr(results, alpha=0.05, method="bh", verbose=False)
print([round(row["pvalue_adjusted"], 3) for row in adjusted])
# → [0.03, 0.06, 0.2]
```

### 4. Linter for SciPy calls

`scitex-stats` ships 6 stats-specific lint rules (`STX-ST001..006`, all
warnings). Each flags a raw `scipy.stats` call (`ttest_ind`, `mannwhitneyu`,
`pearsonr`, `f_oneway`, `wilcoxon`, `kruskal`) and points to the matching
`run_test(...)` name. These six rules are available with the standalone
package. The rules are a plugin
([`_linter_plugin.py`](src/scitex_stats/_linter_plugin.py)) that
[`scitex-dev`](https://github.com/scitex-ai/scitex-dev)'s linter loads through
the `scitex_dev.linter.plugins` entry point; scitex-dev is already a hard
dependency.

```bash
scitex-dev linter validate-files src/             # report findings in your source tree
```

### 5. Descriptive statistics, post-hoc tests and normality

<details>
<summary><b>Descriptive statistics, post-hoc, normality checks</b></summary>

<br>

```python
import numpy as np
import scitex_stats as ss

rng = np.random.default_rng(42)
groups = [rng.normal(mean, 1, 30) for mean in (0, 0.5, 1)]
values, names = ss.describe(groups[0])
pairwise = ss.posthoc_test(groups, method="tukey")  # pairwise adjusted p-values
normality = ss.run_test("shapiro", data=groups[0])
```

</details>

## Available Tests

```mermaid
flowchart LR
    All[26 test functions] --> P[Parametric]
    All --> N[Nonparametric]
    All --> C[Correlation]
    All --> Cat[Categorical]
    All --> Norm[Normality]
    All --> Agr[Agreement]

    P --> P1[t-test ind / paired / 1-samp]
    P --> P2[ANOVA 1-way / Welch / RM / 2-way]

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
    Norm --> Norm4[Normality helper]

    Agr --> Agr1[Kendall's W]
    Agr --> Agr2[ICC]

    style All fill:#4a90d9,stroke:#2c3e50,color:#fff
```

<p align="center"><sub><b>Figure 2.</b> Test families in <code>scitex_stats</code>. Call <code>available_tests()</code> for the names accepted by <code>run_test</code>.</sub></p>

See [Choosing a statistical test](examples/README.md) for a decision flowchart.

## Examples

Three runnable notebooks under [`examples/`](./examples/) — each one
executes end-to-end in CI and is the canonical reference for its
workflow.

| Notebook | Workflow |
|----------|----------|
| [`01_basic_ttest.ipynb`](./examples/01_basic_ttest.ipynb) | `run_test("ttest_ind", ...)` → unified result dict → APA string |
| [`02_test_recommendation.ipynb`](./examples/02_test_recommendation.ipynb) | `StatContext` → `recommend_tests` → top recommendation through `run_test` |
| [`03_multiple_comparison.ipynb`](./examples/03_multiple_comparison.ipynb) | Family of comparisons → `correct.correct_fdr` (Benjamini-Hochberg) |

<sub><b>Table 2.</b> Runnable example notebooks and the workflow each demonstrates.</sub>

From a source checkout with the package installed in your active Python
environment, install the notebook runner and execute the examples:

```bash
python -m pip install nbconvert ipykernel
# Re-execute every notebook in place (refreshes outputs)
bash examples/00_run_all.sh
```

## Five Interfaces

<details>
<summary><strong>Python API ⭐⭐⭐</strong></summary>

<br>

```python
import scitex_stats as ss

sample_a = [1, 2, 3, 4, 5]
sample_b = [4, 8, 5, 10, 11]
result = ss.run_test("ttest_ind", data=sample_a, data2=sample_b)
print(result["formatted"])
# → t = -2.994, p = .017, Cohen's d = -1.894, *
```

> **[Full API reference](https://scitex-stats.readthedocs.io/en/latest/api/index.html)**

</details>

<details>
<summary><strong>CLI Commands ⭐</strong></summary>

<br>

```bash
scitex-stats --help-recursive                # Show all public commands
scitex-stats list-python-apis                # List Python API tree
scitex-stats list-python-apis -v             # With docstrings
scitex-stats mcp list-tools                  # List MCP tools
scitex-stats mcp doctor                      # Check server health
scitex-stats tests list                      # Test names run_test accepts
printf 'a,b\n1,4\n2,8\n3,5\n4,10\n5,11\n' > example-groups.csv
scitex-stats tests execute ttest_ind example-groups.csv --x a --y b > example-result.json
scitex-stats verify example-result.json example-groups.csv --x a --y b
```

> **[Full CLI reference](https://scitex-stats.readthedocs.io/en/latest/cli.html)**

</details>

<details>
<summary><strong>REST API ⭐</strong></summary>

<br>

With the `[server]` extra, a SciTeX host serves the calculations at
`/api/v1/stats` (`scitex.apis` entry point `stats`). Every POST is a
read-only calculation with a typed JSON body. Six operations cover
these eight test functions and their input formats:

| Operation | Functions |
|---|---|
| `POST /api/v1/stats/factorial-anovas/run` | `test_anova_2way` (`values` + `factor_a`/`factor_b` labels) |
| `POST /api/v1/stats/repeated-measures/run` | `test_anova_rm`, `test_cochran_q` (`matrix`: subjects × conditions; Cochran's Q takes 0/1) |
| `POST /api/v1/stats/paired-tables/run` | `test_mcnemar` (`table` [[a, b], [c, d]] or `before`/`after` 0/1 lists) |
| `POST /api/v1/stats/agreements/run` | `test_icc`, `test_kendalls_w` (`ratings`: subjects × raters) |
| `POST /api/v1/stats/robust-regressions/run` | `test_theilsen` (`x`, `y`) |
| `POST /api/v1/stats/normality-checks/run` | `test_normality` (`samples`, one array per sample) |

`run_test` also accepts `anova_rm` and `mcnemar`. All six operations have CLI
commands. A host can register MCP tools such as `stats_factorial_anovas_run`
using `scitex_stats._rest.register_mcp`. For example, run a two-way ANOVA
from the CLI with the same JSON body as the REST operation:

```bash
scitex-stats tests execute-factorial-anovas --body '{"values":[1,3,3,4,4,6,8,10],"factor_a":["A","A","A","A","B","B","B","B"],"factor_b":["X","X","Y","Y","X","X","Y","Y"]}'
```

</details>

<details>
<summary><strong>MCP Server ⭐⭐</strong></summary>

<br>

AI agents can recommend and run tests, compute effect sizes, power and
corrections, and format or verify results through MCP tools
(`run_test`, `recommend_tests`, `power_analysis`, `correct_pvalues`,
`format_results`, `verify_result`, …).

```bash
scitex-stats mcp list-tools                  # every tool, grouped by module
scitex-stats mcp install                     # print the client config snippet
```

An MCP client launches the server using standard input and output:

```bash
scitex-stats mcp start
```

In your client, call `run_test` with these arguments for an independent t-test.
Put each sample in its own array within `data`. The response reports the
p-value in `p_value`.

```json
{"test_name": "ttest_ind", "data": [[1, 2, 3, 4, 5], [4, 8, 5, 10, 11]]}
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

<p align="center"><sub><b>Figure 3.</b> scitex-stats and the packages it is most often used with. The dashed edge is an optional import.</sub></p>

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
