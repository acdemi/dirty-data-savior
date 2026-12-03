from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


SuggestedRoleType = Literal["group", "replicate_id", "numeric", "datetime", "text"]


class ColumnInfo(BaseModel):
    name: str = Field(..., description="列名称（无表头列已自动命名为 未命名列_1, 未命名列_2...）")
    dtype: str = Field(..., description="推断的数据类型")
    missing_count: int = Field(..., description="缺失值数量")
    missing_rate: float = Field(..., description="缺失率 (0.0 ~ 1.0)")
    suggested_role: SuggestedRoleType = Field(
        "numeric",
        description="推荐列角色：group(分组列) / replicate_id(重复编号列) / numeric(数值指标列) / datetime(时间列) / text(普通文本列)",
    )


class DataProfileResponse(BaseModel):
    file_id: str = Field(..., description="服务端暂存的唯一文件ID")
    filename: str = Field(..., description="原始文件名")
    encoding: Optional[str] = Field(None, description="文件编码（CSV适用，Excel为 XLSX (OpenPyXL 合并展开)）")
    sheet_names: List[str] = Field(
        default_factory=list, description="Excel 工作簿中的所有 Sheet 名称列表（CSV 为空列表）"
    )
    active_sheet: Optional[str] = Field(
        None, description="当前解析生效的 Sheet 名称（CSV 为 None）"
    )
    rows: int = Field(..., description="有效总行数（已剔除全空分隔行）")
    cols: int = Field(..., description="有效总列数（已剔除全空分隔列）")
    duplicate_rows: int = Field(..., description="完全重复的行数")
    columns_info: List[ColumnInfo] = Field(..., description="各列的字段体检与角色推断信息")
    group_candidates: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="潜在分组列及其按原始出现顺序排列的完整去重分组列表",
    )
    preview: List[Dict[str, Any]] = Field(..., description="前 10 行数据预览")


class SwitchSheetRequest(BaseModel):
    file_id: str = Field(..., description="已上传的 Excel 文件唯一ID")
    sheet_name: str = Field(..., description="要切换并重新解析的目标 Sheet 名称")


class CleanRequest(BaseModel):
    file_id: str = Field(..., description="待清洗的文件唯一ID")
    drop_duplicates: bool = Field(True, description="是否去除重复行")
    missing_strategy: Literal["none", "drop", "mean", "median", "ffill"] = Field(
        "median",
        description="缺失值处理策略：none(不处理) / drop(删除含缺失行) / mean(均值填充) / median(中位数填充) / ffill(前向填充)",
    )
    outlier_method: Literal["none", "iqr", "zscore"] = Field(
        "iqr",
        description="异常值检测方法（仅对数值列生效）：none(不处理) / iqr(四分位距法) / zscore(标准差法)",
    )
    outlier_action: Literal["drop", "clip"] = Field(
        "clip",
        description="异常值处置方式：drop(删除所在行) / clip(截断至上下边界)",
    )
    group_col: Optional[str] = Field(
        None, description="指定的分组列名称（配合 group_wise_clean 使用）"
    )
    group_wise_clean: bool = Field(
        False,
        description="是否按分组内独立执行缺失值填充和异常值检测（防止高产/特殊处理组被误判为全局离群值）",
    )
    ignore_cols: List[str] = Field(
        default_factory=list,
        description="清洗时忽略的列（例如生物学重复编号列 1~12），原样保留不参与统计填充与异常检测",
    )


class CleanResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    logs: List[str] = Field(..., description="每一步具体改动的中文日志")
    before_stats: Dict[str, int] = Field(
        ..., description="清洗前指标：rows, cols, total_missing, duplicate_rows"
    )
    after_stats: Dict[str, int] = Field(
        ..., description="清洗后指标：rows, cols, total_missing, duplicate_rows"
    )
    preview: List[Dict[str, Any]] = Field(
        ..., description="清洗后前 10 行数据预览（NaN/Inf 已转为 null）"
    )


# ==================== 第三阶段：自动统计分析与可视化模型 ====================


class ColumnTypesClassification(BaseModel):
    numeric: List[str] = Field(default_factory=list, description="数值列（已排除自增ID/重复编号列）")
    datetime: List[str] = Field(default_factory=list, description="时间序列列")
    categorical: List[str] = Field(default_factory=list, description="分组类别列")
    excluded_id: List[str] = Field(default_factory=list, description="被识别并排除的自增/重复编号ID列")


class DescriptiveStatItem(BaseModel):
    column: str = Field(..., description="数值列名称")
    count: int = Field(..., description="有效非空样本数")
    mean: Optional[float] = Field(None, description="均值")
    std: Optional[float] = Field(None, description="标准差")
    min: Optional[float] = Field(None, description="最小值")
    q1: Optional[float] = Field(None, description="25%分位数 (Q1)")
    median: Optional[float] = Field(None, description="中位数 (50%)")
    q3: Optional[float] = Field(None, description="75%分位数 (Q3)")
    max: Optional[float] = Field(None, description="最大值")


class StatTestItem(BaseModel):
    method: str = Field(..., description="检验方法名称（独立样本 t 检验 / 单因素方差分析 ANOVA）")
    group_col: str = Field(..., description="分组列名称")
    target_col: str = Field(..., description="目标数值列名称")
    group_count: int = Field(..., description="参与检验的有效分组数")
    statistic: Optional[float] = Field(None, description="检验统计量 (t 值或 F 值)")
    p_value: Optional[float] = Field(None, description="P 值")
    is_significant: bool = Field(False, description="是否显著 (p < 0.05)")
    conclusion: str = Field(..., description="中文统计结论说明")


class ChartItem(BaseModel):
    chart_id: str = Field(..., description="图表唯一标识")
    chart_type: Literal[
        "correlation_heatmap",
        "boxplot",
        "timeseries",
        "group_bar",
        "boxplot_strip",
        "normalized_heatmap",
        "scatter_regression",
        "radar",
    ] = Field(..., description="图表类型")
    title: str = Field(..., description="图表主标题")
    subtitle: str = Field("", description="图表副标题或数据说明")
    data: Dict[str, Any] = Field(..., description="图表渲染所需的结构化数据")


class AnalyzeResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: Literal["cleaned", "parsed", "raw"] = Field(
        ..., description="数据来源：cleaned(清洗后数据) / parsed(预处理表) / raw(原始数据)"
    )
    rows: int = Field(..., description="分析数据集总行数")
    column_types: ColumnTypesClassification = Field(..., description="自动推断的字段分类结果")
    descriptive_stats: List[DescriptiveStatItem] = Field(
        default_factory=list, description="数值列基础描述统计列表"
    )
    stat_tests: List[StatTestItem] = Field(
        default_factory=list, description="分组显著性检验结果列表"
    )
    charts: List[ChartItem] = Field(
        default_factory=list, description="自动匹配的交互式图表数据列表"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="默认分析过程中无法计算或已跳过的项目说明",
    )


# ==================== 自选分组、对照组显著性与自选绘图模型 ====================


CustomChartType = Literal[
    "group_bar",
    "boxplot_strip",
    "correlation_heatmap",
    "normalized_heatmap",
    "scatter_regression",
    "radar",
]


class CustomAnalyzeRequest(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    group_col: str = Field(..., description="用户选定的分组列名称")
    selected_groups: List[str] = Field(
        default_factory=list,
        description="用户选中的分组列表（保持用户选择顺序；若为空则默认全选）",
    )
    control_group: Optional[str] = Field(
        None,
        description="用户指定的对照组名称（如 LP+DMSO；若指定则排在首位并与其他各组做 Welch's t-test）",
    )
    selected_metrics: List[str] = Field(
        ..., description="用户勾选的数值指标列列表（支持单选或多选）"
    )
    chart_types: List[CustomChartType] = Field(
        default_factory=lambda: [
            "group_bar",
            "boxplot_strip",
            "correlation_heatmap",
            "normalized_heatmap",
        ],
        description="用户自选要生成的图表类型列表",
    )
    sort_by: Literal["original", "mean_desc"] = Field(
        "original",
        description="分组排序方式：original(保持原始/用户勾选顺序，对照组置顶) / mean_desc(按第一选中指标均值降序，对照组置顶)",
    )
    scatter_x: Optional[str] = Field(
        None,
        description="双变量散点回归图指定的 X 轴指标（未传时默认取 selected_metrics 的第 1 项）",
    )
    scatter_y: Optional[str] = Field(
        None,
        description="双变量散点回归图指定的 Y 轴指标（未传时默认取 selected_metrics 的第 2 项）",
    )


class GroupMetricStatItem(BaseModel):
    group: str = Field(..., description="处理组名称")
    metric: str = Field(..., description="数值指标名称")
    n: int = Field(..., description="有效样本数")
    mean: Optional[float] = Field(None, description="均值")
    sd: Optional[float] = Field(None, description="标准差 (SD)")
    se: Optional[float] = Field(None, description="标准误 (SE = SD / sqrt(n))")
    median: Optional[float] = Field(None, description="中位数")
    q1: Optional[float] = Field(None, description="25%分位数")
    q3: Optional[float] = Field(None, description="75%分位数")
    min: Optional[float] = Field(None, description="最小值")
    max: Optional[float] = Field(None, description="最大值")
    is_control: bool = Field(False, description="是否为对照组")
    t_stat: Optional[float] = Field(None, description="与对照组相比的 Welch's t 统计量")
    p_value: Optional[float] = Field(None, description="与对照组相比的 P 值")
    sig_label: str = Field(
        "-",
        description="显著性标记：control(对照组) / ***(p<0.001) / **(p<0.01) / *(p<0.05) / ns(不显著) / -(无法计算)",
    )


class CustomAnalyzeResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: Literal["cleaned", "parsed", "raw"] = Field(..., description="数据来源")
    group_col: str = Field(..., description="分组列名称")
    ordered_groups: List[str] = Field(
        ..., description="最终用于展示和绘图的分组顺序（若指定了 control_group 则对照组置顶）"
    )
    control_group: Optional[str] = Field(None, description="生效的对照组名称")
    selected_metrics: List[str] = Field(..., description="生效的数值指标列")
    sort_by: Literal["original", "mean_desc"] = Field("original", description="生效的排序方式")
    filtered_rows: int = Field(..., description="按选中分组过滤后的总行数")
    group_stats: List[GroupMetricStatItem] = Field(
        default_factory=list,
        description="各分组在各指标上的详细统计量及与对照组的显著性检验结果",
    )
    charts: List[ChartItem] = Field(
        default_factory=list, description="按用户所选 chart_types 生成的图表数据列表"
    )


# ==================== 第四阶段：AI 诊断报告请求模型 ====================


class ReportRequest(BaseModel):
    filename: str = Field(..., description="原始数据文件名")
    clean_logs: List[str] = Field(default_factory=list, description="数据清洗步骤日志")
    before_stats: Optional[Dict[str, Any]] = Field(None, description="清洗前统计指标")
    after_stats: Optional[Dict[str, Any]] = Field(None, description="清洗后统计指标")
    analysis_result: Optional[Dict[str, Any]] = Field(
        None, description="传统分组统计与图表结果对象（Tab2 自选分析；仅做深度统计时可为空）"
    )
    stats_summary: Optional[Dict[str, Any]] = Field(
        None,
        description="Tab2 专业统计分析工作台的深度统计结果精简摘要（回归 R²/VIF、ANOVA η²/Tukey 字母、相关性 Top 对、PCA 解释率与载荷）",
    )


class ExportBundleRequest(BaseModel):
    """一键分析包导出请求。"""

    file_id: str = Field(..., description="已上传文件的唯一 ID")
    filename: str = Field("dataset.csv", description="用户可见的原始文件名")
    report_markdown: Optional[str] = Field(None, description="已生成的分析报告 Markdown")
    stats_summary: Optional[Dict[str, Any]] = Field(
        None, description="Tab2 九类统计分析的精简摘要"
    )
    cleaning_logs: List[str] = Field(
        default_factory=list, description="清洗审计日志；仅作为文本写入分析包"
    )
