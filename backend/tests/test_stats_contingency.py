"""分类变量列联表检验的独立参考对拍。"""

import json
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.schemas.stats_contingency import ContingencyRequest
from app.services import stats_contingency


def _run(
    register_df: Callable[[pd.DataFrame], str],
    df: pd.DataFrame,
    **kwargs,
) -> dict:
    request = ContingencyRequest(
        file_id=register_df(df),
        row_col=kwargs.pop("row_col", "row"),
        col_col=kwargs.pop("col_col", "col"),
        **kwargs,
    )
    return stats_contingency.run_contingency(request)


def _table_from_levels(
    row_levels: list[str],
    col_levels: list[str],
    values: list[list[int]],
) -> pd.DataFrame:
    records = []
    for row_index, row_level in enumerate(row_levels):
        for col_index, col_level in enumerate(col_levels):
            records.extend(
                [{"row": row_level, "col": col_level}]
                * values[row_index][col_index]
            )
    return pd.DataFrame(records)


def test_large_2x2_matches_scipy_and_manual_percentages(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = [[30, 20], [15, 35]]
    df = _table_from_levels(["A", "B"], ["X", "Y"], values)
    result = _run(register_df, df)

    statistic, p_value, dof, expected = stats.chi2_contingency(
        np.asarray(values), correction=False
    )
    yates_stat, yates_p, yates_dof, _ = stats.chi2_contingency(
        np.asarray(values), correction=True
    )
    odds_ratio, fisher_p = stats.fisher_exact(np.asarray(values))

    assert result["n_obs"] == 100
    assert result["row_levels"] == ["A", "B"]
    assert result["col_levels"] == ["X", "Y"]
    assert result["observed"] == values
    assert result["primary_test"]["method"] == "Pearson chi-square"
    assert result["pearson"]["statistic"] == pytest.approx(
        round(float(statistic), 6), abs=1e-6
    )
    assert result["pearson"]["p_value"] == pytest.approx(
        round(float(p_value), 6), abs=1e-6
    )
    assert result["pearson"]["dof"] == dof
    assert result["yates"]["statistic"] == pytest.approx(
        round(float(yates_stat), 6), abs=1e-6
    )
    assert result["yates"]["p_value"] == pytest.approx(
        round(float(yates_p), 6), abs=1e-6
    )
    assert result["yates"]["dof"] == yates_dof
    assert result["fisher"]["odds_ratio"] == pytest.approx(
        round(float(odds_ratio), 6), abs=1e-6
    )
    assert result["fisher"]["p_value"] == pytest.approx(
        round(float(fisher_p), 6), abs=1e-6
    )
    assert result["expected"] == [
        [round(float(value), 6) for value in row] for row in expected
    ]
    assert result["standardized_residuals"][0][0] == pytest.approx(
        round(float((values[0][0] - expected[0][0]) / expected[0][0] ** 0.5), 6),
        abs=1e-6,
    )
    assert result["row_percentages"] == [[0.6, 0.4], [0.3, 0.7]]
    assert result["col_percentages"] == [
        [round(30 / 45, 6), round(20 / 55, 6)],
        [round(15 / 45, 6), round(35 / 55, 6)],
    ]
    expected_v = np.sqrt(statistic / (100 * 1))
    assert result["cramers_v"] == pytest.approx(
        round(float(expected_v), 6), abs=1e-6
    )
    assert result["stacked_percent"][0]["values"] == {
        "X": 0.6,
        "Y": 0.4,
    }


def test_sparse_2x2_auto_selects_fisher(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = [[1, 9], [8, 2]]
    result = _run(
        register_df,
        _table_from_levels(["A", "B"], ["X", "Y"], values),
    )
    _, fisher_p = stats.fisher_exact(np.asarray(values))

    assert result["min_expected"] < 5
    assert result["primary_test"]["method"] == "Fisher exact (two-sided)"
    assert result["primary_test"]["p_value"] == pytest.approx(
        round(float(fisher_p), 6), abs=1e-6
    )
    assert any("自动选择 Fisher" in item for item in result["warnings"])


def test_3x3_pearson_matches_scipy_and_low_expected_warning(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = [[20, 0, 1], [0, 2, 18], [2, 0, 0]]
    result = _run(
        register_df,
        _table_from_levels(["A", "B", "C"], ["X", "Y", "Z"], values),
    )
    statistic, p_value, dof, expected = stats.chi2_contingency(
        np.asarray(values), correction=False
    )

    assert result["primary_test"]["method"] == "Pearson chi-square"
    assert result["pearson"]["statistic"] == pytest.approx(
        round(float(statistic), 6), abs=1e-6
    )
    assert result["pearson"]["p_value"] == pytest.approx(
        round(float(p_value), 6), abs=1e-6
    )
    assert result["pearson"]["dof"] == int(dof)
    assert result["yates"] is None
    assert result["fisher"] is None
    assert result["expected_lt5_ratio"] == pytest.approx(
        float(np.mean(expected < 5)), abs=1e-6
    )
    assert any("超过 20%" in item for item in result["warnings"])
    assert len(result["stacked_percent"]) == 3
    json.dumps(result, allow_nan=False)


def test_group_filter_order_and_numeric_category_normalization(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _table_from_levels(["1.0", "2.0"], ["X", "Y"], [[9, 6], [4, 12]])
    df["group"] = ["B"] * 15 + ["C"] * 5 + ["A"] * 11
    df.loc[df["row"] == "1.0", "group"] = "B"
    result = _run(
        register_df,
        df,
        group_col="group",
        selected_groups=["B", "C"],
    )

    assert result["rows"] == 20
    assert result["selected_groups"] == ["B", "C"]
    assert result["row_levels"] == ["1", "2"]
    assert result["n_obs"] == 20
    assert result["row_percentages"][0] == [0.6, 0.4]


def test_missing_values_single_level_and_many_categories_are_friendly(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    missing = pd.DataFrame(
        {
            "row": ["A", "A", None, "A", "A"],
            "col": ["X", "X", "Y", "Y", "Y"],
        }
    )
    result = _run(register_df, missing)
    assert "至少需要 2 个" in result["error_detail"]
    assert any("已剔除 1 行" in item for item in result["warnings"])

    single = pd.DataFrame(
        {"row": ["A", "A", "A"], "col": ["X", "Y", "X"]}
    )
    result = _run(register_df, single)
    assert "至少需要 2 个" in result["error_detail"]

    many = pd.DataFrame(
        {
            "row": [f"R{index}" for index in range(31)] * 2,
            "col": ["X", "Y"] * 31,
        }
    )
    result = _run(register_df, many)
    assert "超过 30 个" in result["error_detail"]


def test_same_variable_and_unknown_column_are_explicit(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame({"row": ["A", "B"], "col": ["X", "Y"]})
    result = _run(register_df, df, row_col="row", col_col="row")
    assert result["error_detail"] == "行分类变量与列分类变量不能相同。"

    with pytest.raises(Exception) as exc_info:
        _run(register_df, df, row_col="missing", col_col="col")
    assert "不存在" in str(exc_info.value)
