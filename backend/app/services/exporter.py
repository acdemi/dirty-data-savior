"""使用标准库生成个人科研分析 ZIP 包。"""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.core.config import get_tmp_dir
from app.schemas.data import ExportBundleRequest
from app.services.cleaner import find_raw_file, load_parsed_or_raw_dataframe


def _safe_archive_base(filename: str) -> str:
    """生成不含路径分隔符和 Windows 保留字符的下载文件名。"""
    stem = Path(filename or "dataset").stem
    stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", stem).strip(" ._")
    return (stem[:60] or "dataset") + "_分析包.zip"


def _flatten_summary(value: Any, prefix: str = "") -> List[Tuple[str, str]]:
    """把任意统计摘要展开为两列 CSV，保留数组下标且不丢失结论字段。"""
    rows: List[Tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            rows.extend(_flatten_summary(item, path))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            rows.extend(_flatten_summary(item, f"{prefix}[{index}]"))
    elif value is None:
        rows.append((prefix, ""))
    else:
        rows.append((prefix, str(value)))
    return rows


def _source_csv(file_id: str) -> Tuple[str, bytes]:
    """优先打包清洗结果，其次为预处理表；两者都缺失时从原始表生成预处理表。"""
    safe_id = Path(file_id).name
    tmp_dir = get_tmp_dir()
    cleaned = tmp_dir / f"{safe_id}_cleaned.csv"
    if cleaned.is_file():
        return "cleaned.csv", cleaned.read_bytes()

    parsed = tmp_dir / f"{safe_id}_parsed.csv"
    if not parsed.is_file():
        load_parsed_or_raw_dataframe(file_id)
    if parsed.is_file():
        return "parsed.csv", parsed.read_bytes()

    raw = find_raw_file(file_id)
    return f"raw{raw.suffix.lower()}", raw.read_bytes()


def build_export_bundle(req: ExportBundleRequest) -> Tuple[bytes, str]:
    """返回 ZIP 字节和安全的下载文件名。"""
    source_name, source_bytes = _source_csv(req.file_id)
    report = (req.report_markdown or "").strip()
    if not report:
        report = "# 分析包\n\n尚未生成分析报告。请先在应用内生成 Markdown 报告后重新打包。\n"

    summary = req.stats_summary or {}
    summary_json = json.dumps(summary, ensure_ascii=False, indent=2)
    summary_buffer = io.StringIO(newline="")
    writer = csv.writer(summary_buffer)
    writer.writerow(["path", "value"])
    writer.writerows(_flatten_summary(summary))
    summary_csv = "\ufeff" + summary_buffer.getvalue()

    audit_lines = req.cleaning_logs or ["未记录清洗步骤；当前分析包可能基于未清洗基准数据。"]
    audit_text = "\n".join(str(line) for line in audit_lines) + "\n"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(source_name, source_bytes)
        archive.writestr("diagnostic_report.md", report)
        archive.writestr("stats_summary.json", summary_json)
        archive.writestr("stats_summary.csv", summary_csv)
        archive.writestr("cleaning_audit.txt", audit_text)

    return buffer.getvalue(), _safe_archive_base(req.filename)
