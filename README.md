<table width="100%">
<tr>
<td width="75%"><h1>SciTeX Stats</h1></td>
<td align="right"><a href="https://scitex.ai"><strong>SciTeX</strong><br>scitex.ai</a></td>
</tr>
</table>

Compare research groups in Python and save the test, effect size, and checks together in a report. SciTeX is a collection of tools for research workflows.

Current release: **1.10.2**.

## Quick Start

1. Activate a Python 3.10+ environment.
2. Install with <code>pip install scitex-stats</code>.
3. Save the example as <code>stats-demo.py</code> and run <code>python stats-demo.py</code>.

```python
import scitex_stats as ss

groups = {
    "A": [480, 520, 510, 495, 505],
    "B": [465, 480, 470, 460, 475],
}
report = ss.report(
    groups, design="between", output="report.md", formats=["md"],
    y_label="Reaction time (ms)",
)
print(report["summary"]["primary_apa"])
```

For these invented reaction times, Welch’s t-test prints:

```text
t(6.01) = 4.17, p = .006, d = 2.63, 95% CI [0.94, 4.33], n₁ = 5, n₂ = 5
```

The call writes the test choice, assumption checks, and effect size to <code>report.md</code>, and saves <code>report-figure-1.svg</code>.

`run_test` dispatches 20 of the 26 test functions by name; `available_tests()` lists 25 names, aliases included. Call the other 6 directly: `test_anova_2way`, `test_cochran_q`, `test_icc`, `test_kendalls_w`, `test_normality`, `test_theilsen`.

See the [test selection guide and example notebook](examples/README.md) for more study designs.

`verify` checks saved result and input hashes exactly. Its recomputation
allows a relative difference of 1e-10 for floating-point outputs, or 1e-8
for Shapiro–Wilk W and 1e-6 for its p-value across SciPy versions.
Two-way ANOVA effect statistics and effect sizes also allow an absolute
difference of 1e-12 for rounding near zero.

<table width="100%">
<tr>
<td align="center" width="50%"><a href="docs/gallery/stats-plot.svg"><img src="docs/gallery/stats-reaction-times.png" alt="Reaction times in milliseconds for groups A and B, with a dot for every observation"></a><br>Group comparison</td>
<td align="center" width="50%"><a href="docs/gallery/stats-result.png"><img src="docs/gallery/stats-result.png" alt="The statistical result as printed in the report"></a><br>Report excerpt</td>
</tr>
</table>
