from typing import Callable

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from fastapi import HTTPException
from scipy import stats
from statsmodels.stats.outliers_influence import variance_inflation_factor

from app.schemas.stats import RegressionRequest
from app.services import stats_engine


def _regression(
    register_df: Callable[[pd.DataFrame], str],
    df: pd.DataFrame,
    target: str,
    features: list[str],
) -> dict:
    file_id = register_df(df)
    return stats_engine.run_regression(
        RegressionRequest(file_id=file_id, target_y=target, feature_xs=features)
    )


def test_univariate_linear_matches_scipy(register_df: Callable[[pd.DataFrame], str]) -> None:
    rng = np.random.default_rng(42)
    x = rng.uniform(-4.0, 7.0, 36)
    y = 2.75 * x - 1.2 + rng.normal(0.0, 0.35, len(x))

    result = _regression(register_df, pd.DataFrame({"x": x, "y": y}), "y", ["x"])
    actual = result["univariate"]["linear"]
    expected = stats.linregress(x, y)
    expected_r2 = expected.rvalue**2

    assert result["error_detail"] is None
    assert actual["slope"] == pytest.approx(expected.slope, rel=1e-5)
    assert actual["intercept"] == pytest.approx(expected.intercept, rel=1e-5)
    assert actual["r2"] == pytest.approx(expected_r2, rel=1e-5)
    assert actual["p_value"] == pytest.approx(expected.pvalue, rel=1e-5)
    assert len(actual["points"]) == 2


def test_quadratic_fit_matches_polyfit_and_beats_linear(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    x = rng.uniform(-5.0, 5.0, 80)
    y = 1.8 * x**2 - 2.4 * x + 3.1 + rng.normal(0.0, 0.2, len(x))

    result = _regression(register_df, pd.DataFrame({"x": x, "y": y}), "y", ["x"])
    fit = result["univariate"]["quadratic"]
    expected = np.polyfit(x, y, deg=2)

    # 二次项系数来自系数表，一次项与常数分别对应返回值字段。
    assert fit["slope"] == pytest.approx(expected[1], rel=1e-5)
    assert fit["intercept"] == pytest.approx(expected[2], rel=1e-5)
    formula_parts = fit["formula"].split()
    assert float(formula_parts[2].removesuffix("x²")) == pytest.approx(
        expected[0], abs=5e-5
    )
    assert fit["r2"] > result["univariate"]["linear"]["r2"] + 0.5
    assert len(fit["points"]) == 80


def test_multiple_ols_vif_and_random_forest_importance(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    n = 120
    x1 = rng.normal(size=n)
    x2 = rng.uniform(-2.0, 2.0, n)
    x3 = rng.normal(size=n)
    y = 3.0 * x1 - 1.5 * x2 + 0.2 * x3 + 4.0 + rng.normal(0.0, 0.1, n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "x3": x3, "y": y})

    result = _regression(register_df, df, "y", ["x1", "x2", "x3"])
    design = sm.add_constant(df[["x1", "x2", "x3"]], has_constant="add")
    expected = sm.OLS(df["y"], design).fit()

    coef = {item["variable"]: item for item in result["multiple"]["coefficients"]}
    for name in ("const", "x1", "x2", "x3"):
        index = list(design.columns).index(name)
        assert coef[name]["coef"] == pytest.approx(expected.params.iloc[index], rel=1e-5)
        assert coef[name]["std_err"] == pytest.approx(expected.bse.iloc[index], rel=1e-4)
        assert coef[name]["p_value"] == pytest.approx(
            expected.pvalues.iloc[index], rel=1e-4
        )
    assert result["multiple"]["model"]["r2"] == pytest.approx(
        expected.rsquared, rel=1e-5
    )
    assert result["multiple"]["model"]["adj_r2"] == pytest.approx(
        expected.rsquared_adj, rel=1e-5
    )

    values = design.to_numpy(dtype=float)
    for index, name in enumerate(("x1", "x2", "x3"), start=1):
        expected_vif = variance_inflation_factor(values, index)
        assert coef[name]["vif"] == pytest.approx(round(expected_vif, 4), abs=1e-4)

    importances = {item["variable"]: item["importance"] for item in result["feature_importances"]}
    assert set(importances) == {"x1", "x2", "x3"}
    assert sum(importances.values()) == pytest.approx(100.0, abs=1e-3)
    assert max(importances, key=importances.get) == "x1"


def test_near_collinearity_sets_warning(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    x1 = rng.normal(size=80)
    x2 = rng.normal(size=80)
    x3 = x1 + x2 + rng.normal(scale=0.005, size=80)
    y = 2.0 * x1 - 0.5 * x2 + rng.normal(scale=0.1, size=80)

    result = _regression(
        register_df,
        pd.DataFrame({"x1": x1, "x2": x2, "x3": x3, "y": y}),
        "y",
        ["x1", "x2", "x3"],
    )
    assert result["multiple"]["collinearity_warning"] is True
    assert any(item["collinearity_warning"] for item in result["multiple"]["coefficients"])
    assert any("VIF" in warning for warning in result["warnings"])


@pytest.mark.xfail(
    strict=True,
    reason="BUG-T2-02: 常数因变量仍返回线性拟合对象，未显式标记无法解释模型",
)
def test_constant_target_degrades_without_uncaught_exception(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame({"x": np.arange(8.0), "y": [5.0] * 8})
    result = _regression(register_df, df, "y", ["x"])
    assert result["error_detail"] is not None or result["univariate"]["linear"] is None


def test_regression_guardrails(register_df: Callable[[pd.DataFrame], str]) -> None:
    one_row = _regression(
        register_df, pd.DataFrame({"x": [1.0], "y": [2.0]}), "y", ["x"]
    )
    assert "样本量不足" in one_row["error_detail"]

    same_column = _regression(
        register_df,
        pd.DataFrame({"x": np.arange(10.0), "y": np.arange(10.0)}),
        "x",
        ["x"],
    )
    assert "不能同时" in same_column["error_detail"]

    file_id = register_df(pd.DataFrame({"x": np.arange(8.0), "y": np.arange(8.0)}))
    with pytest.raises(HTTPException) as exc_info:
        stats_engine.run_regression(
            RegressionRequest(file_id=file_id, target_y="missing", feature_xs=["x"])
        )
    assert exc_info.value.status_code == 400

    constant_x = _regression(
        register_df,
        pd.DataFrame({"x": [1.0] * 10, "y": np.arange(10.0)}),
        "y",
        ["x"],
    )
    assert "所有自变量均为常数" in constant_x["error_detail"]
