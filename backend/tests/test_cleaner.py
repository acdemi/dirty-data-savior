from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException

from app.schemas.data import CleanRequest
from app.services import cleaner


def _write_parsed(tmp_dir: Path, frame: pd.DataFrame, file_id: str = "demo") -> Path:
    path = tmp_dir / f"{file_id}_parsed.csv"
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def test_file_helpers_and_dataset_stats(
    make_csv: Callable[[pd.DataFrame, str], bytes],
    isolated_tmp: Path,
) -> None:
    source = pd.DataFrame({"组别": ["A", "A", "B"], "值": [1, np.nan, 3]})
    raw_path = isolated_tmp / "raw.csv"
    raw_path.write_bytes(make_csv(source))

    assert cleaner.find_raw_file("raw") == raw_path
    loaded = cleaner.load_parsed_or_raw_dataframe("raw")
    assert loaded.shape == (3, 2)
    assert (isolated_tmp / "raw_parsed.csv").exists()
    assert cleaner.compute_dataset_stats(loaded) == {
        "rows": 3,
        "cols": 2,
        "total_missing": 1,
        "duplicate_rows": 0,
    }

    cleaned_path = isolated_tmp / "raw_cleaned.csv"
    cleaned_path.write_text("已清洗", encoding="utf-8")
    assert cleaner.get_cleaned_file_path("raw") == cleaned_path

    with pytest.raises(HTTPException) as missing_raw:
        cleaner.find_raw_file("missing")
    assert missing_raw.value.status_code == 404

    with pytest.raises(HTTPException) as missing_cleaned:
        cleaner.get_cleaned_file_path("missing")
    assert missing_cleaned.value.status_code == 404


def test_load_parsed_prefers_existing_parsed_file(isolated_tmp: Path) -> None:
    expected = pd.DataFrame({"组别": ["已解析"], "值": [42]})
    _write_parsed(isolated_tmp, expected, file_id="cached")

    loaded = cleaner.load_parsed_or_raw_dataframe("cached")

    pd.testing.assert_frame_equal(loaded, expected)


def test_compute_dataset_stats_handles_empty_frame() -> None:
    assert cleaner.compute_dataset_stats(pd.DataFrame()) == {
        "rows": 0,
        "cols": 0,
        "total_missing": 0,
        "duplicate_rows": 0,
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [(1.0, "1"), (1.25, "1.25"), (float("nan"), "NaN")],
)
def test_format_num(value: float, expected: str) -> None:
    assert cleaner._format_num(value) == expected


def test_preprocess_dirty_cells_normalizes_placeholders_units_and_whitespace() -> None:
    frame = pd.DataFrame(
        {
            "组别": [" A ", " A ", "B", None],
            "编号": [" ND ", " 1 ", "--", "x"],
            "产量": ["1,200.5 g", "46.3cm", "-12.4%", "N/A"],
            "阈值": ["10", "20", "30", "bad"],
            "全空": [None, None, None, None],
            "文本": [" 甲 ", "乙", "丙", "丁"],
        }
    )
    logs: list[str] = []

    result = cleaner._preprocess_dirty_cells(
        frame, "组别", {"编号"}, logs
    )

    assert result.loc[0, "组别"] == "A"
    assert pd.isna(result.loc[3, "组别"])
    assert pd.isna(result.loc[0, "编号"])
    assert pd.isna(result.loc[2, "编号"])
    assert result.loc[1, "编号"] == "1"
    assert result["产量"].tolist()[:3] == [1200.5, 46.3, -12.4]
    assert pd.isna(result.loc[3, "产量"])
    assert not pd.api.types.is_numeric_dtype(result["阈值"])
    assert result["阈值"].tolist() == ["10", "20", "30", "bad"]
    assert result.loc[0, "文本"] == "甲"
    assert any("格式规范化" in log for log in logs)
    assert any("占位符转换" in log for log in logs)
    assert any("单位/千分位剥离" in log for log in logs)


def test_preprocess_dirty_cells_returns_empty_frame_unchanged() -> None:
    frame = pd.DataFrame()
    logs: list[str] = []

    result = cleaner._preprocess_dirty_cells(frame, None, set(), logs)

    assert result is frame
    assert logs == []


@pytest.mark.parametrize("drop_duplicates", [True, False])
def test_handle_duplicates_respects_switch(drop_duplicates: bool) -> None:
    frame = pd.DataFrame({"组别": ["A", "A", "B"], "值": [1, 1, 2]})
    logs: list[str] = []

    result = cleaner._handle_duplicates(frame, drop_duplicates, logs)

    assert len(result) == (2 if drop_duplicates else 3)
    assert len(logs) == 1
    assert ("已删除 1 行" in logs[0]) is drop_duplicates


def test_handle_duplicates_logs_no_duplicates() -> None:
    logs: list[str] = []
    frame = pd.DataFrame({"值": [1, 2]})

    result = cleaner._handle_duplicates(frame, True, logs)

    assert len(result) == 2
    assert "未检测到" in logs[0]


def test_handle_missing_values_none_empty_and_no_missing() -> None:
    frame = pd.DataFrame({"值": [1.0, np.nan]})
    logs: list[str] = []

    result = cleaner._handle_missing_values(frame, "none", None, False, set(), logs)
    assert result is frame
    assert "跳过" in logs[-1]

    empty = pd.DataFrame()
    result = cleaner._handle_missing_values(empty, "mean", None, False, set(), logs)
    assert result is empty
    assert "数据表为空" in logs[-1]

    complete = pd.DataFrame({"值": [1.0, 2.0]})
    result = cleaner._handle_missing_values(
        complete, "mean", None, False, set(), logs
    )
    assert result.equals(complete)
    assert "无任何缺失值" in logs[-1]


def test_handle_missing_values_drop() -> None:
    frame = pd.DataFrame({"组别": ["A", None, "B"], "值": [1.0, 2.0, np.nan]})
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "drop", None, False, set(), logs
    )

    assert result.to_dict(orient="records") == [{"组别": "A", "值": 1.0}]
    assert "已删除 2 行" in logs[-1]


def test_handle_missing_values_ffill_global_and_with_empty_column() -> None:
    frame = pd.DataFrame(
        {
            "值": [1.0, np.nan, 3.0, np.nan],
            "文本": ["A", np.nan, "C", np.nan],
            "全空": [np.nan, np.nan, np.nan, np.nan],
        }
    )
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "ffill", None, False, set(), logs
    )

    assert result["值"].tolist() == [1.0, 1.0, 3.0, 3.0]
    assert result["文本"].tolist() == ["A", "A", "C", "C"]
    assert result["全空"].isna().all()
    assert sum("使用前向填充" in log for log in logs) == 2
    assert any("全部为缺失值" in log for log in logs)


def test_handle_missing_values_ffill_group_wise() -> None:
    frame = pd.DataFrame(
        {
            "组别": ["A", "A", "B", "B", "B"],
            "值": [1.0, np.nan, np.nan, 5.0, 6.0],
        }
    )
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "ffill", "组别", True, set(), logs
    )

    assert result["值"].tolist() == [1.0, 1.0, 5.0, 5.0, 6.0]
    assert "按分组" in logs[-1]


def test_handle_missing_values_mean_and_median_distinguish_numeric_fill() -> None:
    mean_frame = pd.DataFrame({"值": [1.0, np.nan, 2.0, 100.0]})
    median_frame = mean_frame.copy()
    mean_logs: list[str] = []
    median_logs: list[str] = []

    mean_result = cleaner._handle_missing_values(
        mean_frame, "mean", None, False, set(), mean_logs
    )
    median_result = cleaner._handle_missing_values(
        median_frame, "median", None, False, set(), median_logs
    )

    assert mean_result.loc[1, "值"] == 34.3333
    assert median_result.loc[1, "值"] == 2.0
    assert "全局均值" in mean_logs[-1]
    assert "全局中位数" in median_logs[-1]


def test_handle_missing_values_group_wise_numeric_and_group_column_fill() -> None:
    frame = pd.DataFrame(
        {
            "组别": ["A", "A", "A", "B", "B", "B"],
            "值": [1.0, np.nan, 3.0, 10.0, np.nan, 20.0],
        }
    )
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "mean", "组别", True, set(), logs
    )

    assert result.loc[1, "值"] == 2.0
    assert result.loc[4, "值"] == 15.0
    assert any("组内均值" in log for log in logs)


def test_handle_missing_values_fills_missing_group_from_mode() -> None:
    frame = pd.DataFrame({"组别": ["A", "A", "B", None], "值": [1.0, 2.0, 3.0, 4.0]})
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "mean", "组别", True, set(), logs
    )

    assert result.loc[3, "组别"] == "A"
    assert any("分组列" in log for log in logs)


def test_handle_missing_values_uses_mode_for_categorical() -> None:
    frame = pd.DataFrame({"组别": ["A", "A", np.nan, "B"]})
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "median", None, False, set(), logs
    )

    assert result.loc[2, "组别"] == "A"
    assert "众数" in logs[-1]


def test_handle_missing_values_skips_all_empty_numeric_column() -> None:
    frame = pd.DataFrame({"值": [np.nan, np.nan]}, dtype=float)
    logs: list[str] = []

    result = cleaner._handle_missing_values(
        frame, "mean", None, False, set(), logs
    )

    assert result["值"].isna().all()
    assert "全部为缺失值" in logs[-1]


def test_calculate_bounds_matches_manual_iqr_and_zscore() -> None:
    values = pd.Series([1.0, 2.0, 3.0, 4.0])

    assert cleaner._calculate_bounds(values, "iqr") == (-0.5, 5.5)
    z_lower, z_upper = cleaner._calculate_bounds(values, "zscore")
    assert z_lower == pytest.approx(2.5 - 3.0 * np.std(values, ddof=0))
    assert z_upper == pytest.approx(2.5 + 3.0 * np.std(values, ddof=0))
    assert cleaner._calculate_bounds(pd.Series([1.0, 1.0, 1.0]), "zscore") is None
    assert cleaner._calculate_bounds(values, "unknown") is None


def test_handle_outliers_none_empty_and_non_numeric_paths() -> None:
    frame = pd.DataFrame({"组别": ["A", "B"]})
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "none", "clip", None, False, set(), logs
    )
    assert result is frame
    assert "跳过" in logs[-1]

    empty = pd.DataFrame()
    result = cleaner._handle_outliers(
        empty, "iqr", "clip", None, False, set(), logs
    )
    assert result is empty
    assert "表为空" in logs[-1]

    result = cleaner._handle_outliers(
        frame, "iqr", "clip", None, False, set(), logs
    )
    assert result.equals(frame)
    assert "未包含待处理的数值" in logs[-1]


@pytest.mark.parametrize("action", ["clip", "drop"])
def test_handle_outliers_global_iqr(action: str) -> None:
    frame = pd.DataFrame(
        {"组别": ["A"] * 4 + ["B"], "值": [1.0, 2.0, 3.0, 4.0, 100.0]}
    )
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "iqr", action, "组别", False, set(), logs
    )

    if action == "clip":
        assert result["值"].tolist() == [1.0, 2.0, 3.0, 4.0, 7.0]
    else:
        assert len(result) == 4
        assert result["值"].max() == 4.0
    assert any("7" in log for log in logs)


def test_handle_outliers_skip_short_and_zero_variance_series() -> None:
    frame = pd.DataFrame(
        {"短列": [1.0, 2.0, 100.0, np.nan], "常数列": [5.0, 5.0, 5.0, 5.0]}
    )
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "zscore", "clip", None, False, set(), logs
    )

    assert result.equals(frame)
    assert any("不足 4" in log for log in logs)
    assert any("标准差为 0" in log for log in logs)


def test_handle_outliers_honors_ignored_columns() -> None:
    frame = pd.DataFrame(
        {
            "保护列": [1.0, 1.0, 1.0, 1.0, 1000.0],
            "清洗列": [1.0, 2.0, 3.0, 4.0, 10.0],
        }
    )
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "iqr", "clip", None, False, {"保护列"}, logs
    )

    assert result["保护列"].tolist() == [1.0, 1.0, 1.0, 1.0, 1000.0]
    assert result["清洗列"].tolist() == [1.0, 2.0, 3.0, 4.0, 7.0]
    assert any("[清洗列]" in log for log in logs)


@pytest.mark.parametrize("action", ["clip", "drop"])
def test_handle_outliers_group_wise_detects_within_group_extremes(action: str) -> None:
    frame = pd.DataFrame(
        {
            "组别": ["A"] * 5 + ["B"] * 5,
            "值": [1.0, 1.0, 1.0, 1.0, 100.0, 1000.0, 1000.0, 1000.0, 1000.0, 2000.0],
        }
    )
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "iqr", action, "组别", True, set(), logs
    )

    if action == "clip":
        assert result.loc[4, "值"] == 1.0
        assert result.loc[9, "值"] == 1000.0
    else:
        assert len(result) == 8
        assert result["值"].max() == 1000.0
    assert "组内" in logs[-1]


@pytest.mark.parametrize("action", ["clip", "drop"])
def test_handle_outliers_group_wise_logs_when_clean(action: str) -> None:
    frame = pd.DataFrame(
        {"组别": ["A"] * 4 + ["B"] * 4, "值": [1.0, 2.0, 3.0, 4.0] * 2}
    )
    logs: list[str] = []

    result = cleaner._handle_outliers(
        frame, "iqr", action, "组别", True, set(), logs
    )

    assert len(result) == 8
    assert "未发现" in logs[-1]


def test_run_cleaning_pipeline_is_non_destructive_and_utf8_sig(
    make_csv: Callable[[pd.DataFrame, str], bytes],
    isolated_tmp: Path,
) -> None:
    source = pd.DataFrame(
        {
            "组别": ["A", "A", "A", "B", "B", "B"],
            "值": ["1", "1", "ND", "10", "11", "1000"],
        }
    )
    raw_bytes = make_csv(source, "utf-8")
    parsed_bytes = make_csv(source, "utf-8-sig")
    raw_path = isolated_tmp / "stable.csv"
    parsed_path = isolated_tmp / "stable_parsed.csv"
    raw_path.write_bytes(raw_bytes)
    parsed_path.write_bytes(parsed_bytes)
    raw_hash = hashlib.sha256(raw_bytes).hexdigest()
    parsed_hash = hashlib.sha256(parsed_bytes).hexdigest()

    response = cleaner.run_cleaning_pipeline(
        CleanRequest(
            file_id="stable",
            drop_duplicates=True,
            missing_strategy="mean",
            outlier_method="none",
            group_col="组别",
            group_wise_clean=False,
        )
    )

    cleaned_path = isolated_tmp / "stable_cleaned.csv"
    assert cleaned_path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == raw_hash
    assert hashlib.sha256(parsed_path.read_bytes()).hexdigest() == parsed_hash
    assert response.before_stats == {
        "rows": 6,
        "cols": 2,
        "total_missing": 1,
        "duplicate_rows": 1,
    }
    assert response.after_stats["rows"] == 5
    assert response.after_stats["total_missing"] == 0
    assert all(any("\u4e00" <= char <= "\u9fff" for char in log) for log in response.logs)
    assert response.preview[0]["组别"] == "A"


def test_consecutive_cleanings_are_independent_and_group_mode_is_logged(
    isolated_tmp: Path,
) -> None:
    source = pd.DataFrame(
        {
            "组别": ["A", "A", "A", "B", "B", "B"],
            "值": [1.0, np.nan, 3.0, 10.0, 11.0, 12.0],
        }
    )
    _write_parsed(isolated_tmp, source, "repeat")

    first = cleaner.run_cleaning_pipeline(
        CleanRequest(
            file_id="repeat",
            missing_strategy="drop",
            outlier_method="none",
            group_col="组别",
            group_wise_clean=False,
        )
    )
    first_values = pd.read_csv(
        isolated_tmp / "repeat_cleaned.csv", encoding="utf-8-sig"
    )["值"].tolist()

    second = cleaner.run_cleaning_pipeline(
        CleanRequest(
            file_id="repeat",
            missing_strategy="mean",
            outlier_method="none",
            group_col="组别",
            group_wise_clean=True,
            ignore_cols=["不存在的列"],
        )
    )
    second_values = pd.read_csv(
        isolated_tmp / "repeat_cleaned.csv", encoding="utf-8-sig"
    )["值"].tolist()

    assert first.after_stats["rows"] == 5
    assert second.after_stats["rows"] == 6
    assert first_values == [1.0, 3.0, 10.0, 11.0, 12.0]
    assert second_values == [1.0, 2.0, 3.0, 10.0, 11.0, 12.0]
    assert any("分组清洗模式" in log for log in second.logs)


def test_pipeline_group_wise_fallback_without_valid_group_column(
    isolated_tmp: Path,
) -> None:
    source = pd.DataFrame({"组别": ["A", "B"], "值": [1.0, 2.0]})
    _write_parsed(isolated_tmp, source)

    response = cleaner.run_cleaning_pipeline(
        CleanRequest(
            file_id="demo",
            missing_strategy="none",
            outlier_method="none",
            group_col="不存在",
            group_wise_clean=True,
        )
    )

    assert any("自动回退为全局清洗模式" in log for log in response.logs)
