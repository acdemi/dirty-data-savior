"""二分类逻辑回归：系数、OR、分类评估与 ROC/AUC。"""

import math
import warnings
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
import statsmodels.api as sm
from fastapi import HTTPException
from numpy.linalg import LinAlgError
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from statsmodels.tools.sm_exceptions import PerfectSeparationError

from app.schemas.stats_logistic import LogisticRequest
from app.services.stats_engine import (
    _apply_group_filter,
    _dedupe,
    _load_stats_dataframe,
    _safe_float,
    _sig_label,
    sanitize_json,
)

ALPHA = 0.05
MAX_ROC_POINTS = 500
SEPARATION_PARAMETER_LIMIT = 20.0
POSITIVE_PRIORITY = ("1", "true", "yes")


def _label_text(value: Any) -> Optional[str]:
    """把分类标签规范化为稳定字符串；缺失和无效占位符返回 None。"""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (bool, np.bool_)):
        return "True" if bool(value) else "False"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        number = float(value)
        if not math.isfinite(number):
            return None
        return str(int(number)) if number.is_integer() else str(number)
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "null", "nat", "<na>"}:
        return None
    try:
        number = float(text)
    except ValueError:
        return text
    if not math.isfinite(number):
        return None
    return str(int(number)) if number.is_integer() else text


def _choose_labels(
    labels: Sequence[str], positive_label: Optional[str]
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """返回 (正类, 负类, 错误原因)。"""
    available = list(labels)
    if positive_label is not None:
        requested = _label_text(positive_label)
        match = next((label for label in available if label == requested), None)
        if match is None:
            return None, None, f"指定的正类标签 '{positive_label}' 不在因变量中。"
    else:
        match = next(
            (
                label
                for label in available
                if label.lower() in POSITIVE_PRIORITY
            ),
            None,
        )
        if match is None:
            match = sorted(available)[1]
    negative = next(label for label in available if label != match)
    return match, negative, None


def _base_result(req: LogisticRequest, source: str, rows: int) -> Dict[str, Any]:
    """构造字段稳定的失败/成功响应骨架。"""
    return {
        "file_id": req.file_id,
        "source": source,
        "rows": int(rows),
        "target_y": req.target_y,
        "feature_xs": _dedupe(req.feature_xs),
        "group_col": req.group_col,
        "selected_groups": [],
        "unique_labels": [],
        "positive_label": None,
        "negative_label": None,
        "positive_count": 0,
        "negative_count": 0,
        "coefficients": [],
        "model": {
            "n": 0,
            "positive_count": 0,
            "negative_count": 0,
            "pseudo_r2": None,
            "llr_p": None,
            "aic": None,
            "bic": None,
            "converged": False,
        },
        "confusion_matrix": {"tn": 0, "fp": 0, "fn": 0, "tp": 0},
        "metrics": {
            "accuracy": None,
            "precision": None,
            "recall": None,
            "f1": None,
            "auc": None,
        },
        "roc": {"points": [], "n_points": 0},
        "warnings": [],
        "error_detail": None,
    }


def _downsample_roc(fpr: np.ndarray, tpr: np.ndarray) -> List[List[float]]:
    """超过 500 点时等距降采样，并保留 ROC 首尾端点。"""
    if len(fpr) > MAX_ROC_POINTS:
        indices = np.linspace(0, len(fpr) - 1, MAX_ROC_POINTS, dtype=int)
        fpr = fpr[indices]
        tpr = tpr[indices]
    return [
        [_safe_float(x, 6) or 0.0, _safe_float(y, 6) or 0.0]
        for x, y in zip(fpr, tpr)
    ]


def run_logistic(req: LogisticRequest) -> Dict[str, Any]:
    """运行二分类 Logit 模型。"""
    df, source = _load_stats_dataframe(req.file_id)
    subset, _group_key, selected_groups = _apply_group_filter(
        df, req.group_col, req.selected_groups
    )
    result = _base_result(req, source, len(subset))
    result["selected_groups"] = selected_groups

    feature_xs = _dedupe([str(name) for name in req.feature_xs])
    result["feature_xs"] = feature_xs
    required = [req.target_y, *feature_xs]
    missing = [name for name in required if name not in subset.columns]
    if missing:
        raise HTTPException(
            status_code=400,
            detail="逻辑回归所需列不存在：" + "、".join(missing),
        )
    if req.target_y in feature_xs:
        result["error_detail"] = "因变量不能同时出现在自变量列表中。"
        return sanitize_json(result)

    work = subset[required].copy()
    work["__target_text__"] = work[req.target_y].map(_label_text)
    numeric_features = []
    for name in feature_xs:
        work[name] = pd.to_numeric(work[name], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )
        numeric_features.append(name)

    initial_rows = len(work)
    work = work.dropna(subset=["__target_text__", *numeric_features])
    dropped_rows = initial_rows - len(work)
    if dropped_rows:
        result["warnings"].append(
            f"已剔除 {dropped_rows} 行因变量或自变量缺失/非数值的记录。"
        )

    labels = list(dict.fromkeys(work["__target_text__"].tolist()))
    result["unique_labels"] = labels
    if len(labels) != 2:
        result["error_detail"] = (
            "因变量必须恰好包含 2 个有效类别；"
            f"当前检测到 {len(labels)} 个：{labels}。"
        )
        return sanitize_json(result)

    positive, negative, label_error = _choose_labels(labels, req.positive_label)
    if label_error:
        result["error_detail"] = label_error
        return sanitize_json(result)
    result["positive_label"] = positive
    result["negative_label"] = negative

    y = (work["__target_text__"] == positive).to_numpy(dtype=int)
    positive_count = int(y.sum())
    negative_count = int(len(y) - positive_count)
    result["positive_count"] = positive_count
    result["negative_count"] = negative_count
    result["model"]["positive_count"] = positive_count
    result["model"]["negative_count"] = negative_count

    if len(y) < len(feature_xs) + 2:
        result["error_detail"] = (
            f"有效样本量不足：n={len(y)}，至少需要 {len(feature_xs) + 2} 行。"
        )
        return sanitize_json(result)
    if positive_count == 0 or negative_count == 0:
        result["error_detail"] = "因变量在有效样本中只剩一个类别，无法估计 Logit 模型。"
        return sanitize_json(result)
    constant_features = [
        name
        for name in feature_xs
        if float(work[name].max() - work[name].min()) == 0.0
    ]
    if constant_features:
        result["error_detail"] = (
            "以下自变量为常数列，模型属于奇异矩阵："
            + "、".join(constant_features)
        )
        return sanitize_json(result)

    design = sm.add_constant(work[feature_xs].astype(float), has_constant="add")
    if np.linalg.matrix_rank(design) < design.shape[1]:
        result["error_detail"] = "设计矩阵奇异或存在完全共线，无法完成 Logit 估计。"
        return sanitize_json(result)

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fitted = sm.Logit(y, design).fit(disp=False, maxiter=200)
    except (PerfectSeparationError, LinAlgError) as exc:
        result["error_detail"] = "检测到完美分离或奇异矩阵，已停止 Logit 估计：" + str(exc)
        return sanitize_json(result)
    except Exception as exc:
        result["error_detail"] = "Logit 模型估计失败：" + str(exc)
        return sanitize_json(result)

    scores = np.asarray(fitted.predict(design), dtype=float)
    predicted = (scores >= 0.5).astype(int)
    max_parameter = float(np.max(np.abs(np.asarray(fitted.params, dtype=float))))
    converged = bool(fitted.mle_retvals.get("converged", False))
    if not converged:
        result["error_detail"] = "Logit 优化器未收敛，请检查共线性、样本量或类别分离。"
        return sanitize_json(result)
    if max_parameter > SEPARATION_PARAMETER_LIMIT and accuracy_score(y, predicted) == 1.0:
        result["error_detail"] = (
            "检测到疑似完美分离：模型系数绝对值异常大且训练集分类完全正确。"
        )
        return sanitize_json(result)

    confidence_intervals = fitted.conf_int(alpha=ALPHA)
    coefficient_rows = []
    for index, variable in enumerate(design.columns):
        ci_low, ci_high = confidence_intervals.iloc[index]
        p_value = _safe_float(fitted.pvalues.iloc[index], 6)
        coefficient_rows.append(
            {
                "variable": str(variable),
                "coef": _safe_float(fitted.params.iloc[index], 6),
                "std_err": _safe_float(fitted.bse.iloc[index], 6),
                "z_stat": _safe_float(fitted.tvalues.iloc[index], 6),
                "p_value": p_value,
                "sig_label": _sig_label(p_value),
                "odds_ratio": _safe_float(np.exp(fitted.params.iloc[index]), 6),
                "or_ci_low": _safe_float(np.exp(ci_low), 6),
                "or_ci_high": _safe_float(np.exp(ci_high), 6),
            }
        )

    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    fpr, tpr, _thresholds = roc_curve(y, scores)
    result["coefficients"] = coefficient_rows
    result["model"] = {
        "n": int(len(y)),
        "positive_count": positive_count,
        "negative_count": negative_count,
        "pseudo_r2": _safe_float(fitted.prsquared, 6),
        "llr_p": _safe_float(fitted.llr_pvalue, 6),
        "aic": _safe_float(fitted.aic, 6),
        "bic": _safe_float(fitted.bic, 6),
        "converged": converged,
    }
    result["confusion_matrix"] = {
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }
    result["metrics"] = {
        "accuracy": _safe_float(accuracy_score(y, predicted), 6),
        "precision": _safe_float(
            precision_score(y, predicted, zero_division=0), 6
        ),
        "recall": _safe_float(recall_score(y, predicted, zero_division=0), 6),
        "f1": _safe_float(f1_score(y, predicted, zero_division=0), 6),
        "auc": _safe_float(roc_auc_score(y, scores), 6),
    }
    result["roc"] = {
        "points": _downsample_roc(fpr, tpr),
        "n_points": int(len(fpr)),
    }
    return sanitize_json(result)
