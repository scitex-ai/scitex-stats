"""Tool names, version provenance and bounded default responses."""

import asyncio
import importlib.metadata
import json

import pytest

GROUPS = [[1.0, 2.0, 3.0, 4.0, 6.0], [3.0, 5.0, 11.0, 15.0, 19.0]]


def test_test_ids_and_distribution():
    import scipy.stats as sp
    import scitex_stats as st
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    for kind, equal in [("ttest_welch", False), ("ttest_ind", True)]:
        result = run_test_sync(kind, GROUPS)
        want = sp.ttest_ind(*GROUPS, equal_var=equal)
        assert result["p_value"] == pytest.approx(want.pvalue)
        assert ("Student" if equal else "Welch") in result["test"]
        assert result["version"] == importlib.metadata.version("scitex-stats")
        assert result["equal_var"] is equal
        assert st.verify(result)["verified"]


def test_variance_test():
    from scipy.stats import levene
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    result = run_test_sync("levene", GROUPS)
    import scitex_stats as st

    assert st.verify(result)["verified"]
    assert "Brown" in result["test"]
    assert result["p_value"] == pytest.approx(levene(*GROUPS, center="median").pvalue)
    with pytest.raises(ValueError):
        run_test_sync("levene", GROUPS, alternative="less")


@pytest.mark.parametrize("name", ["check_applicability", "run_all_applicable"])
def test_detail(name):
    from scitex_stats import _server

    tool = getattr(_server, name)

    def request(**kw):
        fn = getattr(tool, "fn", tool)
        return json.loads(asyncio.run(fn(groups=GROUPS, design="independent", **kw)))

    short = request()
    assert short["success"]
    assert len(json.dumps(short, ensure_ascii=False)) < 6200
    full = request(detail="full")
    field = "results" if name.startswith("run") else "applicability"
    assert [z["test_id"] for z in short[field]] == [z["test_id"] for z in full[field]]
    if field == "results":
        assert short["primary_test"] == full["primary_test"]
        assert short["results"][0]["pvalue"] == full["results"][0]["pvalue"]
    assert len(json.dumps(full)) > len(json.dumps(short))
    assert request(detail="unknown")["success"] is False


@pytest.mark.parametrize(
    "test_id,expected",
    [
        ("ttest_ind", "Student"),
        ("ttest_welch", "Welch"),
    ],
)
def test_answer_explains_variance_in_plain_words(test_id, expected):
    from scitex_stats import _server

    fn = getattr(_server.run_test, "fn", _server.run_test)
    assert test_id in fn.__doc__
    answer = json.loads(asyncio.run(fn(test_name=test_id, data=GROUPS)))
    assert answer["success"], answer.get("error")
    note = answer["method_note"]
    assert expected in note
    if test_id == "ttest_ind":
        assert "assumes equal population variances" in note
        assert "ttest_welch" in note
    else:
        assert "does not assume equal population variances" in note
