"""T 检验工作台。

提供独立样本、配对样本和单样本参数检验，并同步给出 Mann-Whitney U /
Wilcoxon 符号秩非参数对照、前提体检、效应量和前端绘图数据。
所有可能退化的分支都返回中文 ``error_detail`` 或 ``warnings``，不向上抛 500。
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats as sps

from app.schemas.stats_ttest import TTestRequest
from app.services.stats_engine import (
    _apply_group_filter,
    _load_stats_dataframe,
    _safe_float,
    _sig_label,
    sanitize_json,
)


class _TTestInputError(ValueError):
    """可由 API 转为友好提示的输入错误。"""


def _base_result(req: TTestRequest) -> Dict[str, Any]:
    """构造所有响应分支共享的稳定字段集合。"""
    return {
        "file_id": req.file_id,
        "source": None,
        "rows": 0,
        "mode": req.mode,
        "alternative": req.alternative,
        "alpha": req.alpha,
        "group_col": req.group_col,
        "selected_groups": list(req.selected_groups),
        "metric": req.metric,
        "metric_a": req.metric_a,
        "metric_b": req.metric_b,
        "test_value": req.test_value,
        "groups": [],
        "paired_difference": None,
        "normality": [],
        "levene": None,
        "parametric": None,
        "recommended_parametric": None,
        "parametric_tests": [],
        "nonparametric": None,
        "effect_sizes": {
            "cohen_d": None,
            "hedges_g": None,
            "cohen_dz": None,
            "rank_biserial_r": None,
        },
        "plot": {},
        "warnings": [],
        "error_detail": None,
    }


def _summarize(name: str, values: np.ndarray) -> Dict[str, Any]:
    """计算 n / mean / SD / median / SE；n < 2 时 SD 与 SE 为 None。"""
    clean = np.asarray(values, dtype=float)
    count = int(clean.size)
    if count == 0:
        return {"name": name, "n": 0, "mean": None, "sd": None, "median": None, "se": None}
    mean = float(np.mean(clean))
    sd = float(np.std(clean, ddof=1)) if count >= 2 else None
    se = sd / math.sqrt(count) if sd is not None else None
    return {
        "name": name,
        "n": count,
        "mean": _safe_float(mean, 4),
        "sd": _safe_float(sd, 4),
        "median": _safe_float(np.median(clean), 4),
        "se": _safe_float(se, 4),
    }


def _normality(name: str, values: np.ndarray, alpha: float) -> Dict[str, Any]:
    """执行 Shapiro-Wilk；样本量不足或常量数据时返回 null 和说明。"""
    clean = np.asarray(values, dtype=float)
    count = int(clean.size)
    if count < 3:
        return {
            "name": name,
            "n": count,
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "note": "n < 3，无法执行 Shapiro-Wilk 正态性检验",
        }
    if np.allclose(clean, clean[0]):
        return {
            "name": name,
            "n": count,
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "note": "数据为常量，Shapiro-Wilk 正态性检验无定义",
        }
    try:
        statistic, p_value = sps.shapiro(clean)
    except (ValueError, TypeError) as exc:
        return {
            "name": name,
            "n": count,
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "note": "Shapiro-Wilk 检验失败：" + str(exc),
        }
    p_number = float(p_value)
    return {
        "name": name,
        "n": count,
        "statistic": _safe_float(statistic, 4),
        "p_value": _safe_float(p_number, 6),
        "is_normal": bool(p_number >= alpha),
        "note": "",
    }


def _confidence_interval(
    estimate: float,
    standard_error: Optional[float],
    degrees_of_freedom: Optional[float],
    alpha: float,
    alternative: str,
) -> Tuple[Optional[float], Optional[float]]:
    """计算双侧或单侧置信区间；无界一侧用 null 表示。"""
    if (
        standard_error is None
        or degrees_of_freedom is None
        or not math.isfinite(standard_error)
        or not math.isfinite(degrees_of_freedom)
        or degrees_of_freedom <= 0
        or standard_error < 0
    ):
        return None, None
    quantile = 1 - alpha / 2 if alternative == "two-sided" else 1 - alpha
    critical = float(sps.t.ppf(quantile, degrees_of_freedom))
    margin = critical * standard_error
    if alternative == "greater":
        return _safe_float(estimate - margin, 4), None
    if alternative == "less":
        return None, _safe_float(estimate + margin, 4)
    return _safe_float(estimate - margin, 4), _safe_float(estimate + margin, 4)


def _statistic_result(
    method: str,
    statistic_name: str,
    statistic: Any,
    p_value: Any,
    alpha: float,
    *,
    df: Optional[float] = None,
    mean_difference: Optional[float] = None,
    ci_low: Optional[float] = None,
    ci_high: Optional[float] = None,
    note: str = "",
) -> Dict[str, Any]:
    """把 scipy 结果转换为统一、JSON 安全的结果对象。"""
    p_number = _safe_float(p_value, 6)
    significant = p_number < alpha if p_number is not None else None
    return {
        "method": method,
        "statistic_name": statistic_name,
        "statistic": _safe_float(statistic, 4),
        "df": _safe_float(df, 4),
        "p_value": p_number,
        "mean_difference": _safe_float(mean_difference, 4),
        "ci_low": ci_low,
        "ci_high": ci_high,
        "sig_label": _sig_label(p_number),
        "is_significant": significant,
        "note": note,
    }


def _numeric_values(df: pd.DataFrame, column: Optional[str], label: str) -> np.ndarray:
    """验证列存在并返回剔除缺失/Inf 后的有限数值数组。"""
    if not column:
        raise _TTestInputError("请选择" + label + "列。")
    if column not in df.columns:
        raise _TTestInputError("指定的" + label + "列 '" + column + "' 不存在。")
    values = pd.to_numeric(df[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
    return values.dropna().to_numpy(dtype=float)


def _cap_values(values: np.ndarray, limit: int) -> List[float]:
    """展示数据等距降采样，统计计算仍使用全量。"""
    if values.size <= limit:
        selected = values
    else:
        selected = values[np.linspace(0, values.size - 1, limit, dtype=int)]
    return [float(item) for item in selected]


def _box_summary(values: np.ndarray) -> Dict[str, Optional[float]]:
    """生成 ECharts boxplot 所需的五数概括。"""
    if values.size == 0:
        return {"min": None, "q1": None, "median": None, "q3": None, "max": None}
    return {
        "min": _safe_float(np.min(values), 4),
        "q1": _safe_float(np.quantile(values, 0.25), 4),
        "median": _safe_float(np.median(values), 4),
        "q3": _safe_float(np.quantile(values, 0.75), 4),
        "max": _safe_float(np.max(values), 4),
    }


def _histogram(values: np.ndarray, bins: int = 20) -> Dict[str, List[float]]:
    """返回差值分布直方图数据；常量数据也能输出安全空箱。"""
    if values.size == 0:
        return {"edges": [], "counts": []}
    if np.allclose(values, values[0]):
        return {"edges": [float(values[0] - 0.5), float(values[0] + 0.5)], "counts": [int(values.size)]}
    counts, edges = np.histogram(values, bins=bins)
    return {
        "edges": [float(item) for item in edges],
        "counts": [int(item) for item in counts],
    }


def _wilcoxon(
    values: np.ndarray,
    alternative: str,
    alpha: float,
    method_name: str,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """执行 Wilcoxon；全零差值返回 warning 而不是异常。"""
    if values.size == 0:
        return None, method_name + " 无有效差值。"
    if np.allclose(values, 0.0, atol=1e-12):
        return None, method_name + " 的差值全为 0，无法定义符号秩检验。"
    try:
        test = sps.wilcoxon(values, alternative=alternative)
    except (ValueError, TypeError) as exc:
        return None, method_name + " 计算失败：" + str(exc)
    return (
        _statistic_result(
            method_name,
            "W",
            test.statistic,
            test.pvalue,
            alpha,
        ),
        None,
    )


def _cohen_hedges(
    difference: float,
    pooled_sd: Optional[float],
    sample_total: int,
) -> Tuple[Optional[float], Optional[float]]:
    """独立样本 Cohen's d 与 Hedges' g（小样本校正）。"""
    if pooled_sd is None or pooled_sd <= 0 or not math.isfinite(pooled_sd):
        return None, None
    cohen_d = difference / pooled_sd
    correction = 1 - 3 / (4 * sample_total - 9) if sample_total > 2 else 1.0
    return _safe_float(cohen_d, 4), _safe_float(cohen_d * correction, 4)


def _run_independent(
    req: TTestRequest,
    df: pd.DataFrame,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    if not req.group_col:
        raise _TTestInputError("独立样本 T 检验必须选择分组列。")
    subset, group_key, groups = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )
    result["group_col"] = req.group_col
    result["selected_groups"] = groups
    if len(groups) != 2:
        raise _TTestInputError(
            "独立样本 T 检验必须恰好选择 2 个分组，当前为 "
            + str(len(groups))
            + " 个。"
        )
    if group_key is None:
        raise _TTestInputError("分组过滤未生成有效分组列。")

    values = _numeric_values(subset, req.metric, "数值指标")
    work = subset.assign(__ttest_value__=pd.to_numeric(subset[req.metric], errors="coerce"))
    work = work.replace([np.inf, -np.inf], np.nan).dropna(subset=["__ttest_value__"])
    group_values = [
        work.loc[work[group_key] == group, "__ttest_value__"].to_numpy(dtype=float)
        for group in groups
    ]
    if len(values) == 0:
        raise _TTestInputError("所选指标的数值列没有有效数据。")
    if min(len(group_values[0]), len(group_values[1])) < 2:
        raise _TTestInputError("两个分组都至少需要 2 个有效样本。")

    first, second = group_values
    result["groups"] = [
        _summarize(groups[0], first),
        _summarize(groups[1], second),
    ]
    result["normality"] = [
        _normality(groups[0], first, req.alpha),
        _normality(groups[1], second, req.alpha),
    ]
    try:
        levene = sps.levene(first, second, center="mean")
        levene_p = float(levene.pvalue)
        result["levene"] = {
            "statistic": _safe_float(levene.statistic, 4),
            "p_value": _safe_float(levene_p, 6),
            "is_homogeneous": bool(levene_p >= req.alpha),
            "note": "方差齐（p >= alpha），推荐 Student t"
            if levene_p >= req.alpha
            else "方差不齐（p < alpha），推荐 Welch t",
        }
    except (ValueError, TypeError) as exc:
        result["levene"] = {
            "statistic": None,
            "p_value": None,
            "is_homogeneous": None,
            "note": "Levene 检验失败：" + str(exc),
        }

    difference = float(np.mean(first) - np.mean(second))
    var_first = float(np.var(first, ddof=1))
    var_second = float(np.var(second, ddof=1))
    n_first = len(first)
    n_second = len(second)
    pooled_var = ((n_first - 1) * var_first + (n_second - 1) * var_second) / (
        n_first + n_second - 2
    )
    pooled_sd = math.sqrt(pooled_var) if pooled_var >= 0 else None
    student_se = (
        pooled_sd * math.sqrt(1 / n_first + 1 / n_second)
        if pooled_sd is not None
        else None
    )
    student_df = n_first + n_second - 2
    welch_numerator = (var_first / n_first + var_second / n_second) ** 2
    welch_denominator = 0.0
    if n_first > 1:
        welch_denominator += (var_first / n_first) ** 2 / (n_first - 1)
    if n_second > 1:
        welch_denominator += (var_second / n_second) ** 2 / (n_second - 1)
    welch_df = (
        welch_numerator / welch_denominator if welch_denominator > 0 else None
    )
    welch_se = math.sqrt(var_first / n_first + var_second / n_second)

    student_test = sps.ttest_ind(
        first, second, equal_var=True, alternative=req.alternative
    )
    welch_test = sps.ttest_ind(
        first, second, equal_var=False, alternative=req.alternative
    )
    student_low, student_high = _confidence_interval(
        difference, student_se, float(student_df), req.alpha, req.alternative
    )
    welch_low, welch_high = _confidence_interval(
        difference, welch_se, welch_df, req.alpha, req.alternative
    )
    student_record = _statistic_result(
        "Student t-test",
        "t",
        student_test.statistic,
        student_test.pvalue,
        req.alpha,
        df=float(student_df),
        mean_difference=difference,
        ci_low=student_low,
        ci_high=student_high,
    )
    welch_record = _statistic_result(
        "Welch t-test",
        "t",
        welch_test.statistic,
        welch_test.pvalue,
        req.alpha,
        df=welch_df,
        mean_difference=difference,
        ci_low=welch_low,
        ci_high=welch_high,
    )
    result["parametric_tests"] = [student_record, welch_record]
    recommended = "student"
    if result["levene"] and result["levene"]["is_homogeneous"] is False:
        recommended = "welch"
    result["recommended_parametric"] = recommended
    result["parametric"] = welch_record if recommended == "welch" else student_record

    cohen_d, hedges_g = _cohen_hedges(difference, pooled_sd, n_first + n_second)
    result["effect_sizes"]["cohen_d"] = cohen_d
    result["effect_sizes"]["hedges_g"] = hedges_g
    if cohen_d is None:
        result["warnings"].append("合并标准差为 0，Cohen's d 与 Hedges' g 无法计算。")

    try:
        mann_whitney = sps.mannwhitneyu(
            first, second, alternative=req.alternative
        )
        rank_biserial = (
            2 * float(mann_whitney.statistic) / (n_first * n_second) - 1
        )
        result["nonparametric"] = _statistic_result(
            "Mann-Whitney U",
            "U",
            mann_whitney.statistic,
            mann_whitney.pvalue,
            req.alpha,
            mean_difference=difference,
        )
        result["effect_sizes"]["rank_biserial_r"] = _safe_float(
            rank_biserial, 4
        )
    except (ValueError, TypeError) as exc:
        result["warnings"].append("Mann-Whitney U 计算失败：" + str(exc))

    result["plot"] = {
        "type": "independent",
        "independent_groups": [
            {
                "name": groups[0],
                "mean": result["groups"][0]["mean"],
                "sd": result["groups"][0]["sd"],
                "values": _cap_values(first, 3000),
                "box": _box_summary(first),
            },
            {
                "name": groups[1],
                "mean": result["groups"][1]["mean"],
                "sd": result["groups"][1]["sd"],
                "values": _cap_values(second, 3000),
                "box": _box_summary(second),
            },
        ],
    }
    if result["parametric"] and result["parametric"]["p_value"] is None:
        result["error_detail"] = "两组数据无法形成有限的 t 统计量，请检查常量或退化数据。"
    return result


def _run_paired(
    req: TTestRequest,
    df: pd.DataFrame,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    first = _numeric_values(df, req.metric_a, "配对列 A")
    second = _numeric_values(df, req.metric_b, "配对列 B")
    if not req.metric_a or not req.metric_b or req.metric_a == req.metric_b:
        raise _TTestInputError("配对样本 T 检验需要两个不同的数值列。")
    if req.metric_a not in df.columns or req.metric_b not in df.columns:
        raise _TTestInputError("配对样本指定的列不存在。")
    paired = df[[req.metric_a, req.metric_b]].apply(pd.to_numeric, errors="coerce")
    paired = paired.replace([np.inf, -np.inf], np.nan).dropna()
    if len(paired) < 2:
        raise _TTestInputError("配对样本至少需要 2 对完整数据。")

    first = paired[req.metric_a].to_numpy(dtype=float)
    second = paired[req.metric_b].to_numpy(dtype=float)
    differences = first - second
    result["groups"] = [
        _summarize(req.metric_a, first),
        _summarize(req.metric_b, second),
    ]
    result["paired_difference"] = _summarize("A - B", differences)
    result["normality"] = [_normality("A - B", differences, req.alpha)]
    mean_difference = float(np.mean(differences))
    sd_difference = float(np.std(differences, ddof=1))
    standard_error = sd_difference / math.sqrt(len(differences))
    if sd_difference == 0:
        result["warnings"].append("配对差值全为 0 或为常量差值，效应量与 t 检验无法定义。")
        wilcoxon, warning = _wilcoxon(
            differences, req.alternative, req.alpha, "Wilcoxon 符号秩检验"
        )
        result["nonparametric"] = wilcoxon
        if warning:
            result["warnings"].append(warning)
        result["plot"] = _paired_plot(first, second, differences)
        result["error_detail"] = "配对差值为常量，无法完成配对 t 检验。"
        return result

    test = sps.ttest_rel(first, second, alternative=req.alternative)
    ci_low, ci_high = _confidence_interval(
        mean_difference,
        standard_error,
        float(len(differences) - 1),
        req.alpha,
        req.alternative,
    )
    record = _statistic_result(
        "Paired t-test",
        "t",
        test.statistic,
        test.pvalue,
        req.alpha,
        df=float(len(differences) - 1),
        mean_difference=mean_difference,
        ci_low=ci_low,
        ci_high=ci_high,
    )
    result["parametric"] = record
    result["parametric_tests"] = [record]
    result["recommended_parametric"] = "paired"
    result["effect_sizes"]["cohen_dz"] = _safe_float(
        mean_difference / sd_difference, 4
    )
    wilcoxon, warning = _wilcoxon(
        differences, req.alternative, req.alpha, "Wilcoxon 符号秩检验"
    )
    result["nonparametric"] = wilcoxon
    if warning:
        result["warnings"].append(warning)
    result["plot"] = _paired_plot(first, second, differences)
    return result


def _paired_plot(
    first: np.ndarray,
    second: np.ndarray,
    differences: np.ndarray,
) -> Dict[str, Any]:
    """配对散点最多展示 200 对，差值图使用全量。"""
    indices = np.arange(len(first))
    if len(indices) > 200:
        indices = np.linspace(0, len(indices) - 1, 200, dtype=int)
    return {
        "type": "paired",
        "paired_points": [
            [float(first[index]), float(second[index])] for index in indices
        ],
        "differences": _cap_values(differences, 3000),
        "difference_histogram": _histogram(differences),
    }


def _run_one_sample(
    req: TTestRequest,
    df: pd.DataFrame,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    if req.test_value is None:
        raise _TTestInputError("单样本 T 检验必须提供目标基准值 μ0。")
    values = _numeric_values(df, req.metric, "数值指标")
    if len(values) < 2:
        raise _TTestInputError("单样本 T 检验至少需要 2 个有效样本。")

    differences = values - float(req.test_value)
    result["groups"] = [_summarize(req.metric or "样本", values)]
    result["paired_difference"] = _summarize("x - μ0", differences)
    result["normality"] = [_normality(req.metric or "样本", values, req.alpha)]
    mean_difference = float(np.mean(values) - req.test_value)
    sd = float(np.std(values, ddof=1))
    standard_error = sd / math.sqrt(len(values))
    if sd == 0:
        result["warnings"].append("样本为常量，单样本 t 检验与 Cohen's d 无法定义。")
        wilcoxon, warning = _wilcoxon(
            differences, req.alternative, req.alpha, "Wilcoxon 符号秩检验"
        )
        result["nonparametric"] = wilcoxon
        if warning:
            result["warnings"].append(warning)
        result["plot"] = {
            "type": "one_sample",
            "values": _cap_values(values, 3000),
            "test_value": float(req.test_value),
            "difference_histogram": _histogram(differences),
        }
        result["error_detail"] = "样本为常量，无法完成单样本 t 检验。"
        return result

    test = sps.ttest_1samp(
        values, float(req.test_value), alternative=req.alternative
    )
    ci_low, ci_high = _confidence_interval(
        mean_difference,
        standard_error,
        float(len(values) - 1),
        req.alpha,
        req.alternative,
    )
    record = _statistic_result(
        "One-sample t-test",
        "t",
        test.statistic,
        test.pvalue,
        req.alpha,
        df=float(len(values) - 1),
        mean_difference=mean_difference,
        ci_low=ci_low,
        ci_high=ci_high,
    )
    result["parametric"] = record
    result["parametric_tests"] = [record]
    result["recommended_parametric"] = "one_sample"
    cohen_d = mean_difference / sd
    correction = 1 - 3 / (4 * len(values) - 9) if len(values) > 2 else 1.0
    result["effect_sizes"]["cohen_d"] = _safe_float(cohen_d, 4)
    result["effect_sizes"]["hedges_g"] = _safe_float(cohen_d * correction, 4)
    wilcoxon, warning = _wilcoxon(
        differences, req.alternative, req.alpha, "Wilcoxon 符号秩检验"
    )
    result["nonparametric"] = wilcoxon
    if warning:
        result["warnings"].append(warning)
    result["plot"] = {
        "type": "one_sample",
        "values": _cap_values(values, 3000),
        "test_value": float(req.test_value),
        "difference_histogram": _histogram(differences),
    }
    return result


def run_ttest(req: TTestRequest) -> Dict[str, Any]:
    """执行三类 T 检验工作台分析，返回 JSON 安全字典。"""
    result = _base_result(req)
    try:
        df, source = _load_stats_dataframe(req.file_id)
        result["source"] = source
        result["rows"] = int(len(df))
        if req.mode == "independent":
            result = _run_independent(req, df, result)
        elif req.mode == "paired":
            result = _run_paired(req, df, result)
        else:
            result = _run_one_sample(req, df, result)
    except _TTestInputError as exc:
        result["error_detail"] = str(exc)
    except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
        result["error_detail"] = "T 检验失败：" + str(exc)
    return sanitize_json(result)
