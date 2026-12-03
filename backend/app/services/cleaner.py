from pathlib import Path
import re
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd
from fastapi import HTTPException

from app.core.config import get_tmp_dir
from app.schemas.data import CleanRequest, CleanResponse
from app.services.profiler import (
    ALLOWED_EXTENSIONS,
    read_dataframe,
    sanitize_preview_records,
)

# 常见科研实验缺失占位符集合（全部不区分大小写）
MISSING_PLACEHOLDERS = {
    "nd",
    "n.d.",
    "n/d",
    "-",
    "--",
    "---",
    "/",
    "//",
    "n/a",
    "na",
    "nan",
    "null",
    "none",
    "nil",
    "缺测",
    "缺失",
    "未检出",
    "未测",
    "无",
    "空",
}

# 提取混入单位或千分位逗号的数值正则（例如 "46.3cm", "1,200.5 g", "-12.4%"）
NUMERIC_WITH_UNIT_PATTERN = re.compile(
    r"^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[a-zA-Z%℃°μℓ/]+)?$"
)
NUMBER_EXTRACT_PATTERN = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")


def find_raw_file(file_id: str) -> Path:
    """
    根据 file_id 查找原始暂存文件（严格区分原始文件与 _parsed.csv / _cleaned.csv）
    """
    safe_id = Path(file_id).name
    tmp_dir = get_tmp_dir()
    for ext in ALLOWED_EXTENSIONS:
        candidate = tmp_dir / f"{safe_id}{ext}"
        if candidate.exists() and candidate.is_file():
            return candidate
    raise HTTPException(
        status_code=404,
        detail=f"未找到 file_id 为 '{file_id}' 的原始数据文件，请重新上传。",
    )


def load_parsed_or_raw_dataframe(file_id: str) -> pd.DataFrame:
    """
    优先读取预处理后的基准表 tmp/{file_id}_parsed.csv（已展开合并单元格、剔除全空行/列、规范化表头）；
    若不存在则回退读取原始文件并生成 _parsed.csv。
    严禁覆盖原始文件和 _parsed.csv，确保用户可以无限次重新调整策略清洗。
    """
    safe_id = Path(file_id).name
    parsed_path = get_tmp_dir() / f"{safe_id}_parsed.csv"
    if parsed_path.exists() and parsed_path.is_file():
        df = pd.read_csv(parsed_path, encoding="utf-8-sig")
        return df

    raw_path = find_raw_file(file_id)
    ext = raw_path.suffix.lower()
    raw_bytes = raw_path.read_bytes()
    df, _ = read_dataframe(raw_bytes, ext)
    df.to_csv(parsed_path, index=False, encoding="utf-8-sig")
    return df


def get_cleaned_file_path(file_id: str) -> Path:
    """
    获取清洗后导出的 CSV 文件路径
    """
    safe_id = Path(file_id).name
    path = get_tmp_dir() / f"{safe_id}_cleaned.csv"
    if not path.exists() or not path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"未找到 file_id 为 '{file_id}' 的清洗结果文件，请先执行清洗。",
        )
    return path


def compute_dataset_stats(df: pd.DataFrame) -> Dict[str, int]:
    """
    计算数据集核心统计指标：rows, cols, total_missing, duplicate_rows
    """
    rows = int(df.shape[0])
    cols = int(df.shape[1])
    total_missing = int(df.isna().sum().sum()) if rows > 0 and cols > 0 else 0
    duplicate_rows = int(df.duplicated().sum()) if rows > 0 else 0
    return {
        "rows": rows,
        "cols": cols,
        "total_missing": total_missing,
        "duplicate_rows": duplicate_rows,
    }


def _format_num(val: float) -> str:
    if pd.isna(val):
        return "NaN"
    rounded = round(float(val), 4)
    if rounded.is_integer():
        return str(int(rounded))
    return str(rounded)


def _preprocess_dirty_cells(
    df: pd.DataFrame,
    group_col: Optional[str],
    ignored_set: Set[str],
    logs: List[str],
) -> pd.DataFrame:
    """
    单元格脏值清理与隐形空格处理：
    1. 对所有文本/分组列默认执行首尾去空格 (strip)，防止 "LP+T2 " 和 "LP+T2" 被拆成两个组；
    2. 将常见科研缺失占位符（ND、-、/、N/A、缺测、null）统一转为 NaN；
    3. 对混入单位或千分位逗号的数值列文本（如 46.3cm、1,200）自动用正则提取纯数字，并在 logs 中记录转换数量。
    """
    if df.empty:
        return df

    total_trimmed = 0
    total_placeholder_to_nan = 0
    unit_extracted_details: List[str] = []

    for col in df.columns:
        col_str = str(col)
        s = df[col]

        if not (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)):
            continue

        # 1. 首尾去空格 & 统计被清理的隐形空格单元格数
        non_null_mask = s.notna()
        for idx in s[non_null_mask].index:
            val = s.at[idx]
            if isinstance(val, str):
                stripped = val.strip()
                if stripped != val:
                    total_trimmed += 1
                if stripped == "" or stripped.lower() in MISSING_PLACEHOLDERS:
                    if stripped != "":
                        total_placeholder_to_nan += 1
                    df.at[idx, col] = np.nan
                else:
                    df.at[idx, col] = stripped

        # 若该列是分组列或被忽略列，只做去空格和空占位符清理，不做强行数值提取
        if col_str == str(group_col) or col_str in ignored_set:
            continue

        # 2. 检查该列是否本质上是混入了单位/千分位逗号/占位符的数值列
        valid_after = df[col].dropna()
        if len(valid_after) == 0:
            continue

        parsed_nums: List[Optional[float]] = []
        extracted_unit_cnt = 0
        valid_numeric_cnt = 0

        for raw_v in valid_after:
            if isinstance(raw_v, (int, float, np.number)):
                parsed_nums.append(float(raw_v))
                valid_numeric_cnt += 1
                continue
            v_str = str(raw_v).strip()
            # 先尝试直接 float
            try:
                f_v = float(v_str)
                parsed_nums.append(f_v)
                valid_numeric_cnt += 1
                continue
            except ValueError:
                pass

            # 检查是否匹配带千分位逗号或带单位的数字（如 "1,200.5", "46.3cm", "25.4%"）
            if NUMERIC_WITH_UNIT_PATTERN.match(v_str):
                clean_str = v_str.replace(",", "")
                m = NUMBER_EXTRACT_PATTERN.search(clean_str)
                if m:
                    try:
                        parsed_nums.append(float(m.group(0)))
                        valid_numeric_cnt += 1
                        extracted_unit_cnt += 1
                        continue
                    except ValueError:
                        pass
            parsed_nums.append(None)

        # 若该列 80% 以上的非空值都是数字（或带单位数字），则将其整体转化为数值列
        if len(valid_after) > 0 and (valid_numeric_cnt / len(valid_after)) >= 0.8:
            new_series = pd.Series(np.nan, index=df.index, dtype=float)
            for idx_pos, orig_idx in enumerate(valid_after.index):
                num_val = parsed_nums[idx_pos]
                if num_val is not None:
                    new_series.at[orig_idx] = num_val
            df[col] = new_series
            if extracted_unit_cnt > 0:
                unit_extracted_details.append(f"[{col_str}] 提取 {extracted_unit_cnt} 个")

    if total_trimmed > 0:
        logs.append(f"【格式规范化】已自动清理 {total_trimmed} 个单元格的首尾隐形空格（防止同名分组被拆分）。")
    if total_placeholder_to_nan > 0:
        logs.append(
            f"【占位符转换】已将 {total_placeholder_to_nan} 个科研缺失占位符（如 ND / - / N/A / 缺测）统一标准化为缺失值 (NaN)。"
        )
    if unit_extracted_details:
        logs.append(
            f"【单位/千分位剥离】已从混入单位或千分位逗号的文本中正则提取纯数字：{ '、'.join(unit_extracted_details) }。"
        )

    return df


def _handle_duplicates(df: pd.DataFrame, drop_duplicates: bool, logs: List[str]) -> pd.DataFrame:
    if not drop_duplicates:
        logs.append("【去重】已跳过重复行处理（策略：保留重复行）。")
        return df

    dup_count = int(df.duplicated().sum()) if len(df) > 0 else 0
    if dup_count > 0:
        df = df.drop_duplicates().reset_index(drop=True)
        logs.append(f"【去重】已删除 {dup_count} 行完全重复记录，剩余 {len(df)} 行。")
    else:
        logs.append("【去重】未检测到完全重复行，无需删除。")
    return df


def _handle_missing_values(
    df: pd.DataFrame,
    strategy: str,
    group_col: Optional[str],
    group_wise: bool,
    ignored_set: Set[str],
    logs: List[str],
) -> pd.DataFrame:
    if strategy == "none":
        logs.append("【缺失值】已跳过缺失值处理（策略：不处理）。")
        return df

    if len(df) == 0:
        logs.append("【缺失值】当前数据表为空，跳过缺失值处理。")
        return df

    target_cols = [c for c in df.columns if str(c) not in ignored_set]
    total_missing_before = int(df[target_cols].isna().sum().sum()) if target_cols else 0
    if total_missing_before == 0:
        logs.append("【缺失值】目标列无任何缺失值，无需填充或删除。")
        return df

    if strategy == "drop":
        before_rows = len(df)
        df = df.dropna(subset=target_cols).reset_index(drop=True)
        dropped = before_rows - len(df)
        logs.append(f"【缺失值】已删除 {dropped} 行包含缺失值的记录，剩余 {len(df)} 行。")
        return df

    use_group_wise = bool(group_wise and group_col and group_col in df.columns)

    if strategy == "ffill":
        for col in target_cols:
            if col == group_col:
                continue
            missing_cnt = int(df[col].isna().sum())
            if missing_cnt == 0:
                continue
            if int(df[col].notna().sum()) == 0:
                logs.append(f"【缺失值】列 [{col}] 全部为缺失值，无法执行前向填充，已跳过。")
                continue

            if use_group_wise:
                df[col] = df.groupby(group_col, sort=False)[col].transform(
                    lambda s: s.ffill().bfill()
                )
                df[col] = df[col].ffill().bfill()
                filled_cnt = missing_cnt - int(df[col].isna().sum())
                logs.append(
                    f"【缺失值】列 [{col}] 按分组 [{group_col}] 组内前向填充修复了 {filled_cnt} 个缺失值。"
                )
            else:
                df[col] = df[col].ffill().bfill()
                filled_cnt = missing_cnt - int(df[col].isna().sum())
                logs.append(
                    f"【缺失值】列 [{col}] 使用前向填充（首行空值后向兜底）修复了 {filled_cnt} 个缺失值。"
                )
        return df

    if strategy in ("mean", "median"):
        strategy_cn = "均值" if strategy == "mean" else "中位数"
        for col in target_cols:
            if col == group_col:
                m_cnt = int(df[col].isna().sum())
                if m_cnt > 0:
                    modes = df[col].dropna().mode()
                    fb = modes.iloc[0] if len(modes) > 0 else "Unknown"
                    df[col] = df[col].fillna(fb)
                    logs.append(f"【缺失值】分组列 [{col}] 使用 '{fb}' 填充了 {m_cnt} 个缺失值。")
                continue

            series = df[col]
            missing_cnt = int(series.isna().sum())
            if missing_cnt == 0:
                continue

            valid_series = series.dropna()
            if len(valid_series) == 0:
                logs.append(
                    f"【缺失值】列 [{col}] 全部为缺失值（100% 空值），无法计算统计量，已跳过该列。"
                )
                continue

            is_num = pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(
                series
            )

            if is_num:
                if use_group_wise:
                    global_stat = (
                        float(valid_series.mean())
                        if strategy == "mean"
                        else float(valid_series.median())
                    )
                    grp_transform = df.groupby(group_col, sort=False)[col].transform(
                        lambda s: s.fillna(
                            round(float(s.mean() if strategy == "mean" else s.median()), 4)
                        )
                        if s.notna().any()
                        else s
                    )
                    df[col] = grp_transform.fillna(round(global_stat, 4))
                    n_groups = int(df[group_col].nunique())
                    logs.append(
                        f"【缺失值】数值列 [{col}] 已在 {n_groups} 个 [{group_col}] 分组内独立使用组内{strategy_cn}填充了 {missing_cnt} 个缺失值。"
                    )
                else:
                    fill_val = (
                        float(valid_series.mean())
                        if strategy == "mean"
                        else float(valid_series.median())
                    )
                    if pd.isna(fill_val):
                        logs.append(
                            f"【缺失值】列 [{col}] 无法计算出有效{strategy_cn}，已跳过该列。"
                        )
                        continue
                    df[col] = series.fillna(round(fill_val, 4))
                    logs.append(
                        f"【缺失值】数值列 [{col}] 使用全局{strategy_cn} {_format_num(fill_val)} 填充了 {missing_cnt} 个缺失值。"
                    )
            else:
                modes = valid_series.mode()
                if len(modes) > 0 and pd.notna(modes.iloc[0]):
                    fallback_val = modes.iloc[0]
                    df[col] = series.fillna(fallback_val)
                    logs.append(
                        f"【缺失值】非数值列 [{col}] 不适用{strategy_cn}，已自动使用众数 '{fallback_val}' 兜底填充了 {missing_cnt} 个缺失值。"
                    )
                else:
                    df[col] = series.fillna("Unknown")
                    logs.append(
                        f"【缺失值】非数值列 [{col}] 不适用{strategy_cn}，已使用默认值 'Unknown' 兜底填充了 {missing_cnt} 个缺失值。"
                    )
        return df

    return df


def _calculate_bounds(valid_series: pd.Series, method: str) -> Optional[Tuple[float, float]]:
    """
    计算数值序列的异常值上下界 (lower_bound, upper_bound)
    """
    if method == "iqr":
        q1 = float(valid_series.quantile(0.25))
        q3 = float(valid_series.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        return lower, upper
    elif method == "zscore":
        mean = float(valid_series.mean())
        std = float(valid_series.std(ddof=0))
        if std == 0 or pd.isna(std):
            return None
        lower = mean - 3.0 * std
        upper = mean + 3.0 * std
        return lower, upper
    return None


def _handle_outliers(
    df: pd.DataFrame,
    method: str,
    action: str,
    group_col: Optional[str],
    group_wise: bool,
    ignored_set: Set[str],
    logs: List[str],
) -> pd.DataFrame:
    if method == "none":
        logs.append("【异常值】已跳过异常值检测与处理（策略：不处理）。")
        return df

    if len(df) == 0:
        logs.append("【异常值】当前数据表为空，跳过异常值检测。")
        return df

    numeric_cols = [
        col
        for col in df.columns
        if str(col) not in ignored_set
        and str(col) != str(group_col)
        and pd.api.types.is_numeric_dtype(df[col])
        and not pd.api.types.is_bool_dtype(df[col])
    ]

    if not numeric_cols:
        logs.append("【异常值】数据表中未包含待处理的数值型指标列，已自动跳过异常值检测。")
        return df

    method_label = "IQR (四分位距法)" if method == "iqr" else "Z-Score (3σ 标准差法)"
    use_group_wise = bool(group_wise and group_col and group_col in df.columns)

    if use_group_wise:
        n_groups = int(df[group_col].nunique())
        if action == "clip":
            total_clipped_all_cols = 0
            col_details: List[str] = []

            for col in numeric_cols:
                col_clipped_cnt = 0
                new_col_series = df[col].copy().astype(float)

                for _, grp_series in df.groupby(group_col, sort=False)[col]:
                    valid = grp_series.replace([np.inf, -np.inf], np.nan).dropna()
                    if len(valid) < 4:
                        continue
                    bounds = _calculate_bounds(valid, method)
                    if bounds is None:
                        continue
                    lower, upper = bounds
                    mask = (grp_series < lower) | (grp_series > upper)
                    cnt = int(mask.sum())
                    if cnt > 0:
                        col_clipped_cnt += cnt
                        new_col_series.loc[grp_series.index] = grp_series.clip(
                            lower=lower, upper=upper
                        ).round(6)

                if col_clipped_cnt > 0:
                    df[col] = new_col_series
                    total_clipped_all_cols += col_clipped_cnt
                    col_details.append(f"[{col}] 修正 {col_clipped_cnt} 个")

            if total_clipped_all_cols > 0:
                detail_str = "、".join(col_details)
                logs.append(
                    f"【异常值】已在 {n_groups} 个 [{group_col}] 分组内独立执行 {method_label} 异常值截断，共修正 {total_clipped_all_cols} 个组内离群点（{detail_str}）。"
                )
            else:
                logs.append(
                    f"【异常值】已在 {n_groups} 个 [{group_col}] 分组内独立使用 {method_label} 扫描全部 {len(numeric_cols)} 个数值指标列，未发现超出组内正常边界的异常值。"
                )

        elif action == "drop":
            combined_outlier_mask = pd.Series(False, index=df.index)
            col_details: List[str] = []

            for col in numeric_cols:
                col_out_cnt = 0
                for _, grp_series in df.groupby(group_col, sort=False)[col]:
                    valid = grp_series.replace([np.inf, -np.inf], np.nan).dropna()
                    if len(valid) < 4:
                        continue
                    bounds = _calculate_bounds(valid, method)
                    if bounds is None:
                        continue
                    lower, upper = bounds
                    mask = (grp_series < lower) | (grp_series > upper)
                    cnt = int(mask.sum())
                    if cnt > 0:
                        col_out_cnt += cnt
                        combined_outlier_mask.loc[grp_series.index] = (
                            combined_outlier_mask.loc[grp_series.index] | mask
                        )
                if col_out_cnt > 0:
                    col_details.append(f"[{col}] 检出 {col_out_cnt} 个")

            rows_to_drop = int(combined_outlier_mask.sum())
            if rows_to_drop > 0:
                df = df.loc[~combined_outlier_mask].reset_index(drop=True)
                detail_str = "、".join(col_details)
                logs.append(
                    f"【异常值】已在 {n_groups} 个 [{group_col}] 分组内独立执行 {method_label} 检测（{detail_str}），共删除包含组内离群值的记录 {rows_to_drop} 行，剩余 {len(df)} 行。"
                )
            else:
                logs.append(
                    f"【异常值】已在 {n_groups} 个 [{group_col}] 分组内独立使用 {method_label} 扫描全部 {len(numeric_cols)} 个数值指标列，未发现需要删除的组内异常行。"
                )

        return df

    total_outliers_handled = 0

    if action == "clip":
        for col in numeric_cols:
            series = df[col].replace([np.inf, -np.inf], np.nan)
            valid = series.dropna()
            if len(valid) < 4:
                logs.append(f"【异常值】数值列 [{col}] 有效样本数不足 4 个，已跳过异常值检测。")
                continue

            bounds = _calculate_bounds(valid, method)
            if bounds is None:
                logs.append(f"【异常值】数值列 [{col}] 标准差为 0，无离群波动，已跳过。")
                continue

            lower, upper = bounds
            outlier_mask = (series < lower) | (series > upper)
            outlier_cnt = int(outlier_mask.sum())

            if outlier_cnt > 0:
                df[col] = series.clip(lower=lower, upper=upper).round(6)
                total_outliers_handled += outlier_cnt
                logs.append(
                    f"【异常值】列 [{col}] 通过 {method_label} 截断了 {outlier_cnt} 个离群异常值（正常边界: [{_format_num(lower)}, {_format_num(upper)}]）。"
                )
        if total_outliers_handled == 0:
            logs.append(
                f"【异常值】已使用 {method_label} 扫描全部 {len(numeric_cols)} 个数值列，未发现超出边界的异常值。"
            )

    elif action == "drop":
        combined_outlier_mask = pd.Series(False, index=df.index)
        for col in numeric_cols:
            series = df[col].replace([np.inf, -np.inf], np.nan)
            valid = series.dropna()
            if len(valid) < 4:
                logs.append(f"【异常值】数值列 [{col}] 有效样本数不足 4 个，已跳过异常值检测。")
                continue

            bounds = _calculate_bounds(valid, method)
            if bounds is None:
                continue

            lower, upper = bounds
            col_mask = (series < lower) | (series > upper)
            col_outlier_cnt = int(col_mask.sum())
            if col_outlier_cnt > 0:
                combined_outlier_mask = combined_outlier_mask | col_mask
                logs.append(
                    f"【异常值】列 [{col}] 通过 {method_label} 检出 {col_outlier_cnt} 个异常值（正常边界: [{_format_num(lower)}, {_format_num(upper)}]）。"
                )

        rows_to_drop = int(combined_outlier_mask.sum())
        if rows_to_drop > 0:
            df = df.loc[~combined_outlier_mask].reset_index(drop=True)
            logs.append(
                f"【异常值】已删除包含离群异常值的记录共 {rows_to_drop} 行，剩余 {len(df)} 行。"
            )
        else:
            logs.append(
                f"【异常值】已使用 {method_label} 扫描全部 {len(numeric_cols)} 个数值列，未发现需要删除的异常行。"
            )

    return df


def run_cleaning_pipeline(req: CleanRequest) -> CleanResponse:
    """
    执行完整的数据清洗流水线：
    1. 读取预处理后的 tmp/{file_id}_parsed.csv（不覆盖原文件与 _parsed.csv）
    2. 单元格脏值预处理（首尾去空格、科研缺失占位符转 NaN、带单位/千分位数字正则提取）
    3. 按顺序执行：去重 -> 缺失值处理 -> 异常值检测与处理
    4. 导出 tmp/{file_id}_cleaned.csv (utf-8-sig)
    """
    df_base = load_parsed_or_raw_dataframe(req.file_id)
    df = df_base.copy()

    df = df.replace([np.inf, -np.inf], np.nan)
    logs: List[str] = []
    ignored_set: Set[str] = {str(c) for c in (req.ignore_cols or []) if c in df.columns}

    # 先执行隐形空格清理、占位符转 NaN 与单位剥离，以便准确统计清洗前的总缺失值
    df = _preprocess_dirty_cells(df, req.group_col, ignored_set, logs)
    before_stats = compute_dataset_stats(df)

    if ignored_set:
        logs.append(
            f"【列保护】已将列 {', '.join(f'[{c}]' for c in req.ignore_cols if c in ignored_set)} 标记为忽略列，原样保留不参与统计插补与异常值处理。"
        )

    if req.group_wise_clean:
        if req.group_col and req.group_col in df.columns:
            n_g = int(df[req.group_col].nunique())
            logs.append(
                f"【分组清洗模式】已启用按 [{req.group_col}]（共 {n_g} 个处理组）组内独立清洗策略，防止高产/特殊处理组被误判为全局离群值。"
            )
        else:
            logs.append(
                "【分组清洗模式】未指定有效的分组列，已自动回退为全局清洗模式。"
            )

    # Step 1: 去重
    df = _handle_duplicates(df, req.drop_duplicates, logs)

    # Step 2: 缺失值处理
    df = _handle_missing_values(
        df,
        req.missing_strategy,
        req.group_col,
        req.group_wise_clean,
        ignored_set,
        logs,
    )

    # Step 3: 异常值检测与处置
    df = _handle_outliers(
        df,
        req.outlier_method,
        req.outlier_action,
        req.group_col,
        req.group_wise_clean,
        ignored_set,
        logs,
    )

    after_stats = compute_dataset_stats(df)

    safe_id = Path(req.file_id).name
    cleaned_path = get_tmp_dir() / f"{safe_id}_cleaned.csv"
    df.to_csv(cleaned_path, index=False, encoding="utf-8-sig")

    preview_records = sanitize_preview_records(df.head(10))

    return CleanResponse(
        file_id=req.file_id,
        logs=logs,
        before_stats=before_stats,
        after_stats=after_stats,
        preview=preview_records,
    )
