from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

from fastapi import HTTPException
import pytest

from app.services.storage import purge_expired, validate_file_id


OLD_ID = "a" * 32
FRESH_ID = "b" * 32


def _write_file(path: Path, mtime: datetime) -> None:
    path.write_text("test", encoding="utf-8")
    timestamp = mtime.timestamp()
    os.utime(path, (timestamp, timestamp))


def test_validate_file_id_accepts_only_lowercase_hex32() -> None:
    assert validate_file_id(OLD_ID) == OLD_ID

    for invalid in (
        OLD_ID.upper(),
        "abc",
        OLD_ID + "0",
        " " + OLD_ID,
        "../etc/passwd",
    ):
        with pytest.raises(HTTPException) as exc_info:
            validate_file_id(invalid)
        assert exc_info.value.status_code == 400


def test_purge_expired_removes_related_files_as_a_group(
    isolated_tmp: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TMP_TTL_HOURS", "1")
    now = datetime.now(timezone.utc)
    old_time = now - timedelta(hours=2)

    for suffix in (".csv", ".xlsx", ".meta", "_parsed.csv", "_cleaned.csv"):
        _write_file(isolated_tmp / f"{OLD_ID}{suffix}", old_time)
    _write_file(isolated_tmp / f"{FRESH_ID}.csv", now)
    _write_file(isolated_tmp / f"{FRESH_ID}_parsed.csv", now)
    unrelated = isolated_tmp / "keep.txt"
    _write_file(unrelated, old_time)

    removed = purge_expired(now=now)

    assert removed == 5
    assert not any((isolated_tmp / name).exists() for name in (
        f"{OLD_ID}.csv",
        f"{OLD_ID}.xlsx",
        f"{OLD_ID}.meta",
        f"{OLD_ID}_parsed.csv",
        f"{OLD_ID}_cleaned.csv",
    ))
    assert (isolated_tmp / f"{FRESH_ID}.csv").exists()
    assert (isolated_tmp / f"{FRESH_ID}_parsed.csv").exists()
    assert unrelated.exists()


def test_purge_uses_latest_sibling_mtime_to_keep_active_group(
    isolated_tmp: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TMP_TTL_HOURS", "1")
    now = datetime.now(timezone.utc)
    _write_file(isolated_tmp / f"{OLD_ID}.csv", now - timedelta(hours=2))
    _write_file(isolated_tmp / f"{OLD_ID}_parsed.csv", now)

    assert purge_expired(now=now) == 0
    assert (isolated_tmp / f"{OLD_ID}.csv").exists()
    assert (isolated_tmp / f"{OLD_ID}_parsed.csv").exists()
