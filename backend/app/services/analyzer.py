from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple
import re
import warnings

import numpy as np
import pandas as pd
from fastapi import HTTPException
from scipy import stats

from app.core.config import get_tmp_dir
from app.schemas.data import (
    AnalyzeResponse,
    ChartItem,
    ColumnTypesClassification,
    CustomAnalyzeRequest,
    CustomAnalyzeResponse,
    DescriptiveStatItem,
    GroupMetricStatItem,
    StatTestItem,
)
from app.services.cleaner import find_raw_file
from app.services.profiler import infer_column_role, read_dataframe


def _safe_float(val: Any, digits: int = 4) -> Optional[float]:
    """
    将数值安全转换为 Python float，遇到 NaN / Inf / None 一律返回 None（JSON null）。
    """
    if val is None:
        return None
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return round(f, digits)
    except Exception:
        return None


def _p_to_sig_label(p_val: Optional[float]) -> str:
    """
    根据 P 值返回学术显著性星号标记：
    p < 0.001 -> '***'
    p < 0.01  -> '**'
    p < 0.05  -> '*'
    p >= 0.05 -> 'ns'
    无法计算   -> '-'
    """
    if p_val is None:
        return "-"
    if p_val < 0.001:
        return "***"
    if p_val < 0.01:
        return "**"
    if p_val < 0.05:
        return "*"
    return "ns"


def load_dataframe_for_analysis(
    file_id: str,
) -> Tuple[pd.DataFrame, Literal["cleaned", "parsed", "raw"]]:
    """
    按优先级读取数据表：
    1. tmp/{file_id}_cleaned.csv（用户已执行清洗）
    2. tmp/{file_id}_parsed.csv（用户跳过清洗时，自动回退读取上传时经 openpyxl 预处理后的干净基准表）
    3. 原始上传文件
    """
    safe_id = Path(file_id).name
    tmp_dir = get_tmp_dir()
    cleaned_path = tmp_dir / f"{safe_id}_cleaned.csv"
    if cleaned_path.exists() and cleaned_path.is_file():
        df = pd.read_csv(cleaned_path, encoding="utf-8-sig")
        return df.replace([np.inf, -np.inf], np.nan), "cleaned"

    parsed_path = tmp_dir / f"{safe_id}_parsed.csv"
    if parsed_path.exists() and parsed_path.is_file():
        df = pd.read_csv(parsed_path, encoding="utf-8-sig")
        return df.replace([np.inf, -np.inf], np.nan), "parsed"

    raw_path = find_raw_file(file_id)
    ext = raw_path.suffix.lower()
    raw_bytes = raw_path.read_bytes()
    df, _ = read_dataframe(raw_bytes, ext)
    return df.replace([np.inf, -np.inf], np.nan), "raw"


def classify_columns(
    df: pd.DataFrame,
) -> Tuple[ColumnTypesClassification, Dict[str, pd.Series]]:
    """
    自动字段分类（与 profiler.infer_column_role 保持一致）：
    - Numeric: 普通连续/离散数值指标列（自动排除自增主键与 1~N 规律循环的 replicate_id 列）
    - Datetime: 原生时间列或文本时间解析成功率 > 80%
    - Categorical: 分组列（支持高基数如 40 个或更多处理组）
    - Excluded ID: 自增 ID 列或生物学重复编号列 (replicate_id)
    """
    numeric_cols: List[str] = []
    datetime_cols: List[str] = []
    categorical_cols: List[str] = []
    excluded_id_cols: List[str] = []
    parsed_dt_map: Dict[str, pd.Series] = {}

    total_rows = len(df)

    for col in df.columns:
        col_str = str(col)
        series = df[col]
        is_unnamed = bool(re.match(r"^未命名列_\d+$", col_str))
        role = infer_column_role(col_str, series, is_unnamed, total_rows)

        if role == "datetime":
            datetime_cols.append(col_str)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                parsed_dt_map[col_str] = pd.to_datetime(series, errors="coerce", format="mixed")
        elif role == "replicate_id":
            excluded_id_cols.append(col_str)
        elif role == "numeric":
            numeric_cols.append(col_str)
        elif role == "group":
            categorical_cols.append(col_str)

    classification = ColumnTypesClassification(
        numeric=numeric_cols,
        datetime=datetime_cols,
        categorical=categorical_cols,
        excluded_id=excluded_id_cols,
    )
    return classification, parsed_dt_map


def compute_descriptive_stats(
    df: pd.DataFrame, numeric_cols: List[str]
) -> List[DescriptiveStatItem]:
    """
    计算每个数值列的基础描述统计：均值、标准差、最小值、Q1、中位数、Q3、最大值
    """
    results: List[DescriptiveStatItem] = []
    for col in numeric_cols:
        if col not in df.columns:
            continue
        valid = pd.to_numeric(df[col], errors="coerce").dropna()
        cnt = int(len(valid))
        if cnt == 0:
            results.append(
                DescriptiveStatItem(
                    column=col,
                    count=0,
                    mean=None,
                    std=None,
                    min=None,
                    q1=None,
                    median=None,
                    q3=None,
                    max=None,
                )
            )
            continue

        q1, median, q3 = np.percentile(valid, [25, 50, 75])
        std_val = float(valid.std(ddof=1)) if cnt > 1 else None

        results.append(
            DescriptiveStatItem(
                column=col,
                count=cnt,
                mean=_safe_float(valid.mean()),
                std=_safe_float(std_val),
                min=_safe_float(valid.min()),
                q1=_safe_float(q1),
                median=_safe_float(median),
                q3=_safe_float(q3),
                max=_safe_float(valid.max()),
            )
        )
    return results


def _safe_pearson_corr_matrix(
    df_num: pd.DataFrame, cols: List[str]
) -> Tuple[List[List[Optional[float]]], List[List[Any]], List[str]]:
    """
    零方差与低样本防崩的 Pearson 相关系数矩阵计算：
    对每对列先检查有效配对样本量 >= 3 且各自标准差 > 0；
    无法估计时返回 null，并记录原因供 API warnings 使用。
    """
    n = len(cols)
    raw_matrix: List[List[Optional[float]]] = []
    matrix_points: List[List[Any]] = []
    warnings_out: List[str] = []

    for i in range(n):
        row_vals: List[Optional[float]] = []
        for j in range(n):
            if i == j:
                val = 1.0
            else:
                pair_df = df_num[[cols[i], cols[j]]].dropna()
                if len(pair_df) < 3:
                    val = None
                    warnings_out.append(
                        f"指标对 '{cols[i]}' - '{cols[j]}' 有效配对样本不足 3，相关系数无法计算。"
                    )
                else:
                    s1 = pair_df[cols[i]].to_numpy(dtype=float)
                    s2 = pair_df[cols[j]].to_numpy(dtype=float)
                    if np.std(s1) == 0 or np.std(s2) == 0:
                        val = None
                        warnings_out.append(
                            f"指标对 '{cols[i]}' - '{cols[j]}' 存在零方差指标，相关系数无法计算。"
                        )
                    else:
                        try:
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore")
                                r_res, _ = stats.pearsonr(s1, s2)
                            val = _safe_float(r_res, 3)
                        except Exception as exc:
                            val = None
                            warnings_out.append(
                                f"指标对 '{cols[i]}' - '{cols[j]}' 计算失败：{exc}"
                            )
                        if val is None:
                            warnings_out.append(
                                f"指标对 '{cols[i]}' - '{cols[j]}' 未得到有限相关系数，已置空。"
                            )
            row_vals.append(val)
            matrix_points.append([j, i, val])
        raw_matrix.append(row_vals)

    return raw_matrix, matrix_points, warnings_out


def run_group_significance_tests(
    df: pd.DataFrame, categorical_cols: List[str], numeric_cols: List[str]
) -> List[StatTestItem]:
    """
    全局分组显著性检验（带零方差与样本量 < 2 防崩保护）。
    """
    test_results: List[StatTestItem] = []
    if not categorical_cols or not numeric_cols:
        return test_results

    for g_col in categorical_cols:
        for num_col in numeric_cols:
            sub = df[[g_col, num_col]].dropna()
            if len(sub) < 4:
                continue

            groups: List[np.ndarray] = []
            for _, grp_df in sub.groupby(g_col, sort=False):
                vals = (
                    pd.to_numeric(grp_df[num_col], errors="coerce")
                    .dropna()
                    .to_numpy(dtype=float)
                )
                if len(vals) >= 2:
                    groups.append(vals)

            k = len(groups)
            if k < 2:
                continue

            # 零方差检查：若所有组都为相同常数或全部组内方差均为 0 且组间均值相同，安全跳过
            all_concat = np.concatenate(groups)
            if np.std(all_concat) == 0:
                continue
            if all(np.std(g) == 0 for g in groups):
                continue

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    if k == 2:
                        method_name = "独立样本 t 检验 (Welch's t-test)"
                        stat_val, p_val = stats.ttest_ind(groups[0], groups[1], equal_var=False)
                    else:
                        method_name = "单因素方差分析 (One-way ANOVA)"
                        stat_val, p_val = stats.f_oneway(*groups)

                safe_stat = _safe_float(stat_val, 4)
                safe_p = _safe_float(p_val, 6)
                if safe_stat is None or safe_p is None:
                    continue

                is_sig = bool(safe_p < 0.05)
                if is_sig:
                    conclusion = f"不同 [{g_col}] ({k} 组) 在 [{num_col}] 上存在显著统计学差异 (p < 0.05)"
                else:
                    conclusion = f"不同 [{g_col}] ({k} 组) 在 [{num_col}] 上未见显著差异 (p ≥ 0.05)"

                test_results.append(
                    StatTestItem(
                        method=method_name,
                        group_col=g_col,
                        target_col=num_col,
                        group_count=k,
                        statistic=safe_stat,
                        p_value=safe_p,
                        is_significant=is_sig,
                        conclusion=conclusion,
                    )
                )
            except Exception:
                continue

    return test_results


def build_charts_data(
    df: pd.DataFrame,
    classification: ColumnTypesClassification,
    parsed_dt_map: Dict[str, pd.Series],
    warnings_out: Optional[List[str]] = None,
) -> List[ChartItem]:
    """
    默认一键分析（兼容旧接口 GET /api/analyze/{file_id}）生成最多 4 类图表数据。
    """
    charts: List[ChartItem] = []
    numeric_cols = classification.numeric
    datetime_cols = classification.datetime
    categorical_cols = classification.categorical

    # 1. 相关性热力图 (correlation_heatmap)
    if len(numeric_cols) >= 2:
        corr_cols = numeric_cols[:12]
        num_df = df[corr_cols].apply(pd.to_numeric, errors="coerce")
        raw_matrix, matrix_points, correlation_warnings = _safe_pearson_corr_matrix(
            num_df, corr_cols
        )
        if warnings_out is not None:
            warnings_out.extend(correlation_warnings)

        charts.append(
            ChartItem(
                chart_id="correlation_heatmap",
                chart_type="correlation_heatmap",
                title="数值特征 Pearson 相关性热力图",
                subtitle=f"共分析 {len(corr_cols)} 个数值型特征之间的线性相关程度 (-1 ~ +1)",
                data={
                    "columns": corr_cols,
                    "matrix": raw_matrix,
                    "points": matrix_points,
                },
            )
        )

    # 2. 数值分布箱线图 (boxplot)
    if len(numeric_cols) >= 1:
        box_cols = numeric_cols[:10]
        categories: List[str] = []
        box_data: List[List[float]] = []

        for col in box_cols:
            valid = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(valid) == 0:
                continue
            q1, med, q3 = np.percentile(valid, [25, 50, 75])
            five_num = [
                _safe_float(valid.min()) or 0.0,
                _safe_float(q1) or 0.0,
                _safe_float(med) or 0.0,
                _safe_float(q3) or 0.0,
                _safe_float(valid.max()) or 0.0,
            ]
            categories.append(col)
            box_data.append(five_num)

        if categories:
            charts.append(
                ChartItem(
                    chart_id="boxplot",
                    chart_type="boxplot",
                    title="数值字段五数分布箱线图 (Boxplot)",
                    subtitle="展示各数值列的 [最小值, Q1, 中位数, Q3, 最大值] 分布形态",
                    data={
                        "columns": categories,
                        "box_data": box_data,
                    },
                )
            )

    # 3. 时序趋势折线图 (timeseries)
    if len(datetime_cols) >= 1 and len(numeric_cols) >= 1:
        dt_col = datetime_cols[0]
        target_num_cols = numeric_cols[:4]

        temp_df = df[target_num_cols].copy()
        temp_df["__dt__"] = parsed_dt_map.get(dt_col, pd.to_datetime(df[dt_col], errors="coerce"))
        temp_df = temp_df.dropna(subset=["__dt__"]).sort_values("__dt__").reset_index(drop=True)

        total_valid_ts = len(temp_df)
        if total_valid_ts >= 2:
            max_points = 500
            if total_valid_ts > max_points:
                indices = np.linspace(0, total_valid_ts - 1, max_points, dtype=int)
                temp_df = temp_df.iloc[indices].reset_index(drop=True)
                sampled_note = f"（原 {total_valid_ts} 点，已等距降采样至 {len(temp_df)} 点）"
            else:
                sampled_note = f"（共 {total_valid_ts} 个时间观测点）"

            has_time = (temp_df["__dt__"].dt.hour != 0).any() or (
                temp_df["__dt__"].dt.minute != 0
            ).any()
            fmt = "%Y-%m-%d %H:%M:%S" if has_time else "%Y-%m-%d"
            timestamps = temp_df["__dt__"].dt.strftime(fmt).tolist()

            series_list: List[Dict[str, Any]] = []
            for n_col in target_num_cols:
                vals = [
                    _safe_float(v)
                    for v in pd.to_numeric(temp_df[n_col], errors="coerce").tolist()
                ]
                series_list.append({"name": n_col, "values": vals})

            charts.append(
                ChartItem(
                    chart_id="timeseries",
                    chart_type="timeseries",
                    title=f"时间序列趋势图 ({dt_col})",
                    subtitle=f"按时间轴排序展示核心数值指标变化趋势{sampled_note}",
                    data={
                        "time_column": dt_col,
                        "timestamps": timestamps,
                        "series": series_list,
                    },
                )
            )

    # 4. 分组均值对比柱状图 (group_bar)
    if len(categorical_cols) >= 1 and len(numeric_cols) >= 1:
        g_col = categorical_cols[0]
        target_num_cols = numeric_cols[:3]

        sub = df[[g_col] + target_num_cols].dropna(subset=[g_col])
        if len(sub) > 0:
            group_names: List[str] = [str(k) for k, _ in sub.groupby(g_col, sort=False)]
            bar_series: List[Dict[str, Any]] = []

            for n_col in target_num_cols:
                means: List[Optional[float]] = []
                stds: List[Optional[float]] = []
                ses: List[Optional[float]] = []
                ns: List[int] = []
                for _, grp_df in sub.groupby(g_col, sort=False):
                    valid_vals = pd.to_numeric(grp_df[n_col], errors="coerce").dropna()
                    n_cnt = int(len(valid_vals))
                    ns.append(n_cnt)
                    if n_cnt == 0:
                        means.append(None)
                        stds.append(None)
                        ses.append(None)
                    else:
                        means.append(_safe_float(valid_vals.mean()))
                        std_v = (
                            float(valid_vals.std(ddof=1)) if n_cnt > 1 else None
                        )
                        se_v = (
                            std_v / np.sqrt(n_cnt)
                            if std_v is not None
                            else None
                        )
                        stds.append(_safe_float(std_v))
                        ses.append(_safe_float(se_v))
                bar_series.append(
                    {
                        "name": n_col,
                        "means": means,
                        "stds": stds,
                        "sds": stds,
                        "ses": ses,
                        "ns": ns,
                    }
                )

            if group_names and bar_series:
                charts.append(
                    ChartItem(
                        chart_id="group_bar",
                        chart_type="group_bar",
                        title=f"按 [{g_col}] 分组的均值对比柱状图",
                        subtitle=f"展示共 {len(group_names)} 个分组下数值指标的均值与标准差 (Mean ± SD)",
                        data={
                            "group_column": g_col,
                            "groups": group_names,
                            "series": bar_series,
                        },
                    )
                )

    return charts


def run_analysis_pipeline(file_id: str) -> AnalyzeResponse:
    """
    执行默认一键数据统计检验与可视化图表生成流水线（GET /api/analyze/{file_id}）。
    """
    df, source_tag = load_dataframe_for_analysis(file_id)
    total_rows = int(len(df))

    classification, parsed_dt_map = classify_columns(df)
    descriptive_stats = compute_descriptive_stats(df, classification.numeric)
    stat_tests = run_group_significance_tests(
        df, classification.categorical, classification.numeric
    )
    analysis_warnings: List[str] = []
    charts = build_charts_data(
        df,
        classification,
        parsed_dt_map,
        warnings_out=analysis_warnings,
    )

    return AnalyzeResponse(
        file_id=file_id,
        source=source_tag,
        rows=total_rows,
        column_types=classification,
        descriptive_stats=descriptive_stats,
        stat_tests=stat_tests,
        charts=charts,
        warnings=analysis_warnings,
    )


# ==================== 自选分组 + 对照组显著性 + 排序 + 自选绘图引擎 ====================


def run_custom_analysis_pipeline(req: CustomAnalyzeRequest) -> CustomAnalyzeResponse:
    """
    核心自选分析引擎 (POST /api/analyze/custom)：
    1. 加载数据（优先 _cleaned.csv，否则自动回退 _parsed.csv / raw）
    2. 对分组列去除首尾隐形空格，按 selected_groups 过滤并保持顺序
    3. 计算各分组在每个 selected_metric 上的统计量，并在检测非零方差与样本量 >= 2 后与 control_group 进行 Welch's t 检验
    4. 若 sort_by == "mean_desc"，按第一选中指标的均值降序排列各分组（若指定了 control_group，对照组始终排在首位）
    5. 严格按用户请求的 chart_types 按需生成对应的图表数据
    """
    df, source_tag = load_dataframe_for_analysis(req.file_id)

    if req.group_col not in df.columns:
        raise HTTPException(
            status_code=400,
            detail=f"指定的分组列 '{req.group_col}' 在数据表中不存在。可选列: {list(df.columns)}",
        )

    valid_metrics = [m for m in req.selected_metrics if m in df.columns and m != req.group_col]
    if not valid_metrics:
        raise HTTPException(
            status_code=400,
            detail="请至少选择一个有效的数值指标列 (selected_metrics)。",
        )

    df = df.copy()
    df[req.group_col] = df[req.group_col].astype(str).str.strip()
    df = df[
        df[req.group_col].notna()
        & (df[req.group_col] != "")
        & (df[req.group_col].str.lower() != "nan")
    ]

    all_available_groups = list(dict.fromkeys(df[req.group_col].tolist()))
    if not all_available_groups:
        raise HTTPException(status_code=400, detail=f"分组列 '{req.group_col}' 中无有效分组数据。")

    if req.selected_groups:
        available_set = set(all_available_groups)
        ordered_groups = list(
            dict.fromkeys([g.strip() for g in req.selected_groups if g.strip() in available_set])
        )
        if not ordered_groups:
            raise HTTPException(
                status_code=400,
                detail="所选分组 (selected_groups) 在数据表中均未匹配到记录。",
            )
    else:
        ordered_groups = all_available_groups

    effective_control: Optional[str] = None
    if req.control_group and req.control_group.strip():
        ctrl_name = req.control_group.strip()
        if ctrl_name in all_available_groups:
            effective_control = ctrl_name
            if ctrl_name not in ordered_groups:
                ordered_groups.insert(0, ctrl_name)

    sub_df = df[df[req.group_col].isin(ordered_groups)].copy()
    filtered_rows = int(len(sub_df))

    # 先对所有选中分组与指标计算统计量和显著性检验
    stats_lookup: Dict[str, Dict[str, Dict[str, Any]]] = {m: {} for m in valid_metrics}

    for metric in valid_metrics:
        metric_series_by_group: Dict[str, np.ndarray] = {}
        for g in ordered_groups:
            g_rows = sub_df[sub_df[req.group_col] == g]
            vals = (
                pd.to_numeric(g_rows[metric], errors="coerce")
                .replace([np.inf, -np.inf], np.nan)
                .dropna()
                .to_numpy(dtype=float)
            )
            metric_series_by_group[g] = vals

        ctrl_vals = (
            metric_series_by_group.get(effective_control)
            if effective_control is not None
            else None
        )

        for g in ordered_groups:
            vals = metric_series_by_group[g]
            n_cnt = int(len(vals))
            is_ctrl = bool(effective_control is not None and g == effective_control)

            if n_cnt == 0:
                mean_v = sd_v = se_v = med_v = q1_v = q3_v = min_v = max_v = None
                five_num = [0.0, 0.0, 0.0, 0.0, 0.0]
            else:
                q1_raw, med_raw, q3_raw = np.percentile(vals, [25, 50, 75])
                mean_v = _safe_float(np.mean(vals))
                sd_raw = float(np.std(vals, ddof=1)) if n_cnt > 1 else None
                se_raw = (
                    sd_raw / np.sqrt(n_cnt) if sd_raw is not None else None
                )
                sd_v = _safe_float(sd_raw)
                se_v = _safe_float(se_raw)
                med_v = _safe_float(med_raw)
                q1_v = _safe_float(q1_raw)
                q3_v = _safe_float(q3_raw)
                min_v = _safe_float(np.min(vals))
                max_v = _safe_float(np.max(vals))
                five_num = [
                    min_v if min_v is not None else 0.0,
                    q1_v if q1_v is not None else 0.0,
                    med_v if med_v is not None else 0.0,
                    q3_v if q3_v is not None else 0.0,
                    max_v if max_v is not None else 0.0,
                ]

            # 对照组显著性检验（严格零方差与样本数 < 2 防崩）
            t_stat_v: Optional[float] = None
            p_val_v: Optional[float] = None
            sig_label = "-"

            if is_ctrl:
                sig_label = "control"
            elif effective_control is not None and ctrl_vals is not None:
                if len(ctrl_vals) >= 2 and n_cnt >= 2:
                    std_ctrl = float(np.std(ctrl_vals, ddof=1))
                    std_curr = float(np.std(vals, ddof=1))
                    # 若两组标准差均为 0（零方差），无法做 t 检验，安全返回 "-"
                    if std_ctrl == 0.0 and std_curr == 0.0:
                        t_stat_v = None
                        p_val_v = None
                        sig_label = "-"
                    else:
                        try:
                            with warnings.catch_warnings():
                                warnings.simplefilter("ignore")
                                t_res, p_res = stats.ttest_ind(vals, ctrl_vals, equal_var=False)
                            t_stat_v = _safe_float(t_res, 4)
                            p_val_v = _safe_float(p_res, 6)
                            sig_label = _p_to_sig_label(p_val_v)
                        except Exception:
                            t_stat_v = None
                            p_val_v = None
                            sig_label = "-"

            stats_lookup[metric][g] = {
                "n": n_cnt,
                "mean": mean_v,
                "sd": sd_v,
                "se": se_v,
                "median": med_v,
                "q1": q1_v,
                "q3": q3_v,
                "min": min_v,
                "max": max_v,
                "five_num": five_num,
                "raw_values": [_safe_float(v) for v in vals.tolist()],
                "is_control": is_ctrl,
                "t_stat": t_stat_v,
                "p_value": p_val_v,
                "sig_label": sig_label,
            }

    # 排序逻辑：支持 original 或 mean_desc（按第一选中指标均值降序），若指定了 control_group 则对照组始终置顶
    primary_metric = valid_metrics[0]
    if req.sort_by == "mean_desc":
        ordered_groups = sorted(
            ordered_groups,
            key=lambda g: (
                stats_lookup[primary_metric][g]["mean"]
                if stats_lookup[primary_metric][g]["mean"] is not None
                else float("-inf")
            ),
            reverse=True,
        )

    if effective_control and effective_control in ordered_groups:
        ordered_groups = [effective_control] + [
            g for g in ordered_groups if g != effective_control
        ]

    # 按最终排序后的 ordered_groups 组装 group_stats_list
    group_stats_list: List[GroupMetricStatItem] = []
    for metric in valid_metrics:
        for g in ordered_groups:
            info = stats_lookup[metric][g]
            group_stats_list.append(
                GroupMetricStatItem(
                    group=g,
                    metric=metric,
                    n=info["n"],
                    mean=info["mean"],
                    sd=info["sd"],
                    se=info["se"],
                    median=info["median"],
                    q1=info["q1"],
                    q3=info["q3"],
                    min=info["min"],
                    max=info["max"],
                    is_control=info["is_control"],
                    t_stat=info["t_stat"],
                    p_value=info["p_value"],
                    sig_label=info["sig_label"],
                )
            )

    # 按需生成用户勾选的 chart_types
    charts: List[ChartItem] = []
    requested_types = list(dict.fromkeys(req.chart_types))

    for c_type in requested_types:
        # 1. 分组均值对比柱状图（带 SD/SE 误差棒数据与对照组显著性星号）
        if c_type == "group_bar":
            bar_series: List[Dict[str, Any]] = []
            for metric in valid_metrics:
                m_lookup = stats_lookup[metric]
                bar_series.append(
                    {
                        "name": metric,
                        "means": [m_lookup[g]["mean"] for g in ordered_groups],
                        "sds": [m_lookup[g]["sd"] for g in ordered_groups],
                        "stds": [m_lookup[g]["sd"] for g in ordered_groups],
                        "ses": [m_lookup[g]["se"] for g in ordered_groups],
                        "ns": [m_lookup[g]["n"] for g in ordered_groups],
                        "p_values": [m_lookup[g]["p_value"] for g in ordered_groups],
                        "sig_labels": [m_lookup[g]["sig_label"] for g in ordered_groups],
                    }
                )

            ctrl_subtitle = (
                f"对照组 [{effective_control}] 已置顶高亮，误差棒为 Mean ± SD，柱顶标注 Welch's t 检验显著性 (* p<0.05, ** p<0.01, *** p<0.001)"
                if effective_control
                else f"展示所选 {len(ordered_groups)} 个分组在 {len(valid_metrics)} 个指标上的 Mean ± SD"
            )
            charts.append(
                ChartItem(
                    chart_id="group_bar",
                    chart_type="group_bar",
                    title=f"分组均值对比与显著性柱状图 ({req.group_col})",
                    subtitle=ctrl_subtitle,
                    data={
                        "group_column": req.group_col,
                        "control_group": effective_control,
                        "groups": ordered_groups,
                        "metrics": valid_metrics,
                        "series": bar_series,
                    },
                )
            )

        # 2. 箱线图叠加原始散点 (boxplot_strip)
        elif c_type == "boxplot_strip":
            metrics_box_data: List[Dict[str, Any]] = []
            for metric in valid_metrics:
                m_lookup = stats_lookup[metric]
                box_data = [m_lookup[g]["five_num"] for g in ordered_groups]
                scatter_points: List[List[Any]] = []
                for g_idx, g in enumerate(ordered_groups):
                    for val in m_lookup[g]["raw_values"]:
                        if val is not None:
                            scatter_points.append([g_idx, val, g])
                metrics_box_data.append(
                    {
                        "metric": metric,
                        "box_data": box_data,
                        "scatter_points": scatter_points,
                        "sig_labels": [m_lookup[g]["sig_label"] for g in ordered_groups],
                        "p_values": [m_lookup[g]["p_value"] for g in ordered_groups],
                    }
                )

            primary = metrics_box_data[0]
            charts.append(
                ChartItem(
                    chart_id="boxplot_strip",
                    chart_type="boxplot_strip",
                    title=f"分组五数分布箱线图与样本散点 ({primary['metric']})",
                    subtitle=f"展示各处理组 [Min, Q1, Median, Q3, Max] 箱线分布及生物学重复单点观测值（支持切换 {len(valid_metrics)} 个指标）",
                    data={
                        "group_column": req.group_col,
                        "control_group": effective_control,
                        "groups": ordered_groups,
                        "primary_metric": primary["metric"],
                        "box_data": primary["box_data"],
                        "scatter_points": primary["scatter_points"],
                        "sig_labels": primary["sig_labels"],
                        "metrics_data": metrics_box_data,
                    },
                )
            )

        # 3. 选中分组子集与选中指标的相关性热力图 (correlation_heatmap，需指标 >= 2)
        elif c_type == "correlation_heatmap":
            if len(valid_metrics) >= 2:
                num_df = sub_df[valid_metrics].apply(pd.to_numeric, errors="coerce")
                raw_matrix, matrix_points, _ = _safe_pearson_corr_matrix(
                    num_df, valid_metrics
                )

                charts.append(
                    ChartItem(
                        chart_id="correlation_heatmap",
                        chart_type="correlation_heatmap",
                        title="选中分组子集 Pearson 相关性热力图",
                        subtitle=f"基于当前选中的 {len(ordered_groups)} 个分组（{filtered_rows} 行样本）计算 {len(valid_metrics)} 个指标的相关系数矩阵",
                        data={
                            "columns": valid_metrics,
                            "matrix": raw_matrix,
                            "points": matrix_points,
                        },
                    )
                )

        # 4. 多指标 Z-score 标准化综合表现热力图 (normalized_heatmap，需指标 >= 2)
        elif c_type == "normalized_heatmap":
            if len(valid_metrics) >= 2:
                raw_means_matrix: List[List[Optional[float]]] = []
                for g in ordered_groups:
                    row_means = [stats_lookup[m][g]["mean"] for m in valid_metrics]
                    raw_means_matrix.append(row_means)

                means_df = pd.DataFrame(
                    raw_means_matrix, index=ordered_groups, columns=valid_metrics, dtype=float
                )

                z_df = pd.DataFrame(index=ordered_groups, columns=valid_metrics, dtype=float)
                for m in valid_metrics:
                    col_s = means_df[m]
                    valid_s = col_s.dropna()
                    if len(valid_s) >= 2:
                        c_mean = float(valid_s.mean())
                        c_std = float(valid_s.std(ddof=0))
                        if c_std > 0:
                            z_df[m] = (col_s - c_mean) / c_std
                        else:
                            z_df[m] = 0.0
                    else:
                        z_df[m] = 0.0

                z_matrix: List[List[Optional[float]]] = []
                heatmap_points: List[List[Any]] = []
                for g_idx, g in enumerate(ordered_groups):
                    z_row: List[Optional[float]] = []
                    for m_idx, m in enumerate(valid_metrics):
                        z_val = _safe_float(z_df.loc[g, m], 3)
                        raw_mean_val = _safe_float(means_df.loc[g, m], 4)
                        sig_lbl = stats_lookup[m][g]["sig_label"]
                        if z_val is None:
                            z_val = 0.0
                        z_row.append(z_val)
                        heatmap_points.append([m_idx, g_idx, z_val, raw_mean_val, sig_lbl])
                    z_matrix.append(z_row)

                charts.append(
                    ChartItem(
                        chart_id="normalized_heatmap",
                        chart_type="normalized_heatmap",
                        title="各处理组多指标 Z-Score 标准化综合表现热力图",
                        subtitle="横轴为测量指标，纵轴为处理组；颜色代表组均值在该指标下的相对高低（按列 Z-Score 标准化）",
                        data={
                            "group_column": req.group_col,
                            "control_group": effective_control,
                            "groups": ordered_groups,
                            "metrics": valid_metrics,
                            "z_matrix": z_matrix,
                            "raw_mean_matrix": raw_means_matrix,
                            "points": heatmap_points,
                        },
                    )
                )

        # 5. 双变量散点回归图 (scatter_regression，需选中指标 >= 2)
        elif c_type == "scatter_regression":
            if len(valid_metrics) >= 2:
                x_col = (
                    req.scatter_x
                    if req.scatter_x and req.scatter_x in valid_metrics
                    else valid_metrics[0]
                )
                y_col = (
                    req.scatter_y
                    if req.scatter_y and req.scatter_y in valid_metrics and req.scatter_y != x_col
                    else next((m for m in valid_metrics if m != x_col), valid_metrics[1])
                )

                # 提取 X / Y 均非空的有效行
                pair_df = sub_df[[req.group_col, x_col, y_col]].copy()
                pair_df[x_col] = pd.to_numeric(pair_df[x_col], errors="coerce").replace(
                    [np.inf, -np.inf], np.nan
                )
                pair_df[y_col] = pd.to_numeric(pair_df[y_col], errors="coerce").replace(
                    [np.inf, -np.inf], np.nan
                )
                pair_df = pair_df.dropna(subset=[x_col, y_col])

                group_points: Dict[str, List[List[float]]] = {}
                for g in ordered_groups:
                    g_sub = pair_df[pair_df[req.group_col] == g]
                    pts: List[List[float]] = []
                    for _, r_row in g_sub.iterrows():
                        xv = _safe_float(r_row[x_col], 4)
                        yv = _safe_float(r_row[y_col], 4)
                        if xv is not None and yv is not None:
                            pts.append([xv, yv])
                    if pts:
                        group_points[g] = pts

                x_arr = pair_df[x_col].to_numpy(dtype=float)
                y_arr = pair_df[y_col].to_numpy(dtype=float)
                n_pairs = int(len(pair_df))

                slope_v: Optional[float] = None
                intercept_v: Optional[float] = None
                r_val_v: Optional[float] = None
                r_sq_v: Optional[float] = None
                p_val_v: Optional[float] = None
                line_points: List[List[float]] = []

                if n_pairs >= 2 and np.std(x_arr) > 0 and np.std(y_arr) > 0:
                    try:
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            reg = stats.linregress(x_arr, y_arr)
                        slope_v = _safe_float(reg.slope, 4)
                        intercept_v = _safe_float(reg.intercept, 4)
                        r_val_v = _safe_float(reg.rvalue, 4)
                        r_sq_v = _safe_float(reg.rvalue ** 2, 4) if reg.rvalue is not None else None
                        p_val_v = _safe_float(reg.pvalue, 6)

                        if slope_v is not None and intercept_v is not None:
                            x_min = float(np.min(x_arr))
                            x_max = float(np.max(x_arr))
                            y_pred_min = _safe_float(slope_v * x_min + intercept_v, 4)
                            y_pred_max = _safe_float(slope_v * x_max + intercept_v, 4)
                            x_min_s = _safe_float(x_min, 4)
                            x_max_s = _safe_float(x_max, 4)
                            if (
                                x_min_s is not None
                                and x_max_s is not None
                                and y_pred_min is not None
                                and y_pred_max is not None
                            ):
                                line_points = [[x_min_s, y_pred_min], [x_max_s, y_pred_max]]
                    except Exception:
                        pass

                if r_sq_v is not None and p_val_v is not None:
                    p_str = "< 0.0001" if p_val_v < 0.0001 else f"= {p_val_v:.4f}"
                    sign_str = "+" if (intercept_v or 0) >= 0 else "-"
                    eq_str = f"y = {slope_v}x {sign_str} {abs(intercept_v or 0):.4f}"
                    sub_text = f"线性拟合: {eq_str} | R² = {r_sq_v} | p {p_str} (N = {n_pairs})"
                else:
                    sub_text = f"共 {n_pairs} 个有效配对样本点（样本量不足或零方差，未生成拟合直线）"

                charts.append(
                    ChartItem(
                        chart_id="scatter_regression",
                        chart_type="scatter_regression",
                        title=f"双变量散点与线性回归图 ({x_col} vs {y_col})",
                        subtitle=sub_text,
                        data={
                            "x_metric": x_col,
                            "y_metric": y_col,
                            "n_pairs": n_pairs,
                            "groups": [g for g in ordered_groups if g in group_points],
                            "control_group": effective_control,
                            "group_points": group_points,
                            "slope": slope_v,
                            "intercept": intercept_v,
                            "r_value": r_val_v,
                            "r_squared": r_sq_v,
                            "p_value": p_val_v,
                            "line_points": line_points,
                        },
                    )
                )

        # 6. 多指标对比雷达图 (radar，需选中指标 >= 3)
        elif c_type == "radar":
            if len(valid_metrics) >= 3:
                indicators: List[Dict[str, Any]] = []
                valid_radar_metrics: List[str] = []

                for m in valid_metrics:
                    m_means = [
                        stats_lookup[m][g]["mean"]
                        for g in ordered_groups
                        if stats_lookup[m][g]["mean"] is not None
                    ]
                    if not m_means:
                        continue
                    max_mean = float(max(m_means))
                    min_mean = float(min(m_means))
                    # 若全为 0，安全设为 1.0 避免雷达图坐标轴崩溃
                    if max_mean == 0 and min_mean == 0:
                        max_bound = 1.0
                    elif max_mean > 0:
                        max_bound = round(max_mean * 1.15, 4)
                    else:
                        max_bound = 0.0
                    min_bound = round(min_mean * 1.15, 4) if min_mean < 0 else 0.0

                    valid_radar_metrics.append(m)
                    indicators.append(
                        {
                            "name": m,
                            "max": _safe_float(max_bound, 4) or 1.0,
                            "min": _safe_float(min_bound, 4) or 0.0,
                        }
                    )

                if len(valid_radar_metrics) >= 3:
                    radar_series_data: List[Dict[str, Any]] = []
                    for g in ordered_groups:
                        vals = [
                            stats_lookup[m][g]["mean"]
                            if stats_lookup[m][g]["mean"] is not None
                            else 0.0
                            for m in valid_radar_metrics
                        ]
                        radar_series_data.append(
                            {
                                "name": g,
                                "value": vals,
                                "is_control": bool(
                                    effective_control is not None and g == effective_control
                                ),
                            }
                        )

                    charts.append(
                        ChartItem(
                            chart_id="radar",
                            chart_type="radar",
                            title=f"多指标表型综合对比雷达图 ({len(valid_radar_metrics)} 维指标)",
                            subtitle=f"各轴上限已按该指标组最大均值的 1.15 倍自适应量纲归一化（共对比 {len(ordered_groups)} 个处理组）",
                            data={
                                "group_column": req.group_col,
                                "control_group": effective_control,
                                "groups": ordered_groups,
                                "metrics": valid_radar_metrics,
                                "indicators": indicators,
                                "series_data": radar_series_data,
                            },
                        )
                    )

    return CustomAnalyzeResponse(
        file_id=req.file_id,
        source=source_tag,
        group_col=req.group_col,
        ordered_groups=ordered_groups,
        control_group=effective_control,
        selected_metrics=valid_metrics,
        sort_by=req.sort_by,
        filtered_rows=filtered_rows,
        group_stats=group_stats_list,
        charts=charts,
    )
