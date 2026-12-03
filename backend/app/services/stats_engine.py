"""深度统计分析引擎。

在原有数据体检 / 清洗流水线之上，提供四类可直接对接前端可视化的专业统计接口：
1. 回归与 R² 解释度分析（一元线性 / 二次多项式 / 多元 OLS / VIF / 随机森林重要性）
2. 组间差异、前提体检与效应量分析（Shapiro-Wilk / Levene / ANOVA / Kruskal-Wallis /
   对照组 FDR 校正两两比较 / Tukey HSD 紧凑字母标记 CLD）
3. 深度相关性分析（Pearson / Spearman 相关系数、P 值、r² 与显著性矩阵）
4. PCA 主成分降维与载荷分析（标准化、特征值、方差解释率、载荷、分组得分）

统一约定：
- 所有接口优先读取 tmp/{file_id}_cleaned.csv，缺失时回退 tmp/{file_id}_parsed.csv，
  再回退解析原始上传文件；group_col + selected_groups 先做数据子集过滤。
- 所有返回值经 sanitize_json 递归清洗，绝不返回 NaN / Inf / numpy 原生标量。
- 数据层面的异常（零方差、完全共线、样本量不足、奇异矩阵）一律转换为清晰的中文
  error_detail 或安全跳过，不向上抛出未处理的 500 错误。
"""
import math
import re
import warnings
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from fastapi import HTTPException
from scipy import stats as sps
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.multicomp import pairwise_tukeyhsd
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.outliers_influence import variance_inflation_factor

from app.core.config import get_tmp_dir
from app.schemas.stats import (
    CorrelationRequest,
    CorrelationResponse,
    DifferenceRequest,
    DifferenceResponse,
    PcaRequest,
    PcaResponse,
    RegressionRequest,
    RegressionResponse,
)
from app.services.cleaner import find_raw_file
from app.services.profiler import read_dataframe

ALPHA = 0.05
VIF_THRESHOLD = 10.0
MAX_CLD_GROUPS = 40
MAX_SCATTER_POINTS = 3000
MAX_SHAPIRO_SAMPLE = 5000
GROUP_KEY = "__stats_group__"


# ==================== 通用工具：JSON 清洗 / 数值转换 ====================


def sanitize_json(obj: Any) -> Any:
    """递归清洗任意对象，确保可被 FastAPI 安全序列化为标准 JSON。

    - NaN / Inf / -Inf -> None
    - numpy 标量 / 数组 -> Python 原生 int / float / list
    - pandas Timestamp / NaT / NA -> ISO 字符串或 None
    - 无法识别的对象 -> str(obj) 兜底
    """
    if obj is None:
        return None
    if obj is pd.NaT or obj is pd.NA:
        return None
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        value = float(obj)
        return value if math.isfinite(value) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return {str(key): sanitize_json(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple, set, np.ndarray)):
        return [sanitize_json(value) for value in obj]
    if isinstance(obj, (pd.Timestamp, datetime, date)):
        return obj.isoformat()
    if isinstance(obj, np.datetime64):
        return str(obj)
    try:
        value = float(obj)
    except (TypeError, ValueError):
        return str(obj)
    return value if math.isfinite(value) else None


def _safe_float(value: Any, digits: int = 4) -> Optional[float]:
    """安全转换为指定小数位的 Python float，NaN / Inf / 转换失败返回 None。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


def _sig_label(p_value: Optional[float]) -> str:
    """P 值 -> 显著性星号；无法计算时用 \"-\" 与不显著区分。"""
    if p_value is None or not math.isfinite(float(p_value)):
        return "-"
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return "ns"


def _corr_sig_label(p_value: Optional[float]) -> str:
    """相关性显著性标记：仅使用 * / ** / *** / 空串（不显著的维度留空）。"""
    if p_value is None or not math.isfinite(float(p_value)):
        return ""
    if p_value < 0.001:
        return "***"
    if p_value < 0.01:
        return "**"
    if p_value < 0.05:
        return "*"
    return ""


def _dedupe(items: Sequence[str]) -> List[str]:
    """按出现顺序去重（保持用户传入顺序）。"""
    return list(dict.fromkeys([str(item) for item in items]))


def _numeric_series(series: pd.Series) -> pd.Series:
    """转为数值并清除 ±Inf。"""
    return pd.to_numeric(series, errors="coerce").replace([np.inf, -np.inf], np.nan)


def _normalize_group_label(value: Any) -> str:
    """统一分组标签，避免数值列 1.0 与前端字符串 "1" 无法匹配。"""
    if value is None or pd.isna(value):
        return ""
    if isinstance(value, (bool, np.bool_)):
        return str(bool(value))
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if math.isfinite(number) and number.is_integer():
            return str(int(number))
        return str(number)
    text = str(value).strip()
    if re.fullmatch(r"[+-]?\d+\.0+", text):
        return str(int(float(text)))
    return text


def _cap_points(points: List[List[float]], limit: int = MAX_SCATTER_POINTS) -> List[List[float]]:
    """散点过多时等距降采样，避免响应体过大。"""
    if len(points) <= limit:
        return points
    indices = np.linspace(0, len(points) - 1, limit, dtype=int)
    return [points[int(index)] for index in indices]


# ==================== 数据加载与分组过滤 ====================


def _load_stats_dataframe(file_id: str) -> Tuple[pd.DataFrame, str]:
    """优先读取 cleaned -> parsed -> 原始文件。"""
    safe_id = Path(file_id).name
    tmp_dir = get_tmp_dir()
    cleaned_path = tmp_dir / (safe_id + "_cleaned.csv")
    parsed_path = tmp_dir / (safe_id + "_parsed.csv")

    try:
        if cleaned_path.exists() and cleaned_path.is_file():
            df = pd.read_csv(cleaned_path, encoding="utf-8-sig")
            return df.replace([np.inf, -np.inf], np.nan), "cleaned"
        if parsed_path.exists() and parsed_path.is_file():
            df = pd.read_csv(parsed_path, encoding="utf-8-sig")
            return df.replace([np.inf, -np.inf], np.nan), "parsed"
        raw_path = find_raw_file(file_id)
        df, _ = read_dataframe(raw_path.read_bytes(), raw_path.suffix.lower())
        return df.replace([np.inf, -np.inf], np.nan), "raw"
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="读取数据文件失败：" + str(exc))


def _group_key_for(df: pd.DataFrame) -> str:
    """生成不与现有列冲突的分组辅助列名。"""
    key = GROUP_KEY
    suffix = 2
    while key in df.columns:
        key = GROUP_KEY + str(suffix)
        suffix += 1
    return key


def _apply_group_filter(
    df: pd.DataFrame,
    group_col: Optional[str],
    selected_groups: Sequence[str],
) -> Tuple[pd.DataFrame, Optional[str], List[str]]:
    """按分组列与选中分组过滤数据子集，返回 (子集, 分组辅助列名, 生效分组顺序)。"""
    if not group_col:
        return df.copy(), None, []

    if group_col not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="指定的分组列 '" + group_col + "' 在数据表中不存在。可选列：" + str(list(df.columns)),
        )

    key = _group_key_for(df)
    work = df.copy()
    work[key] = work[group_col].map(_normalize_group_label)
    valid_mask = (
        work[group_col].notna()
        & (work[key] != "")
        & (work[key].str.lower() != "nan")
        & (work[key].str.lower() != "none")
    )
    work = work[valid_mask]

    available = list(dict.fromkeys(work[key].tolist()))
    if not available:
        raise HTTPException(status_code=400, detail="分组列 '" + group_col + "' 中无有效分组数据。")

    if selected_groups:
        available_set = set(available)
        ordered = [
            group
            for group in _dedupe([str(item).strip() for item in selected_groups])
            if group in available_set
        ]
        if not ordered:
            raise HTTPException(
                status_code=400,
                detail="所选分组 (selected_groups) 在数据表中均未匹配到记录。",
            )
    else:
        ordered = available

    subset = work[work[key].isin(ordered)].copy()
    return subset, key, ordered


# ==================== 一元 / 多元回归 ====================


def _fmt_signed(term: float, suffix: str, first: bool) -> str:
    """格式化带符号的公式项，如 -1.2300x / + 4.5600。"""
    if first:
        return format(term, ".4f") + suffix
    sign = "+" if term >= 0 else "-"
    return sign + " " + format(abs(term), ".4f") + suffix


def _linear_formula(slope: float, intercept: float) -> str:
    return "y = " + _fmt_signed(slope, "x", True) + " " + _fmt_signed(intercept, "", False)


def _quadratic_formula(a: float, b: float, c: float) -> str:
    return (
        "y = "
        + _fmt_signed(a, "x²", True)
        + " "
        + _fmt_signed(b, "x", False)
        + " "
        + _fmt_signed(c, "", False)
    )


def _fit_univariate_linear(x: np.ndarray, y: np.ndarray) -> Optional[Dict[str, Any]]:
    """一元线性回归（scipy.linregress），返回 R²、调整 R²、RMSE、P 值与直线端点。"""
    n = len(x)
    if n < 3 or float(np.std(x)) == 0:
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = sps.linregress(x, y)
        y_hat = fit.intercept + fit.slope * x
        rmse = float(np.sqrt(np.mean((y - y_hat) ** 2)))
        r2 = float(fit.rvalue ** 2)
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - 2)
        x_min = float(np.min(x))
        x_max = float(np.max(x))
        points = [
            [_safe_float(x_min, 6), _safe_float(fit.intercept + fit.slope * x_min, 6)],
            [_safe_float(x_max, 6), _safe_float(fit.intercept + fit.slope * x_max, 6)],
        ]
    return {
        "r2": _safe_float(r2, 6),
        "adj_r2": _safe_float(adj_r2, 6),
        "rmse": _safe_float(rmse, 6),
        "p_value": _safe_float(fit.pvalue, 6),
        "formula": _linear_formula(float(fit.slope), float(fit.intercept)),
        "slope": _safe_float(fit.slope, 6),
        "intercept": _safe_float(fit.intercept, 6),
        "points": [point for point in points if point[0] is not None and point[1] is not None],
    }


def _fit_univariate_quadratic(x: np.ndarray, y: np.ndarray) -> Optional[Dict[str, Any]]:
    """二次多项式回归（OLS + x²），返回 R²、调整 R²、RMSE、P 值与 80 点拟合曲线。"""
    n = len(x)
    if n < 4 or float(np.std(x)) == 0:
        return None
    exog = sm.add_constant(np.column_stack([x, x ** 2]), has_constant="add")
    if np.linalg.matrix_rank(exog) < exog.shape[1]:
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = sm.OLS(y, exog).fit()
        y_hat = model.predict(exog)
        rmse = float(np.sqrt(np.mean((y - y_hat) ** 2)))
        coef_quad = float(model.params[2])
        coef_linear = float(model.params[1])
        coef_const = float(model.params[0])
        grid_x = np.linspace(float(np.min(x)), float(np.max(x)), 80)
        grid_y = coef_quad * grid_x ** 2 + coef_linear * grid_x + coef_const
        points = [
            [_safe_float(grid_x[index], 6), _safe_float(grid_y[index], 6)]
            for index in range(len(grid_x))
        ]
    return {
        "r2": _safe_float(model.rsquared, 6),
        "adj_r2": _safe_float(model.rsquared_adj, 6),
        "rmse": _safe_float(rmse, 6),
        "p_value": _safe_float(model.f_pvalue, 6),
        "formula": _quadratic_formula(coef_quad, coef_linear, coef_const),
        "slope": _safe_float(coef_linear, 6),
        "intercept": _safe_float(coef_const, 6),
        "points": [
            point for point in points if point[0] is not None and point[1] is not None
        ],
    }


def _vif_map(design: pd.DataFrame, features: List[str]) -> Tuple[Dict[str, Optional[float]], bool]:
    """基于含常数项设计矩阵计算各变量 VIF；单自变量时固定为 1.0。"""
    if len(features) == 1:
        return {features[0]: 1.0}, False

    values = design.to_numpy(dtype=float)
    result: Dict[str, Optional[float]] = {}
    has_warning = False
    for offset, name in enumerate(features, start=1):
        value: Optional[float] = None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                raw_value = float(variance_inflation_factor(values, offset))
            if math.isfinite(raw_value):
                value = raw_value
        except Exception:
            value = None
        result[name] = _safe_float(value, 4)
        if value is not None and value > VIF_THRESHOLD:
            has_warning = True
    return result, has_warning


def _fit_multiple_ols(
    data: pd.DataFrame, target: str, features: List[str]
) -> Dict[str, Any]:
    """多元线性回归：整体指标、系数表（含 VIF）、回归诊断散点。"""
    x_values = data[features].to_numpy(dtype=float)
    y_values = data[target].to_numpy(dtype=float)

    design = pd.DataFrame(x_values, columns=features)
    design.insert(0, "const", 1.0)
    design_values = design.to_numpy(dtype=float)

    if np.linalg.matrix_rank(design_values) < design.shape[1]:
        return {
            "model": None,
            "coefficients": [],
            "actual_vs_predicted": [],
            "residuals": [],
            "collinearity_warning": False,
            "error_detail": (
                "自变量之间存在完全共线性（设计矩阵秩亏），无法稳定估计 OLS 系数。"
                "请移除重复或线性组合的自变量后重试。"
            ),
        }

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = sm.OLS(y_values, design_values).fit()
        predicted = model.predict(design_values)
        residual = y_values - predicted
        rmse = float(np.sqrt(np.mean(residual ** 2)))
        vif_values, has_vif_warning = _vif_map(design, features)

    coefficients: List[Dict[str, Any]] = []
    for index, name in enumerate(["const"] + features):
        vif_value = None if name == "const" else vif_values.get(name)
        coefficients.append(
            {
                "variable": name,
                "coef": _safe_float(model.params[index], 6),
                "std_err": _safe_float(model.bse[index], 6),
                "t_stat": _safe_float(model.tvalues[index], 4),
                "p_value": _safe_float(model.pvalues[index], 6),
                "vif": vif_value,
                "collinearity_warning": bool(
                    vif_value is not None and vif_value > VIF_THRESHOLD
                ),
            }
        )

    actual_vs_predicted = _cap_points(
        [
            [_safe_float(y_values[index], 6), _safe_float(predicted[index], 6)]
            for index in range(len(y_values))
        ]
    )
    residual_points = _cap_points(
        [
            [_safe_float(predicted[index], 6), _safe_float(residual[index], 6)]
            for index in range(len(residual))
        ]
    )

    return {
        "model": {
            "r2": _safe_float(model.rsquared, 6),
            "adj_r2": _safe_float(model.rsquared_adj, 6),
            "f_stat": _safe_float(model.fvalue, 4),
            "f_pvalue": _safe_float(model.f_pvalue, 6),
            "rmse": _safe_float(rmse, 6),
            "aic": _safe_float(model.aic, 4),
            "n_obs": int(len(y_values)),
            "df_model": _safe_float(model.df_model, 2),
            "df_resid": _safe_float(model.df_resid, 2),
            "condition_number": _safe_float(model.condition_number, 4),
        },
        "coefficients": coefficients,
        "actual_vs_predicted": actual_vs_predicted,
        "residuals": residual_points,
        "collinearity_warning": bool(has_vif_warning),
        "error_detail": None,
    }


def run_regression(req: RegressionRequest) -> Dict[str, Any]:
    """回归与 R² 解释度分析。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, _group_key, selected = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )

    result: Dict[str, Any] = {
        "file_id": req.file_id,
        "source": source,
        "rows": int(len(subset)),
        "n_obs": 0,
        "target_y": req.target_y,
        "feature_xs": list(req.feature_xs),
        "group_col": req.group_col,
        "selected_groups": selected if req.group_col else [],
        "univariate": None,
        "multiple": {
            "model": None,
            "coefficients": [],
            "actual_vs_predicted": [],
            "residuals": [],
            "collinearity_warning": False,
            "error_detail": None,
        },
        "feature_importances": [],
        "warnings": [],
        "error_detail": None,
    }
    notices: List[str] = result["warnings"]

    try:
        required = _dedupe([req.target_y] + list(req.feature_xs))
        missing = [name for name in required if name not in subset.columns]
        if missing:
            raise HTTPException(
                status_code=400,
                detail="以下列在数据表中不存在：" + str(missing) + "。可选列：" + str(list(subset.columns)),
            )
        if req.target_y in req.feature_xs:
            result["error_detail"] = "因变量 target_y 不能同时作为自变量出现在 feature_xs 中。"
            return sanitize_json(result)

        features = _dedupe([name for name in req.feature_xs if name != req.target_y])
        if not features:
            result["error_detail"] = "请至少提供一个有效的自变量 (feature_xs)。"
            return sanitize_json(result)

        data = pd.DataFrame({req.target_y: _numeric_series(subset[req.target_y])})
        for name in features:
            data[name] = _numeric_series(subset[name])
        data = data.replace([np.inf, -np.inf], np.nan).dropna()
        n_obs = int(len(data))
        result["n_obs"] = n_obs

        if n_obs < 3:
            result["error_detail"] = (
                "有效完整样本量不足（n=" + str(n_obs) + "），至少需要 3 行因变量与自变量均为数值的数据。"
            )
            return sanitize_json(result)

        if float(data[req.target_y].std(ddof=1)) <= 0:
            result["error_detail"] = (
                "因变量 '" + req.target_y + "' 方差为 0（常数），无法进行回归分析。"
            )
            return sanitize_json(result)

        kept: List[str] = []
        for name in features:
            if float(data[name].std(ddof=1)) <= 0:
                notices.append("自变量 '" + name + "' 方差为 0（常数），已从回归模型中剔除。")
            else:
                kept.append(name)

        if not kept:
            result["error_detail"] = "所有自变量均为常数（零方差），无法进行回归分析。"
            return sanitize_json(result)
        result["feature_xs"] = kept

        x_values = data[kept[0]].to_numpy(dtype=float)
        y_values = data[req.target_y].to_numpy(dtype=float)

        if len(kept) == 1:
            linear_fit = _fit_univariate_linear(x_values, y_values)
            quadratic_fit = _fit_univariate_quadratic(x_values, y_values)
            univariate_error = None
            if linear_fit is None:
                univariate_error = "一元线性拟合失败：有效样本量不足或自变量方差为 0。"
            if quadratic_fit is None:
                univariate_error = (
                    "二次多项式拟合失败：至少需要 4 个有效样本且自变量方差大于 0。"
                )
            result["univariate"] = {
                "x": kept[0],
                "linear": linear_fit,
                "quadratic": quadratic_fit,
                "error_detail": univariate_error,
            }

        if n_obs > len(kept) + 1:
            result["multiple"] = _fit_multiple_ols(data, req.target_y, kept)
        else:
            result["multiple"]["error_detail"] = (
                "有效样本量不足：n="
                + str(n_obs)
                + "，自变量个数="
                + str(len(kept))
                + "，OLS 至少需要 n > k+1（即 n ≥ k+2）才能保留残差自由度。"
            )

        if len(kept) >= 2:
            try:
                forest = RandomForestRegressor(n_estimators=50, random_state=42)
                forest.fit(data[kept].to_numpy(dtype=float), y_values)
                result["feature_importances"] = [
                    {
                        "variable": name,
                        "importance": _safe_float(float(importance) * 100.0, 4),
                    }
                    for name, importance in zip(kept, forest.feature_importances_)
                ]
            except Exception as exc:
                notices.append("随机森林特征重要性计算失败：" + str(exc))

        if result["multiple"]["collinearity_warning"]:
            notices.append(
                "检测到 VIF > 10 的自变量，存在较强多重共线性，建议剔除冗余变量或改用岭回归。"
            )
    except HTTPException:
        raise
    except Exception as exc:
        result["error_detail"] = "回归分析执行失败：" + str(exc)

    return sanitize_json(result)


# ==================== 组间差异：前提体检 / ANOVA / 事后比较 / CLD ====================


def _describe_group(name: str, values: np.ndarray) -> Dict[str, Any]:
    """单组描述统计。"""
    count = int(len(values))
    if count == 0:
        return {
            "group": name,
            "n": 0,
            "mean": None,
            "sd": None,
            "median": None,
            "q1": None,
            "q3": None,
            "min": None,
            "max": None,
        }
    q1, median, q3 = np.percentile(values, [25, 50, 75])
    sd_value = float(np.std(values, ddof=1)) if count > 1 else None
    return {
        "group": name,
        "n": count,
        "mean": _safe_float(np.mean(values), 4),
        "sd": _safe_float(sd_value, 4),
        "median": _safe_float(median, 4),
        "q1": _safe_float(q1, 4),
        "q3": _safe_float(q3, 4),
        "min": _safe_float(np.min(values), 4),
        "max": _safe_float(np.max(values), 4),
    }


def _shapiro_item(name: str, values: np.ndarray) -> Dict[str, Any]:
    """单组 Shapiro-Wilk 正态性检验（n < 3 跳过；n > 5000 固定种子降采样）。"""
    count = int(len(values))
    if count < 3:
        return {
            "group": name,
            "n": count,
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "note": "有效样本量 < 3，已跳过正态性检验",
        }
    sample = values
    if count > MAX_SHAPIRO_SAMPLE:
        rng = np.random.default_rng(42)
        sample = rng.choice(values, size=MAX_SHAPIRO_SAMPLE, replace=False)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            statistic, p_value = sps.shapiro(sample)
        if not math.isfinite(float(p_value)):
            raise ValueError("P 值非有限值")
        is_normal = bool(float(p_value) >= ALPHA)
        return {
            "group": name,
            "n": count,
            "statistic": _safe_float(statistic, 4),
            "p_value": _safe_float(p_value, 6),
            "is_normal": is_normal,
            "note": "满足正态性" if is_normal else "偏离正态分布",
        }
    except Exception as exc:
        return {
            "group": name,
            "n": count,
            "statistic": None,
            "p_value": None,
            "is_normal": None,
            "note": "正态性检验失败：" + str(exc),
        }


def _build_recommendation(
    all_normal: Optional[bool], homogeneous: Optional[bool]
) -> str:
    """依据正态性与方差齐性体检结果生成方法建议。"""
    if all_normal is False and homogeneous is False:
        return (
            "数据既不满足正态性假设，也方差不齐；建议以 Kruskal-Wallis 与 "
            "Mann-Whitney U 非参数检验结果作为主要结论。"
        )
    if homogeneous is False:
        return "数据方差不齐，建议关注 Welch's 检验或非参数检验结果。"
    if all_normal is False:
        return "部分分组未通过 Shapiro-Wilk 正态性检验，建议优先参考 Kruskal-Wallis 非参数检验结果。"
    if all_normal is None:
        return (
            "部分分组有效样本量不足（n < 3），正态性无法完整评估；"
            "建议结合方差齐性结果谨慎解释参数检验结论。"
        )
    if homogeneous is None:
        return "正态性假设满足，但方差齐性无法检验；建议同时参考 Welch's 检验结果。"
    return (
        "正态性与方差齐性假设基本满足（p ≥ 0.05），建议采用单因素 ANOVA 与 "
        "Tukey HSD 事后多重比较结果。"
    )


def _column_to_letters(index: int) -> str:
    """0 -> a, 25 -> z, 26 -> aa ..."""
    letters = ""
    position = index
    while True:
        letters = chr(ord("a") + position % 26) + letters
        position = position // 26 - 1
        if position < 0:
            break
    return letters


def _absorb_columns(columns: List[set]) -> List[set]:
    """紧凑字母显示（CLD）的列吸收：去重并删除被其它列真包含的子集列。"""
    unique: List[set] = []
    seen = set()
    for column in columns:
        if not column:
            continue
        key = tuple(sorted(column))
        if key in seen:
            continue
        seen.add(key)
        unique.append(column)

    kept: List[set] = []
    for index, column in enumerate(unique):
        is_subset = any(
            index != other_index and column < other
            for other_index, other in enumerate(unique)
        )
        if not is_subset:
            kept.append(column)
    return kept


def _compact_letter_display(
    names: List[str], means: List[float], sig_diff: List[List[bool]]
) -> Tuple[List[str], Dict[str, str]]:
    """Piepho insert-and-absorb 紧凑字母标记算法。

    columns 初始为全体分组；对每一对显著不同的分组，在同时包含二者的列中
    分别删去其中一个分组，得到两个候选列；随后吸收被真包含的子集列。
    最终每列的字母即该列内所有分组共享的字母，一个分组可拥有多个字母（如 ab）。
    分组按均值降序排列，字母按列中最高均值分组的位置依次分配。
    """
    size = len(names)
    order = sorted(range(size), key=lambda index: (-means[index], index))
    ordered_names = [names[index] for index in order]
    ordered_sig = [
        [bool(sig_diff[order[row]][order[column]]) for column in range(size)]
        for row in range(size)
    ]

    columns: List[set] = [set(range(size))]
    for left in range(size):
        for right in range(left + 1, size):
            if not ordered_sig[left][right]:
                continue
            split_columns: List[set] = []
            for column in columns:
                if left in column and right in column:
                    without_left = column - {left}
                    without_right = column - {right}
                    if without_left:
                        split_columns.append(without_left)
                    if without_right:
                        split_columns.append(without_right)
                else:
                    split_columns.append(column)
            columns = _absorb_columns(split_columns)

    columns = _absorb_columns(columns)
    columns.sort(key=lambda column: (min(column), -len(column)))

    letters_by_position: Dict[int, List[str]] = {position: [] for position in range(size)}
    for column_index, column in enumerate(columns):
        letter = _column_to_letters(column_index)
        for member in column:
            letters_by_position[member].append(letter)

    display: Dict[str, str] = {}
    for position, name in enumerate(ordered_names):
        display[name] = "".join(letters_by_position[position]) or "a"
    return ordered_names, display


def _run_tukey_cld(
    group_names: List[str], group_values: List[np.ndarray], alpha: float = ALPHA
) -> Dict[str, Any]:
    """Tukey HSD 两两比较 + 紧凑字母标记。"""
    group_count = len(group_names)
    if group_count < 2:
        return {
            "available": False,
            "method": "Tukey HSD",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "有效分组不足 2 个，无法执行 Tukey HSD。",
        }
    if group_count > MAX_CLD_GROUPS:
        return {
            "available": False,
            "method": "Tukey HSD",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "有效分组数超过 " + str(MAX_CLD_GROUPS) + " 个，已跳过 Tukey HSD 字母标记。",
        }
    if any(len(values) < 2 for values in group_values):
        return {
            "available": False,
            "method": "Tukey HSD",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "部分分组有效样本量 < 2，已跳过 Tukey HSD 字母标记。",
        }

    try:
        endog = np.concatenate([np.asarray(values, dtype=float) for values in group_values])
        labels = np.concatenate(
            [
                np.array([name] * len(values), dtype=object)
                for name, values in zip(group_names, group_values)
            ]
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tukey = pairwise_tukeyhsd(endog, labels, alpha=alpha)
        tukey_names = [str(name) for name in tukey.groupsunique]
        size = len(tukey_names)
        means = {
            name: float(np.mean(values)) for name, values in zip(group_names, group_values)
        }
        counts = {
            name: int(len(values)) for name, values in zip(group_names, group_values)
        }

        # statsmodels 的 pvalues 是长度 k*(k-1)/2 的一维数组，
        # 顺序为 (0,1), (0,2), ..., (0,k-1), (1,2), ... 即按行优先的上三角展开。
        raw_pvalues = np.asarray(tukey.pvalues, dtype=float).ravel()
        pair_positions: List[Tuple[int, int]] = [
            (row, column) for row in range(size) for column in range(row + 1, size)
        ]
        pair_p: Dict[Tuple[int, int], Optional[float]] = {}
        sig_diff = [[False] * size for _ in range(size)]
        for position, (row, column) in enumerate(pair_positions):
            value = float(raw_pvalues[position]) if position < len(raw_pvalues) else float("nan")
            adjusted = value if math.isfinite(value) else None
            pair_p[(row, column)] = adjusted
            if adjusted is not None and adjusted < alpha:
                sig_diff[row][column] = True
                sig_diff[column][row] = True

        pairwise: List[Dict[str, Any]] = []
        for row in range(size):
            for column in range(row + 1, size):
                raw_p = pair_p.get((row, column))
                pairwise.append(
                    {
                        "group1": tukey_names[row],
                        "group2": tukey_names[column],
                        "meandiff": _safe_float(
                            means.get(tukey_names[column], np.nan)
                            - means.get(tukey_names[row], np.nan),
                            4,
                        ),
                        "p_adj": _safe_float(raw_p, 6),
                        "reject": bool(raw_p is not None and raw_p < alpha),
                        "sig_label": _sig_label(raw_p),
                    }
                )

        ordered_names, display = _compact_letter_display(
            tukey_names, [means.get(name, 0.0) for name in tukey_names], sig_diff
        )
        groups = [
            {
                "group": name,
                "mean": _safe_float(means.get(name), 4),
                "n": counts.get(name, 0),
                "letters": display.get(name, ""),
            }
            for name in ordered_names
        ]
        return {
            "available": True,
            "method": "Tukey HSD",
            "alpha": alpha,
            "groups": groups,
            "pairwise": pairwise,
            "note": "字母相同表示组间差异不显著（Tukey HSD，α = " + str(alpha) + "）。",
        }
    except Exception as exc:
        return {
            "available": False,
            "method": "Tukey HSD",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "Tukey HSD 计算失败：" + str(exc),
        }


def _run_welch_anova(
    group_values: List[np.ndarray], homogeneous: Optional[bool]
) -> Optional[Dict[str, Any]]:
    """计算 Welch ANOVA；样本不足或数值失败时返回 None。"""
    if len(group_values) < 2 or any(len(values) < 2 for values in group_values):
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            reference = anova_oneway(group_values, use_var="unequal")
        p_value = float(reference.pvalue)
        if homogeneous is False:
            note = (
                "Levene 检验提示方差不齐，Welch ANOVA 不要求各组方差相等，"
                "建议与 Kruskal-Wallis 结果交叉参考。"
            )
        elif homogeneous is None:
            note = (
                "方差齐性无法完整判断，Welch ANOVA 可作为不依赖等方差的参考。"
            )
        else:
            note = "Welch ANOVA 不要求各组方差相等，可与经典单因素 ANOVA 对照参考。"
        return {
            "f_stat": _safe_float(reference.statistic, 4),
            "df_num": _safe_float(reference.df_num, 4),
            "df_denom": _safe_float(reference.df_denom, 4),
            "p_value": _safe_float(p_value, 6),
            "is_significant": bool(math.isfinite(p_value) and p_value < ALPHA),
            "note": note,
        }
    except Exception:
        return None


def _run_dunn_cld(
    group_names: List[str],
    group_values: List[np.ndarray],
    alpha: float = ALPHA,
) -> Dict[str, Any]:
    """Dunn 两两秩比较（tie 校正 + BH-FDR）与紧凑字母标记。"""
    group_count = len(group_names)
    if group_count < 2:
        return {
            "available": False,
            "method": "Dunn (BH-FDR)",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "有效分组不足 2 个，无法执行 Dunn 检验。",
        }
    if group_count > MAX_CLD_GROUPS:
        return {
            "available": False,
            "method": "Dunn (BH-FDR)",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "有效分组数超过 "
            + str(MAX_CLD_GROUPS)
            + " 个，已跳过 Dunn 检验。",
        }
    if any(len(values) < 2 for values in group_values):
        return {
            "available": False,
            "method": "Dunn (BH-FDR)",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "部分分组有效样本量 n<2，已跳过 Dunn 检验。",
        }

    try:
        combined = np.concatenate([np.asarray(values, dtype=float) for values in group_values])
        total = int(len(combined))
        ranks = sps.rankdata(combined, method="average")
        _, tie_counts = np.unique(combined, return_counts=True)
        tie_term = float(np.sum(tie_counts**3 - tie_counts))
        rank_variance = total * (total + 1) / 12.0
        if total > 1:
            rank_variance -= tie_term / (12.0 * (total - 1))
        if rank_variance <= 0:
            raise ValueError("tie 校正后秩方差非正")

        offsets = np.cumsum([0] + [len(values) for values in group_values[:-1]])
        mean_ranks = [
            float(ranks[int(offset) : int(offset) + len(values)].mean())
            for offset, values in zip(offsets, group_values)
        ]
        means = [float(np.mean(values)) for values in group_values]

        pair_positions: List[Tuple[int, int]] = [
            (left, right)
            for left in range(group_count)
            for right in range(left + 1, group_count)
        ]
        raw_p_values: List[float] = []
        for left, right in pair_positions:
            denominator = math.sqrt(
                rank_variance
                * (
                    1.0 / len(group_values[left])
                    + 1.0 / len(group_values[right])
                )
            )
            z_value = (mean_ranks[left] - mean_ranks[right]) / denominator
            raw_p_values.append(float(2.0 * sps.norm.sf(abs(z_value))))

        adjusted = multipletests(raw_p_values, alpha=alpha, method="fdr_bh")[1]
        sig_diff = [[False] * group_count for _ in range(group_count)]
        pairwise: List[Dict[str, Any]] = []
        for (left, right), p_adj in zip(pair_positions, adjusted):
            adjusted_value = float(p_adj)
            is_significant = bool(adjusted_value < alpha)
            sig_diff[left][right] = is_significant
            sig_diff[right][left] = is_significant
            pairwise.append(
                {
                    "group1": group_names[left],
                    "group2": group_names[right],
                    "meandiff": _safe_float(means[right] - means[left], 4),
                    "p_adj": _safe_float(adjusted_value, 6),
                    "reject": is_significant,
                    "sig_label": _sig_label(adjusted_value),
                }
            )

        ordered_names, display = _compact_letter_display(
            group_names, means, sig_diff
        )
        groups = [
            {
                "group": name,
                "mean": _safe_float(means[group_names.index(name)], 4),
                "n": int(len(group_values[group_names.index(name)])),
                "letters": display.get(name, ""),
            }
            for name in ordered_names
        ]
        return {
            "available": True,
            "method": "Dunn (BH-FDR)",
            "alpha": alpha,
            "groups": groups,
            "pairwise": pairwise,
            "note": "Dunn 两两秩比较含结（tie）校正，P 值经 Benjamini-Hochberg FDR 校正；字母相同表示差异不显著。",
        }
    except Exception as exc:
        return {
            "available": False,
            "method": "Dunn (BH-FDR)",
            "alpha": alpha,
            "groups": [],
            "pairwise": [],
            "note": "Dunn 检验计算失败：" + str(exc),
        }


def run_difference(req: DifferenceRequest) -> Dict[str, Any]:
    """组间差异、前提假设体检与效应量分析。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, group_key, selected = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )

    result: Dict[str, Any] = {
        "file_id": req.file_id,
        "source": source,
        "rows": int(len(subset)),
        "group_col": req.group_col,
        "selected_groups": selected if req.group_col else [],
        "metric": req.metric,
        "control_group": None,
        "test_mode": req.test_mode,
        "test_mode_used": None,
        "descriptives": [],
        "assumptions": {
            "normality": {"tests": [], "all_normal": None, "skipped_groups": [], "note": ""},
            "levene": {"stat": None, "p_value": None, "is_homogeneous": None, "note": ""},
            "recommendation": "",
        },
        "anova": {
            "f_stat": None,
            "p_value": None,
            "eta_squared": None,
            "df_between": None,
            "df_within": None,
            "is_significant": None,
            "note": "",
        },
        "kruskal": {"h_stat": None, "p_value": None, "is_significant": None, "note": ""},
        "posthoc": {
            "method": "",
            "control_group": None,
            "control_mean": None,
            "control_sd": None,
            "control_median": None,
            "alpha": ALPHA,
            "comparisons": [],
            "note": "",
        },
        "cld": {"available": False, "method": "Tukey HSD", "alpha": ALPHA, "groups": [], "pairwise": [], "note": ""},
        "welch_anova": None,
        "dunn_cld": None,
        "warnings": [],
        "error_detail": None,
    }
    notices: List[str] = result["warnings"]

    try:
        if req.metric not in subset.columns:
            raise HTTPException(
                status_code=400,
                detail="指标列 '" + req.metric + "' 在数据表中不存在。可选列：" + str(list(subset.columns)),
            )
        if group_key is None:
            result["error_detail"] = "组间差异分析必须提供有效的分组列 (group_col)。"
            return sanitize_json(result)

        group_names: List[str] = []
        group_values: List[np.ndarray] = []
        for name in selected:
            mask = subset[group_key].astype(str) == name
            values = (
                _numeric_series(subset.loc[mask, req.metric])
                .dropna()
                .to_numpy(dtype=float)
            )
            if len(values) == 0:
                notices.append("分组 '" + name + "' 在指标 '" + req.metric + "' 上没有有效数值，已跳过。")
                continue
            group_names.append(name)
            group_values.append(values)

        if len(group_names) < 2:
            result["error_detail"] = (
                "有效分组不足 2 个（每个分组至少需要 1 个数值样本），无法进行组间差异分析。"
            )
            return sanitize_json(result)

        result["selected_groups"] = group_names
        descriptives = [
            _describe_group(name, values) for name, values in zip(group_names, group_values)
        ]
        result["descriptives"] = descriptives

        normality_tests: List[Dict[str, Any]] = []
        skipped: List[str] = []
        for name, values in zip(group_names, group_values):
            item = _shapiro_item(name, values)
            normality_tests.append(item)
            if item["is_normal"] is None:
                skipped.append(name)
        tested = [item for item in normality_tests if item["is_normal"] is not None]
        all_normal: Optional[bool] = None
        if tested:
            all_normal = all(item["is_normal"] for item in tested)
        if skipped:
            normality_note = "以下分组样本量不足或检验失败，未纳入正态性判定：" + "、".join(skipped)
        elif all_normal:
            normality_note = "所有分组均满足正态性假设（Shapiro-Wilk p ≥ 0.05）。"
        else:
            normality_note = "至少一个分组未通过正态性检验（Shapiro-Wilk p < 0.05）。"
        result["assumptions"]["normality"] = {
            "tests": normality_tests,
            "all_normal": all_normal,
            "skipped_groups": skipped,
            "note": normality_note,
        }

        levene_groups = [values for values in group_values if len(values) >= 2]
        if len(levene_groups) >= 2 and any(float(np.std(values)) > 0 for values in levene_groups):
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    levene_stat, levene_p = sps.levene(*levene_groups, center="mean")
                homogeneous = bool(math.isfinite(float(levene_p)) and float(levene_p) >= ALPHA)
                result["assumptions"]["levene"] = {
                    "stat": _safe_float(levene_stat, 4),
                    "p_value": _safe_float(levene_p, 6),
                    "is_homogeneous": homogeneous,
                    "note": (
                        "方差齐性成立（p ≥ 0.05）。"
                        if homogeneous
                        else "方差齐性不成立（p < 0.05），建议参考 Welch's 检验。"
                    ),
                }
            except Exception as exc:
                result["assumptions"]["levene"] = {
                    "stat": None,
                    "p_value": None,
                    "is_homogeneous": None,
                    "note": "Levene 方差齐性检验失败：" + str(exc),
                }
        else:
            result["assumptions"]["levene"] = {
                "stat": None,
                "p_value": None,
                "is_homogeneous": None,
                "note": "各分组有效样本量不足或全部为常数，无法执行 Levene 检验。",
            }

        homogeneous = result["assumptions"]["levene"]["is_homogeneous"]
        result["assumptions"]["recommendation"] = _build_recommendation(all_normal, homogeneous)

        if req.test_mode == "auto":
            nonparametric = (all_normal is False) or (homogeneous is False)
            mode_used = "nonparametric" if nonparametric else "parametric"
        else:
            mode_used = req.test_mode
        result["test_mode_used"] = mode_used

        total_count = int(sum(len(values) for values in group_values))
        df_between = len(group_names) - 1
        df_within = total_count - len(group_names)
        grand_mean = float(np.concatenate(group_values).mean())
        ss_between = float(
            sum(len(values) * (float(np.mean(values)) - grand_mean) ** 2 for values in group_values)
        )
        ss_within = float(
            sum(float(np.sum((values - float(np.mean(values))) ** 2)) for values in group_values)
        )
        ss_total = ss_between + ss_within
        result["anova"]["df_between"] = df_between
        result["anova"]["df_within"] = df_within

        if ss_total > 0 and df_within >= 1:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    f_stat, f_p = sps.f_oneway(*group_values)
                eta_squared = ss_between / ss_total
                result["anova"] = {
                    "f_stat": _safe_float(f_stat, 4),
                    "p_value": _safe_float(f_p, 6),
                    "eta_squared": _safe_float(eta_squared, 6),
                    "df_between": df_between,
                    "df_within": df_within,
                    "is_significant": bool(
                        math.isfinite(float(f_p)) and float(f_p) < ALPHA
                    ),
                    "note": "η² = SS_between / SS_total，用于衡量分组因素的效应大小。",
                }
            except Exception as exc:
                result["anova"]["note"] = "单因素 ANOVA 计算失败：" + str(exc)
        elif df_within < 1:
            result["anova"]["eta_squared"] = None
            result["anova"]["note"] = (
                "每组仅 1 个有效观测，组内自由度为 0，无法计算 ANOVA 与 η²。"
            )
        else:
            result["anova"]["note"] = "所有观测值完全一致（总平方和为 0），无法计算 ANOVA。"

        result["welch_anova"] = _run_welch_anova(group_values, homogeneous)

        if ss_total > 0:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    h_stat, h_p = sps.kruskal(*group_values)
                result["kruskal"] = {
                    "h_stat": _safe_float(h_stat, 4),
                    "p_value": _safe_float(h_p, 6),
                    "is_significant": bool(
                        math.isfinite(float(h_p)) and float(h_p) < ALPHA
                    ),
                    "note": "Kruskal-Wallis 秩和检验，不依赖正态性假设。",
                }
            except Exception as exc:
                result["kruskal"]["note"] = "Kruskal-Wallis 检验失败：" + str(exc)
        else:
            result["kruskal"]["note"] = "所有观测值完全一致，无法计算 Kruskal-Wallis 检验。"

        control_name: Optional[str] = None
        requested_control = (req.control_group or "").strip()
        if requested_control:
            if requested_control in group_names:
                control_name = requested_control
            else:
                notices.append("指定的对照组 '" + requested_control + "' 不在有效分组中，已忽略。")

        if control_name is None:
            result["posthoc"]["note"] = "未指定有效对照组，跳过对照组两两比较。"
        else:
            result["control_group"] = control_name
            control_values = group_values[group_names.index(control_name)]
            control_desc = _describe_group(control_name, control_values)
            result["posthoc"]["control_group"] = control_name
            result["posthoc"]["control_mean"] = control_desc["mean"]
            result["posthoc"]["control_sd"] = control_desc["sd"]
            result["posthoc"]["control_median"] = control_desc["median"]

            comparisons: List[Dict[str, Any]] = []
            raw_p_values: List[Optional[float]] = []
            for name, values in zip(group_names, group_values):
                if name == control_name:
                    continue
                desc = _describe_group(name, values)
                statistic: Optional[float] = None
                raw_p: Optional[float] = None
                if mode_used == "parametric":
                    method_name = "Welch's t 检验（FDR-BH 校正）"
                    if len(values) >= 2 and len(control_values) >= 2:
                        try:
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore")
                                stat_value, p_value = sps.ttest_ind(
                                    values, control_values, equal_var=False
                                )
                            statistic = _safe_float(stat_value, 4)
                            if math.isfinite(float(p_value)):
                                raw_p = float(p_value)
                        except Exception:
                            raw_p = None
                else:
                    method_name = "Mann-Whitney U 检验（FDR-BH 校正）"
                    try:
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            stat_value, p_value = sps.mannwhitneyu(
                                values, control_values, alternative="two-sided"
                            )
                        statistic = _safe_float(stat_value, 4)
                        if math.isfinite(float(p_value)):
                            raw_p = float(p_value)
                    except Exception:
                        raw_p = None
                comparisons.append(
                    {
                        "group": name,
                        "n": desc["n"],
                        "mean": desc["mean"],
                        "sd": desc["sd"],
                        "median": desc["median"],
                        "statistic": statistic,
                        "p_value": _safe_float(raw_p, 6),
                        "p_adj": None,
                        "sig_label": "-",
                    }
                )
                raw_p_values.append(raw_p)

            valid_indices = [
                index for index, value in enumerate(raw_p_values) if value is not None
            ]
            adjusted: List[Optional[float]] = [None] * len(raw_p_values)
            if valid_indices:
                try:
                    _, adjusted_values, _, _ = multipletests(
                        [raw_p_values[index] for index in valid_indices],
                        alpha=ALPHA,
                        method="fdr_bh",
                    )
                    for position, index in enumerate(valid_indices):
                        adjusted[index] = float(adjusted_values[position])
                except Exception as exc:
                    notices.append("FDR-BH 多重比较校正失败：" + str(exc))

            unexecuted_indices = [
                index
                for index, value in enumerate(raw_p_values)
                if value is None
            ]
            for index in unexecuted_indices:
                reason = (
                    "n<2"
                    if (
                        len(group_values[index]) < 2
                        or len(control_values) < 2
                    )
                    else "检验失败"
                )
                notices.append(
                    "组 '"
                    + comparisons[index]["group"]
                    + "' 与对照组 '"
                    + control_name
                    + "' 的检验未执行（原因："
                    + reason
                    + "），p 值与校正 p 值已置空。"
                )

            for index, comparison in enumerate(comparisons):
                p_adj = adjusted[index]
                comparison["p_adj"] = _safe_float(p_adj, 6)
                comparison["sig_label"] = _sig_label(p_adj)

            result["posthoc"]["method"] = method_name
            result["posthoc"]["comparisons"] = comparisons
            posthoc_note = (
                "共执行 "
                + str(len(valid_indices))
                + " 次与对照组的比较，P 值经 Benjamini-Hochberg FDR 校正。"
            )
            if unexecuted_indices:
                posthoc_note += (
                    "另有 "
                    + str(len(unexecuted_indices))
                    + " 个比较因样本量不足或检验失败而未执行。"
                )
            result["posthoc"]["note"] = posthoc_note

        result["cld"] = _run_tukey_cld(group_names, group_values, alpha=ALPHA)
        result["dunn_cld"] = _run_dunn_cld(
            group_names, group_values, alpha=ALPHA
        )
    except HTTPException:
        raise
    except Exception as exc:
        result["error_detail"] = "组间差异分析执行失败：" + str(exc)

    return sanitize_json(result)


# ==================== 深度相关性分析 ====================


def run_correlation(req: CorrelationRequest) -> Dict[str, Any]:
    """Pearson / Spearman 相关性矩阵、精确 P 值、r² 与显著性标记。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, _group_key, selected = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )

    result: Dict[str, Any] = {
        "file_id": req.file_id,
        "source": source,
        "rows": int(len(subset)),
        "group_col": req.group_col,
        "selected_groups": selected if req.group_col else [],
        "method": req.method,
        "metrics": [],
        "r_matrix": [],
        "p_matrix": [],
        "r2_matrix": [],
        "sig_matrix": [],
        "top_pairs": [],
        "warnings": [],
        "error_detail": None,
    }
    notices: List[str] = result["warnings"]

    try:
        metrics = _dedupe(req.metrics)
        missing = [name for name in metrics if name not in subset.columns]
        if missing:
            raise HTTPException(
                status_code=400,
                detail="以下指标列在数据表中不存在：" + str(missing) + "。可选列：" + str(list(subset.columns)),
            )
        if len(metrics) < 2:
            result["error_detail"] = "至少需要选择 2 个不同的指标列进行相关性分析。"
            return sanitize_json(result)
        result["metrics"] = metrics

        numeric = subset[metrics].apply(_numeric_series)
        numeric = numeric.replace([np.inf, -np.inf], np.nan)
        if len(numeric) < 3:
            result["error_detail"] = (
                "有效样本量不足（n=" + str(len(numeric)) + "），相关性分析至少需要 3 行数据。"
            )
            return sanitize_json(result)

        size = len(metrics)
        r_matrix: List[List[Optional[float]]] = [[None] * size for _ in range(size)]
        p_matrix: List[List[Optional[float]]] = [[None] * size for _ in range(size)]
        r2_matrix: List[List[Optional[float]]] = [[None] * size for _ in range(size)]
        sig_matrix: List[List[str]] = [[""] * size for _ in range(size)]
        pair_counts: Dict[Tuple[int, int], int] = {}
        constant_pairs = 0

        for row in range(size):
            for column in range(size):
                if row == column:
                    r_matrix[row][column] = 1.0
                    p_matrix[row][column] = 0.0
                    r2_matrix[row][column] = 1.0
                    sig_matrix[row][column] = ""
                    continue
                if column < row:
                    r_matrix[row][column] = r_matrix[column][row]
                    p_matrix[row][column] = p_matrix[column][row]
                    r2_matrix[row][column] = r2_matrix[column][row]
                    sig_matrix[row][column] = sig_matrix[column][row]
                    continue

                pair = numeric.iloc[:, [row, column]].dropna()
                pair_n = int(len(pair))
                pair_counts[(row, column)] = pair_n
                if pair_n < 3:
                    notices.append(
                        "指标对 '" + metrics[row] + "' - '" + metrics[column] + "' 有效配对样本不足 3，已置空。"
                    )
                    continue
                left = pair.iloc[:, 0].to_numpy(dtype=float)
                right = pair.iloc[:, 1].to_numpy(dtype=float)
                if float(np.std(left)) == 0 or float(np.std(right)) == 0:
                    constant_pairs += 1
                    notices.append(
                        "指标对 '" + metrics[row] + "' - '" + metrics[column] + "' 存在零方差指标，相关系数无法估计。"
                    )
                    continue
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        if req.method == "pearson":
                            stat_value, p_value = sps.pearsonr(left, right)
                        else:
                            stat_value, p_value = sps.spearmanr(left, right)
                    r_value = float(stat_value)
                    p_value = float(p_value)
                    if not math.isfinite(r_value) or not math.isfinite(p_value):
                        continue
                    r_matrix[row][column] = _safe_float(r_value, 4)
                    p_matrix[row][column] = _safe_float(p_value, 6)
                    r2_matrix[row][column] = _safe_float(r_value ** 2, 4)
                    sig_matrix[row][column] = _corr_sig_label(p_value)
                except Exception as exc:
                    notices.append(
                        "指标对 '" + metrics[row] + "' - '" + metrics[column] + "' 计算失败：" + str(exc)
                    )

        result["r_matrix"] = r_matrix
        result["p_matrix"] = p_matrix
        result["r2_matrix"] = r2_matrix
        result["sig_matrix"] = sig_matrix

        top_pairs: List[Dict[str, Any]] = []
        for row in range(size):
            for column in range(row + 1, size):
                r_value = r_matrix[row][column]
                if r_value is None:
                    continue
                raw_p = p_matrix[row][column]
                top_pairs.append(
                    {
                        "var1": metrics[row],
                        "var2": metrics[column],
                        "r": r_value,
                        "r2": _safe_float(float(r_value) ** 2, 4),
                        "p_value": raw_p,
                        "sig_label": _corr_sig_label(raw_p),
                        "n": pair_counts.get((row, column), 0),
                    }
                )
        top_pairs.sort(key=lambda item: abs(item["r"]), reverse=True)
        result["top_pairs"] = top_pairs[:10]

        if constant_pairs:
            notices.append(
                "共有 " + str(constant_pairs) + " 个指标对因存在零方差指标而无法计算相关系数。"
            )
    except HTTPException:
        raise
    except Exception as exc:
        result["error_detail"] = "相关性分析执行失败：" + str(exc)

    return sanitize_json(result)


# ==================== PCA 主成分降维 ====================


def run_pca(req: PcaRequest) -> Dict[str, Any]:
    """标准化 PCA：特征值、方差解释率、载荷矩阵与分组 PC1/PC2 得分。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, group_key, selected = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )

    result: Dict[str, Any] = {
        "file_id": req.file_id,
        "source": source,
        "rows": int(len(subset)),
        "group_col": req.group_col,
        "selected_groups": selected if req.group_col else [],
        "metrics": [],
        "n_samples": 0,
        "n_features": 0,
        "components_summary": [],
        "loadings": [],
        "scores": [],
        "warnings": [],
        "error_detail": None,
    }
    notices: List[str] = result["warnings"]

    try:
        metrics = _dedupe(req.metrics)
        missing = [name for name in metrics if name not in subset.columns]
        if missing:
            raise HTTPException(
                status_code=400,
                detail="以下指标列在数据表中不存在：" + str(missing) + "。可选列：" + str(list(subset.columns)),
            )
        if len(metrics) < 2:
            result["error_detail"] = "至少需要选择 2 个不同的指标列进行 PCA。"
            return sanitize_json(result)

        work = pd.DataFrame({name: _numeric_series(subset[name]) for name in metrics})
        work = work.replace([np.inf, -np.inf], np.nan).dropna()
        sample_count = int(len(work))
        result["n_samples"] = sample_count
        result["n_features"] = len(metrics)
        result["metrics"] = metrics

        if sample_count < 3:
            result["error_detail"] = (
                "有效完整样本量不足（n=" + str(sample_count) + "），PCA 至少需要 3 行无缺失数据。"
            )
            return sanitize_json(result)

        zero_variance = [
            name for name in metrics if float(work[name].std(ddof=0)) == 0
        ]
        varying = [name for name in metrics if name not in zero_variance]
        result["metrics"] = varying
        result["n_features"] = len(varying)
        if len(varying) < 2:
            result["error_detail"] = (
                "有效变异指标不足 2 个（零方差指标：" + str(zero_variance) + "），无法进行 PCA。"
            )
            return sanitize_json(result)
        if zero_variance:
            notices.append(
                "以下指标方差为 0，对主成分无贡献：" + "、".join(zero_variance)
            )

        features = work[varying].to_numpy(dtype=float)
        scaled = StandardScaler().fit_transform(features)
        pca = PCA()
        score_values = pca.fit_transform(scaled)

        component_count = int(score_values.shape[1])
        explained_variance = np.asarray(pca.explained_variance_, dtype=float)
        explained_ratio = np.asarray(pca.explained_variance_ratio_, dtype=float)
        cumulative = np.cumsum(explained_ratio)

        components_summary: List[Dict[str, Any]] = []
        for index in range(component_count):
            components_summary.append(
                {
                    "component": "PC" + str(index + 1),
                    "eigenvalue": _safe_float(explained_variance[index], 6),
                    "explained_variance_ratio": _safe_float(explained_ratio[index], 6),
                    "cumulative_ratio": _safe_float(cumulative[index], 6),
                }
            )
        result["components_summary"] = components_summary

        loadings_matrix = np.asarray(pca.components_, dtype=float).T * np.sqrt(
            np.maximum(explained_variance, 0.0)
        )
        loadings: List[Dict[str, Any]] = []
        for index, name in enumerate(varying):
            loadings.append(
                {
                    "variable": name,
                    "pc1": _safe_float(loadings_matrix[index][0], 6)
                    if component_count >= 1
                    else None,
                    "pc2": _safe_float(loadings_matrix[index][1], 6)
                    if component_count >= 2
                    else None,
                    "pc3": _safe_float(loadings_matrix[index][2], 6)
                    if component_count >= 3
                    else None,
                }
            )
        result["loadings"] = loadings

        if group_key is None:
            group_labels = ["全部样本"] * sample_count
            group_order = ["全部样本"]
        else:
            group_labels = subset.loc[work.index, group_key].astype(str).tolist()
            present = set(group_labels)
            group_order = [name for name in selected if name in present]
            for name in group_labels:
                if name not in group_order:
                    group_order.append(name)

        sample_limit = sample_count > MAX_SCATTER_POINTS
        keep_indices: Optional[set] = None
        if sample_limit:
            sampled = np.linspace(0, sample_count - 1, MAX_SCATTER_POINTS, dtype=int)
            keep_indices = {int(index) for index in sampled}
            notices.append(
                "PCA 得分散点已等距降采样至 " + str(MAX_SCATTER_POINTS) + " 个点（原始 " + str(sample_count) + " 个）。"
            )

        buckets: Dict[str, List[List[float]]] = {name: [] for name in group_order}
        for index in range(sample_count):
            if keep_indices is not None and index not in keep_indices:
                continue
            label = str(group_labels[index])
            buckets.setdefault(label, []).append(
                [
                    _safe_float(score_values[index][0], 6),
                    _safe_float(score_values[index][1], 6),
                ]
            )
        result["scores"] = [
            {"group": name, "points": points}
            for name, points in buckets.items()
            if points
        ]
    except HTTPException:
        raise
    except Exception as exc:
        result["error_detail"] = "PCA 主成分分析执行失败：" + str(exc)

    return sanitize_json(result)
