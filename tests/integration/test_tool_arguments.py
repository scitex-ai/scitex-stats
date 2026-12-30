"""Tool names, version provenance and bounded default responses."""

import asyncio
import importlib.metadata
import json

import pytest

GROUPS = [[1.0, 2.0, 3.0, 4.0, 6.0], [3.0, 5.0, 11.0, 15.0, 19.0]]
DETAIL_TOOLS = ["check_applicability", "run_all_applicable"]


@pytest.mark.parametrize(
    "kind,equal,word", [("ttest_welch", False, "Welch"), ("ttest_ind", True, "Student")]
)
def test_test_ids_and_distribution(kind, equal, word):
    # Arrange
    import scipy.stats as sp
    import scitex_stats as st
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    want = sp.ttest_ind(*GROUPS, equal_var=equal)
    # Act
    result = run_test_sync(kind, GROUPS)
    # Assert
    assert (
        result["p_value"],
        word in result["test"],
        result["version"],
        result["equal_var"] is equal,
        bool(st.verify(result)["verified"]),
    ) == (
        pytest.approx(want.pvalue),
        True,
        importlib.metadata.version("scitex-stats"),
        True,
        True,
    )


def test_variance_test_is_brown_forsythe():
    # Arrange
    import scitex_stats as st
    from scipy.stats import levene
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    want = levene(*GROUPS, center="median")
    # Act
    result = run_test_sync("levene", GROUPS)
    # Assert
    assert (
        bool(st.verify(result)["verified"]),
        "Brown" in result["test"],
        result["p_value"],
    ) == (True, True, pytest.approx(want.pvalue))


def test_variance_test_refuses_one_side():
    # Arrange
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    # Act
    call = lambda: run_test_sync("levene", GROUPS, alternative="less")  # noqa: E731
    # Assert
    with pytest.raises(ValueError):
        call()


def _request(name, **kw):
    from scitex_stats import _server

    tool = getattr(_server, name)
    fn = getattr(tool, "fn", tool)
    return json.loads(asyncio.run(fn(groups=GROUPS, design="independent", **kw)))


def _listed_ids(name, reply):
    field = "results" if name.startswith("run") else "applicability"
    return [z["test_id"] for z in reply[field]]


@pytest.mark.parametrize("name", DETAIL_TOOLS)
def test_summary_answer_is_short(name):
    # Arrange
    limit = 6200
    # Act
    short = _request(name)
    full = _request(name, detail="full")
    # Assert
    assert (
        bool(short["success"]),
        len(json.dumps(short, ensure_ascii=False)) < limit,
        len(json.dumps(full)) > len(json.dumps(short)),
    ) == (True, True, True)


@pytest.mark.parametrize("name", DETAIL_TOOLS)
def test_summary_lists_the_same_tests(name):
    # Arrange
    full = _request(name, detail="full")
    # Act
    short = _request(name)
    # Assert
    assert _listed_ids(name, short) == _listed_ids(name, full)


def test_summary_keeps_the_primary_result():
    # Arrange
    full = _request("run_all_applicable", detail="full")
    # Act
    short = _request("run_all_applicable")
    # Assert
    assert (short["primary_test"], short["results"][0]["pvalue"]) == (
        full["primary_test"],
        full["results"][0]["pvalue"],
    )


@pytest.mark.parametrize("name", DETAIL_TOOLS)
def test_unknown_detail_is_refused(name):
    # Arrange
    detail = "unknown"
    # Act
    reply = _request(name, detail=detail)
    # Assert
    assert reply["success"] is False


@pytest.mark.parametrize(
    "test_id,expected,phrases",
    [
        pytest.param(
            "ttest_ind",
            "Student",
            ["assumes equal population variances", "ttest_welch"],
            id="ttest_ind-Student",
        ),
        pytest.param(
            "ttest_welch",
            "Welch",
            ["does not assume equal population variances"],
            id="ttest_welch-Welch",
        ),
    ],
)
def test_answer_explains_variance_in_plain_words(test_id, expected, phrases):
    # Arrange
    from scitex_stats import _server

    fn = getattr(_server.run_test, "fn", _server.run_test)
    # Act
    answer = json.loads(asyncio.run(fn(test_name=test_id, data=GROUPS)))
    note = answer["method_note"]
    # Assert
    assert (
        test_id in fn.__doc__,
        bool(answer["success"]),
        expected in note,
        [phrase for phrase in phrases if phrase not in note],
    ) == (True, True, True, []), answer.get("error")
