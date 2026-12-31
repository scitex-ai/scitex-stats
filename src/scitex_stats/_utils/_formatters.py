#!/usr/bin/env python3
# Timestamp: "2025-10-01 14:45:00 (ywatanabe)"
# File: scitex_stats/utils/_formatters.py

"""Statistical result formatters.

Functionalities:
  - Convert p-values to significance stars for scientific reporting
  - Format p-values according to publication standards
  - Support pandas DataFrames and numpy arrays

Dependencies:
  - packages: numpy, pandas

IO:
  - input: p-values (float, array, or DataFrame)
  - output: formatted strings with significance indicators
"""

"""Imports"""
import argparse  # noqa: E402
import re  # noqa: E402
from typing import Optional, Union  # noqa: E402

import matplotlib.pyplot as _mpl_plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from scitex_stats._logging import getLogger

logger = getLogger(__name__)

"""Functions"""

# Matplotlib mathtext mapping for publication stat symbols.
# Latin letters use \mathit{} for italic (APA style) because SCITEX sets
# mathtext.default=regular which renders plain $t$ upright.
# Greek letters are naturally upright in APA, so no \mathit{} needed.
_MATHTEXT = {
    "t": "$\\mathit{t}$",
    "F": "$\\mathit{F}$",
    "p": "$\\mathit{p}$",
    "r": "$\\mathit{r}$",
    "d": "$\\mathit{d}$",
    "D": "$\\mathit{D}$",
    "U": "$\\mathit{U}$",
    "W": "$\\mathit{W}$",
    "H": "$\\mathit{H}$",
    "Z": "$\\mathit{Z}$",
    "BM": "$\\mathit{BM}$",
    "n": "$\\mathit{n}$",
    "n_x": "$\\mathit{n}_x$",
    "n_y": "$\\mathit{n}_y$",
    "n_1": "$\\mathit{n}_1$",
    "n_2": "$\\mathit{n}_2$",
    "X": "$\\mathit{X}$",
    "Y": "$\\mathit{Y}$",
    "chi2": "$\\chi^2$",
    "delta": "$\\delta$",
    "epsilon2": "$\\epsilon^2$",
    "eta2": "$\\eta^2$",
    "eta_p2": "$\\eta_p^2$",
    "eta^2": "$\\eta^2$",
    "eta_p^2": "$\\eta_p^2$",
    "R2": "$\\mathit{R}^2$",
    "rho": "$\\rho$",
    "rho2": "$\\rho^2$",
    "tau": "$\\tau$",
    "tau2": "$\\tau^2$",
    "ICC": "$\\mathrm{ICC}$",
}


# Latin stat symbols that need \mathit{} for APA italic rendering.
# Single letters only — multi-char like "ns", Greek, or already-decorated skipped.
_ITALIC_LATIN = frozenset("tFprdDUWHZnR")


def italicize_stats(text: str) -> str:
    r"""Auto-convert plain $X$ to $\mathit{X}$ for known Latin stat symbols.

    Users can write simple ``$t$`` or ``$p$`` and this function ensures
    they render italic under SCITEX's ``mathtext.default=regular`` setting.

    Already-decorated expressions (containing ``\mathit``, ``\chi``, ``\eta``,
    ``\rho``, ``\tau``) are left untouched.

    Parameters
    ----------
    text : str
        Text potentially containing plain mathtext like ``$t$``, ``$F$``.

    Returns
    -------
    str
        Text with Latin stat symbols wrapped in ``\mathit{}``.

    Examples
    --------
    >>> italicize_stats('$t$ = 2.31')
    '$\\mathit{t}$ = 2.31'
    >>> italicize_stats('$\\chi^2$ = 5.99')
    '$\\chi^2$ = 5.99'
    >>> italicize_stats('$\\mathit{F}$ = 3.14')
    '$\\mathit{F}$ = 3.14'
    """

    def _replace(m):
        inner = m.group(1)
        # Skip already-decorated or Greek
        if "\\" in inner:
            return m.group(0)
        # Single Latin stat letter
        if inner in _ITALIC_LATIN:
            return f"$\\mathit{{{inner}}}$"
        # Subscripted forms like n_x, n_1
        if re.match(r"^[A-Za-z]_[A-Za-z0-9]$", inner):
            base = inner[0]
            sub = inner[2]
            if base in _ITALIC_LATIN:
                return f"$\\mathit{{{base}}}_{sub}$"
        # R^2 pattern
        if re.match(r"^([A-Za-z])\^(\d)$", inner):
            base = inner[0]
            exp = inner[2]
            if base in _ITALIC_LATIN:
                return f"$\\mathit{{{base}}}^{exp}$"
        return m.group(0)

    return re.sub(r"\$([^$]+)\$", _replace, text)


def fmt_sym(symbol: str) -> str:
    """Return mathtext-italic stat symbol for matplotlib annotations.

    Parameters
    ----------
    symbol : str
        Plain symbol name (e.g. 't', 'F', 'p', 'chi2', 'eta_p2').

    Returns
    -------
    str
        Mathtext string (e.g. '$t$', '$F$', '$\\\\chi^2$').

    Examples
    --------
    >>> fmt_sym('t')
    '$\\\\mathit{t}$'
    >>> fmt_sym('chi2')
    '$\\\\chi^2$'
    """
    return _MATHTEXT.get(symbol, f"${symbol}$")


def fmt_sym_md(symbol: str) -> str:
    """Return a markdown-italicized stat symbol for plain-text reports.

    Companion to :func:`fmt_sym` (which targets matplotlib mathtext): this
    targets plain-text / Markdown six-stat report strings (see
    ``scitex_stats.reporting.full_report``). Sample-size subscripts keep the
    N (subject-level, upper-case) / n (window-level, lower-case) convention
    verbatim from the caller — this function only italicizes the base
    letter, it does not decide N vs n.

    Parameters
    ----------
    symbol : str
        Plain symbol name (e.g. 't', 'p', 'n_x', 'N_subjects').

    Returns
    -------
    str
        Markdown-italicized string (e.g. '*t*', '*n*_x', '*N*_subjects').

    Examples
    --------
    >>> fmt_sym_md('t')
    '*t*'
    >>> fmt_sym_md('n_x')
    '*n*_x'
    >>> fmt_sym_md('N_subjects')
    '*N*_subjects'
    """
    if "_" in symbol:
        base, sub = symbol.split("_", 1)
        return f"*{base}*_{sub}"
    return f"*{symbol}*"


def fmt_stat(
    symbol: str,
    value,
    fmt: Optional[str] = None,
    df=None,
    stars: str = None,
) -> str:
    """Format a stat line with italic symbol for matplotlib text.

    Parameters
    ----------
    symbol : str
        Stat symbol name (e.g. 't', 'F', 'p').
    value : float or str
        Statistic value.
    fmt : str, optional
        Format spec for the value (default '.3f'). Without it ``p`` is shown as
        :func:`format_p` shows it: a small p is ``< .001``, never ``= 0.0000``.
    df : str or tuple, optional
        Degrees of freedom. Shown as symbol(df) = value.
    stars : str, optional
        Significance stars to append.

    Returns
    -------
    str
        Formatted line, e.g. '$t$(28) = 2.310 ***'.

    Examples
    --------
    >>> fmt_stat('t', -10.521, stars='***')
    '$\\\\mathit{t}$ = -10.521 ***'
    >>> fmt_stat('F', 119.265, df='2, 147', stars='***')
    '$\\\\mathit{F}$(2, 147) = 119.265 ***'
    >>> fmt_stat('p', 0.0001)
    '$\\\\mathit{p}$ < .001'
    """
    sym = fmt_sym(symbol)
    if symbol == "p" and fmt is None and not isinstance(value, str):
        from ._apa._numbers import format_p

        return f"{sym} {format_p(value)}" + (f" {stars.replace('ns', '$ns$')}" if stars else "")
    if value is None:
        val = "NA"
    else:
        val = f"{value:{fmt or '.3f'}}" if isinstance(value, (int, float)) else str(value)
    # Replace hyphen-minus with proper Unicode minus sign for display
    val = val.replace("-", "\u2212")
    if df is not None:
        line = f"{sym}({df}) = {val}"
    else:
        line = f"{sym} = {val}"
    if stars:
        s = stars.replace("ns", "$ns$")
        line += f" {s}"
    return line


def require_probability(value, name: str = "p_value") -> float:
    """The value as a float; ``ValueError`` unless it lies in [0, 1] (NaN does not)."""
    number = float(value)
    if not 0 <= number <= 1:
        raise ValueError(f"{name} must lie between 0 and 1, got {value}")
    return number


def p2stars(
    pvalue: Union[float, np.ndarray, pd.Series, pd.DataFrame],
    thresholds: tuple = (0.001, 0.01, 0.05),
    symbols: tuple = ("***", "**", "*", "ns"),
    ns_symbol: bool = True,
) -> Union[str, np.ndarray, pd.Series, pd.DataFrame]:
    """
    Convert p-values to significance stars.

    This is the single star implementation in scitex-stats; every other
    place that shows stars (result dicts, posthoc/correction tables, the
    MCP tool, StatStyle, plot brackets, bundles, reports) calls it.

    The comparison is a strict "less than", matching "p < .05 is
    significant": a p-value exactly on a threshold falls in the weaker
    band (0.05 -> 'ns', 0.01 -> '*', 0.001 -> '**').

    Parameters
    ----------
    pvalue : float, array, Series, or DataFrame
        P-value(s) to convert to stars
    thresholds : tuple of float, default (0.001, 0.01, 0.05)
        Significance thresholds (must be in ascending order)
    symbols : tuple of str, default ('***', '**', '*', 'ns')
        Symbols for each threshold level; the last one is used when p is
        not below any threshold. Length must be len(thresholds) + 1
    ns_symbol : bool, default True
        Whether to include 'ns' for non-significant results
        If False, returns empty string for non-significant

    Returns
    -------
    str, array, Series, or DataFrame
        Significance symbols matching input type

    Notes
    -----
    Default thresholds and symbols:
    - p < 0.001: '***' (highly significant)
    - p < 0.01:  '**'  (very significant)
    - p < 0.05:  '*'   (significant)
    - p >= 0.05: 'ns'  (not significant)

    Examples
    --------
    >>> p2stars(0.0009)
    '***'

    >>> # Boundaries belong to the weaker band (strict "<")
    >>> p2stars(0.001), p2stars(0.01), p2stars(0.05)
    ('**', '*', 'ns')

    >>> p2stars(0.023)
    '*'

    >>> p2stars(0.15)
    'ns'

    >>> p2stars(0.15, ns_symbol=False)
    ''

    >>> # Works with arrays
    >>> pvals = np.array([0.0001, 0.005, 0.045, 0.15])
    >>> p2stars(pvals)
    array(['***', '**', '*', 'ns'], dtype='<U3')

    >>> # Works with DataFrames
    >>> df = pd.DataFrame({'pvalue': [0.001, 0.05, 0.15]})
    >>> p2stars(df['pvalue']).tolist()
    ['**', 'ns', 'ns']
    """
    # Validate inputs
    if len(symbols) != len(thresholds) + 1:
        raise ValueError(
            f"symbols must have {len(thresholds) + 1} elements "
            f"(one more than thresholds)"
        )

    if not all(thresholds[i] < thresholds[i + 1] for i in range(len(thresholds) - 1)):
        raise ValueError("thresholds must be in ascending order")

    def one(p):
        return _p2stars_scalar(p, thresholds, symbols, ns_symbol)

    # Handle different input types
    if isinstance(pvalue, pd.DataFrame):
        # Element-wise (DataFrame.apply would pass whole columns)
        return pvalue.apply(lambda col: col.map(one))
    if isinstance(pvalue, pd.Series):
        return pvalue.map(one)
    if isinstance(pvalue, np.ndarray):
        if pvalue.size == 0:
            return np.array([], dtype=str).reshape(pvalue.shape)
        return np.vectorize(one)(pvalue)
    # Single value
    return one(pvalue)


def _p2stars_scalar(
    pvalue: float, thresholds: tuple, symbols: tuple, ns_symbol: bool
) -> str:
    """Convert single p-value to stars (internal function)."""
    # Handle NaN
    if pd.isna(pvalue):
        return "NaN"

    # Handle invalid p-values
    if pvalue < 0 or pvalue > 1:
        logger.warning(f"Invalid p-value: {pvalue}. Should be between 0 and 1.")
        return "invalid"

    # Strict "<": p exactly on a threshold is not below it ("p < .05").
    for i, threshold in enumerate(thresholds):
        if pvalue < threshold:
            return symbols[i]

    # Non-significant
    return symbols[-1] if ns_symbol else ""


"""Main function"""


def main(args):
    """Demonstrate p2stars functionality."""
    from ._apa._numbers import format_p_text

    logger.info("Demonstrating p2stars functionality")

    # Example 1: Single p-values
    logger.info("\n=== Example 1: Single p-values ===")
    test_pvalues = [0.0001, 0.005, 0.023, 0.049, 0.051, 0.15]

    for p in test_pvalues:
        stars = p2stars(p)
        logger.info(f"{format_p_text(p)} → {stars:3s}")

    # Example 2: Array of p-values
    logger.info("\n=== Example 2: Array of p-values ===")
    pvals_array = np.array([0.0001, 0.005, 0.023, 0.049, 0.051, 0.15])
    stars_array = p2stars(pvals_array)

    logger.info(f"P-values: {pvals_array}")
    logger.info(f"Stars:    {stars_array}")

    # Example 3: DataFrame
    logger.info("\n=== Example 3: DataFrame ===")
    df = pd.DataFrame(
        {
            "test": ["Test 1", "Test 2", "Test 3", "Test 4"],
            "pvalue": [0.0001, 0.023, 0.051, 0.15],
        }
    )

    df["pstars"] = p2stars(df["pvalue"])
    logger.info(f"\n{df}")

    # Example 4: Custom thresholds
    logger.info("\n=== Example 4: Custom thresholds (more stringent) ===")
    custom_stars = p2stars(
        0.01, thresholds=(0.0001, 0.001, 0.01), symbols=("****", "***", "**", "ns")
    )
    logger.info(f"p = 0.01 with custom thresholds → {custom_stars}")

    # Example 5: Without 'ns' symbol
    logger.info("\n=== Example 5: Without 'ns' symbol ===")
    for p in [0.001, 0.05, 0.15]:
        stars = p2stars(p, ns_symbol=False)
        logger.info(f"{format_p_text(p)} → '{stars}'")

    # Create visualization
    logger.info("\n=== Creating visualization ===")
    fig, ax = _mpl_plt.subplots(figsize=(10, 6))

    # Generate range of p-values
    pvals = np.logspace(-4, 0, 100)  # 0.0001 to 1.0
    stars = p2stars(pvals)

    # Color map for stars
    color_map = {"***": "red", "**": "orange", "*": "yellow", "ns": "lightgray"}
    colors = [color_map.get(s, "gray") for s in stars]

    # Plot
    ax.scatter(pvals, range(len(pvals)), c=colors, alpha=0.6, s=50)
    ax.set_xscale("log")
    ax.set_xlabel("P-value")
    ax.set_ylabel("Test index")
    ax.set_title("P-value to Stars Conversion")

    # Add vertical lines for thresholds
    for threshold in [0.001, 0.01, 0.05]:
        ax.axvline(threshold, color="black", linestyle="--", alpha=0.3)
        ax.text(
            threshold,
            len(pvals) * 0.95,
            f"{threshold}",
            ha="center",
            va="bottom",
            fontsize=10,
        )

    # Add legend
    from matplotlib.patches import Patch

    legend_elements = [
        Patch(facecolor="red", label="p < 0.001 (***)"),
        Patch(facecolor="orange", label="p < 0.01 (**)"),
        Patch(facecolor="yellow", label="p < 0.05 (*)"),
        Patch(facecolor="lightgray", label="p ≥ 0.05 (ns)"),
    ]
    ax.legend(handles=legend_elements, loc="upper left")

    # Save
    fig.savefig("./p2stars_demo.jpg")
    _mpl_plt.close(fig)
    logger.info("Visualization saved")

    return 0


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Demonstrate p-value to stars conversion"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    return parser.parse_args()


def run_main():
    """Run main without the scitex umbrella session helpers."""
    import matplotlib

    matplotlib.use("Agg")

    args = parse_args()
    return main(args)


if __name__ == "__main__":
    run_main()

# EOF
