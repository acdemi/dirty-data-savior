import uuid
from pathlib import Path
from typing import Callable, Iterator

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.core import config
from app.main import app


@pytest.fixture(autouse=True)
def isolated_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """通过集中配置把所有服务的临时目录统一隔离到 pytest 临时目录。"""
    monkeypatch.setenv("TMP_DIR", str(tmp_path))
    monkeypatch.setattr(config, "ENV_PATH", tmp_path / "missing.env")
    tmp_path.mkdir(parents=True, exist_ok=True)
    return tmp_path


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_sensor_bytes() -> bytes:
    sample_path = Path(__file__).resolve().parents[1] / "sample_data" / "sensor_logs_dirty.csv"
    return sample_path.read_bytes()


@pytest.fixture
def sample_experiment_bytes() -> bytes:
    sample_path = (
        Path(__file__).resolve().parents[1]
        / "sample_data"
        / "experiment_groups_dirty.csv"
    )
    return sample_path.read_bytes()


@pytest.fixture
def make_csv() -> Callable[[pd.DataFrame, str], bytes]:
    def _make_csv(df: pd.DataFrame, encoding: str = "utf-8-sig") -> bytes:
        return df.to_csv(index=False).encode(encoding)

    return _make_csv


@pytest.fixture
def register_df(isolated_tmp: Path) -> Callable[[pd.DataFrame], str]:
    """把合成数据写入隔离临时目录，并返回供统计引擎读取的内部 ID。"""

    def _register(df: pd.DataFrame) -> str:
        file_id = "stats_" + uuid.uuid4().hex
        df.to_csv(isolated_tmp / f"{file_id}.csv", index=False, encoding="utf-8-sig")
        return file_id

    return _register
