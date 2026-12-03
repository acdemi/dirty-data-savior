"""分布探索、分位数、正态拟合与 Q-Q 图诊断。"""

import math
import warnings
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy import stats as sps

from app.schemas.stats_distribution import DistributionRequest
from app.services.stats_engine import (
    MAX_SHAPIRO_SAMPLE,
    _apply_group_filter,
    _load_stats_dataframe,
    _numeric_series,
    _safe_float,
    sanitize_json,
)

MAX_QQ_POINTS = 3000
NORMAL_CURVE_POINTS = 40
SHAPIRO_SEED = 42


def _round_list(values: Any, digits: int = 6) -> List[float]:
    """清洗一维数值列表，保持 JSON 安全。"""
    return [_safe_float(value, digits) for value in np.asarray(values).tolist()]


def _empty_metric_result(metric: str, n: int, missing: int) -> Dict[str, Any]:
    """构造完整的单指标基础响应。"""
    return {
        "metric": metric,
        "n": int(n),
        "missing": int(missing),
        "mean": None,
        "sd": None,
        "skewness": None,
        "kurtosis": None,
        "min": None,
        "p5": None,
        "p25": None,
        "p50": None,
        "p75": None,
        "p95": None,
        "max": None,
        "iqr": None,
        "normality": {
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "sample_n": 0,
            "sampled": False,
            "note": "",
        },
        "histogram": {"bin_edges": [], "counts": [], "density": []},
        "normal_curve": [],
        "qq": {
            "points": [],
            "fit_line": [],
            "sampled": False,
            "note": "",
        },
        "warnings": [],
        "error_detail": None,
    }


def _shapiro_result(values: np.ndarray) -> Dict[str, Any]:
    """执行 Shapiro-Wilk；超过 5000 点使用固定种子无放回抽样。"""
    result = {
        "statistic": None,
        "p_value": None,
        "is_normal": None,
        "sample_n": 0,
        "sampled": False,
        "note": "",
    }
    if len(values) < 3:
        result["note"] = "有效样本量少于 3，无法执行 Shapiro-Wilk 检验。"
        return result

    sample = values
    if len(values) > MAX_SHAPIRO_SAMPLE:
        sample = np.random.default_rng(SHAPIRO_SEED).choice(
            values, size=MAX_SHAPIRO_SAMPLE, replace=False
        )
        result["sampled"] = True
        result["note"] = (
            f"样本量超过 {MAX_SHAPIRO_SAMPLE}，使用固定种子 42 "
            f"降采样至 {MAX_SHAPIRO_SAMPLE} 点。"
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            statistic, p_value = sps.shapiro(sample)
    except (ValueError, TypeError) as exc:
        result["note"] = "Shapiro-Wilk 检验失败：" + str(exc)
        return result

    rounded_p = _safe_float(p_value, 6)
    result.update(
        {
            "statistic": _safe_float(statistic, 6),
            "p_value": rounded_p,
            "is_normal": None if rounded_p is None else rounded_p >= 0.05,
            "sample_n": int(len(sample)),
        }
    )
    return result


def _histogram_result(values: np.ndarray, bins: int) -> Dict[str, Any]:
    """计算直方图频数与密度。"""
    counts, edges = np.histogram(values, bins=bins)
    widths = np.diff(edges)
    density = counts / (len(values) * widths)
    return {
        "bin_edges": _round_list(edges),
        "counts": [int(value) for value in counts],
        "density": _round_list(density, 8),
    }


def _normal_curve(
    values: np.ndarray, mean: float, sd: float
) -> List[List[float]]:
    """在样本范围内计算正态 PDF 拟合曲线。"""
    if not math.isfinite(sd) or sd <= 0:
        return []
    x_values = np.linspace(float(np.min(values)), float(np.max(values)), NORMAL_CURVE_POINTS)
    if np.allclose(x_values[0], x_values[-1]):
        return []
    densities = sps.norm.pdf(x_values, loc=mean, scale=sd)
    return [
        [_safe_float(x_value, 6), _safe_float(y_value, 8)]
        for x_value, y_value in zip(x_values, densities)
    ]


def _qq_result(values: np.ndarray) -> Dict[str, Any]:
    """计算 Q-Q 点，并以全量理论分位数范围输出参考直线。"""
    theoretical, sample = sps.probplot(values, dist="norm")[0]
    slope, intercept = sps.probplot(values, dist="norm")[1][:2]
    raw_points = [
        [float(x_value), float(y_value)]
        for x_value, y_value in zip(theoretical, sample)
    ]
    sampled = len(raw_points) > MAX_QQ_POINTS
    if sampled:
        indices = np.linspace(0, len(raw_points) - 1, MAX_QQ_POINTS, dtype=int)
        raw_points = [raw_points[int(index)] for index in indices]

    x_min = float(np.min(theoretical))
    x_max = float(np.max(theoretical))
    fit_line = [
        [_safe_float(x_min, 6), _safe_float(intercept + slope * x_min, 6)],
        [_safe_float(x_max, 6), _safe_float(intercept + slope * x_max, 6)],
    ]
    return {
        "points": [
            [_safe_float(x_value, 6), _safe_float(y_value, 6)]
            for x_value, y_value in raw_points
        ],
        "fit_line": fit_line,
        "sampled": sampled,
        "note": (
            f"Q-Q 点超过 {MAX_QQ_POINTS}，按排序位置等距降采样。"
            if sampled
            else ""
        ),
    }


def _analyze_metric(
    frame: pd.DataFrame, metric: str, bins: int
) -> Dict[str, Any]:
    """计算单个指标的完整分布诊断。"""
    if metric not in frame.columns:
        result = _empty_metric_result(metric, 0, 0)
        result["error_detail"] = f"指标列 '{metric}' 在数据表中不存在。"
        return result

    series = _numeric_series(frame[metric])
    valid = series.dropna().to_numpy(dtype=float)
    missing = int(series.isna().sum())
    result = _empty_metric_result(metric, len(valid), missing)
    if len(valid) < 3:
        result["error_detail"] = (
            "有效数值样本量少于 3，无法进行稳定的分布与正态诊断。"
        )
        result["warnings"].append(
            f"指标 '{metric}' 仅有 {len(valid)} 个有效值；已跳过分布诊断。"
        )
        return result

    mean = float(np.mean(valid))
    sd = float(np.std(valid, ddof=1))
    quantiles = np.percentile(valid, [5, 25, 50, 75, 95])
    has_variance = sd > 0
    result.update(
        {
            "mean": _safe_float(mean, 6),
            "sd": _safe_float(sd, 6),
            "skewness": (
                _safe_float(sps.skew(valid, bias=False), 6)
                if has_variance
                else None
            ),
            "kurtosis": (
                _safe_float(sps.kurtosis(valid, bias=False), 6)
                if len(valid) >= 4 and has_variance
                else None
            ),
            "min": _safe_float(np.min(valid), 6),
            "p5": _safe_float(quantiles[0], 6),
            "p25": _safe_float(quantiles[1], 6),
            "p50": _safe_float(quantiles[2], 6),
            "p75": _safe_float(quantiles[3], 6),
            "p95": _safe_float(quantiles[4], 6),
            "max": _safe_float(np.max(valid), 6),
            "iqr": _safe_float(quantiles[3] - quantiles[1], 6),
        }
    )
    result["normality"] = _shapiro_result(valid)
    result["histogram"] = _histogram_result(valid, bins)
    result["normal_curve"] = _normal_curve(valid, mean, sd)
    result["qq"] = _qq_result(valid)

    if sd <= 0:
        result["warnings"].append(
            f"指标 '{metric}' 为零方差常数列，已跳过正态拟合曲线。"
        )
    if missing:
        result["warnings"].append(
            f"指标 '{metric}' 有 {missing} 个缺失或非有限值，已从计算中剔除。"
        )
    return result


def run_distribution(req: DistributionRequest) -> Dict[str, Any]:
    """执行 1–10 个数值列的分布探索与正态诊断。"""
    frame, source = _load_stats_dataframe(req.file_id)
    subset, _group_key, selected_groups = _apply_group_filter(
        frame, req.group_col, req.selected_groups
    )
    metrics = list(dict.fromkeys(str(metric) for metric in req.metrics))
    results = [_analyze_metric(subset, metric, req.bins) for metric in metrics]
    warnings = [
        f"{item['metric']}：{warning}"
        for item in results
        for warning in item["warnings"]
    ]
    response = {
        "file_id": req.file_id,
        "source": source,
        "rows": int(len(subset)),
        "group_col": req.group_col,
        "selected_groups": selected_groups,
        "results": results,
        "warnings": warnings,
        "error_detail": (
            "所有所选指标均无法完成分布诊断。" if all(
                item["error_detail"] for item in results
            ) else None
        ),
    }
    return sanitize_json(response)
