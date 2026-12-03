import io
import re
import uuid
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import chardet
import numpy as np
import openpyxl
import pandas as pd
from fastapi import HTTPException, UploadFile

from app.core.config import get_settings, get_tmp_dir
from app.schemas.data import ColumnInfo, DataProfileResponse, SuggestedRoleType

# 项目后端根目录
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# 内置示例脏数据目录：backend/sample_data/
SAMPLE_DIR = BASE_DIR / "sample_data"

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}

SAMPLE_FILES_MAP = {
    "sensor_logs": "sensor_logs_dirty.csv",
    "sensor_logs_dirty": "sensor_logs_dirty.csv",
    "sensor_logs_dirty.csv": "sensor_logs_dirty.csv",
    "experiment_groups": "experiment_groups_dirty.csv",
    "experiment_groups_dirty": "experiment_groups_dirty.csv",
    "experiment_groups_dirty.csv": "experiment_groups_dirty.csv",
}

GROUP_HEADER_PATTERN = re.compile(
    r"(分组|组别|处理|处理组|组名|类别|group|groups|treatment|treatments|category|condition|strain)",
    re.IGNORECASE,
)
REPLICATE_HEADER_PATTERN = re.compile(
    r"(重复|生物学重复|技术重复|编号|序号|样本号|replicate|rep|id|index|idx|rowid|sample_id)",
    re.IGNORECASE,
)


def detect_csv_encoding(raw_bytes: bytes) -> str:
    """
    自动检测 CSV 字节流编码，兼容 UTF-8-BOM、UTF-8、GBK/GB18030 等常见中文编码。
    """
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    sample = raw_bytes[:65536]
    detected = chardet.detect(sample)
    encoding = (detected.get("encoding") or "utf-8").lower()

    if encoding in ("gb2312", "gbk", "gb18030"):
        return "gb18030"
    if "utf-8" in encoding or encoding == "ascii":
        return "utf-8"
    return encoding


def _read_csv_with_recovery(raw_bytes: bytes, encoding: str) -> pd.DataFrame:
    """
    恢复带前言/多行标题的 CSV：依次尝试常见分隔符和最多 20 行前言。

    使用列数、有效表头数量和数据行数进行评分，避免把只有一列的前言误认为表头；
    同分时保留 skiprows 更小的候选，等价于优先采用标准首行表头。
    """
    text = raw_bytes.decode(encoding)
    line_count = len(text.splitlines())
    max_skip = min(20, max(line_count - 1, 0))
    best_df: Optional[pd.DataFrame] = None
    best_score: Optional[Tuple[int, int, int, int]] = None
    last_error: Optional[Exception] = None
    delimiters: List[str] = [",", ";", "\t", "|"]

    for skiprows in range(max_skip + 1):
        for delimiter in delimiters:
            try:
                candidate = pd.read_csv(
                    io.StringIO(text),
                    sep=delimiter,
                    skiprows=skiprows,
                )
            except Exception as exc:
                last_error = exc
                continue

            if candidate.shape[1] == 0:
                continue
            headers = [str(col).strip() for col in candidate.columns]
            named_headers = sum(
                1
                for header in headers
                if header
                and header.lower() not in {"nan", "none"}
                and not re.match(r"^unnamed:\s*\d+", header, flags=re.IGNORECASE)
            )
            score = (
                int(candidate.shape[1]),
                named_headers,
                int(candidate.shape[0]),
                -skiprows,
            )
            if best_score is None or score > best_score:
                best_df = candidate
                best_score = score

    if best_df is None:
        raise ValueError(str(last_error or "CSV 无有效表格结构"))
    return best_df


def _is_empty_cell(val: object) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and np.isnan(val):
        return True
    if isinstance(val, str) and val.strip() == "":
        return True
    return False


def _clean_dataframe_structure(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, List[bool]]:
    """
    对读取后的 DataFrame 执行结构规范化：
    1. 对所有字符串单元格先执行首尾去隐形空格 (strip)，将空字符串替换为 NaN；
    2. 剔除全空行（分隔行）和全空列（分隔列），重置索引；
    3. 对没有表头的列（None / 空串 / Unnamed: x）自动按顺序命名为 未命名列_1、未命名列_2...
    4. 尝试将可转为数值的 object 列转换为数值类型；
    返回 (cleaned_df, was_unnamed_flags)
    """
    if df.empty:
        return df, []

    # 对所有文本单元格去除首尾隐形空白，防止 "LP+T2 " 与 "LP+T2" 被拆成两个组
    for col_idx in range(df.shape[1]):
        s = df.iloc[:, col_idx]
        if pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s):
            df.iloc[:, col_idx] = s.apply(
                lambda x: x.strip() if isinstance(x, str) else x
            )

    df = df.replace(r"^\s*$", np.nan, regex=True)

    # 1. 剔除整行全为空的分隔行 & 整列全为空的分隔列
    df = df.dropna(how="all", axis=0).reset_index(drop=True)
    df = df.dropna(how="all", axis=1)

    if df.empty or df.shape[1] == 0:
        return df, []

    # 2. 无表头列智能命名（未命名列_1, 未命名列_2...）
    new_cols: List[str] = []
    was_unnamed_flags: List[bool] = []
    unnamed_counter = 1
    seen_names: Dict[str, int] = {}

    for raw_col in df.columns:
        col_str = "" if raw_col is None else str(raw_col).strip()
        is_unnamed = (
            col_str == ""
            or col_str.lower() == "none"
            or col_str.lower() == "nan"
            or bool(re.match(r"^unnamed:\s*\d+", col_str, flags=re.IGNORECASE))
            or bool(re.match(r"^未命名列_\d+$", col_str))
        )
        if is_unnamed:
            if re.match(r"^未命名列_\d+$", col_str):
                candidate = col_str
            else:
                candidate = f"未命名列_{unnamed_counter}"
                unnamed_counter += 1
            was_unnamed_flags.append(True)
        else:
            candidate = col_str
            was_unnamed_flags.append(False)

        if candidate in seen_names:
            seen_names[candidate] += 1
            candidate = f"{candidate}_{seen_names[candidate]}"
        else:
            seen_names[candidate] = 1
        new_cols.append(candidate)

    df.columns = new_cols

    # 3. 对 object 列尝试自动推断数值类型
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_object_dtype(s):
            valid = s.dropna()
            if len(valid) > 0:
                converted = pd.to_numeric(valid, errors="coerce")
                if converted.notna().mean() >= 0.95:
                    df[col] = pd.to_numeric(s, errors="coerce")

    return df, was_unnamed_flags


def _read_excel_with_openpyxl(
    raw_bytes: bytes, sheet_name: Optional[str] = None
) -> Tuple[pd.DataFrame, List[bool], List[str], str]:
    """
    使用 openpyxl 预处理 .xlsx 文件（支持多 Sheet 选择）：
    1. 获取全部 sheet_names；若未指定 sheet_name，默认定位第一个非空 Sheet；
    2. 遍历 ws.merged_cells.ranges，获取左上角主单元格的值，取消合并并填充到整个合并区域；
    3. 识别第 1 行有效表头行，将其余数据行构造为 DataFrame；
    4. 剔除全空分隔行与全空分隔列，并对无表头列命名为 未命名列_1, 未命名列_2...
    返回 (df, was_unnamed_flags, sheet_names, active_sheet)
    """
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), data_only=True)
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Excel (.xlsx) 文件解析失败: {str(e)}",
        )

    sheet_names = list(wb.sheetnames)
    if not sheet_names:
        raise HTTPException(status_code=400, detail="Excel 文件中没有任何工作表 (Sheet)。")

    target_sheet: Optional[str] = None
    if sheet_name and sheet_name.strip():
        req_sheet = sheet_name.strip()
        if req_sheet not in sheet_names:
            raise HTTPException(
                status_code=400,
                detail=f"指定的 Sheet '{req_sheet}' 不存在。可选 Sheet: {sheet_names}",
            )
        target_sheet = req_sheet
    else:
        # 默认定位第一个包含非空单元格的 Sheet
        for s_name in sheet_names:
            ws_cand = wb[s_name]
            has_content = False
            for row in ws_cand.iter_rows(max_row=min(50, ws_cand.max_row or 1), values_only=True):
                if any(not _is_empty_cell(v) for v in row):
                    has_content = True
                    break
            if has_content:
                target_sheet = s_name
                break
        if target_sheet is None:
            target_sheet = sheet_names[0]

    ws = wb[target_sheet]

    # 1. 展开所有合并单元格并填充左上角主单元格的值
    merged_ranges = list(ws.merged_cells.ranges)
    for m_range in merged_ranges:
        min_col, min_row, max_col, max_row = m_range.bounds
        top_left_val = ws.cell(row=min_row, column=min_col).value
        ws.unmerge_cells(str(m_range))
        for r in range(min_row, max_row + 1):
            for c in range(min_col, max_col + 1):
                ws.cell(row=r, column=c, value=top_left_val)

    # 2. 提取所有非全空行
    all_rows: List[List[object]] = []
    for row in ws.iter_rows(values_only=True):
        row_list = [None if _is_empty_cell(v) else v for v in row]
        if any(v is not None for v in row_list):
            all_rows.append(row_list)

    if not all_rows:
        return pd.DataFrame(), [], sheet_names, target_sheet

    # 合并标题展开后会在同一行重复相同的标题文本。选择前 20 行中首个
    # “至少两个非空且互不重复单元格”的行作为真实表头，避免把标题当列名。
    header_index = 0
    for index, row in enumerate(all_rows[:20]):
        values = [
            str(value).strip()
            for value in row
            if not _is_empty_cell(value)
        ]
        if len(values) >= 2 and len(set(values)) == len(values):
            header_index = index
            break
    else:
        if len(all_rows) > 1:
            for index, row in enumerate(all_rows[:20]):
                if any(not _is_empty_cell(value) for value in row):
                    header_index = index
                    break

    header_row = all_rows[header_index]
    data_rows = all_rows[header_index + 1 :]

    df = pd.DataFrame(data_rows, columns=header_row)
    cleaned_df, was_unnamed = _clean_dataframe_structure(df)
    return cleaned_df, was_unnamed, sheet_names, target_sheet


def read_dataframe(raw_bytes: bytes, ext: str) -> Tuple[pd.DataFrame, str]:
    """
    根据扩展名读取 DataFrame，返回 (df, encoding_label)
    """
    df, encoding_label, _, _, _ = read_dataframe_with_meta(raw_bytes, ext)
    return df, encoding_label


def read_dataframe_with_meta(
    raw_bytes: bytes, ext: str, sheet_name: Optional[str] = None
) -> Tuple[pd.DataFrame, str, List[bool], List[str], Optional[str]]:
    """
    读取 DataFrame 并返回 (df, encoding_label, was_unnamed_flags, sheet_names, active_sheet)
    """
    if ext == ".csv":
        detected_enc = detect_csv_encoding(raw_bytes)
        candidates = [detected_enc, "utf-8-sig", "gb18030", "utf-8", "latin1"]
        seen = set()
        ordered_candidates = [x for x in candidates if not (x in seen or seen.add(x))]

        last_err = None
        for enc in ordered_candidates:
            try:
                df = _read_csv_with_recovery(raw_bytes, enc)
                df, was_unnamed = _clean_dataframe_structure(df)
                display_enc = "GBK / GB18030" if enc == "gb18030" else enc.upper()
                return df, display_enc, was_unnamed, [], None
            except Exception as e:
                last_err = e
                continue
        raise HTTPException(
            status_code=400,
            detail=f"CSV 文件解析失败，无法识别编码或格式损坏: {str(last_err)}",
        )

    elif ext == ".xlsx":
        df, was_unnamed, sheet_names, active_sheet = _read_excel_with_openpyxl(
            raw_bytes, sheet_name=sheet_name
        )
        return df, "XLSX (OpenPyXL 合并展开)", was_unnamed, sheet_names, active_sheet

    raise HTTPException(status_code=400, detail="仅支持 .csv 或 .xlsx 格式文件")


def infer_column_role(
    col_name: str, series: pd.Series, is_unnamed: bool, total_rows: int
) -> SuggestedRoleType:
    """
    智能推断列的推荐角色 suggested_role（关键词 + 数据特征双重匹配）：
    1. 表头包含 分组/组别/处理/group/treatment（不区分大小写）且为文本/分类列 -> 优先设为 group
    2. 未命名列或表头包含 重复/编号/rep/id，且数值呈 1~N 循环 -> replicate_id
    3. 原生时间列或文本时间解析成功率 > 80% -> datetime
    4. 文本/分类列且存在重复值 -> group
    5. 普通连续/离散数值列 -> numeric
    """
    valid = series.dropna()
    if len(valid) == 0:
        return "text"

    col_clean = str(col_name).strip()
    is_group_keyword = bool(GROUP_HEADER_PATTERN.search(col_clean))
    is_rep_keyword = bool(REPLICATE_HEADER_PATTERN.search(col_clean))

    # 1. 原生时间类型
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    # 2. 明确的分组关键词优先于数值类型，兼容 1/2/3 这类整数编码分组
    if is_group_keyword and not is_rep_keyword:
        return "group"

    # 3. 数值类型（排除布尔列）
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        is_int_like = pd.api.types.is_integer_dtype(valid) or bool(
            np.all(np.equal(np.mod(valid.to_numpy(dtype=float), 1), 0))
        )
        if is_int_like and len(valid) >= 4:
            int_vals = valid.astype(int)
            nunique = int(int_vals.nunique())
            min_v, max_v = int(int_vals.min()), int(int_vals.max())

            # 关键词命中 "重复 / 编号 / rep / id" 的整数列 -> replicate_id
            if is_rep_keyword and not is_group_keyword:
                return "replicate_id"

            # 特征匹配 A：规律性小整数重复编号（如 1~12 循环）
            if (
                min_v == 1
                and 2 <= max_v <= 60
                and nunique == max_v
                and len(int_vals) >= nunique * 2
            ):
                if is_unnamed or is_rep_keyword:
                    return "replicate_id"

            # 特征匹配 B：严格从 1 或 0 递增的全局序号列
            diffs = int_vals.diff().dropna()
            if len(diffs) > 0 and bool(np.all(diffs == 1)) and int_vals.iloc[0] in (0, 1):
                if is_unnamed or is_rep_keyword or total_rows >= 10:
                    return "replicate_id"

        return "numeric"

    # 4. 文本 / 类别列：若表头明确包含 分组/组别/处理/group/treatment -> 优先设为 group
    if is_group_keyword:
        return "group"

    # 若表头明确包含 重复/编号/rep/id 且每个值几乎唯一 -> replicate_id
    sample_str = valid.astype(str).str.strip()
    nunique = int(sample_str.nunique())
    if is_rep_keyword and nunique >= len(sample_str) * 0.9:
        return "replicate_id"

    # 5. 检测是否为时间列
    mostly_pure_digits = sample_str.str.match(r"^\d+(\.\d+)?$").mean() > 0.5
    if not mostly_pure_digits:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(series, errors="coerce", format="mixed")
        if int(parsed.notna().sum()) / len(valid) > 0.8:
            return "datetime"

    # 6. 文本/分类列存在重复值（如 40 个处理组） -> group
    if nunique >= 2 and nunique < len(sample_str):
        return "group"

    if nunique == 1 and len(sample_str) > 1:
        return "group"

    return "text"


def sanitize_preview_records(df_head: pd.DataFrame) -> list[dict]:
    """
    将前 N 行 DataFrame 安全转换为 JSON 可序列化的字典列表：
    把 NaN / Inf / NaT 统一替换为 None (JSON null)，浮点数保留合理精度消除二进制浮点尾差。
    """
    cleaned = df_head.replace([np.inf, -np.inf], np.nan)
    records = []
    for _, row in cleaned.iterrows():
        item = {}
        for col in cleaned.columns:
            val = row[col]
            if pd.isna(val):
                item[str(col)] = None
            elif isinstance(val, (pd.Timestamp, np.datetime64)):
                item[str(col)] = str(val)
            elif isinstance(val, (np.integer, int)) and not isinstance(val, bool):
                item[str(col)] = int(val)
            elif isinstance(val, (np.floating, float)):
                f_val = round(float(val), 6)
                item[str(col)] = (
                    int(f_val)
                    if f_val.is_integer() and pd.api.types.is_integer_dtype(cleaned[col])
                    else f_val
                )
            elif isinstance(val, (np.bool_, bool)):
                item[str(col)] = bool(val)
            else:
                item[str(col)] = val
        records.append(item)
    return records


def _build_profile_from_bytes(
    raw_bytes: bytes,
    filename: str,
    file_id: str,
    sheet_name: Optional[str] = None,
) -> DataProfileResponse:
    """
    从原始文件字节流解析指定 Sheet（或 CSV），更新 tmp/{file_id}_parsed.csv 并生成体检响应。
    """
    ext = Path(filename).suffix.lower()
    df, encoding_label, was_unnamed_flags, sheet_names, active_sheet = (
        read_dataframe_with_meta(raw_bytes, ext, sheet_name=sheet_name)
    )

    for col in df.columns:
        if pd.api.types.is_float_dtype(df[col]):
            df[col] = df[col].round(6)

    # 覆盖写入 tmp/{file_id}_parsed.csv 作为后续清洗和分析的干净基准
    tmp_dir = get_tmp_dir()
    parsed_path = tmp_dir / f"{file_id}_parsed.csv"
    df.to_csv(parsed_path, index=False, encoding="utf-8-sig")

    # 如果切换了 Sheet，移除旧的 _cleaned.csv 避免分析阶段读到旧 Sheet 的清洗结果
    old_cleaned = tmp_dir / f"{file_id}_cleaned.csv"
    if old_cleaned.exists():
        old_cleaned.unlink(missing_ok=True)

    total_rows = int(df.shape[0])
    total_cols = int(df.shape[1])
    duplicate_rows = int(df.duplicated().sum()) if total_rows > 0 else 0

    columns_info: List[ColumnInfo] = []
    group_candidates: Dict[str, List[str]] = {}

    for idx, col in enumerate(df.columns):
        col_str = str(col)
        series = df[col]
        is_unnamed = was_unnamed_flags[idx] if idx < len(was_unnamed_flags) else False
        missing_cnt = int(series.isna().sum())
        missing_rate = round(missing_cnt / total_rows, 4) if total_rows > 0 else 0.0

        role = infer_column_role(col_str, series, is_unnamed, total_rows)

        columns_info.append(
            ColumnInfo(
                name=col_str,
                dtype=str(series.dtype),
                missing_count=missing_cnt,
                missing_rate=missing_rate,
                suggested_role=role,
            )
        )

        # 提取所有潜在分组列（以及文本列中唯一值合理的列）的完整保序去重列表
        if role == "group" or (
            role == "text" and 1 <= int(series.dropna().nunique()) <= 200
        ):
            valid_vals = series.dropna().astype(str).str.strip()
            valid_vals = valid_vals[valid_vals != ""]
            ordered_unique_groups = list(dict.fromkeys(valid_vals.tolist()))
            if ordered_unique_groups:
                group_candidates[col_str] = ordered_unique_groups

    preview_records = sanitize_preview_records(df.head(10))

    return DataProfileResponse(
        file_id=file_id,
        filename=filename,
        encoding=encoding_label,
        sheet_names=sheet_names,
        active_sheet=active_sheet,
        rows=total_rows,
        cols=total_cols,
        duplicate_rows=duplicate_rows,
        columns_info=columns_info,
        group_candidates=group_candidates,
        preview=preview_records,
    )


def profile_raw_bytes(
    raw_bytes: bytes, filename: str, sheet_name: Optional[str] = None
) -> DataProfileResponse:
    """
    核心数据暂存与全身体检逻辑。
    """
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式 '{ext}'，请上传 .csv 或 .xlsx 文件。",
        )

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="文件内容为空。")
    if len(raw_bytes) > get_settings().max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"文件大小超过上传上限 {get_settings().max_upload_mb:g} MB。",
        )

    file_id = uuid.uuid4().hex
    tmp_dir = get_tmp_dir()
    saved_path = tmp_dir / f"{file_id}{ext}"
    saved_path.write_bytes(raw_bytes)

    # 保存原始文件名元数据以便 switch-sheet 时恢复文件名
    meta_path = tmp_dir / f"{file_id}.meta"
    meta_path.write_text(filename, encoding="utf-8")

    return _build_profile_from_bytes(
        raw_bytes, filename, file_id=file_id, sheet_name=sheet_name
    )


async def save_and_profile_file(
    upload_file: UploadFile, sheet_name: Optional[str] = None
) -> DataProfileResponse:
    """
    保存上传的文件到 tmp/ 目录并执行全量数据体检。
    """
    filename = upload_file.filename or "unnamed.csv"
    max_bytes = get_settings().max_upload_bytes
    buffer = bytearray()
    total = 0
    while chunk := await upload_file.read(1024 * 1024):
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=(
                    "文件大小超过上传上限 "
                    f"{get_settings().max_upload_mb:g} MB。"
                ),
            )
        buffer.extend(chunk)
    raw_bytes = bytes(buffer)
    return profile_raw_bytes(raw_bytes, filename, sheet_name=sheet_name)


def switch_excel_sheet(file_id: str, sheet_name: str) -> DataProfileResponse:
    """
    切换已上传 Excel 文件的工作表 (Sheet)，重新解析并覆盖 tmp/{file_id}_parsed.csv。
    """
    safe_id = Path(file_id).name
    tmp_dir = get_tmp_dir()
    xlsx_path = tmp_dir / f"{safe_id}.xlsx"
    if not xlsx_path.exists() or not xlsx_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"未找到 file_id 为 '{file_id}' 的 Excel 原始文件，无法切换 Sheet。",
        )

    meta_path = tmp_dir / f"{safe_id}.meta"
    filename = (
        meta_path.read_text(encoding="utf-8").strip()
        if meta_path.exists()
        else f"{safe_id}.xlsx"
    )
    raw_bytes = xlsx_path.read_bytes()
    return _build_profile_from_bytes(
        raw_bytes, filename, file_id=safe_id, sheet_name=sheet_name
    )


def load_and_profile_sample(sample_name: str) -> DataProfileResponse:
    """
    加载 backend/sample_data/ 下的内置示例脏数据到 tmp/ 并返回体检报告。
    """
    key = sample_name.strip().lower()
    target_filename = SAMPLE_FILES_MAP.get(key)
    if not target_filename:
        raise HTTPException(
            status_code=404,
            detail=f"未找到名为 '{sample_name}' 的内置示例数据。支持: sensor_logs_dirty.csv, experiment_groups_dirty.csv",
        )

    sample_path = SAMPLE_DIR / target_filename
    if not sample_path.exists() or not sample_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"内置示例文件 '{target_filename}' 不存在，请检查 backend/sample_data/ 目录。",
        )

    raw_bytes = sample_path.read_bytes()
    return profile_raw_bytes(raw_bytes, target_filename)
