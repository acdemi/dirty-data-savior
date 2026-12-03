from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

import numpy as np
import openpyxl
import pandas as pd
import pytest
from fastapi import HTTPException, UploadFile

from app.services import profiler


def _xlsx_bytes(workbook: openpyxl.Workbook) -> bytes:
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_detect_csv_encoding_handles_common_chinese_encodings() -> None:
    text = "区域,温度,湿度\n温室A,23.5,68\n"

    assert profiler.detect_csv_encoding(text.encode("utf-8")) == "utf-8"
    assert profiler.detect_csv_encoding(text.encode("utf-8-sig")) == "utf-8-sig"
    assert profiler.detect_csv_encoding(text.encode("gb18030")) == "gb18030"
    assert profiler.detect_csv_encoding(b"") == "utf-8"


def test_clean_dataframe_structure_normalizes_headers_whitespace_and_numeric() -> None:
    frame = pd.DataFrame(
        [
            ["  温室A  ", " 12.5 ", "40", "same"],
            ["温室B", "13.5", "41", "same"],
        ],
        columns=[" 区域 ", " Unnamed: 1", "温度", "温度"],
    ).astype(object)

    cleaned, unnamed_flags = profiler._clean_dataframe_structure(frame)

    assert cleaned.columns.tolist() == ["区域", "未命名列_1", "温度", "温度_2"]
    assert unnamed_flags == [False, True, False, False]
    assert cleaned.loc[0, "区域"] == "温室A"
    assert cleaned["未命名列_1"].tolist() == [12.5, 13.5]
    assert pd.api.types.is_numeric_dtype(cleaned["未命名列_1"])
    assert cleaned["温度"].tolist() == [40, 41]


def test_clean_dataframe_structure_handles_empty_input() -> None:
    empty = pd.DataFrame()
    cleaned, flags = profiler._clean_dataframe_structure(empty)

    assert cleaned.empty
    assert flags == []


def test_read_csv_plain_utf8_and_gbk(
    make_csv: Callable[[pd.DataFrame, str], bytes],
) -> None:
    source = pd.DataFrame({"区域": ["A", "B"], "温度": [20.0, 21.5]})

    utf8_df, utf8_encoding = profiler.read_dataframe(
        make_csv(source, "utf-8"), ".csv"
    )
    gbk_df, gbk_encoding = profiler.read_dataframe(
        make_csv(source, "gb18030"), ".csv"
    )

    assert utf8_encoding == "UTF-8"
    assert gbk_encoding == "GBK / GB18030"
    pd.testing.assert_frame_equal(utf8_df, source)
    pd.testing.assert_frame_equal(gbk_df, source)


def test_read_dataframe_with_meta_returns_csv_metadata(
    make_csv: Callable[[pd.DataFrame, str], bytes],
) -> None:
    source = pd.DataFrame({"组别": ["A", "B"], "值": [1, 2]})

    frame, encoding, flags, sheets, active_sheet = (
        profiler.read_dataframe_with_meta(make_csv(source), ".csv")
    )

    assert frame.shape == (2, 2)
    assert encoding == "UTF-8-SIG"
    assert flags == [False, False]
    assert sheets == []
    assert active_sheet is None


def test_read_excel_selects_requested_sheet() -> None:
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "概览"
    first.append(["标题"])
    second = workbook.create_sheet("实验数据")
    second.append(["区域", "温度"])
    second.append(["A", 20])
    second.append(["B", 21])

    frame, encoding, _, sheets, active_sheet = profiler.read_dataframe_with_meta(
        _xlsx_bytes(workbook), ".xlsx", sheet_name="实验数据"
    )

    assert encoding == "XLSX (OpenPyXL 合并展开)"
    assert sheets == ["概览", "实验数据"]
    assert active_sheet == "实验数据"
    assert frame.to_dict(orient="records") == [
        {"区域": "A", "温度": 20},
        {"区域": "B", "温度": 21},
    ]


def test_read_excel_defaults_to_first_non_empty_sheet() -> None:
    workbook = openpyxl.Workbook()
    empty = workbook.active
    empty.title = "空表"
    data = workbook.create_sheet("数据")
    data.append(["组别", "测量值"])
    data.append(["对照", 1.5])

    frame, _, _, _, active_sheet = profiler.read_dataframe_with_meta(
        _xlsx_bytes(workbook), ".xlsx"
    )

    assert active_sheet == "数据"
    assert frame.to_dict(orient="records") == [{"组别": "对照", "测量值": 1.5}]


def test_read_excel_rejects_unknown_sheet() -> None:
    workbook = openpyxl.Workbook()
    workbook.active.append(["列"])

    with pytest.raises(HTTPException) as exc_info:
        profiler.read_dataframe_with_meta(
            _xlsx_bytes(workbook), ".xlsx", sheet_name="不存在"
        )

    assert exc_info.value.status_code == 400
    assert "不存在" in exc_info.value.detail


def test_read_dataframe_rejects_broken_excel_and_unknown_extension() -> None:
    with pytest.raises(HTTPException, match="Excel"):
        profiler.read_dataframe(b"not-an-xlsx", ".xlsx")

    with pytest.raises(HTTPException, match="仅支持"):
        profiler.read_dataframe(b"a,b\n1,2\n", ".txt")


def test_infer_column_role_recognizes_numeric_datetime_group_and_id() -> None:
    numeric = pd.Series([1.2, 2.3, 3.4, 4.5])
    datetime_text = pd.Series(
        [
            "2026-01-01 08:00",
            "2026-01-01 09:00",
            "2026-01-01 10:00",
            "2026-01-01 11:00",
            "2026-01-01 12:00",
            "2026-01-01 13:00",
            "2026-01-01 14:00",
            "2026-01-01 15:00",
            "2026-01-01 16:00",
            "invalid",
        ]
    )
    group = pd.Series(["A", "A", "B", "B"])
    text = pd.Series(["甲", "乙", "丙", "丁", "戊"])
    sample_id = pd.Series(["s1", "s2", "s3", "s4"])

    assert profiler.infer_column_role("温度", numeric, False, 4) == "numeric"
    assert (
        profiler.infer_column_role("timestamp", datetime_text, False, 10)
        == "datetime"
    )
    assert profiler.infer_column_role("group", group, False, 4) == "group"
    assert profiler.infer_column_role("备注", text, False, 5) == "text"
    assert profiler.infer_column_role("sample_id", sample_id, False, 4) == "replicate_id"


def test_infer_column_role_recognizes_unnamed_and_replicate_sequences() -> None:
    repeated = pd.Series([1, 2, 3, 1, 2, 3, 1, 2, 3], dtype="int64")
    sequential = pd.Series([1, 2, 3, 4], dtype="int64")
    native_datetime = pd.Series(pd.date_range("2026-01-01", periods=3, freq="h"))

    assert profiler.infer_column_role("未命名列_1", repeated, True, 9) == "replicate_id"
    assert profiler.infer_column_role("序号", sequential, True, 12) == "replicate_id"
    assert profiler.infer_column_role("时间", native_datetime, False, 3) == "datetime"


@pytest.mark.xfail(
    strict=True,
    reason="BUG-T1-01: 整数编码的分组列在关键词判断前进入 numeric 分支",
)
def test_infer_column_role_keeps_integer_group_column_as_group() -> None:
    series = pd.Series([1, 1, 2, 2, 3, 3], dtype="int64")

    assert profiler.infer_column_role("分组", series, False, 6) == "group"


@pytest.mark.xfail(
    strict=True,
    reason="BUG-T1-02: 循环整数实验因子被启发式规则误判为 replicate_id",
)
def test_infer_column_role_does_not_drop_repeated_integer_factor() -> None:
    series = pd.Series([1, 2, 3, 1, 2, 3, 1, 2, 3], dtype="int64")

    assert profiler.infer_column_role("dose", series, False, 9) == "numeric"


def test_sanitize_preview_records_produces_json_safe_values() -> None:
    frame = pd.DataFrame(
        {
            "float": [1.23456789, np.nan],
            "integer": [np.int64(3), np.int64(4)],
            "inf": [np.inf, -np.inf],
            "time": [pd.Timestamp("2026-01-02 03:04:05"), pd.NaT],
            "flag": [np.bool_(True), np.bool_(False)],
            "text": ["正常", "文本"],
        }
    )

    records = profiler.sanitize_preview_records(frame)

    assert records[0] == {
        "float": 1.234568,
        "integer": 3,
        "inf": None,
        "time": "2026-01-02 03:04:05",
        "flag": True,
        "text": "正常",
    }
    assert records[1]["float"] is None
    assert records[1]["inf"] is None
    assert records[1]["time"] is None
    assert records[1]["flag"] is False
    assert pd.isna(records[1]["float"])


def test_profile_raw_bytes_builds_profile_and_persists_original(
    make_csv: Callable[[pd.DataFrame, str], bytes],
    isolated_tmp: Path,
) -> None:
    source = pd.DataFrame(
        {
            "组别": ["对照", "对照", "处理", "处理"],
            "温度": [20.0, 20.0, 24.0, np.nan],
            "备注": ["A", "B", "C", "D"],
        }
    )

    response = profiler.profile_raw_bytes(
        make_csv(source), "实验.CSV", sheet_name=None
    )

    assert response.filename == "实验.CSV"
    assert response.encoding == "UTF-8-SIG"
    assert response.rows == 4
    assert response.cols == 3
    assert response.duplicate_rows == 0
    assert response.group_candidates["组别"] == ["对照", "处理"]
    assert response.group_candidates["备注"] == ["A", "B", "C", "D"]
    assert response.columns_info[1].missing_count == 1
    assert response.columns_info[1].missing_rate == 0.25
    assert response.preview[3]["温度"] is None
    assert (isolated_tmp / f"{response.file_id}.csv").exists()
    assert (isolated_tmp / f"{response.file_id}_parsed.csv").exists()
    assert (
        isolated_tmp / f"{response.file_id}.meta"
    ).read_text(encoding="utf-8") == "实验.CSV"


def test_profile_raw_bytes_rejects_bad_inputs() -> None:
    with pytest.raises(HTTPException) as unsupported:
        profiler.profile_raw_bytes(b"a,b\n1,2\n", "data.txt")
    assert unsupported.value.status_code == 400
    assert ".txt" in unsupported.value.detail

    with pytest.raises(HTTPException) as empty:
        profiler.profile_raw_bytes(b"", "data.csv")
    assert empty.value.status_code == 400
    assert empty.value.detail == "文件内容为空。"


def test_load_and_profile_sample_supports_aliases(
    sample_sensor_bytes: bytes,
) -> None:
    response = profiler.load_and_profile_sample(" SENSOR_LOGS ")

    assert response.filename == "sensor_logs_dirty.csv"
    assert response.rows > 0
    assert response.duplicate_rows > 0
    assert response.encoding == "GBK / GB18030"
    assert len(sample_sensor_bytes) > 0


def test_load_and_profile_sample_rejects_unknown_name() -> None:
    with pytest.raises(HTTPException) as exc_info:
        profiler.load_and_profile_sample("missing")

    assert exc_info.value.status_code == 404
    assert "sensor_logs_dirty.csv" in exc_info.value.detail


def test_switch_excel_sheet_rebuilds_profile_without_reusing_stale_cleaned_file(
    isolated_tmp: Path,
) -> None:
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "A"
    first.append(["组别", "值"])
    first.append(["对照", 1])
    second = workbook.create_sheet("B")
    second.append(["温度", "湿度"])
    second.append([20.0, 60.0])
    response = profiler.profile_raw_bytes(
        _xlsx_bytes(workbook), "multi.xlsx", sheet_name="A"
    )
    stale_cleaned = isolated_tmp / f"{response.file_id}_cleaned.csv"
    stale_cleaned.write_text("old", encoding="utf-8")

    switched = profiler.switch_excel_sheet(response.file_id, "B")

    assert switched.active_sheet == "B"
    assert switched.filename == "multi.xlsx"
    assert switched.columns_info[0].name == "温度"
    assert not stale_cleaned.exists()


def test_switch_excel_sheet_rejects_missing_file(isolated_tmp: Path) -> None:
    with pytest.raises(HTTPException) as exc_info:
        profiler.switch_excel_sheet("missing-id", "Sheet1")

    assert exc_info.value.status_code == 404
    assert "missing-id" in exc_info.value.detail
    assert list(isolated_tmp.iterdir()) == []


@pytest.mark.asyncio
async def test_save_and_profile_file_reads_upload(
    make_csv: Callable[[pd.DataFrame, str], bytes],
) -> None:
    upload = UploadFile(
        filename="upload.csv",
        file=io.BytesIO(make_csv(pd.DataFrame({"组别": ["A", "B"], "值": [1, 2]}))),
    )

    response = await profiler.save_and_profile_file(upload)

    assert response.filename == "upload.csv"
    assert response.rows == 2


@pytest.mark.xfail(
    strict=True,
    reason="BUG-T1-03: CSV 前言行与分号分隔符未被探测，脏 CSV 无法稳定解析",
)
def test_read_csv_with_preamble_and_semicolon_delimiter() -> None:
    raw = (
        "项目：温室监测\n"
        "导出时间：2026-01-01\n"
        "区域;温度;湿度\n"
        "A;20.5;61\n"
        "B;21.5;62\n"
    ).encode("utf-8")

    frame, _ = profiler.read_dataframe(raw, ".csv")

    assert frame.shape == (2, 3)
    assert frame.columns.tolist() == ["区域", "温度", "湿度"]


@pytest.mark.xfail(
    strict=True,
    reason="BUG-T1-04: Excel 合并标题被当成列名，真正的表头沉入数据行",
)
def test_excel_merged_title_is_not_treated_as_header() -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.merge_cells("A1:D1")
    sheet["A1"] = "温室实验记录"
    sheet.append(["区域", "温度", "湿度", "光照"])
    sheet.append(["A", 20.5, 61, 1200])
    sheet.append(["B", 21.5, 62, 1300])

    frame, _ = profiler.read_dataframe(_xlsx_bytes(workbook), ".xlsx")

    assert frame.columns.tolist() == ["区域", "温度", "湿度", "光照"]
    assert frame.shape == (2, 4)
