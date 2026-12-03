from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.main import create_app


EXPIRED_ID = "c" * 32


def _preflight(client: TestClient, origin: str) -> Any:
    return client.options(
        "/api/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )


def test_upload_over_limit_returns_413(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    response = client.post(
        "/api/upload",
        files={"file": ("too-large.csv", b"a" * (1024 * 1024 + 1), "text/csv")},
    )

    assert response.status_code == 413
    assert "上传上限" in response.json()["detail"]


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/api/download/abc", None),
        ("get", "/api/analyze/abc", None),
        ("post", "/api/switch-sheet", {"file_id": "abc", "sheet_name": "Sheet1"}),
        ("post", "/api/clean", {"file_id": "abc"}),
        (
            "post",
            "/api/analyze/custom",
            {"file_id": "abc", "group_col": "组别", "selected_metrics": ["值"]},
        ),
        (
            "post",
            "/api/stats/regression",
            {"file_id": "abc", "target_y": "y", "feature_xs": ["x"]},
        ),
        (
            "post",
            "/api/stats/difference",
            {"file_id": "abc", "group_col": "组别", "metric": "值"},
        ),
        (
            "post",
            "/api/stats/correlation",
            {"file_id": "abc", "metrics": ["x", "y"]},
        ),
        (
            "post",
            "/api/stats/pca",
            {"file_id": "abc", "metrics": ["x", "y"]},
        ),
    ],
)
def test_all_file_id_entry_points_reject_invalid_ids(
    client: TestClient,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
) -> None:
    if method == "get":
        response = client.get(path)
    else:
        response = client.post(path, json=payload)

    assert response.status_code == 400
    assert "file_id" in response.json()["detail"]


def test_valid_missing_file_id_preserves_404(client: TestClient) -> None:
    missing_id = "0" * 32

    assert client.get(f"/api/analyze/{missing_id}").status_code == 404
    assert client.get(f"/api/download/{missing_id}").status_code == 404


def test_default_cors_allows_local_frontend(client: TestClient) -> None:
    assert _preflight(client, "http://localhost:5173").status_code == 200
    assert _preflight(client, "http://localhost:8080").status_code == 200
    assert _preflight(client, "http://evil.test").status_code == 400


def test_cors_origins_are_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test")

    with TestClient(create_app()) as client:
        assert _preflight(client, "http://a.test").status_code == 200
        assert _preflight(client, "http://localhost:5173").status_code == 400


def test_startup_purges_expired_tmp_files(
    isolated_tmp: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TMP_TTL_HOURS", "0")
    old_time = datetime.now(timezone.utc) - timedelta(hours=1)
    for suffix in (".csv", ".meta", "_parsed.csv", "_cleaned.csv"):
        path = isolated_tmp / f"{EXPIRED_ID}{suffix}"
        path.write_text("expired", encoding="utf-8")
        timestamp = old_time.timestamp()
        os.utime(path, (timestamp, timestamp))

    with TestClient(create_app()):
        pass

    assert not any(path.exists() for path in isolated_tmp.glob(f"{EXPIRED_ID}*"))
