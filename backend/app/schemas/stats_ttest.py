"""T 检验工作台的请求与响应模型。"""
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


TTestMode = Literal["independent", "paired", "one_sample"]
Alternative = Literal["two-sided", "greater", "less"]
StatsSource = Literal["cleaned", "parsed", "raw"]


class TTestRequest(BaseModel):
    """三模式 T 检验请求。字段是否必填由具体 mode 决定。"""

    file_id: str = Field(..., description="已上传文件的唯一 ID")
    mode: TTestMode = Field(..., description="independent / paired / one_sample")
    group_col: Optional[str] = Field(None, description="独立样本模式的分组列")
    selected_groups: List[str] = Field(
        default_factory=list,
        description="独立样本模式参与比较的两个分组，保持传入顺序",
    )
    metric: Optional[str] = Field(None, description="独立样本或单样本模式的数值列")
    metric_a: Optional[str] = Field(None, description="配对样本模式的 A 列")
    metric_b: Optional[str] = Field(None, description="配对样本模式的 B 列")
    test_value: Optional[float] = Field(None, description="单样本模式的基准值 μ0")
    alternative: Alternative = Field("two-sided", description="双侧或单侧备择假设")
    alpha: float = Field(0.05, gt=0, lt=1, description="显著性水平")


class TTestGroupSummary(BaseModel):
    name: str = Field(..., description="分组名或差值名称")
    n: int = Field(0, description="有效样本量")
    mean: Optional[float] = Field(None, description="均值")
    sd: Optional[float] = Field(None, description="样本标准差（ddof=1）")
    median: Optional[float] = Field(None, description="中位数")
    se: Optional[float] = Field(None, description="标准误")


class TTestNormalityItem(BaseModel):
    name: str = Field(..., description="分组/差值名称")
    n: int = Field(0, description="有效样本量")
    statistic: Optional[float] = Field(None, description="Shapiro-Wilk W")
    p_value: Optional[float] = Field(None, description="Shapiro-Wilk p")
    is_normal: Optional[bool] = Field(None, description="p >= alpha 时为 true")
    note: str = Field("", description="样本量不足或检验失败原因")


class TTestLeveneResult(BaseModel):
    statistic: Optional[float] = Field(None, description="Levene F")
    p_value: Optional[float] = Field(None, description="Levene p")
    is_homogeneous: Optional[bool] = Field(None, description="p >= alpha 时方差齐")
    note: str = Field("", description="方差齐性说明")


class TTestStatistic(BaseModel):
    method: str = Field(..., description="检验方法")
    statistic_name: str = Field(..., description="t / U / W")
    statistic: Optional[float] = Field(None, description="检验统计量")
    df: Optional[float] = Field(None, description="自由度（不适用时为 null）")
    p_value: Optional[float] = Field(None, description="精确 p 值")
    mean_difference: Optional[float] = Field(None, description="均值差")
    ci_low: Optional[float] = Field(None, description="95% CI 下限")
    ci_high: Optional[float] = Field(None, description="95% CI 上限")
    sig_label: str = Field("-", description="显著性标记")
    is_significant: Optional[bool] = Field(None, description="p < alpha")
    note: str = Field("", description="备注")


class TTestEffectSizes(BaseModel):
    cohen_d: Optional[float] = Field(None, description="Cohen's d")
    hedges_g: Optional[float] = Field(None, description="Hedges' g")
    cohen_dz: Optional[float] = Field(None, description="配对 Cohen's d_z")
    rank_biserial_r: Optional[float] = Field(None, description="秩二列相关 r")


class TTestResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一 ID")
    source: Optional[StatsSource] = Field(None, description="数据来源")
    rows: int = Field(0, description="加载的数据行数")
    mode: TTestMode = Field(..., description="检验模式")
    alternative: Alternative = Field("two-sided", description="备择假设")
    alpha: float = Field(0.05, description="显著性水平")
    group_col: Optional[str] = Field(None, description="生效分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效分组顺序")
    metric: Optional[str] = Field(None, description="数值指标")
    metric_a: Optional[str] = Field(None, description="配对列 A")
    metric_b: Optional[str] = Field(None, description="配对列 B")
    test_value: Optional[float] = Field(None, description="单样本基准值")
    groups: List[TTestGroupSummary] = Field(default_factory=list, description="描述统计")
    paired_difference: Optional[TTestGroupSummary] = Field(
        None, description="配对差值 A-B 或样本相对 μ0 的差值"
    )
    normality: List[TTestNormalityItem] = Field(
        default_factory=list, description="Shapiro-Wilk 前提体检"
    )
    levene: Optional[TTestLeveneResult] = Field(None, description="Levene 方差齐性")
    parametric: Optional[TTestStatistic] = Field(None, description="推荐参数检验")
    recommended_parametric: Optional[Literal["student", "welch", "paired", "one_sample"]] = Field(
        None, description="推荐使用的参数检验"
    )
    parametric_tests: List[TTestStatistic] = Field(
        default_factory=list, description="全部参数检验（独立样本含 Student 与 Welch）"
    )
    nonparametric: Optional[TTestStatistic] = Field(None, description="非参数对照")
    effect_sizes: TTestEffectSizes = Field(
        default_factory=TTestEffectSizes, description="效应量"
    )
    plot: Dict[str, Any] = Field(default_factory=dict, description="ECharts 绘图数据")
    warnings: List[str] = Field(default_factory=list, description="中文提示")
    error_detail: Optional[str] = Field(None, description="无法完成时的中文原因")
