"""双因素方差分析：Type II/III 主效应、交互作用与单元描述统计。"""

import math
from itertools import product
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from fastapi import HTTPException
from statsmodels.stats.anova import anova_lm

from app.schemas.stats_twoway import TwoWayAnovaRequest
from app.services.stats_engine import (
    _apply_group_filter,
    _load_stats_dataframe,
    _safe_float,
    _sig_label,
    sanitize_json,
)


TERM_MAP = {
    "C(fa)": ("factor_a", "factor_a"),
    "C(fb)": ("factor_b", "factor_b"),
    "C(fa):C(fb)": ("interaction", "factor_a × factor_b"),
    "Residual": ("residual", "残差"),
}


def _category_text(value: Any) -> Optional[str]:
    """把分类水平规范化为稳定字符串，并与数值分组列口径保持一致。"""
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


def _ordered_unique(values: pd.Series) -> List[str]:
    """按数据中首次出现顺序返回分类水平。"""
    return list(dict.fromkeys(values.astype(str).tolist()))


def _base_result(
    req: TwoWayAnovaRequest,
    source: str,
    rows: int,
    factor_a_levels: Optional[List[str]] = None,
    factor_b_levels: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """构造成功与失败路径共用的稳定响应形状。"""
    return {
        "file_id": req.file_id,
        "source": source,
        "rows": int(rows),
        "factor_a": req.factor_a,
        "factor_b": req.factor_b,
        "metric": req.metric,
        "ss_type": req.ss_type,
        "factor_a_levels": factor_a_levels or [],
        "factor_b_levels": factor_b_levels or [],
        "anova": [],
        "cell_stats": [],
        "interaction_chart": {
            "factor_a_levels": factor_a_levels or [],
            "factor_b_levels": factor_b_levels or [],
            "series": [],
        },
        "warnings": [],
        "error_detail": None,
    }


def _error(
    result: Dict[str, Any],
    message: str,
) -> Dict[str, Any]:
    result["error_detail"] = message
    return sanitize_json(result)


def _build_anova_table(
    table: pd.DataFrame,
    residual_sum_sq: Optional[float],
) -> List[Dict[str, Any]]:
    """把 statsmodels ANOVA 表映射为 API 契约。"""
    rows: List[Dict[str, Any]] = []
    for reference_term, (term, label) in TERM_MAP.items():
        if reference_term not in table.index:
            continue
        source_row = table.loc[reference_term]
        sum_sq = _safe_float(source_row.get("sum_sq"), 6)
        df_value = _safe_float(source_row.get("df"), 6)
        mean_sq = (
            _safe_float(sum_sq / df_value, 6)
            if sum_sq is not None and df_value is not None and df_value > 0
            else _safe_float(source_row.get("mean_sq"), 6)
        )
        partial_eta: Optional[float] = None
        if (
            term != "residual"
            and sum_sq is not None
            and residual_sum_sq is not None
            and sum_sq + residual_sum_sq > 0
        ):
            partial_eta = _safe_float(
                sum_sq / (sum_sq + residual_sum_sq),
                6,
            )
        p_value = _safe_float(source_row.get("PR(>F)"), 6)
        rows.append(
            {
                "term": term,
                "label": label,
                "sum_sq": sum_sq,
                "df": df_value,
                "mean_sq": mean_sq,
                "f_stat": _safe_float(source_row.get("F"), 6),
                "p_value": p_value,
                "sig_label": _sig_label(p_value),
                "partial_eta_sq": partial_eta,
            }
        )
    return rows


def _build_cell_stats(
    work: pd.DataFrame,
    factor_a_levels: List[str],
    factor_b_levels: List[str],
) -> List[Dict[str, Any]]:
    """计算完整设计中的单元 n / Mean / SD / SE。"""
    rows: List[Dict[str, Any]] = []
    for level_a, level_b in product(factor_a_levels, factor_b_levels):
        values = work[
            (work["fa"] == level_a) & (work["fb"] == level_b)
        ]["y"].dropna()
        n = int(len(values))
        mean = _safe_float(values.mean(), 6) if n else None
        sd = _safe_float(values.std(ddof=1), 6) if n >= 2 else None
        se = _safe_float(sd / math.sqrt(n), 6) if sd is not None and n else None
        rows.append(
            {
                "factor_a": level_a,
                "factor_b": level_b,
                "n": n,
                "mean": mean,
                "sd": sd,
                "se": se,
            }
        )
    return rows


def _build_interaction_chart(
    cell_stats: List[Dict[str, Any]],
    factor_a_levels: List[str],
    factor_b_levels: List[str],
) -> Dict[str, Any]:
    """把单元统计整理为按因子 B 分组的交互作用折线。"""
    lookup = {
        (item["factor_a"], item["factor_b"]): item for item in cell_stats
    }
    series: List[Dict[str, Any]] = []
    for level_b in factor_b_levels:
        points: List[Dict[str, Any]] = []
        for level_a in factor_a_levels:
            cell = lookup[(level_a, level_b)]
            mean = cell["mean"]
            sd = cell["sd"]
            points.append(
                {
                    "factor_a": level_a,
                    "n": cell["n"],
                    "mean": mean,
                    "sd": sd,
                    "se": cell["se"],
                    "mean_minus_sd": (
                        _safe_float(mean - sd, 6)
                        if mean is not None and sd is not None
                        else None
                    ),
                    "mean_plus_sd": (
                        _safe_float(mean + sd, 6)
                        if mean is not None and sd is not None
                        else None
                    ),
                }
            )
        series.append({"factor_b": level_b, "points": points})
    return {
        "factor_a_levels": factor_a_levels,
        "factor_b_levels": factor_b_levels,
        "series": series,
    }


def run_twoway_anova(req: TwoWayAnovaRequest) -> Dict[str, Any]:
    """运行双因素 ANOVA 主效应和交互作用分析。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, _group_key, _selected = _apply_group_filter(
        df,
        req.group_col,
        req.selected_groups,
    )
    result = _base_result(req, source, len(subset))

    if req.factor_a == req.factor_b:
        return _error(result, "因子 A 与因子 B 不能相同。")

    missing = [
        name
        for name in (req.factor_a, req.factor_b, req.metric)
        if name not in subset.columns
    ]
    if missing:
        raise HTTPException(
            status_code=400,
            detail="双因素 ANOVA 所需列不存在：" + "、".join(missing),
        )

    work = subset[[req.factor_a, req.factor_b, req.metric]].copy()
    work["fa"] = work[req.factor_a].map(_category_text)
    work["fb"] = work[req.factor_b].map(_category_text)
    work["y"] = pd.to_numeric(work[req.metric], errors="coerce").replace(
        [np.inf, -np.inf],
        np.nan,
    )
    before = len(work)
    work = work.dropna(subset=["fa", "fb", "y"])
    dropped = before - len(work)
    if dropped:
        result["warnings"].append(
            f"已剔除 {dropped} 行因子或数值指标缺失、无效的记录。"
        )

    factor_a_levels = _ordered_unique(work["fa"])
    factor_b_levels = _ordered_unique(work["fb"])
    result["factor_a_levels"] = factor_a_levels
    result["factor_b_levels"] = factor_b_levels
    result["rows"] = int(len(work))

    if len(factor_a_levels) < 2 or len(factor_b_levels) < 2:
        return _error(
            result,
            (
                "双因素 ANOVA 的每个因子至少需要 2 个有效水平；"
                f"当前因子 A={len(factor_a_levels)}、因子 B={len(factor_b_levels)}。"
            ),
        )

    observed_cells = set(zip(work["fa"], work["fb"]))
    complete_cells = set(product(factor_a_levels, factor_b_levels))
    missing_cells = sorted(complete_cells - observed_cells)
    if missing_cells:
        preview = "、".join(f"{left}×{right}" for left, right in missing_cells[:6])
        return _error(
            result,
            "存在空单元，交互作用不可估计：" + preview,
        )

    # 参数个数：截距 + A 哑变量 + B 哑变量 + 交互哑变量。
    parameter_count = len(factor_a_levels) * len(factor_b_levels)
    if len(work) <= parameter_count:
        return _error(
            result,
            (
                "有效观测不足，残差自由度不大于 0，无法估计双因素模型；"
                f"观测数={len(work)}，单元数={parameter_count}。"
            ),
        )

    try:
        model = smf.ols(
            "y ~ C(fa) + C(fb) + C(fa):C(fb)",
            data=work,
        ).fit()
        table = anova_lm(model, typ=req.ss_type)
    except Exception as exc:
        return _error(result, "双因素 ANOVA 估计失败：" + str(exc))

    residual_sum_sq = _safe_float(
        table.loc["Residual", "sum_sq"] if "Residual" in table.index else None,
        6,
    )
    result["anova"] = _build_anova_table(table, residual_sum_sq)
    result["cell_stats"] = _build_cell_stats(
        work,
        factor_a_levels,
        factor_b_levels,
    )
    result["interaction_chart"] = _build_interaction_chart(
        result["cell_stats"],
        factor_a_levels,
        factor_b_levels,
    )

    singleton_cells = [
        f"{item['factor_a']}×{item['factor_b']}"
        for item in result["cell_stats"]
        if item["n"] == 1
    ]
    if singleton_cells:
        result["warnings"].append(
            "以下单元仅 1 个有效观测，SD 与 SE 返回 null："
            + "、".join(singleton_cells)
        )

    return sanitize_json(result)
