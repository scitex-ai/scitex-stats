"""Design-based recommendations with test IDs accepted by the dispatcher."""

from dataclasses import replace

from ._context import StatContext
from ._rules import TEST_RULES, TestFamily
from ._selector import recommend_tests as _rank_candidates

# The historical menu rule for ttest_ind describes Welch's assumptions.
# The dispatcher reserves ttest_ind for the pooled-variance test.
WELCH_RULE = replace(
    TEST_RULES["ttest_ind"],
    name="ttest_welch",
    priority=TEST_RULES["brunner_munzel"].priority + 1,
)


def recommend_tests(
    ctx: StatContext,
    top_k: int = 3,
    families: list[TestFamily] | None = None,
) -> list[str]:
    """Rank candidates for a study design. Welch leads when applicable.

    Use ``recommend_test`` on observations to get a primary test after
    checking the data. If the context records failed normality, rank tests
    remain available and Welch is excluded.
    """
    names = _rank_candidates(ctx, top_k=len(TEST_RULES), families=families)
    if "ttest_ind" in names:
        names.remove("ttest_ind")
        names.insert(0, WELCH_RULE.name)
    return names[:top_k]
