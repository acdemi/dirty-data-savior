import asyncio
import html
import json
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional

from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.core.config import get_settings
from app.schemas.data import ReportRequest

# 加载 backend/.env 环境变量（若存在）
ENV_PATH = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

SYSTEM_PROMPT = """你是一名资深数据分析师与工程排查专家。请基于用户提供的数据清洗日志与统计分析 JSON 摘要，撰写一份专业、严谨、结构化的 Markdown 数据诊断与异常排查报告。

【强约束规则（必须严格遵守）】
1. 防幻觉铁律：报告中引用的所有具体数值（行数、缺失值、均值、中位数、标准差、极值、相关系数 r、检验统计量 t/F、P 值等）必须 100% 严格来自提供的 JSON 摘要，严禁编造任何未出现在摘要中的数字或字段名！
2. 如果某项数据为空（如未执行清洗、无强相关字段对、或无显著性检验结果），请如实指出“当前数据未触发该项或无对应特征”，严禁臆造。
3. 输出必须严格按照以下 5 个 Markdown 二级标题章节组织，不要增删一级/二级章节结构：

## 一、数据质量与清洗评估
- 点评原始数据的质量状况（总行数、列数、缺失值、重复行及脏数据来源推断）。
- 评估清洗操作（去重、缺失值填补、离群值截断/剔除）对样本量及数据完整性的具体影响。

## 二、分析限制说明
- 如实说明默认分析未执行、无法计算或已跳过的项目；仅可引用 JSON 摘要中的 analysis_warnings。

## 三、核心统计发现
- 解读核心数值字段的分布特征（对比均值与中位数判断偏态情况、结合标准差和极值评估波动幅度）。
- 解读绝对值 > 0.5 的强相关字段对（说明正/负相关方向及潜在业务/物理耦合机理）。
- 解读分组显著性检验结果（重点指出 p < 0.05 的显著差异项及其统计含义）。

## 四、异常与潜在风险排查建议
- 针对清洗日志与分布中暴露的缺失值、离群极值或异常波动，从【业务流程】、【传感器/硬件设备】、【数据采集与ETL传输端】三个维度给出具体可落地的工程排查方向。

## 五、下一步分析建议
- 基于当前数据特征（如时间序列列、分类维度、数值特征），给出 2~4 条具体的后续建模、深入归因或监控预警建议。

【深度统计引用要求】若输入 JSON 含 deep_statistics 字段，必须在第三章直接引用其中的精确数值：回归模型的 R²、调整后 R²、整体 F 检验 p 值、VIF（> 10 时必须明确指出多重共线性风险）、一元线性与二次多项式拟合公式对比、ANOVA 的 η² 效应量与解释比例、Tukey HSD 字母标记、Top 相关系数 r 与 r²、PCA 各主成分方差解释率与主导载荷指标；若含 T 检验、列联表、双因素 ANOVA、分布诊断或逻辑回归，还须引用相应统计量、p 值、效应量、AUC/OR。严禁改写、四舍五入到不同位数或自行推算这些数值。
"""


def _round_or_none(value: Any, digits: int = 4) -> Any:
    """深度统计数值统一四舍五入，非法值返回 None，避免 NaN/Inf 进入 prompt。"""
    try:
        if value is None or isinstance(value, bool):
            return None
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, digits)


def _build_deep_stats_digest(stats_summary: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    提取 Tab2 深度统计分析的精简摘要（R²、VIF、η²、Tukey 字母、Top 相关对、PCA 解释率与载荷），
    剔除散点/矩阵等大数组，保证 prompt 只含有可直接引用的精确统计量。
    """
    if not isinstance(stats_summary, dict) or not stats_summary:
        return None

    digest: Dict[str, Any] = {
        "included_modes": stats_summary.get("included_modes") or [],
    }

    regression = stats_summary.get("regression")
    if isinstance(regression, dict):
        model = regression.get("model") or {}

        def _fit_block(fit: Any) -> Optional[Dict[str, Any]]:
            if not isinstance(fit, dict):
                return None
            return {
                "r2": _round_or_none(fit.get("r2")),
                "adj_r2": _round_or_none(fit.get("adj_r2")),
                "rmse": _round_or_none(fit.get("rmse")),
                "p_value": _round_or_none(fit.get("p_value"), 6),
                "formula": fit.get("formula"),
            }

        univariate = regression.get("univariate")
        coefficients = []
        for item in regression.get("coefficients") or []:
            if not isinstance(item, dict):
                continue
            vif_value = _round_or_none(item.get("vif"), 2)
            coefficients.append(
                {
                    "variable": item.get("variable"),
                    "coef": _round_or_none(item.get("coef")),
                    "std_err": _round_or_none(item.get("std_err")),
                    "t_stat": _round_or_none(item.get("t_stat")),
                    "p_value": _round_or_none(item.get("p_value"), 6),
                    "vif": vif_value,
                    "collinearity_warning": bool(item.get("collinearity_warning"))
                    or (vif_value is not None and vif_value > 10),
                }
            )

        digest["regression"] = {
            "target_y": regression.get("target_y"),
            "feature_xs": regression.get("feature_xs") or [],
            "n_obs": regression.get("n_obs"),
            "r2": _round_or_none(model.get("r2")),
            "adj_r2": _round_or_none(model.get("adj_r2")),
            "f_stat": _round_or_none(model.get("f_stat")),
            "f_pvalue": _round_or_none(model.get("f_pvalue"), 6),
            "rmse": _round_or_none(model.get("rmse")),
            "aic": _round_or_none(model.get("aic"), 2),
            "univariate": {
                "x": univariate.get("x"),
                "linear": _fit_block((univariate or {}).get("linear")),
                "quadratic": _fit_block((univariate or {}).get("quadratic")),
            }
            if isinstance(univariate, dict)
            else None,
            "coefficients": coefficients,
            "collinearity_warning": bool(regression.get("collinearity_warning"))
            or any(item["collinearity_warning"] for item in coefficients),
            "feature_importances": [
                {
                    "variable": item.get("variable"),
                    "importance": _round_or_none(item.get("importance"), 2),
                }
                for item in regression.get("feature_importances") or []
                if isinstance(item, dict)
            ],
            "error_detail": regression.get("error_detail"),
        }

    difference = stats_summary.get("difference")
    if isinstance(difference, dict):
        assumptions = difference.get("assumptions") or {}
        normality = assumptions.get("normality") or {}
        levene = assumptions.get("levene") or {}
        anova = difference.get("anova") or {}
        kruskal = difference.get("kruskal") or {}
        posthoc = difference.get("posthoc") or {}
        cld = difference.get("cld") or {}
        digest["difference"] = {
            "group_col": difference.get("group_col"),
            "metric": difference.get("metric"),
            "control_group": difference.get("control_group"),
            "test_mode_used": difference.get("test_mode_used"),
            "rows": difference.get("rows"),
            "anova": {
                "f_stat": _round_or_none(anova.get("f_stat")),
                "p_value": _round_or_none(anova.get("p_value"), 6),
                "eta_squared": _round_or_none(anova.get("eta_squared")),
                "is_significant": anova.get("is_significant"),
            },
            "kruskal": {
                "h_stat": _round_or_none(kruskal.get("h_stat")),
                "p_value": _round_or_none(kruskal.get("p_value"), 6),
                "is_significant": kruskal.get("is_significant"),
            },
            "assumptions": {
                "all_normal": normality.get("all_normal"),
                "skipped_groups": normality.get("skipped_groups") or [],
                "normality_note": normality.get("note"),
                "levene_stat": _round_or_none(levene.get("stat")),
                "levene_p_value": _round_or_none(levene.get("p_value"), 6),
                "is_homogeneous": levene.get("is_homogeneous"),
                "recommendation": assumptions.get("recommendation"),
            },
            "posthoc": {
                "method": posthoc.get("method"),
                "comparisons": [
                    {
                        "group": item.get("group"),
                        "mean": _round_or_none(item.get("mean")),
                        "sd": _round_or_none(item.get("sd")),
                        "p_value": _round_or_none(item.get("p_value"), 6),
                        "p_adj": _round_or_none(item.get("p_adj"), 6),
                        "sig_label": item.get("sig_label"),
                    }
                    for item in posthoc.get("comparisons") or []
                    if isinstance(item, dict)
                ],
            },
            "cld": {
                "available": cld.get("available"),
                "note": cld.get("note"),
                "letters": [
                    {
                        "group": item.get("group"),
                        "mean": _round_or_none(item.get("mean")),
                        "letters": item.get("letters"),
                    }
                    for item in cld.get("groups") or []
                    if isinstance(item, dict)
                ],
            },
            "error_detail": difference.get("error_detail"),
        }

    correlation = stats_summary.get("correlation")
    if isinstance(correlation, dict):
        digest["correlation"] = {
            "method": correlation.get("method"),
            "metrics": correlation.get("metrics") or [],
            "rows": correlation.get("rows"),
            "top_pairs": [
                {
                    "var1": item.get("var1"),
                    "var2": item.get("var2"),
                    "r": _round_or_none(item.get("r")),
                    "r2": _round_or_none(item.get("r2")),
                    "p_value": _round_or_none(item.get("p_value"), 6),
                    "sig_label": item.get("sig_label"),
                }
                for item in (correlation.get("top_pairs") or [])[:10]
                if isinstance(item, dict)
            ],
            "error_detail": correlation.get("error_detail"),
        }

    pca = stats_summary.get("pca")
    if isinstance(pca, dict):
        digest["pca"] = {
            "n_samples": pca.get("n_samples"),
            "n_features": pca.get("n_features"),
            "metrics": pca.get("metrics") or [],
            "components": [
                {
                    "component": item.get("component"),
                    "eigenvalue": _round_or_none(item.get("eigenvalue")),
                    "explained_variance_ratio": _round_or_none(item.get("explained_variance_ratio")),
                    "cumulative_ratio": _round_or_none(item.get("cumulative_ratio")),
                }
                for item in (pca.get("components_summary") or [])[:6]
                if isinstance(item, dict)
            ],
            "loadings": [
                {
                    "variable": item.get("variable"),
                    "pc1": _round_or_none(item.get("pc1")),
                    "pc2": _round_or_none(item.get("pc2")),
                    "pc3": _round_or_none(item.get("pc3")),
                }
                for item in pca.get("loadings") or []
                if isinstance(item, dict)
            ],
            "dominant_loadings": pca.get("dominant_loadings") or {},
            "error_detail": pca.get("error_detail"),
        }

    ttest = stats_summary.get("ttest")
    if isinstance(ttest, dict):
        def _test_block(item: Any) -> Optional[Dict[str, Any]]:
            if not isinstance(item, dict):
                return None
            return {
                "method": item.get("method"),
                "statistic_name": item.get("statistic_name"),
                "statistic": _round_or_none(item.get("statistic"), 6),
                "df": _round_or_none(item.get("df"), 4),
                "p_value": _round_or_none(item.get("p_value"), 6),
                "mean_difference": _round_or_none(item.get("mean_difference"), 6),
                "ci_low": _round_or_none(item.get("ci_low"), 6),
                "ci_high": _round_or_none(item.get("ci_high"), 6),
                "sig_label": item.get("sig_label"),
            }

        effects = ttest.get("effect_sizes") or {}
        digest["ttest"] = {
            "mode": ttest.get("mode"),
            "alternative": ttest.get("alternative"),
            "group_col": ttest.get("group_col"),
            "metric": ttest.get("metric"),
            "metric_a": ttest.get("metric_a"),
            "metric_b": ttest.get("metric_b"),
            "test_value": _round_or_none(ttest.get("test_value"), 6),
            "recommended_parametric": ttest.get("recommended_parametric"),
            "parametric": _test_block(ttest.get("parametric")),
            "nonparametric": _test_block(ttest.get("nonparametric")),
            "effect_sizes": {
                "cohen_d": _round_or_none(effects.get("cohen_d"), 4),
                "hedges_g": _round_or_none(effects.get("hedges_g"), 4),
                "cohen_dz": _round_or_none(effects.get("cohen_dz"), 4),
                "rank_biserial_r": _round_or_none(
                    effects.get("rank_biserial_r"), 4
                ),
            },
            "error_detail": ttest.get("error_detail"),
        }

    contingency = stats_summary.get("contingency")
    if isinstance(contingency, dict):
        def _contingency_test(item: Any) -> Optional[Dict[str, Any]]:
            if not isinstance(item, dict):
                return None
            return {
                "method": item.get("method"),
                "statistic": _round_or_none(item.get("statistic"), 6),
                "p_value": _round_or_none(item.get("p_value"), 6),
                "dof": item.get("dof"),
                "odds_ratio": _round_or_none(item.get("odds_ratio"), 6),
                "sig_label": item.get("sig_label"),
            }

        digest["contingency"] = {
            "row_col": contingency.get("row_col"),
            "col_col": contingency.get("col_col"),
            "n_obs": contingency.get("n_obs"),
            "primary_test": _contingency_test(contingency.get("primary_test")),
            "pearson": _contingency_test(contingency.get("pearson")),
            "yates": _contingency_test(contingency.get("yates")),
            "fisher": _contingency_test(contingency.get("fisher")),
            "cramers_v": _round_or_none(contingency.get("cramers_v"), 6),
            "min_expected": _round_or_none(
                contingency.get("min_expected"), 6
            ),
            "expected_lt5_ratio": _round_or_none(
                contingency.get("expected_lt5_ratio"), 6
            ),
            "error_detail": contingency.get("error_detail"),
        }

    twoway = stats_summary.get("twoway")
    if isinstance(twoway, dict):
        digest["twoway"] = {
            "factor_a": twoway.get("factor_a"),
            "factor_b": twoway.get("factor_b"),
            "metric": twoway.get("metric"),
            "ss_type": twoway.get("ss_type"),
            "terms": [
                {
                    "term": item.get("term"),
                    "label": item.get("label"),
                    "f_stat": _round_or_none(item.get("f_stat"), 6),
                    "p_value": _round_or_none(item.get("p_value"), 6),
                    "partial_eta_sq": _round_or_none(
                        item.get("partial_eta_sq"), 6
                    ),
                    "sig_label": item.get("sig_label"),
                }
                for item in twoway.get("anova") or []
                if isinstance(item, dict)
            ],
            "error_detail": twoway.get("error_detail"),
        }

    distribution = stats_summary.get("distribution")
    if isinstance(distribution, dict):
        digest["distribution"] = {
            "results": [
                {
                    "metric": item.get("metric"),
                    "n": item.get("n"),
                    "missing": item.get("missing"),
                    "mean": _round_or_none(item.get("mean"), 6),
                    "sd": _round_or_none(item.get("sd"), 6),
                    "skewness": _round_or_none(item.get("skewness"), 6),
                    "kurtosis": _round_or_none(item.get("kurtosis"), 6),
                    "p5": _round_or_none(item.get("p5"), 6),
                    "p50": _round_or_none(item.get("p50"), 6),
                    "p95": _round_or_none(item.get("p95"), 6),
                    "normality": {
                        "statistic": _round_or_none(
                            (item.get("normality") or {}).get("statistic"), 6
                        ),
                        "p_value": _round_or_none(
                            (item.get("normality") or {}).get("p_value"), 6
                        ),
                        "is_normal": (item.get("normality") or {}).get(
                            "is_normal"
                        ),
                    },
                    "error_detail": item.get("error_detail"),
                }
                for item in distribution.get("results") or []
                if isinstance(item, dict)
            ],
            "error_detail": distribution.get("error_detail"),
        }

    logistic = stats_summary.get("logistic")
    if isinstance(logistic, dict):
        model = logistic.get("model") or {}
        metrics = logistic.get("metrics") or {}
        digest["logistic"] = {
            "target_y": logistic.get("target_y"),
            "feature_xs": logistic.get("feature_xs") or [],
            "positive_label": logistic.get("positive_label"),
            "negative_label": logistic.get("negative_label"),
            "model": {
                "n": model.get("n"),
                "pseudo_r2": _round_or_none(model.get("pseudo_r2"), 6),
                "llr_p": _round_or_none(model.get("llr_p"), 6),
                "converged": model.get("converged"),
            },
            "coefficients": [
                {
                    "variable": item.get("variable"),
                    "coef": _round_or_none(item.get("coef"), 6),
                    "p_value": _round_or_none(item.get("p_value"), 6),
                    "odds_ratio": _round_or_none(
                        item.get("odds_ratio"), 6
                    ),
                    "or_ci_low": _round_or_none(
                        item.get("or_ci_low"), 6
                    ),
                    "or_ci_high": _round_or_none(
                        item.get("or_ci_high"), 6
                    ),
                    "sig_label": item.get("sig_label"),
                }
                for item in logistic.get("coefficients") or []
                if isinstance(item, dict)
            ],
            "metrics": {
                "accuracy": _round_or_none(metrics.get("accuracy"), 6),
                "precision": _round_or_none(metrics.get("precision"), 6),
                "recall": _round_or_none(metrics.get("recall"), 6),
                "f1": _round_or_none(metrics.get("f1"), 6),
                "auc": _round_or_none(metrics.get("auc"), 6),
            },
            "error_detail": logistic.get("error_detail"),
        }

    if len(digest) <= 1:
        return None
    return digest


def _fmt_pct(value: Any, digits: int = 2) -> str:
    rounded = _round_or_none(value, digits + 4)
    if rounded is None:
        return "N/A"
    return f"{rounded * 100:.{digits}f}%"


def _fmt_num(value: Any, digits: int = 4) -> str:
    rounded = _round_or_none(value, digits)
    if rounded is None:
        return "N/A"
    return f"{rounded:.{digits}f}"


def _escape_md_inline(value: Any) -> str:
    """
    将用户可控值安全地嵌入规则报告的单行 Markdown 文本。

    先做 HTML 实体转义，再处理可能破坏 inline code 或表格结构的字符。
    ``:`` 和 ``=`` 也转为实体，避免 ``javascript:`` 或 ``onerror=`` 以原样
    威胁载荷出现在最终 Markdown 中；浏览器显示效果保持不变。
    """
    text = "" if value is None else str(value)
    text = html.escape(text, quote=True)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
    text = text.replace("`", "&#96;").replace("|", "&#124;")
    text = text.replace(":", "&#58;").replace("=", "&#61;")
    return text


def _p_value_below_alpha(value: Any, alpha: float = 0.05) -> bool:
    """仅将可解析且严格小于显著性水平的 P 值归入显著结果。"""
    try:
        p_value = float(value)
    except (TypeError, ValueError):
        return False
    return p_value == p_value and p_value < alpha


def build_compact_summary(req: ReportRequest) -> Dict[str, Any]:
    """
    防幻觉与省 Token 精简函数：
    仅提取文件名、清洗前后对比、清洗日志、描述统计（均值/中位数/标准差/极值）、
    显著性检验（突出 p < 0.05）以及 |r| > 0.5 的强相关字段对，严禁传入原始明细行或冗余大数组。
    """
    analysis = req.analysis_result or {}

    # 1. 提取描述统计摘要（兼容默认 descriptive_stats 与自选分组的 group_stats）
    desc_list: List[Dict[str, Any]] = []
    for item in analysis.get("descriptive_stats", []):
        desc_list.append(
            {
                "column": item.get("column"),
                "count": item.get("count"),
                "mean": item.get("mean"),
                "median": item.get("median"),
                "std": item.get("std"),
                "min": item.get("min"),
                "max": item.get("max"),
                "q1": item.get("q1"),
                "q3": item.get("q3"),
            }
        )

    # 若来自 POST /api/analyze/custom 且无 descriptive_stats，则按指标聚合 group_stats
    if not desc_list and analysis.get("group_stats"):
        by_metric: Dict[str, List[Dict[str, Any]]] = {}
        for gs in analysis.get("group_stats", []):
            m_name = gs.get("metric")
            if m_name:
                by_metric.setdefault(m_name, []).append(gs)
        for m_name, g_items in by_metric.items():
            valid_means = [x["mean"] for x in g_items if x.get("mean") is not None]
            valid_mins = [x["min"] for x in g_items if x.get("min") is not None]
            valid_maxs = [x["max"] for x in g_items if x.get("max") is not None]
            total_n = sum(int(x.get("n", 0)) for x in g_items)
            if valid_means:
                desc_list.append(
                    {
                        "column": f"{m_name} (跨 {len(g_items)} 个处理组汇总)",
                        "count": total_n,
                        "mean": round(float(sum(valid_means) / len(valid_means)), 4),
                        "median": round(float(sorted(valid_means)[len(valid_means) // 2]), 4),
                        "std": round(float(max(valid_means) - min(valid_means)), 4),
                        "min": min(valid_mins) if valid_mins else None,
                        "max": max(valid_maxs) if valid_maxs else None,
                        "q1": min(valid_means),
                        "q3": max(valid_means),
                    }
                )

    # 2. 提取显著性检验结果（兼容默认 stat_tests 与自选对照组的 group_stats）
    significant_tests: List[Dict[str, Any]] = []
    insignificant_tests: List[Dict[str, Any]] = []
    for t in analysis.get("stat_tests", []):
        entry = {
            "method": t.get("method"),
            "group_col": t.get("group_col"),
            "target_col": t.get("target_col"),
            "group_count": t.get("group_count"),
            "statistic": t.get("statistic"),
            "p_value": t.get("p_value"),
            "is_significant": t.get("is_significant"),
            "conclusion": t.get("conclusion"),
        }
        if t.get("is_significant") and _p_value_below_alpha(t.get("p_value")):
            significant_tests.append(entry)
        else:
            insignificant_tests.append(entry)

    # 兼容 POST /api/analyze/custom 返回的 group_stats（与对照组 control_group 的 Welch's t-test）
    ctrl_grp = analysis.get("control_group")
    grp_col_name = analysis.get("group_col", "group")
    for gs in analysis.get("group_stats", []):
        if gs.get("is_control"):
            continue
        sig_lbl = gs.get("sig_label", "-")
        p_val = gs.get("p_value")
        is_sig = sig_lbl in ("*", "**", "***") and _p_value_below_alpha(p_val)
        entry = {
            "method": f"Welch's t-test (vs 对照组 {ctrl_grp})",
            "group_col": f"{grp_col_name}={gs.get('group')}",
            "target_col": gs.get("metric"),
            "group_count": 2,
            "statistic": gs.get("t_stat"),
            "p_value": p_val,
            "sig_label": sig_lbl,
            "mean": gs.get("mean"),
            "sd": gs.get("sd"),
            "is_significant": is_sig,
        }
        if is_sig:
            significant_tests.append(entry)
        elif sig_lbl == "ns":
            insignificant_tests.append(entry)

    # 3. 从 correlation_heatmap 和 scatter_regression 图表数据中提取强相关字段对与线性回归结果
    strong_correlations: List[Dict[str, Any]] = []
    linear_regressions: List[Dict[str, Any]] = []
    for chart in analysis.get("charts", []):
        if chart.get("chart_type") == "correlation_heatmap":
            c_data = chart.get("data") or {}
            cols = c_data.get("columns") or []
            matrix = c_data.get("matrix") or []
            n = len(cols)
            for i in range(n):
                for j in range(i + 1, n):
                    try:
                        r_val = matrix[i][j]
                        if r_val is not None and abs(float(r_val)) > 0.5:
                            strong_correlations.append(
                                {
                                    "field_a": cols[i],
                                    "field_b": cols[j],
                                    "pearson_r": round(float(r_val), 3),
                                    "relation": "强正相关" if float(r_val) > 0 else "强负相关",
                                }
                            )
                    except Exception:
                        continue
        elif chart.get("chart_type") == "scatter_regression":
            s_data = chart.get("data") or {}
            if s_data.get("r_squared") is not None:
                linear_regressions.append(
                    {
                        "x_metric": s_data.get("x_metric"),
                        "y_metric": s_data.get("y_metric"),
                        "n_pairs": s_data.get("n_pairs"),
                        "slope": s_data.get("slope"),
                        "intercept": s_data.get("intercept"),
                        "r_squared": s_data.get("r_squared"),
                        "p_value": s_data.get("p_value"),
                    }
                )

    # 按相关系数绝对值降序排列
    strong_correlations.sort(key=lambda x: abs(x["pearson_r"]), reverse=True)

    analyzed_rows = analysis.get("rows")
    if analyzed_rows is None:
        analyzed_rows = analysis.get("filtered_rows")
    if analyzed_rows is None:
        analyzed_rows = (req.after_stats or {}).get("rows")
    if analyzed_rows is None:
        analyzed_rows = (req.before_stats or {}).get("rows")

    compact = {
        "filename": req.filename,
        "data_source": analysis.get("source", "unknown"),
        "analyzed_rows": analyzed_rows,
        "column_types": analysis.get("column_types") or {},
        "analysis_warnings": analysis.get("warnings") or [],
        "cleaning_summary": {
            "executed": bool(req.clean_logs),
            "before_stats": req.before_stats,
            "after_stats": req.after_stats,
            "clean_logs": req.clean_logs,
        },
        "descriptive_statistics": desc_list,
        "strong_correlations_gt_0_5": strong_correlations,
        "linear_regressions": linear_regressions,
        "hypothesis_testing": {
            "significant_items_p_lt_0_05": significant_tests,
            "other_items": insignificant_tests[:10],
        },
        "deep_statistics": _build_deep_stats_digest(req.stats_summary),
    }
    return compact


def _build_fallback_markdown(summary: Dict[str, Any], reason_tag: str = "演示模式 - 未配置 API Key") -> str:
    """
    无 API Key 或规则兜底模式下，严格基于传入的统计摘要 JSON 动态拼装一份结构化 Markdown 报告。
    """
    filename = _escape_md_inline(summary.get("filename", "未命名文件"))
    rows = summary.get("analyzed_rows")
    if rows is None:
        rows = 0
    col_types = summary.get("column_types") or {}
    num_cols = col_types.get("numeric") or []
    dt_cols = col_types.get("datetime") or []
    cat_cols = col_types.get("categorical") or []
    id_cols = col_types.get("excluded_id") or []

    clean_info = summary.get("cleaning_summary") or {}
    before_s = clean_info.get("before_stats") or {}
    after_s = clean_info.get("after_stats") or {}
    clean_logs = clean_info.get("clean_logs") or []

    desc_list = summary.get("descriptive_statistics") or []
    strong_corrs = summary.get("strong_correlations_gt_0_5") or []
    hypo = summary.get("hypothesis_testing") or {}
    sig_tests = hypo.get("significant_items_p_lt_0_05") or []
    other_tests = hypo.get("other_items") or []

    lines: List[str] = [
        f"> **[{reason_tag}]** 以下报告由内置规则引擎基于后端真实计算的清洗日志与统计摘要 JSON 自动生成。若需启用大模型深度推理，请在 `backend/.env` 中配置 `LLM_API_KEY`。",
        "",
        f"# 📊 `{filename}` 数据质量诊断与统计分析报告",
        "",
        "## 一、数据质量与清洗评估",
        "",
    ]

    if before_s and after_s:
        b_rows, a_rows = before_s.get("rows", 0), after_s.get("rows", 0)
        b_miss, a_miss = before_s.get("total_missing", 0), after_s.get("total_missing", 0)
        b_dup, a_dup = before_s.get("duplicate_rows", 0), after_s.get("duplicate_rows", 0)
        lines.append(
            f"- **样本规模与完备性变化**：清洗前原始数据共 **{b_rows}** 行 × **{before_s.get('cols', 0)}** 列，清洗后有效样本为 **{a_rows}** 行（净变化 `{a_rows - b_rows}` 行）。"
        )
        lines.append(
            f"- **冗余与缺失治理成效**：全表总缺失值由 **{b_miss}** 个降至 **{a_miss}** 个；完全重复行由 **{b_dup}** 行降至 **{a_dup}** 行。"
        )
    else:
        lines.append(
            f"- **当前分析数据源**：直接基于原始数据（共 **{rows}** 行）执行统计分析，尚未触发清洗流水线。"
        )

    if col_types:
        lines.append(
            f"- **字段语义结构**：共识别出数值分析列 **{len(num_cols)}** 个（{', '.join(f'`{_escape_md_inline(c)}`' for c in num_cols) or '无'}）、时间序列列 **{len(dt_cols)}** 个（{', '.join(f'`{_escape_md_inline(c)}`' for c in dt_cols) or '无'}）、分组类别列 **{len(cat_cols)}** 个（{', '.join(f'`{_escape_md_inline(c)}`' for c in cat_cols) or '无'}），并自动剔除了 **{len(id_cols)}** 个自增/主键列（{', '.join(f'`{_escape_md_inline(c)}`' for c in id_cols) or '无'}）。"
        )
    else:
        lines.append("- **字段语义结构**：未执行默认分析。")

    if clean_logs:
        lines.append("- **清洗执行审计摘要**：")
        for log_item in clean_logs:
            lines.append(f"  - {_escape_md_inline(log_item)}")

    lines.extend(["", "## 二、分析限制说明", ""])
    warnings = summary.get("analysis_warnings") or []
    if warnings:
        for warning in warnings:
            lines.append(f"- {_escape_md_inline(warning)}")
    else:
        lines.append("- 默认分析未记录额外限制。")

    lines.extend(["", "## 三、核心统计发现", ""])

    if desc_list:
        lines.append("### 1. 数值指标分布特征")
        for d in desc_list:
            col = _escape_md_inline(d.get("column"))
            mean_v, med_v, std_v = d.get("mean"), d.get("median"), d.get("std")
            min_v, max_v = d.get("min"), d.get("max")
            q1_v, q3_v = d.get("q1"), d.get("q3")
            lines.append(
                f"- **`{col}`**（有效样本 $N={d.get('count')}$）：均值 = **{mean_v}**，中位数 = **{med_v}**，标准差 = **{std_v}**，极值区间为 `[{min_v}, {max_v}]`，四分位区间 $[Q_1, Q_3]$ 为 `[{q1_v}, {q3_v}]`。"
            )
    else:
        lines.append("- 当前数据集未检测到有效数值型字段，无描述性统计量。")

    lines.append("")
    lines.append("### 2. 强相关特征耦合分析（$|r| > 0.5$）")
    if strong_corrs:
        for sc in strong_corrs:
            field_a = _escape_md_inline(sc.get("field_a"))
            field_b = _escape_md_inline(sc.get("field_b"))
            lines.append(
                f"- **`{field_a}` × `{field_b}`**：Pearson 相关系数 $r = {sc['pearson_r']}$（**{sc['relation']}**），提示两个指标之间存在显著的线性协同演化趋势。"
            )
    else:
        lines.append("- 数值特征间未检出 $|r| > 0.5$ 的强线性相关字段对，各指标线性独立性较高。")

    lines.append("")
    lines.append("### 3. 分组假设检验结论（显著性水平 $\\alpha = 0.05$）")
    if sig_tests:
        for st in sig_tests:
            group_col = _escape_md_inline(st.get("group_col"))
            target_col = _escape_md_inline(st.get("target_col"))
            method = _escape_md_inline(st.get("method"))
            lines.append(
                f"- ★ **显著差异**：按 **`{group_col}`**（{st['group_count']} 组）对 **`{target_col}`** 进行 `{method}`，统计量 = **{st['statistic']}**，$p = {st['p_value']} < 0.05$，表明不同分组下的指标均值/分布存在显著统计学差异。"
            )
    elif other_tests:
        lines.append(
            f"- 已完成 {len(other_tests)} 项分组检验，所有分组下的目标数值列均满足 $p \\ge 0.05$，暂未发现显著的组间差异。"
        )
    else:
        lines.append("- 当前数据未同时包含分组列（唯一值 2~10）与数值列，未触发分组显著性检验。")

    deep = summary.get("deep_statistics") or {}
    if deep:
        lines.append("")
        lines.append("### 4. 深度统计分析结论（专业统计工作台）")

        regression = deep.get("regression") or {}
        if regression:
            target = _escape_md_inline(regression.get("target_y"))
            feats = regression.get("feature_xs") or []
            feat_text = (
                ", ".join(f"`{_escape_md_inline(f)}`" for f in feats) or "无"
            )
            if regression.get("error_detail"):
                lines.append(
                    f"- **回归建模未完成**：以 **`{target}`** 为因变量、{feat_text} 为自变量的 OLS 回归被安全拦截 —— {_escape_md_inline(regression['error_detail'])}"
                )
            else:
                lines.append(
                    f"- **回归解释度（`{target}` ~ {feat_text}，$N={regression.get('n_obs')}$）**：$R^2 = {_fmt_num(regression.get('r2'))}$，调整后 $R^2 = {_fmt_num(regression.get('adj_r2'))}$，整体 F 检验 $F = {_fmt_num(regression.get('f_stat'), 3)}$、$p = {_fmt_num(regression.get('f_pvalue'), 6)}$，残差 RMSE = {_fmt_num(regression.get('rmse'))}（AIC = {_fmt_num(regression.get('aic'), 2)}）。"
                )
                univariate = regression.get("univariate") or {}
                linear = univariate.get("linear") or {}
                quadratic = univariate.get("quadratic") or {}
                if linear and quadratic:
                    better = "二次多项式" if (quadratic.get("r2") or 0) > (linear.get("r2") or 0) else "一元线性"
                    univariate_x = _escape_md_inline(univariate.get("x"))
                    linear_formula = _escape_md_inline(linear.get("formula"))
                    quadratic_formula = _escape_md_inline(quadratic.get("formula"))
                    lines.append(
                        f"- **一元拟合形态对比（`{univariate_x}`）**：线性模型 $\\hat{{y}} = {linear_formula}$（$R^2 = {_fmt_num(linear.get('r2'))}$，RMSE = {_fmt_num(linear.get('rmse'))}）vs 二次模型 $\\hat{{y}} = {quadratic_formula}$（$R^2 = {_fmt_num(quadratic.get('r2'))}$，RMSE = {_fmt_num(quadratic.get('rmse'))}），当前 **{better}** 拟合更优。"
                    )
                coefs = regression.get("coefficients") or []
                risky = [c for c in coefs if c.get("collinearity_warning")]
                if risky:
                    detail = "、".join(
                        f"`{_escape_md_inline(c.get('variable'))}`(VIF={_fmt_num(c.get('vif'), 2)})"
                        for c in risky
                    )
                    lines.append(
                        f"- ⚠️ **多重共线性预警**：{detail} 的 VIF 已超过 10 的经验阈值，系数估计不稳定且符号可能反转，建议剔除冗余自变量、做差分或改用 PCA 降维后再建模。"
                    )
                elif coefs:
                    max_vif = max([c.get("vif") or 0 for c in coefs] or [0])
                    lines.append(
                        f"- **共线性体检**：各自变量 VIF 最大值为 {_fmt_num(max_vif, 2)}，未超过 10 的经验阈值，系数可解释性良好。"
                    )
                    sig_coefs = [
                        c for c in coefs
                        if isinstance(c.get("p_value"), (int, float)) and c["p_value"] < 0.05
                    ]
                    if sig_coefs:
                        detail = "、".join(
                            f"`{_escape_md_inline(c.get('variable'))}`($\\beta = {_fmt_num(c.get('coef'))}$，$p = {_fmt_num(c.get('p_value'), 6)}$)"
                            for c in sig_coefs
                        )
                        lines.append(f"- **显著自变量**：{detail} 在 0.05 水平下对因变量有统计显著影响。")
                importances = regression.get("feature_importances") or []
                if importances:
                    detail = "、".join(
                        f"`{_escape_md_inline(item.get('variable'))}` {_fmt_num(item.get('importance'), 2)}%"
                        for item in importances
                    )
                    lines.append(f"- **随机森林特征重要性**：{detail}（基于 50 棵决策树的重要性归一化结果，用于衡量非线性贡献）。")

        difference = deep.get("difference") or {}
        if difference:
            anova = difference.get("anova") or {}
            kruskal = difference.get("kruskal") or {}
            assumptions = difference.get("assumptions") or {}
            group_col = _escape_md_inline(difference.get("group_col"))
            metric = _escape_md_inline(difference.get("metric"))
            if difference.get("error_detail"):
                lines.append(
                    f"- **组间差异分析未完成**：按 `{group_col}` 分组的 `{metric}` 比较被安全拦截 —— {_escape_md_inline(difference['error_detail'])}"
                )
            else:
                lines.append(
                    f"- **组间差异（`{metric}` 按 `{group_col}` 分组，$N={difference.get('rows')}$）**：单因素 ANOVA $F = {_fmt_num(anova.get('f_stat'), 3)}$、$p = {_fmt_num(anova.get('p_value'), 6)}$，效应量 $\\eta^2 = {_fmt_num(anova.get('eta_squared'))}$（即分组维度解释了 {_fmt_pct(anova.get('eta_squared'), 1)} 的指标变异）；非参数 Kruskal-Wallis $H = {_fmt_num(kruskal.get('h_stat'), 3)}$、$p = {_fmt_num(kruskal.get('p_value'), 6)}$。"
                )
                lines.append(
                    f"- **前提假设体检**：Shapiro-Wilk 正态性检验{'全部通过' if assumptions.get('all_normal') else '存在不通过的分组'}；Levene 方差齐性 $stat = {_fmt_num(assumptions.get('levene_stat'), 3)}$、$p = {_fmt_num(assumptions.get('levene_p_value'), 6)}$（{'方差齐' if assumptions.get('is_homogeneous') else '方差不齐'}）。{_escape_md_inline(assumptions.get('recommendation') or '')}"
                )
                posthoc = difference.get("posthoc") or {}
                comparisons = posthoc.get("comparisons") or []
                if comparisons:
                    if difference.get("control_group"):
                        control_group = _escape_md_inline(difference.get("control_group"))
                        lines.append(
                            f"- **事后两两比较（{_escape_md_inline(posthoc.get('method'))}，FDR-BH 校正，对照组 `{control_group}`）**："
                        )
                    else:
                        lines.append(
                            f"- **事后两两比较（{_escape_md_inline(posthoc.get('method'))}，FDR-BH 校正）**："
                        )
                    for item in comparisons:
                        lines.append(
                            f"  - `{_escape_md_inline(item.get('group'))}`：均值 {_fmt_num(item.get('mean'))} ± {_fmt_num(item.get('sd'))}，校正后 $p = {_fmt_num(item.get('p_adj'), 6)}$，显著性标记 **{_escape_md_inline(item.get('sig_label'))}**"
                        )
                cld = difference.get("cld") or {}
                letters = cld.get("letters") or []
                if cld.get("available") and letters:
                    detail = "、".join(
                        f"`{_escape_md_inline(item.get('group'))}`[{_escape_md_inline(item.get('letters'))}]"
                        for item in letters
                    )
                    lines.append(f"- **Tukey HSD 紧凑字母标记（共享字母即差异不显著）**：{detail}")
                elif cld.get("note"):
                    lines.append(
                        f"- **Tukey HSD 字母标记不可用**：{_escape_md_inline(cld.get('note'))}"
                    )

        correlation = deep.get("correlation") or {}
        if correlation:
            pairs = correlation.get("top_pairs") or []
            method = _escape_md_inline(correlation.get("method"))
            if correlation.get("error_detail"):
                lines.append(
                    f"- **相关性分析未完成**：{_escape_md_inline(correlation['error_detail'])}"
                )
            elif pairs:
                lines.append(f"- **{method} 相关性 Top 结果（$|r|$ 降序）**：")
                for item in pairs[:5]:
                    lines.append(
                        f"  - `{_escape_md_inline(item.get('var1'))}` × `{_escape_md_inline(item.get('var2'))}`：$r = {_fmt_num(item.get('r'))}$，$r^2 = {_fmt_num(item.get('r2'))}$（可解释 {_fmt_pct(item.get('r2'), 1)} 的共同变异），$p = {_fmt_num(item.get('p_value'), 6)}$ {_escape_md_inline(item.get('sig_label') or '')}"
                    )
            else:
                lines.append(f"- **{method} 相关性分析**：所选指标间未检出可报告的显著相关对。")

        pca = deep.get("pca") or {}
        if pca:
            components = pca.get("components") or []
            if pca.get("error_detail"):
                lines.append(
                    f"- **PCA 降维未完成**：{_escape_md_inline(pca['error_detail'])}"
                )
            elif components:
                summary_text = "、".join(
                    f"`{_escape_md_inline(item.get('component'))}` 解释 {_fmt_pct(item.get('explained_variance_ratio'), 2)}"
                    for item in components[:3]
                )
                head = components[0]
                lines.append(
                    f"- **PCA 主成分降维（$N={pca.get('n_samples')}$ 样本 × {pca.get('n_features')} 个标准化指标）**：{summary_text}；前 {len(components)} 个主成分累计解释 {_fmt_pct(head.get('cumulative_ratio'), 2)}。"
                )
                dominant = pca.get("dominant_loadings") or {}
                dominant_text = "、".join(
                    f"`{_escape_md_inline(str(key).upper())}` → `{_escape_md_inline(value.get('variable'))}`（载荷 {_fmt_num(value.get('loading'))}）"
                    for key, value in dominant.items()
                    if isinstance(value, dict)
                )
                if dominant_text:
                    lines.append(f"- **主导载荷指标**：{dominant_text}，可作为后续降维综合评分或聚类的主特征。")

        ttest = deep.get("ttest") or {}
        if ttest:
            if ttest.get("error_detail"):
                lines.append(
                    f"- **T 检验未完成**：{_escape_md_inline(ttest['error_detail'])}"
                )
            else:
                metric_parts = [
                    str(ttest.get(key))
                    for key in ("metric", "metric_a", "metric_b")
                    if ttest.get(key)
                ]
                metric_text = " vs ".join(
                    f"`{_escape_md_inline(item)}`" for item in metric_parts
                ) or "所选指标"
                parametric = ttest.get("parametric") or {}
                nonparametric = ttest.get("nonparametric") or {}
                effects = ttest.get("effect_sizes") or {}
                lines.append(
                    f"- **T 检验（{_escape_md_inline(ttest.get('mode'))}，"
                    f"{_escape_md_inline(ttest.get('alternative'))}，{metric_text}）**："
                    f"{_escape_md_inline(parametric.get('method'))} "
                    f"{_escape_md_inline(parametric.get('statistic_name'))} = "
                    f"{_fmt_num(parametric.get('statistic'), 6)}，"
                    f"$p = {_fmt_num(parametric.get('p_value'), 6)}$；"
                    f"非参数 {_escape_md_inline(nonparametric.get('method'))} "
                    f"{_escape_md_inline(nonparametric.get('statistic_name'))} = "
                    f"{_fmt_num(nonparametric.get('statistic'), 6)}，"
                    f"$p = {_fmt_num(nonparametric.get('p_value'), 6)}$。"
                )
                lines.append(
                    f"- **T 检验效应量**：Cohen's d = "
                    f"{_fmt_num(effects.get('cohen_d'))}，Hedges' g = "
                    f"{_fmt_num(effects.get('hedges_g'))}，d_z = "
                    f"{_fmt_num(effects.get('cohen_dz'))}，秩二列 r = "
                    f"{_fmt_num(effects.get('rank_biserial_r'))}。"
                )

        contingency = deep.get("contingency") or {}
        if contingency:
            row_col = _escape_md_inline(contingency.get("row_col"))
            col_col = _escape_md_inline(contingency.get("col_col"))
            if contingency.get("error_detail"):
                lines.append(
                    f"- **列联表检验未完成**：`{row_col}` × `{col_col}` —— "
                    f"{_escape_md_inline(contingency['error_detail'])}"
                )
            else:
                primary = contingency.get("primary_test") or {}
                lines.append(
                    f"- **列联表检验（`{row_col}` × `{col_col}`，"
                    f"$N={contingency.get('n_obs')}$）**："
                    f"{_escape_md_inline(primary.get('method'))} 统计量 = "
                    f"{_fmt_num(primary.get('statistic'), 6)}，"
                    f"$p = {_fmt_num(primary.get('p_value'), 6)}$，"
                    f"Cramér's V = {_fmt_num(contingency.get('cramers_v'), 6)}，"
                    f"最小期望频数 = {_fmt_num(contingency.get('min_expected'), 3)}。"
                )

        twoway = deep.get("twoway") or {}
        if twoway:
            factor_a = _escape_md_inline(twoway.get("factor_a"))
            factor_b = _escape_md_inline(twoway.get("factor_b"))
            metric = _escape_md_inline(twoway.get("metric"))
            if twoway.get("error_detail"):
                lines.append(
                    f"- **双因素 ANOVA 未完成**：`{metric}` ~ "
                    f"`{factor_a}` × `{factor_b}` —— "
                    f"{_escape_md_inline(twoway['error_detail'])}"
                )
            else:
                term_text = "；".join(
                    f"{_escape_md_inline(item.get('label'))} "
                    f"$F = {_fmt_num(item.get('f_stat'), 4)}$，"
                    f"$p = {_fmt_num(item.get('p_value'), 6)}$，"
                    f"$\\eta_p^2 = {_fmt_num(item.get('partial_eta_sq'), 4)}$"
                    for item in twoway.get("terms") or []
                    if item.get("term") != "residual"
                )
                lines.append(
                    f"- **双因素 ANOVA（`{metric}` ~ `{factor_a}` × "
                    f"`{factor_b}`，Type {twoway.get('ss_type')}）**："
                    f"{term_text or '未返回可解释效应项'}。"
                )

        distribution = deep.get("distribution") or {}
        if distribution:
            distribution_items = distribution.get("results") or []
            if distribution.get("error_detail") and not distribution_items:
                lines.append(
                    f"- **分布诊断未完成**：{_escape_md_inline(distribution['error_detail'])}"
                )
            for item in distribution_items[:10]:
                metric = _escape_md_inline(item.get("metric"))
                normality = item.get("normality") or {}
                if item.get("error_detail"):
                    lines.append(
                        f"- **分布诊断 `{metric}`**："
                        f"{_escape_md_inline(item['error_detail'])}"
                    )
                    continue
                lines.append(
                    f"- **分布诊断 `{metric}`（$N={item.get('n')}$，"
                    f"缺失 {item.get('missing')}）**：偏度 = "
                    f"{_fmt_num(item.get('skewness'))}，超额峰度 = "
                    f"{_fmt_num(item.get('kurtosis'))}，P5/P50/P95 = "
                    f"{_fmt_num(item.get('p5'))} / {_fmt_num(item.get('p50'))} / "
                    f"{_fmt_num(item.get('p95'))}；Shapiro-Wilk $p = "
                    f"{_fmt_num(normality.get('p_value'), 6)}$。"
                )

        logistic = deep.get("logistic") or {}
        if logistic:
            target = _escape_md_inline(logistic.get("target_y"))
            if logistic.get("error_detail"):
                lines.append(
                    f"- **逻辑回归未完成**：因变量 `{target}` —— "
                    f"{_escape_md_inline(logistic['error_detail'])}"
                )
            else:
                model = logistic.get("model") or {}
                metrics = logistic.get("metrics") or {}
                lines.append(
                    f"- **二分类逻辑回归（`{target}`，正类 "
                    f"`{_escape_md_inline(logistic.get('positive_label'))}`）**："
                    f"$N={model.get('n')}$，McFadden 伪 $R^2 = "
                    f"{_fmt_num(model.get('pseudo_r2'))}$，AUC = "
                    f"{_fmt_num(metrics.get('auc'))}$，准确率 = "
                    f"{_fmt_pct(metrics.get('accuracy'), 1)}，F1 = "
                    f"{_fmt_num(metrics.get('f1'))}。"
                )
                significant = [
                    item
                    for item in logistic.get("coefficients") or []
                    if item.get("variable") != "const"
                    and _p_value_below_alpha(item.get("p_value"))
                ]
                if significant:
                    detail = "、".join(
                        f"`{_escape_md_inline(item.get('variable'))}`"
                        f"（OR = {_fmt_num(item.get('odds_ratio'), 6)}，"
                        f"95% CI {_fmt_num(item.get('or_ci_low'), 6)}"
                        f"–{_fmt_num(item.get('or_ci_high'), 6)}，"
                        f"$p = {_fmt_num(item.get('p_value'), 6)}$）"
                        for item in significant
                    )
                    lines.append(f"- **逻辑回归显著 OR**：{detail}。")

    lines.extend(
        [
            "",
            "## 四、异常与潜在风险排查建议",
            "",
            "1. **数据采集与传输链路排查（针对缺失值与重复行）**：",
            "   - 若清洗日志中出现高频缺失或整行重复，建议核查上游业务表导出脚本、消息队列（Kafka/MQTT）重发机制或网关断网重连时的幂等去重逻辑。",
            "2. **传感器/业务边界校验（针对离群极值）**：",
            "   - 对于通过 IQR 或 Z-Score 检出并截断的离群点，建议排查采集终端是否存在瞬时量程漂移、单位换算不一致（如毫秒与秒混传）或人工录入错误。",
            "3. **类别分布失衡风险**：",
            "   - 对检出 $p < 0.05$ 显著差异的分组维度，需确认不同组别的采样时间窗口与外部工况是否一致，防止混杂因子导致辛普森悖论。",
            "",
            "## 五、下一步分析建议",
            "",
            "1. **构建自动化质量门禁**：将本次确认有效的清洗规则（去重 + 缺失插补 + 离群边界阈值）固化到日常 ETL 流水线入库前的校验节点。",
            "2. **多维交叉与时序下钻**：结合可视化工作台中的箱线图与时序趋势图，针对拐点时间段或高方差分组做进一步根因下钻分析。",
            "3. **特征工程与建模应用**：在进入回归或分类建模前，对强相关特征对（$|r| > 0.8$）考虑做共线性筛选或主成分降维（PCA）。",
        ]
    )

    return "\n".join(lines)


async def _stream_text_chunks(text: str, chunk_size: int = 18, delay: float = 0.015) -> AsyncGenerator[str, None]:
    """
    将文本按小块异步流式吐出，实现丝滑的前端打字机效果。
    """
    for i in range(0, len(text), chunk_size):
        yield text[i : i + chunk_size]
        await asyncio.sleep(delay)


async def stream_diagnostic_report(req: ReportRequest) -> AsyncGenerator[str, None]:
    """
    流式生成 Markdown 分析报告：
    - 若配置了有效的 LLM_API_KEY，则通过 AsyncOpenAI 流式调用大模型；
    - 若未配置 LLM_API_KEY，则启用【演示模式 - 未配置 API Key】流式输出结构化规则报告；
    - 若大模型 API 调用过程中出现鉴权失败、超时或网络异常，优雅捕获并在流中输出清晰的错误提示与规则兜底报告。
    """
    # 每次调用时重新读取环境变量，方便用户修改 .env 后无需重启即可生效
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    settings = get_settings()
    api_key = settings.llm_api_key
    base_url = settings.llm_base_url
    model_name = settings.llm_model

    compact_summary = build_compact_summary(req)

    # 无 Key 兜底模式
    if not api_key or api_key.lower() in ("your_api_key_here", "none", "null"):
        fallback_md = _build_fallback_markdown(
            compact_summary, reason_tag="演示模式 - 未配置 API Key"
        )
        async for chunk in _stream_text_chunks(fallback_md):
            yield chunk
        return

    user_prompt = (
        "以下是后端计算生成的数据清洗日志与统计分析摘要 JSON（已剔除原始明细行）。"
        "请严格依据该 JSON 中的真实数值撰写 4 章节 Markdown 诊断报告：\n\n"
        f"```json\n{json.dumps(compact_summary, ensure_ascii=False, indent=2)}\n```"
    )

    try:
        client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=45.0,
        )
        response = await client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            stream=True,
        )

        async for chunk in response:
            if not chunk.choices:
                continue
            delta_content = chunk.choices[0].delta.content
            if delta_content:
                yield delta_content

    except Exception as exc:
        err_msg = str(exc)
        error_notice = (
            f"> ⚠️ **大模型 API 调用异常**（`{type(exc).__name__}: {err_msg}`）\n"
            f"> 请检查 `backend/.env` 中的 `LLM_API_KEY`、`LLM_BASE_URL`（当前: `{base_url}`）与 `LLM_MODEL`（当前: `{model_name}`）是否正确。\n\n"
        )
        yield error_notice
        fallback_md = _build_fallback_markdown(
            compact_summary, reason_tag="应急兜底模式 - API 调用失败自动切换"
        )
        async for chunk in _stream_text_chunks(fallback_md):
            yield chunk
