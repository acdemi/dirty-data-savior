"""分类变量列联表、卡方与 Fisher 精确检验。"""

import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import HTTPException
from scipy import stats as sps

from app.schemas.stats_contingency import ContingencyRequest
from app.services.stats_engine import (
    _apply_group_filter,
    _load_stats_dataframe,
    _safe_float,
    _sig_label,
    sanitize_json,
)

ALPHA = 0.05
MAX_CATEGORIES = 30
EXPECTED_LOW = 5.0
EXPECTED_LOW_RATIO_WARNING = 0.2


def _category_text(value: Any) -> Optional[str]:
    """把分类值规范化为稳定的字符串，并剔除缺失占位符。"""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if not math.isfinite(number):
            return None
        if number.is_integer():
            return str(int(number))
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "nat"}:
        return None
    try:
        number = float(text)
    except ValueError:
        return text
    if math.isfinite(number) and number.is_integer():
        return str(int(number))
    return text


def _base_result(
    req: ContingencyRequest,
    source: str,
    rows: int,
    group_col: Optional[str],
    selected_groups: List[str],
) -> Dict[str, Any]:
    """创建无论成功与否都保持一致形状的基础响应。"""
    return {
        "file_id": req.file_id,
        "source": source,
        "rows": int(rows),
        "row_col": req.row_col,
        "col_col": req.col_col,
        "group_col": group_col,
        "selected_groups": list(selected_groups),
        "row_levels": [],
        "col_levels": [],
        "n_obs": 0,
        "observed": [],
        "expected": [],
        "standardized_residuals": [],
        "row_percentages": [],
        "col_percentages": [],
        "primary_test": None,
        "pearson": None,
        "yates": None,
        "fisher": None,
        "cramers_v": None,
        "min_expected": None,
        "expected_lt5_ratio": None,
        "stacked_percent": [],
        "warnings": [],
        "error_detail": None,
    }


def _test_result(
    method: str,
    statistic: Optional[float],
    p_value: Optional[float],
    *,
    dof: Optional[int] = None,
    odds_ratio: Optional[float] = None,
    note: str = "",
) -> Dict[str, Any]:
    """构造统一格式的检验结果。"""
    rounded_p = _safe_float(p_value, 6)
    return {
        "method": method,
        "statistic": _safe_float(statistic, 6),
        "p_value": rounded_p,
        "dof": dof,
        "odds_ratio": _safe_float(odds_ratio, 6),
        "is_significant": None if rounded_p is None else rounded_p < ALPHA,
        "sig_label": _sig_label(rounded_p),
        "note": note,
    }


def _ratio_matrix(values: np.ndarray, totals: np.ndarray) -> List[List[Optional[float]]]:
    """安全地按给定边际总和计算百分比矩阵。"""
    result: List[List[Optional[float]]] = []
    for row in range(values.shape[0]):
        result.append(
            [
                (
                    _safe_float(values[row, col] / totals[row], 6)
                    if totals[row] > 0
                    else None
                )
                for col in range(values.shape[1])
            ]
        )
    return result


def _stacked_percent(
    row_levels: List[str],
    col_levels: List[str],
    percentages: List[List[Optional[float]]],
) -> List[Dict[str, Any]]:
    """转换成 ECharts 100% 堆叠柱状图所需的行数据。"""
    return [
        {
            "category": row_level,
            "values": {
                col_level: float(percentages[row_index][col_index] or 0.0)
                for col_index, col_level in enumerate(col_levels)
            },
        }
        for row_index, row_level in enumerate(row_levels)
    ]


def run_contingency(req: ContingencyRequest) -> Dict[str, Any]:
    """运行 R×C 列联表独立性检验。

    2×2 且最小期望频数小于 5 时自动把 Fisher 精确检验选为主检验；其他
    情况以 Pearson 卡方为主检验。三种常见检验的原始结果均保留，便于审计
    和后续报告引用。
    """
    df, source = _load_stats_dataframe(req.file_id)
    subset, group_key, selected_groups = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )
    result = _base_result(
        req, source, len(subset), req.group_col, selected_groups
    )

    missing_columns = [
        name for name in (req.row_col, req.col_col) if name not in subset.columns
    ]
    if missing_columns:
        raise HTTPException(
            status_code=400,
            detail="列联表变量在数据表中不存在：" + "、".join(missing_columns),
        )
    if req.row_col == req.col_col:
        result["error_detail"] = "行分类变量与列分类变量不能相同。"
        return sanitize_json(result)

    work = subset[[req.row_col, req.col_col]].copy()
    work[req.row_col] = work[req.row_col].map(_category_text)
    work[req.col_col] = work[req.col_col].map(_category_text)
    initial_rows = len(work)
    work = work.dropna(subset=[req.row_col, req.col_col])
    dropped_rows = initial_rows - len(work)
    if dropped_rows:
        result["warnings"].append(
            f"已剔除 {dropped_rows} 行任一分类变量缺失或无效的记录。"
        )

    row_levels = list(dict.fromkeys(work[req.row_col].astype(str).tolist()))
    col_levels = list(dict.fromkeys(work[req.col_col].astype(str).tolist()))
    if len(row_levels) < 2 or len(col_levels) < 2:
        result["error_detail"] = (
            "列联表至少需要 2 个行分类水平和 2 个列分类水平；"
            f"当前为 {len(row_levels)}×{len(col_levels)}。"
        )
        return sanitize_json(result)
    if len(row_levels) > MAX_CATEGORIES or len(col_levels) > MAX_CATEGORIES:
        result["error_detail"] = (
            f"行或列分类水平超过 {MAX_CATEGORIES} 个，无法形成清晰可靠的列联表。"
        )
        return sanitize_json(result)

    observed = (
        work.groupby([req.row_col, req.col_col], observed=False)
        .size()
        .unstack(fill_value=0)
        .reindex(index=row_levels, columns=col_levels, fill_value=0)
        .to_numpy(dtype=int)
    )

    try:
        pearson_stat, pearson_p, dof, expected = sps.chi2_contingency(
            observed, correction=False
        )
    except (ValueError, TypeError) as exc:
        result["error_detail"] = "Pearson 卡方检验无法执行：" + str(exc)
        return sanitize_json(result)

    n_obs = int(observed.sum())
    min_expected = float(np.min(expected))
    expected_lt5_ratio = float(np.mean(expected < EXPECTED_LOW))
    cramers_v = math.sqrt(
        float(pearson_stat)
        / (n_obs * min(observed.shape[0] - 1, observed.shape[1] - 1))
    )

    with np.errstate(divide="ignore", invalid="ignore"):
        residuals = (observed - expected) / np.sqrt(expected)
    row_totals = observed.sum(axis=1)
    col_totals = observed.sum(axis=0)
    row_percentages = _ratio_matrix(observed, row_totals)
    col_percentages = [
        [
            (
                _safe_float(observed[row, col] / col_totals[col], 6)
                if col_totals[col] > 0
                else None
            )
            for col in range(observed.shape[1])
        ]
        for row in range(observed.shape[0])
    ]

    result.update(
        {
            "row_levels": row_levels,
            "col_levels": col_levels,
            "n_obs": n_obs,
            "observed": observed.tolist(),
            "expected": [
                [_safe_float(value, 6) for value in row] for row in expected
            ],
            "standardized_residuals": [
                [_safe_float(value, 6) for value in row] for row in residuals
            ],
            "row_percentages": row_percentages,
            "col_percentages": col_percentages,
            "cramers_v": _safe_float(cramers_v, 6),
            "min_expected": _safe_float(min_expected, 6),
            "expected_lt5_ratio": _safe_float(expected_lt5_ratio, 6),
            "stacked_percent": _stacked_percent(
                row_levels, col_levels, row_percentages
            ),
        }
    )

    pearson = _test_result(
        "Pearson chi-square",
        pearson_stat,
        pearson_p,
        dof=int(dof),
        note="未进行连续性校正。",
    )
    result["pearson"] = pearson

    if observed.shape == (2, 2):
        yates_stat, yates_p, yates_dof, _ = sps.chi2_contingency(
            observed, correction=True
        )
        result["yates"] = _test_result(
            "Yates continuity-corrected chi-square",
            yates_stat,
            yates_p,
            dof=int(yates_dof),
            note="仅适用于 2×2 列联表。",
        )

        odds_ratio, fisher_p = sps.fisher_exact(
            observed, alternative="two-sided"
        )
        result["fisher"] = _test_result(
            "Fisher exact (two-sided)",
            odds_ratio,
            fisher_p,
            odds_ratio=odds_ratio,
            note="精确检验，不依赖大样本近似。",
        )

        if min_expected < EXPECTED_LOW:
            result["primary_test"] = result["fisher"]
            result["warnings"].append(
                "2×2 表的最小期望频数 "
                f"{_safe_float(min_expected, 3)} < 5，已自动选择 Fisher 精确检验。"
            )
        else:
            result["primary_test"] = pearson
    else:
        result["primary_test"] = pearson

    if expected_lt5_ratio > EXPECTED_LOW_RATIO_WARNING:
        result["warnings"].append(
            "期望频数小于 5 的单元格占 "
            f"{expected_lt5_ratio:.1%}（超过 20%），"
            "Pearson 卡方的大样本近似可能不稳定。"
        )

    return sanitize_json(result)
