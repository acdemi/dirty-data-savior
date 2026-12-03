import json
from datetime import datetime
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from scipy import stats

from app.schemas.data import (
    ColumnTypesClassification,
    CleanRequest,
    CustomAnalyzeRequest,
)
from app.services import analyzer, cleaner, stats_engine


class _Unsupported:
    def __str__(self) -> str:
        return "unsupported-value"


def test_sanitize_json_recursively_normalizes_nonfinite_and_numpy_values() -> None:
    timestamp = pd.Timestamp("2026-12-03T10:20:30")
    source = {
        "nested": [
            np.nan,
            np.inf,
            -np.inf,
            np.float64(2.5),
            np.int64(7),
            timestamp,
            np.datetime64("2026-12-03"),
            _Unsupported(),
        ],
        "mapping": {"nan": np.float32("nan"), "ok": np.bool_(True)},
    }
    result = stats_engine.sanitize_json(source)
    assert result["nested"][:5] == [None, None, None, 2.5, 7]
    assert result["nested"][5] == timestamp.isoformat()
    assert result["nested"][6] == "2026-12-03"
    assert result["nested"][7] == "unsupported-value"
    assert result["mapping"] == {"nan": None, "ok": True}
    json.dumps(result, allow_nan=False)


def test_classify_columns_and_descriptive_statistics() -> None:
    df = pd.DataFrame(
        {
            "sample_id": np.arange(20),
            "group": np.repeat(["A", "B", "C", "D"], 5),
            "timestamp": pd.date_range("2026-01-01", periods=20, freq="h").astype(str),
            "temperature": np.linspace(10.0, 29.0, 20),
            "constant": [4.0] * 20,
        }
    )
    classification, parsed = analyzer.classify_columns(df)
    assert "sample_id" in classification.excluded_id
    assert classification.categorical == ["group"]
    assert classification.datetime == ["timestamp"]
    assert set(classification.numeric) == {"temperature", "constant"}
    assert parsed["timestamp"].notna().all()

    descriptive = {
        item.column: item
        for item in analyzer.compute_descriptive_stats(df, classification.numeric)
    }
    assert descriptive["temperature"].count == 20
    assert descriptive["temperature"].mean == pytest.approx(19.5)
    assert descriptive["temperature"].std == pytest.approx(
        round(float(df["temperature"].std()), 4), abs=1e-4
    )
    assert descriptive["constant"].std == 0.0


def test_descriptive_standard_deviation_is_null_for_single_observation() -> None:
    df = pd.DataFrame({"only_one": [12.5]})
    descriptive = analyzer.compute_descriptive_stats(df, ["only_one"])
    assert descriptive[0].count == 1
    assert descriptive[0].mean == pytest.approx(12.5)
    assert descriptive[0].std is None


def test_group_significance_uses_welch_and_anova() -> None:
    rng = np.random.default_rng(42)
    value = np.concatenate(
        [
            rng.normal(1.0, 1.0, 12),
            rng.normal(2.0, 1.2, 13),
            rng.normal(3.0, 0.8, 15),
        ]
    )
    df = pd.DataFrame(
        {
            "two": np.repeat(["A", "B"], 20),
            "three": np.repeat(["A", "B", "C"], [12, 13, 15]),
            "value": value,
        }
    )
    tests = analyzer.run_group_significance_tests(
        df, ["two", "three"], ["value"]
    )
    two = next(item for item in tests if item.group_col == "two")
    three = next(item for item in tests if item.group_col == "three")

    two_ref = stats.ttest_ind(
        df.loc[df["two"] == "A", "value"],
        df.loc[df["two"] == "B", "value"],
        equal_var=False,
    )
    assert two.statistic == pytest.approx(round(float(two_ref.statistic), 4), abs=1e-4)
    assert two.p_value == pytest.approx(round(float(two_ref.pvalue), 6), abs=1e-6)
    assert "Welch" in two.method

    three_ref = stats.f_oneway(
        *[part["value"].to_numpy() for _, part in df.groupby("three", sort=False)]
    )
    assert three.statistic == pytest.approx(
        round(float(three_ref.statistic), 4), abs=1e-4
    )
    assert three.p_value == pytest.approx(round(float(three_ref.pvalue), 6), abs=1e-6)
    assert "ANOVA" in three.method


def test_build_charts_includes_all_chart_types_and_caps_timeseries() -> None:
    rng = np.random.default_rng(42)
    rows = 720
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=rows, freq="min"),
            "group": np.repeat(["A", "B", "C"], rows // 3),
            "x": rng.normal(size=rows),
            "y": rng.normal(scale=2.0, size=rows),
            "z": np.arange(rows, dtype=float),
            "w": rng.uniform(-1.0, 1.0, rows),
        }
    )
    classification = ColumnTypesClassification(
        numeric=["x", "y", "z", "w"],
        datetime=["timestamp"],
        categorical=["group"],
        excluded_id=[],
    )
    charts = analyzer.build_charts_data(
        df,
        classification,
        {"timestamp": pd.to_datetime(df["timestamp"])},
    )
    by_id = {chart.chart_id: chart for chart in charts}
    assert set(by_id) == {
        "correlation_heatmap",
        "boxplot",
        "timeseries",
        "group_bar",
    }
    assert len(by_id["timeseries"].data["timestamps"]) == 500
    assert "原 720 点" in by_id["timeseries"].subtitle
    assert by_id["group_bar"].data["groups"] == ["A", "B", "C"]


def test_default_analysis_api_keeps_unestimable_correlations_null(
    client,
    isolated_tmp: Path,
) -> None:
    file_id = "a" * 32
    pd.DataFrame(
        {
            "constant": [5.0] * 6,
            "sparse": [1.0, 2.0, np.nan, np.nan, np.nan, np.nan],
            "dynamic": np.arange(6, dtype=float),
        }
    ).to_csv(
        isolated_tmp / f"{file_id}.csv",
        index=False,
        encoding="utf-8-sig",
    )

    response = client.get(f"/api/analyze/{file_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["warnings"]
    assert any("零方差" in warning for warning in payload["warnings"])
    assert any("有效配对" in warning for warning in payload["warnings"])

    heatmap = next(
        chart
        for chart in payload["charts"]
        if chart["chart_id"] == "correlation_heatmap"
    )
    columns = heatmap["data"]["columns"]
    matrix = heatmap["data"]["matrix"]
    constant_index = columns.index("constant")
    sparse_index = columns.index("sparse")
    dynamic_index = columns.index("dynamic")

    assert matrix[constant_index][constant_index] == 1.0
    assert matrix[constant_index][dynamic_index] is None
    assert matrix[dynamic_index][constant_index] is None
    assert matrix[sparse_index][dynamic_index] is None
    assert all(point[2] != 0 for point in heatmap["data"]["points"])


def test_sample_experiment_pipeline_meets_readme_anova_claim(
    isolated_tmp: Path,
    sample_experiment_bytes: bytes,
) -> None:
    file_id = "sample_experiment_stats"
    (isolated_tmp / f"{file_id}.csv").write_bytes(sample_experiment_bytes)
    cleaner.run_cleaning_pipeline(CleanRequest(file_id=file_id))
    result = analyzer.run_analysis_pipeline(file_id)
    assert result.rows > 0
    assert "group" in result.column_types.categorical
    significant = [item for item in result.stat_tests if item.group_col == "group"]
    assert significant
    assert min(item.p_value for item in significant) < 0.0001


def _custom_frame() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "group": np.repeat(["A", "B", "C"], 20),
            "x": np.concatenate(
                [
                    rng.normal(1.0, 0.5, 20),
                    rng.normal(2.0, 0.5, 20),
                    rng.normal(3.0, 0.5, 20),
                ]
            ),
            "y": np.concatenate(
                [
                    rng.normal(-1.0, 0.4, 20),
                    rng.normal(-2.0, 0.4, 20),
                    rng.normal(-3.0, 0.4, 20),
                ]
            ),
            "z": np.concatenate(
                [
                    rng.normal(10.0, 1.0, 20),
                    rng.normal(9.0, 1.0, 20),
                    rng.normal(8.0, 1.0, 20),
                ]
            ),
        }
    )


def test_custom_analysis_all_charts_control_and_sorting(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _custom_frame()
    result = analyzer.run_custom_analysis_pipeline(
        CustomAnalyzeRequest(
            file_id=register_df(df),
            group_col="group",
            selected_groups=["C", "A", "B"],
            control_group="A",
            selected_metrics=["x", "y", "z", "group"],
            chart_types=[
                "group_bar",
                "boxplot_strip",
                "correlation_heatmap",
                "normalized_heatmap",
                "scatter_regression",
                "radar",
            ],
            sort_by="mean_desc",
            scatter_x="x",
            scatter_y="y",
        )
    )
    assert result.ordered_groups[0] == "A"
    assert set(result.selected_metrics) == {"x", "y", "z"}
    assert result.control_group == "A"
    assert len(result.charts) == 6
    assert {chart.chart_id for chart in result.charts} == {
        "group_bar",
        "boxplot_strip",
        "correlation_heatmap",
        "normalized_heatmap",
        "scatter_regression",
        "radar",
    }
    control = next(
        item
        for item in result.group_stats
        if item.group == "A" and item.metric == "x"
    )
    assert control.is_control is True
    assert control.sig_label == "control"


def test_custom_analysis_edge_groups_and_degenerate_values(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame(
        {
            "group": ["A", "A", "B", "B", "C", "C"],
            "constant": [1.0] * 6,
            "nan_only": [np.nan] * 6,
            "only_a": [1.0, 2.0, np.nan, np.nan, np.nan, np.nan],
            "negative": [-1.0, -1.0, -2.0, -2.0, -3.0, -3.0],
        }
    )
    result = analyzer.run_custom_analysis_pipeline(
        CustomAnalyzeRequest(
            file_id=register_df(df),
            group_col="group",
            selected_groups=["C", "B"],
            control_group="A",
            selected_metrics=["constant", "nan_only", "only_a", "negative"],
            chart_types=["group_bar", "normalized_heatmap", "radar"],
            sort_by="original",
        )
    )
    # 未选择的对照组会被保留并置顶。
    assert result.ordered_groups == ["A", "C", "B"]
    empty_stat = next(
        item
        for item in result.group_stats
        if item.metric == "only_a" and item.group == "C"
    )
    assert empty_stat.n == 0
    assert empty_stat.mean is None


def test_custom_analysis_validation_errors(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    file_id = register_df(_custom_frame())
    with pytest.raises(HTTPException):
        analyzer.run_custom_analysis_pipeline(
            CustomAnalyzeRequest(
                file_id=file_id,
                group_col="missing",
                selected_metrics=["x"],
            )
        )
    with pytest.raises(HTTPException):
        analyzer.run_custom_analysis_pipeline(
            CustomAnalyzeRequest(
                file_id=file_id,
                group_col="group",
                selected_metrics=["missing"],
            )
        )
    with pytest.raises(HTTPException):
        analyzer.run_custom_analysis_pipeline(
            CustomAnalyzeRequest(
                file_id=file_id,
                group_col="group",
                selected_metrics=["x"],
                selected_groups=["missing"],
            )
        )

    blank_id = register_df(
        pd.DataFrame({"group": ["", "nan", None], "x": [1.0, 2.0, 3.0]})
    )
    with pytest.raises(HTTPException):
        analyzer.run_custom_analysis_pipeline(
            CustomAnalyzeRequest(
                file_id=blank_id,
                group_col="group",
                selected_metrics=["x"],
            )
        )
