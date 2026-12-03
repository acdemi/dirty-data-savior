import io
from typing import Any

import openpyxl
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.schemas.data import DataProfileResponse


def _xlsx_bytes(workbook: openpyxl.Workbook) -> bytes:
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _validated(response: Any) -> DataProfileResponse:
    assert response.status_code == 200, response.text
    return DataProfileResponse.model_validate(response.json())


def test_upload_gbk_csv_preserves_chinese_columns(client: TestClient) -> None:
    source = pd.DataFrame({"组别": ["对照", "处理"], "温度": [20.5, 21.5]})
    response = client.post(
        "/api/upload",
        files={"file": ("gbk.csv", source.to_csv(index=False).encode("gbk"), "text/csv")},
    )

    profile = _validated(response)
    assert profile.encoding == "GBK / GB18030"
    assert [item.name for item in profile.columns_info] == ["组别", "温度"]


def test_upload_utf8_sig_csv_drops_bom_from_first_column(client: TestClient) -> None:
    source = pd.DataFrame({"区域": ["A", "B"], "湿度": [60.0, 62.0]})
    response = client.post(
        "/api/upload",
        files={
            "file": (
                "utf8-sig.csv",
                source.to_csv(index=False).encode("utf-8-sig"),
                "text/csv",
            )
        },
    )

    profile = _validated(response)
    assert profile.encoding == "UTF-8-SIG"
    assert profile.columns_info[0].name == "区域"


def test_upload_multi_sheet_xlsx_and_switch_sheet(client: TestClient) -> None:
    workbook = openpyxl.Workbook()
    first = workbook.active
    first.title = "First"
    first.append(["组别", "值"])
    first.append(["对照", 1])
    second = workbook.create_sheet("Second")
    second.append(["区域", "温度", "湿度"])
    second.append(["A", 20.5, 61])
    second.append(["B", 21.5, 62])

    uploaded = _validated(
        client.post(
            "/api/upload",
            files={
                "file": (
                    "multi.xlsx",
                    _xlsx_bytes(workbook),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
    )
    assert uploaded.sheet_names == ["First", "Second"]
    assert uploaded.active_sheet == "First"

    switched = _validated(
        client.post(
            "/api/switch-sheet",
            json={"file_id": uploaded.file_id, "sheet_name": "Second"},
        )
    )
    assert switched.active_sheet == "Second"
    assert switched.rows == 2
    assert [item.name for item in switched.columns_info] == ["区域", "温度", "湿度"]


@pytest.mark.parametrize(
    ("filename", "payload"),
    [
        ("empty.csv", b""),
        ("data.txt", b"a,b\n1,2\n"),
        ("broken.xlsx", b"not an xlsx workbook"),
    ],
)
def test_upload_rejects_invalid_payloads(
    client: TestClient,
    filename: str,
    payload: bytes,
) -> None:
    response = client.post(
        "/api/upload",
        files={"file": (filename, payload, "application/octet-stream")},
    )

    assert response.status_code == 400
    assert response.json()["detail"]
