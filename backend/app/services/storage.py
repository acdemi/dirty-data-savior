"""临时文件生命周期管理与 file_id 校验。"""

from datetime import datetime
import re
import time
from pathlib import Path
from typing import Dict, Optional

from fastapi import HTTPException

from app.core.config import get_settings, get_tmp_dir


FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
TMP_FILE_PATTERN = re.compile(
    r"^(?P<file_id>[0-9a-f]{32})"
    r"(?P<suffix>\.(?:csv|xlsx|meta)|_(?:parsed|cleaned)\.csv)$"
)


def validate_file_id(file_id: str) -> str:
    """校验服务端生成的文件 ID；格式不符时返回 400。"""
    if not FILE_ID_PATTERN.fullmatch(file_id):
        raise HTTPException(
            status_code=400,
            detail="file_id 格式无效，必须为 32 位小写十六进制字符串。",
        )
    return file_id


def _related_file_id(path: Path) -> Optional[str]:
    match = TMP_FILE_PATTERN.fullmatch(path.name)
    return match.group("file_id") if match else None


def purge_expired(now: Optional[datetime] = None) -> int:
    """
    按同一 file_id 的最新 mtime 判断整组文件是否过期，并整组删除。

    返回实际删除的文件数。未知文件、目录与符号链接不会被处理。
    """
    tmp_dir = get_tmp_dir()
    cutoff = now.timestamp() if now is not None else time.time()
    ttl_seconds = get_settings().tmp_ttl_hours * 3600

    groups: Dict[str, list[Path]] = {}
    latest_mtime: Dict[str, float] = {}
    for path in tmp_dir.iterdir():
        if path.is_symlink() or not path.is_file():
            continue
        file_id = _related_file_id(path)
        if file_id is None:
            continue
        try:
            mtime = path.stat().st_mtime
        except FileNotFoundError:
            continue
        groups.setdefault(file_id, []).append(path)
        latest_mtime[file_id] = max(latest_mtime.get(file_id, mtime), mtime)

    expired_ids = {
        file_id
        for file_id, mtime in latest_mtime.items()
        if mtime < cutoff - ttl_seconds
    }
    removed = 0
    for file_id in expired_ids:
        for path in groups[file_id]:
            try:
                path.unlink()
                removed += 1
            except FileNotFoundError:
                continue
    return removed
