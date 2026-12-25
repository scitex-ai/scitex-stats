#!/usr/bin/env python3
# Timestamp: "2026-01-24 (ywatanabe)"
# File: scitex_stats/auto/_stat_style.py

"""StatStyle dataclass for statistical reporting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional, Tuple

OutputTarget = Literal["latex", "html", "plain"]

__all__ = ["StatStyle", "OutputTarget"]

# Statistics and effect sizes that cannot lie outside -1 to 1 (APA 7, 6.36).
# "W" is not here: the same symbol stands for the unbounded Wilcoxon statistic,
# so the W of Shapiro-Wilk and of Kendall keeps its zero.
_WITHIN_ONE = frozenset(
    {
        "r",
        "τ",
        "D",
        "effect_size_r",
        "cliffs_delta",
        "eta_squared",
        "partial_eta_squared",
        "prob_superiority",
    }
)


@dataclass
class StatStyle:
    """Style configuration for statistical reporting.

    Defines how to format statistical results for a specific journal
    or output format.

    Parameters
    ----------
    id : str
        Unique identifier for this style.
    label : str
        Human-readable label (e.g., "APA (LaTeX)").
    target : OutputTarget
        Output format: "latex", "html", or "plain".
    stat_symbol_format : dict
        Maps statistic symbols to their formatted versions.
    p_format : str
        Not read any more (kept so that existing styles still load). ``format_p``
        writes p from the symbol, ``decimal_places_p`` and ``leading_zero``.
    alpha_thresholds : list of (float, str)
        P-value thresholds for stars.
    effect_label_format : dict
        Maps effect size names to their formatted labels.
    n_format : str
        Format string for sample sizes.
    decimal_places_p : int
        Decimal places for p-values.
    decimal_places_stat : int
        Decimal places for test statistics.
    decimal_places_effect : int
        Decimal places for effect sizes.
    leading_zero : bool
        False drops the zero before the point for values that cannot exceed 1
        (``p = .028``, ``r = .45``), as APA 7 asks. Others keep it (``d = 0.72``).
    """

    id: str
    label: str
    target: OutputTarget

    stat_symbol_format: Dict[str, str] = field(default_factory=dict)
    p_format: str = "p = {p:.3f}"
    alpha_thresholds: List[Tuple[float, str]] = field(default_factory=list)
    effect_label_format: Dict[str, str] = field(default_factory=dict)
    n_format: str = "n_{%s} = %d"

    decimal_places_p: int = 3
    decimal_places_stat: int = 2
    decimal_places_effect: int = 2
    leading_zero: bool = True

    def _number(self, value: float, decimals: int, name: str) -> str:
        """Round ``value``; without the leading zero where this style drops it."""
        text = f"{value:.{decimals}f}"
        if self.leading_zero or name not in _WITHIN_ONE:
            return text
        if text.startswith(("0.", "-0.")):
            return text.replace("0.", ".", 1)
        return text

    def format_stat(
        self,
        symbol: str,
        value: float,
        df: Optional[float] = None,
    ) -> str:
        """Format a test statistic.

        Parameters
        ----------
        symbol : str
            Statistic symbol (e.g., "t", "F", "chi2").
        value : float
            Statistic value.
        df : float, optional
            Degrees of freedom.

        Returns
        -------
        str
            Formatted statistic string.
        """
        from scitex_stats._utils._apa._numbers import format_df

        fmt_symbol = self.stat_symbol_format.get(symbol, symbol)
        dp = self.decimal_places_stat

        if df is not None:
            return f"{fmt_symbol}({format_df(df)}) = {self._number(value, dp, symbol)}"
        return f"{fmt_symbol} = {self._number(value, dp, symbol)}"

    def format_p(self, p_value: float, adjusted: bool = False) -> str:
        """Format a p-value.

        Parameters
        ----------
        p_value : float
            P-value to format.
        adjusted : bool
            Name it as adjusted for multiple comparisons: ``p_adj``.

        Returns
        -------
        str
            Formatted p-value string.
        """
        from scitex_stats._utils._apa._numbers import format_p_text

        p_symbol = self.stat_symbol_format.get("p", "p")
        if adjusted:
            p_symbol += {
                "latex": "_{\\mathrm{adj}}",
                "html": "<sub>adj</sub>",
                "plain": "_adj",
            }[self.target]
        return format_p_text(
            p_value, p_symbol, self.decimal_places_p, leading_zero=self.leading_zero
        )

    def format_effect(self, name: str, value: float) -> str:
        """Format an effect size.

        Parameters
        ----------
        name : str
            Effect size name (e.g., "cohens_d_ind").
        value : float
            Effect size value.

        Returns
        -------
        str
            Formatted effect size string.
        """
        label = self.effect_label_format.get(name, name)
        dp = self.decimal_places_effect
        return f"{label} = {self._number(value, dp, name)}"

    def format_ci(
        self,
        lower: float,
        upper: float,
        level: Optional[float] = None,
        name: str = "",
    ) -> str:
        """Format a confidence interval.

        Parameters
        ----------
        lower, upper : float
            The two bounds.
        level : float, optional
            Confidence level between 0 and 1. Without it no percentage is
            printed: the level is not known.
        name : str, optional
            Effect size the interval belongs to; its bounds are written like it.

        Returns
        -------
        str
            ``95% CI [0.12, 1.31]``, or ``CI [0.12, 1.31]`` without a level.
        """
        from scitex_stats._utils._apa._numbers import format_level

        dp = self.decimal_places_effect
        low, high = (self._number(bound, dp, name) for bound in (lower, upper))
        text = f"CI [{low}, {high}]"
        if level is None:
            return text
        if not 0 < level < 1:
            raise ValueError(f"ci_level must lie between 0 and 1, got {level!r}")
        percent = "\\%" if self.target == "latex" else "%"
        return f"{format_level(level)}{percent} {text}"

    def format_n(self, group: str, n: int) -> str:
        """Format a sample size.

        Parameters
        ----------
        group : str
            Group name/label.
        n : int
            Sample size.

        Returns
        -------
        str
            Formatted sample size string.
        """
        if "%s" in self.n_format:
            return self.n_format % (group, n)
        return self.n_format % n

    def p_to_stars(self, p_value: float) -> str:
        """Convert p-value to significance stars.

        Parameters
        ----------
        p_value : float
            P-value. None (no p-value) gives "ns"; a number outside [0, 1],
            NaN or infinity raises ``ValueError``.

        Returns
        -------
        str
            Stars string ("***", "**", "*", or "ns"). A p-value exactly
            on a threshold falls in the weaker band (strict "<").
        """
        from scitex_stats._utils._formatters import p2stars, require_probability

        if p_value is None:
            return "ns"

        ordered = sorted(self.alpha_thresholds)
        return p2stars(
            require_probability(p_value),
            thresholds=tuple(t for t, _ in ordered),
            symbols=tuple(s for _, s in ordered) + ("ns",),
        )


# EOF
