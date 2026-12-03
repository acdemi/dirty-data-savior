"""双因素 ANOVA 与 statsmodels 独立参考实现的数值对拍。"""

from typing import Callable

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

from app.schemas.stats_twoway import TwoWayAnovaRequest
from app.services.stats_twoway import run_twoway_anova


def _reference_anova(
    df: pd.DataFrame,
    metric: str,
    factor_a: str,
    factor_b: str,
    typ: int = 2,
) -> pd.DataFrame:
    work = (
        df[[metric, factor_a, factor_b]]
        .dropna()
        .rename(columns={metric: "y", factor_a: "fa", factor_b: "fb"})
    )
    work["fa"] = work["fa"].astype(str)
    work["fb"] = work["fb"].astype(str)
    model = smf.ols("y ~ C(fa) + C(fb) + C(fa):C(fb)", data=work).fit()
    return anova_lm(model, typ=typ)


def _run(register_df: Callable[[pd.DataFrame], str], df: pd.DataFrame, **kwargs) -> dict:
    file_id = register_df(df)
    request = TwoWayAnovaRequest(
        file_id=file_id,
        factor_a=kwargs.pop("factor_a", "factor_a"),
        factor_b=kwargs.pop("factor_b", "factor_b"),
        metric=kwargs.pop("metric", "metric"),
        **kwargs,
    )
    return run_twoway_anova(request)


def _balanced_interaction_frame() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    records = []
    effects = {
        ("低温", "对照"): 0.0,
        ("低温", "处理"): 4.0,
        ("高温", "对照"): 4.0,
        ("高温", "处理"): 0.0,
    }
    for (factor_a, factor_b), effect in effects.items():
        for value in rng.normal(effect, 0.35, 8):
            records.append((factor_a, factor_b, value))
    return pd.DataFrame(records, columns=["factor_a", "factor_b", "metric"])


def test_balanced_design_matches_statsmodels_type2_and_has_interaction(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _balanced_interaction_frame()
    result = _run(register_df, df)
    reference = _reference_anova(df, "metric", "factor_a", "factor_b", typ=2)

    terms = {item["term"]: item for item in result["anova"]}
    mapping = {
        "C(fa)": "factor_a",
        "C(fb)": "factor_b",
        "C(fa):C(fb)": "interaction",
        "Residual": "residual",
    }
    for reference_term, api_term in mapping.items():
        actual = terms[api_term]
        expected = reference.loc[reference_term]
        assert actual["sum_sq"] == pytest.approx(float(expected["sum_sq"]), abs=1e-5)
        assert actual["df"] == pytest.approx(float(expected["df"]), abs=1e-9)
        expected_mean_sq = float(expected["sum_sq"]) / float(expected["df"])
        assert actual["mean_sq"] == pytest.approx(expected_mean_sq, abs=1e-5)
        if reference_term != "Residual":
            assert actual["f_stat"] == pytest.approx(float(expected["F"]), abs=1e-5)
            assert actual["p_value"] == pytest.approx(float(expected["PR(>F)"]), abs=1e-6)
            expected_eta = float(expected["sum_sq"]) / (
                float(expected["sum_sq"]) + float(reference.loc["Residual", "sum_sq"])
            )
            assert actual["partial_eta_sq"] == pytest.approx(expected_eta, abs=1e-6)

    assert terms["interaction"]["p_value"] < 0.05
    assert terms["interaction"]["sig_label"] in {"*", "**", "***"}
    assert len(result["cell_stats"]) == 4
    assert len(result["interaction_chart"]["series"]) == 2


def test_unbalanced_design_matches_statsmodels(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(7)
    df = pd.DataFrame(
        {
            "factor_a": ["A"] * 9 + ["A"] * 13 + ["B"] * 11 + ["B"] * 16,
            "factor_b": ["X"] * 9 + ["Y"] * 13 + ["X"] * 11 + ["Y"] * 16,
            "metric": rng.normal(5.0, 1.0, 49),
        }
    )
    result = _run(register_df, df, ss_type=2)
    reference = _reference_anova(df, "metric", "factor_a", "factor_b", typ=2)
    actual = {item["term"]: item for item in result["anova"]}
    for ref_term, term in (
        ("C(fa)", "factor_a"),
        ("C(fb)", "factor_b"),
        ("C(fa):C(fb)", "interaction"),
    ):
        assert actual[term]["sum_sq"] == pytest.approx(
            float(reference.loc[ref_term, "sum_sq"]), abs=1e-5
        )
        assert actual[term]["p_value"] == pytest.approx(
            float(reference.loc[ref_term, "PR(>F)"]), abs=1e-6
        )


def test_chinese_and_special_column_names_are_safe(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _balanced_interaction_frame().rename(
        columns={
            "factor_a": "温度 (℃)",
            "factor_b": "处理组-1",
            "metric": "产率 (%)",
        }
    )
    result = _run(
        register_df,
        df,
        factor_a="温度 (℃)",
        factor_b="处理组-1",
        metric="产率 (%)",
    )
    assert result["error_detail"] is None
    assert result["factor_a"] == "温度 (℃)"
    assert result["factor_b"] == "处理组-1"
    assert len(result["anova"]) == 4
    assert result["anova"][2]["term"] == "interaction"
    assert result["anova"][2]["p_value"] < 0.05


def test_type3_matches_statsmodels(register_df: Callable[[pd.DataFrame], str]) -> None:
    df = _balanced_interaction_frame()
    result = _run(register_df, df, ss_type=3)
    reference = _reference_anova(df, "metric", "factor_a", "factor_b", typ=3)
    actual = {item["term"]: item for item in result["anova"]}
    assert actual["factor_a"]["sum_sq"] == pytest.approx(
        float(reference.loc["C(fa)", "sum_sq"]), abs=1e-5
    )
    assert actual["interaction"]["f_stat"] == pytest.approx(
        float(reference.loc["C(fa):C(fb)", "F"]), abs=1e-5
    )


def test_empty_cell_degrades_without_exception(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame(
        {
            "factor_a": ["A", "A", "B", "B"],
            "factor_b": ["X", "Y", "X", "X"],
            "metric": [1.0, 2.0, 3.0, 4.0],
        }
    )
    result = _run(register_df, df)
    assert result["error_detail"] is not None
    assert "单元" in result["error_detail"]


def test_single_level_factor_degrades_without_exception(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame(
        {
            "factor_a": ["A", "A", "A", "A"],
            "factor_b": ["X", "Y", "X", "Y"],
            "metric": [1.0, 2.0, 3.0, 4.0],
        }
    )
    result = _run(register_df, df)
    assert result["error_detail"] is not None
    assert "至少需要 2" in result["error_detail"]


def test_singleton_cell_sd_and_se_are_none(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(11)
    records = [("低温", "对照", 1.2)]
    records.extend(
        ("低温", "处理", value)
        for value in rng.normal(3.0, 0.4, 5)
    )
    records.extend(
        ("高温", "对照", value)
        for value in rng.normal(3.5, 0.5, 5)
    )
    records.extend(
        ("高温", "处理", value)
        for value in rng.normal(1.4, 0.3, 5)
    )
    df = pd.DataFrame(records, columns=["factor_a", "factor_b", "metric"])
    result = _run(register_df, df)
    assert result["error_detail"] is None
    cell = next(
        item
        for item in result["cell_stats"]
        if item["factor_a"] == "低温" and item["factor_b"] == "对照"
    )
    assert cell["n"] == 1
    assert cell["sd"] is None
    assert cell["se"] is None


def test_missing_columns_and_same_factor_are_friendly(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _balanced_interaction_frame()
    result = _run(register_df, df, factor_b="factor_a")
    assert result["error_detail"] is not None
    assert "不能相同" in result["error_detail"]

    with pytest.raises(Exception) as exc_info:
        _run(register_df, df, metric="不存在")
    assert "不存在" in str(exc_info.value)
