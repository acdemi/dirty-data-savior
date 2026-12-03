from pathlib import Path

import pytest

from app.core.config import BACKEND_DIR, DEFAULT_CORS_ORIGINS, get_settings


CONFIG_ENV_NAMES = (
    "CORS_ORIGINS",
    "MAX_UPLOAD_MB",
    "TMP_TTL_HOURS",
    "TMP_CLEAN_INTERVAL_MIN",
    "TMP_DIR",
    "LLM_API_KEY",
    "LLM_BASE_URL",
    "LLM_MODEL",
)


def _clear_config_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in CONFIG_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


def test_default_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_config_env(monkeypatch)

    settings = get_settings()

    assert settings.cors_origins == DEFAULT_CORS_ORIGINS
    assert settings.max_upload_mb == 50
    assert settings.max_upload_bytes == 50 * 1024 * 1024
    assert settings.tmp_ttl_hours == 24
    assert settings.tmp_clean_interval_min == 60
    assert settings.tmp_dir == BACKEND_DIR / "tmp"
    assert settings.llm_base_url == "https://api.deepseek.com/v1"
    assert settings.llm_model == "deepseek-chat"


def test_settings_read_environment_and_relative_tmp_dir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_config_env(monkeypatch)
    monkeypatch.setenv("CORS_ORIGINS", "http://a.test, http://b.test")
    monkeypatch.setenv("MAX_UPLOAD_MB", "2.5")
    monkeypatch.setenv("TMP_TTL_HOURS", "0")
    monkeypatch.setenv("TMP_CLEAN_INTERVAL_MIN", "0")
    monkeypatch.setenv("TMP_DIR", "var/tmp")

    settings = get_settings()

    assert settings.cors_origins == ("http://a.test", "http://b.test")
    assert settings.max_upload_mb == 2.5
    assert settings.max_upload_bytes == int(2.5 * 1024 * 1024)
    assert settings.tmp_ttl_hours == 0
    assert settings.tmp_clean_interval_min == 0
    assert settings.tmp_dir == (BACKEND_DIR / "var/tmp").resolve()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_UPLOAD_MB", "0"),
        ("TMP_TTL_HOURS", "-1"),
        ("TMP_CLEAN_INTERVAL_MIN", "not-a-number"),
        ("MAX_UPLOAD_MB", "inf"),
    ],
)
def test_invalid_numeric_settings_raise_clear_error(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    value: str,
) -> None:
    _clear_config_env(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=name):
        get_settings()
