"""A short answer must preserve the evidence for a decision."""

import asyncio
import json

import pytest

GROUPS = [[1, 2, 3, 4, 6], [3, 5, 11, 15, 19]]


def answer(name, **params):
    from scitex_stats import _server

    tool = getattr(_server, name)
    result = asyncio.run(getattr(tool, "fn", tool)(**params))
    reply = json.loads(result)
    assert reply["success"], reply.get("error")
    return reply


@pytest.mark.parametrize(
    "groups, test_id, cause",
    [
        (GROUPS, "ttest_rel", "paired"),
        ([[1, 2, 3, 4, 80], [1, 1, 2, 2, 136]], "ttest_ind", "normality rejected"),
        (GROUPS, "brunner_munzel", "small samples"),
    ],
)
def test_explanation_uses_deciding_checks(groups, test_id, cause):
    def row(detail):
        reply = answer(
            "check_applicability", groups=groups, design="independent", detail=detail
        )
        return next(r for r in reply["applicability"] if r["test_id"] == test_id)

    short, full = row("summary"), row("full")
    assert short["applicable"] == full["applicable"]
    target = "note" if full["applicable"] else "fail"
    deciding = [
        r["text"] for r in full["reason_items"] if r["status"] == target
    ]
    assert deciding and cause in short["reason"].lower()
    assert short["reason"] == " | ".join(deciding)


def test_all_reasons_survive_and_success_needs_no_filler():
    from scitex_stats._server import _brief_results

    def synthetic(passes, *statuses):
        items = [{"status": status, "text": text} for status, text in statuses]
        return dict(
            test_id="example", applicable=passes, reason_items=items,
            reasons=[item["text"] for item in items],
        )

    rows = [
        synthetic(False, ("ok", "Scale"), ("fail", "Design"), ("fail", "Groups")),
        synthetic(True, ("ok", "Scale")),
    ]
    reply = _brief_results({"applicability": rows})
    assert [r["reason"] for r in reply["applicability"]] == ["Design | Groups", None]


def test_reportable_primary():
    params = dict(groups=GROUPS, design="independent", primary="ttest_welch")
    short = answer("run_all_applicable", **params)
    full = answer("run_all_applicable", detail="full", **params)
    row = next(r for r in short["results"] if r["role"] == "primary")
    ref = next(r for r in full["results"] if r["role"] == "primary")
    assert row["test_id"] == "ttest_welch"
    assert row["n_per_group"] == [5, 5]
    assert row["apa_plain"] == ref["apa_plain"]
    assert row["apa_plain"] and "95% CI" in row["apa_plain"]
    for key in ("effect_size", "effect_size_metric", "effect_size_ci_lower",
                "effect_size_ci_upper", "ci_level"):
        assert row[key] == ref[key] is not None
    assert row["effect_size_ci_lower"] < row["effect_size"] < row["effect_size_ci_upper"]
    assert row["ci_level"] == pytest.approx(0.95)
    assert 'detail="full"' in short["hint"]
    assert all("apa_plain" not in r for r in short["results"] if r["role"] != "primary")


def test_welch_has_no_pooled_power():
    student = answer("run_test", test_name="ttest_ind", data=GROUPS)
    welch = answer("run_test", test_name="ttest_welch", data=GROUPS)
    assert 0 < student["power"] < 1
    assert welch["power"] is None
    assert "power" in welch["method_note"].lower()


def test_compact_text_preserves_quotes_and_unicode():
    from scitex_stats._server import _json

    obj = {"label": 'Welch’s "t"\n値', "values": [1, None, 3]}
    text = _json(obj)
    assert isinstance(text, str)
    assert json.loads(text) == obj
    assert text == json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def test_counts_are_observed_group_sizes():
    groups = [[1, 2, float("nan"), 3, 4, 6], [3, 5, 11, 15, 19, 21, 22]]
    out = answer("run_all_applicable", groups=groups, design="independent",
                 primary="ttest_welch")
    assert out["results"][0]["n_per_group"] == [5, 7]


def test_python_welch_does_not_report_pooled_power(capsys):
    from scitex_stats.tests.parametric._test_ttest_ind import test_ttest_ind

    opts = dict(return_as="dict", plot=False, verbose=True)
    welch = test_ttest_ind(*GROUPS, equal_var=False, **opts)
    assert welch["power"] is None
    assert "power =" not in capsys.readouterr().out.lower()
    from scitex_stats._utils._apa._render import apa_render

    rendered = apa_render(welch)
    assert rendered and "Power" not in str(rendered)
    assert "normal approximation" in welch["effect_size_ci_method"].lower()
    student = test_ttest_ind(*GROUPS, equal_var=True, **opts)
    assert 0 < student["power"] < 1


def test_welch_never_invokes_equal_variance_power(monkeypatch):
    import importlib

    module = importlib.import_module("scitex_stats.tests.parametric._test_ttest_ind")
    calls = []

    def estimate(**kwargs):
        calls.append(kwargs["test_type"])
        return 0.125

    from scitex_stats._utils import _power

    monkeypatch.setattr(_power, "power_ttest", estimate)
    module.test_ttest_ind(*GROUPS, equal_var=False, return_as="dict")
    assert not calls
    student = module.test_ttest_ind(*GROUPS, equal_var=True, return_as="dict")
    assert calls == ["two-sample"]
    assert student["power"] == 0.125


def test_method_is_on_the_tool_and_the_primary():
    single = answer("run_test", test_name="ttest_welch", data=GROUPS)
    report = answer("run_all_applicable", groups=GROUPS, design="independent",
                    primary="ttest_welch")
    row = report["results"][0]
    assert "normal approximation" in single["effect_size_ci_method"].lower()
    assert row["effect_size_ci_method"] == single["effect_size_ci_method"]
    assert "normal approximation" in report["hint"].lower()


def test_underflow_is_labeled_on_the_wire():
    from statistics import NormalDist

    quantiles = [NormalDist().inv_cdf((i + 0.5) / 120) for i in range(120)]
    groups = [quantiles, [10000.0 + value for value in quantiles]]
    from scitex_stats.tests.parametric._test_ttest_ind import test_ttest_ind

    direct = test_ttest_ind(*groups, equal_var=False, plot=False, return_as="dict")
    assert direct["pvalue"] == 0 and direct["p_value_text"] == "< 1e-300"
    one = answer("run_test", test_name="ttest_welch", data=groups)
    assert one["p_value"] == 0.0
    assert one["p_value_text"] == "< 1e-300"
    for detail in ("summary", "full"):
        all_tests = answer("run_all_applicable", groups=groups, design="independent",
                           primary="ttest_welch", detail=detail)
        row = all_tests["results"][0]
        assert row["pvalue"] == 0.0
        assert row["p_value_text"] == "< 1e-300"


def test_nonzero_and_undefined_are_not_underflow():
    from scitex_stats._utils._p_value_text import p_value_text

    assert p_value_text(None) is None
    assert p_value_text(float("nan")) is None
    assert p_value_text(0.0) == "< 1e-300"
    assert p_value_text(0.00053) is None
    assert p_value_text(4.2e-309) == "4.2e-309"
