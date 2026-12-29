<table width="100%">
<tr>
<td width="75%"><h1>SciTeX Stats</h1></td>
<td align="right"><a href="https://scitex.ai"><strong>SciTeX</strong><br>scitex.ai</a></td>
</tr>
</table>

Compare research groups in Python and save the test, effect size, and checks together in a report. SciTeX is a collection of tools for research workflows.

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

`run_test` dispatches 20 of the 26 test functions by name; `available_tests()` lists 25 names, aliases included. The other 6 take tables, factor designs or rating matrices and are called directly: `test_anova_2way`, `test_cochran_q`, `test_icc`, `test_kendalls_w`, `test_normality`, `test_theilsen`.

Tested with 1.9.1.

<table width="100%">
<tr>
<td align="center" width="50%"><a href="https://raw.githubusercontent.com/scitex-ai/scitex-stats/v1.9.1/docs/gallery/stats-plot.svg"><img src="https://raw.githubusercontent.com/scitex-ai/scitex-stats/v1.9.1/docs/gallery/stats-reaction-times.png" alt="Reaction times in milliseconds for groups A and B, with a dot for every observation"></a><br>Group comparison</td>
<td align="center" width="50%"><a href="https://raw.githubusercontent.com/scitex-ai/scitex-stats/v1.9.1/docs/gallery/stats-result.png"><img src="https://raw.githubusercontent.com/scitex-ai/scitex-stats/v1.9.1/docs/gallery/stats-result.png" alt="The statistical result as printed in the report"></a><br>Report excerpt</td>
</tr>
</table>
