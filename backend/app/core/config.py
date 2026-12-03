"""集中读取运行时环境变量。"""

from dataclasses import dataclass
import math
import os
from pathlib import Path
from typing import Tuple

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BACKEND_DIR / ".env"
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://localhost:8080",
)


def _env_number(name: str, default: float, *, allow_zero: bool) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"环境变量 {name} 必须是数字，当前值为 {raw!r}") from exc
    if not math.isfinite(value):
        raise RuntimeError(f"环境变量 {name} 必须是有限数字，当前值为 {raw!r}")
    if value < 0 or (value == 0 and not allow_zero):
        relation = "大于等于 0" if allow_zero else "大于 0"
        raise RuntimeError(f"环境变量 {name} 必须{relation}，当前值为 {raw!r}")
    return value


def _parse_cors_origins(raw: str | None) -> Tuple[str, ...]:
    if raw is None:
        return DEFAULT_CORS_ORIGINS
    origins = tuple(item.strip() for item in raw.split(",") if item.strip())
    return origins or DEFAULT_CORS_ORIGINS


def _parse_tmp_dir(raw: str | None) -> Path:
    if raw is None or not raw.strip():
        return BACKEND_DIR / "tmp"
    path = Path(raw.strip()).expanduser()
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


@dataclass(frozen=True)
class Settings:
    cors_origins: Tuple[str, ...]
    max_upload_mb: float
    tmp_ttl_hours: float
    tmp_clean_interval_min: float
    tmp_dir: Path
    llm_api_key: str
    llm_base_url: str
    llm_model: str

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)


def get_settings() -> Settings:
    """每次调用时读取环境，便于测试和容器运行期配置。"""
    load_dotenv(dotenv_path=ENV_PATH, override=False)
    return Settings(
        cors_origins=_parse_cors_origins(os.getenv("CORS_ORIGINS")),
        max_upload_mb=_env_number("MAX_UPLOAD_MB", 50, allow_zero=False),
        tmp_ttl_hours=_env_number("TMP_TTL_HOURS", 24, allow_zero=True),
        tmp_clean_interval_min=_env_number(
            "TMP_CLEAN_INTERVAL_MIN", 60, allow_zero=True
        ),
        tmp_dir=_parse_tmp_dir(os.getenv("TMP_DIR")),
        llm_api_key=(os.getenv("LLM_API_KEY") or "").strip(),
        llm_base_url=(os.getenv("LLM_BASE_URL") or "https://api.deepseek.com/v1").strip(),
        llm_model=(os.getenv("LLM_MODEL") or "deepseek-chat").strip(),
    )


def get_tmp_dir() -> Path:
    """返回并确保临时文件目录存在。"""
    tmp_dir = get_settings().tmp_dir
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir
