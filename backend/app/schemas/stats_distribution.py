"""分布探索与正态诊断的数据模型。"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


StatsSource = Literal["cleaned", "parsed", "raw"]


class DistributionRequest(BaseModel):
    """分布分析请求。"""

    file_id: str = Field(..., description="已上传文件的唯一 ID")
    metrics: List[str] = Field(
        ...,
        min_length=1,
        max_length=10,
        description="参与分析的 1–10 个数值列",
    )
    bins: int = Field(20, ge=5, le=60, description="直方图分箱数（5–60）")
    group_col: Optional[str] = Field(None, description="可选分组列")
    selected_groups: List[str] = Field(
        default_factory=list,
        description="可选参与分析的分组，保持传入顺序",
    )


class NormalityResult(BaseModel):
    """Shapiro-Wilk 正态性检验。"""

    statistic: Optional[float] = Field(None, description="W 统计量")
    p_value: Optional[float] = Field(None, description="P 值")
    is_normal: Optional[bool] = Field(None, description="p ≥ 0.05 时为 true")
    sample_n: int = Field(0, description="实际参与检验的样本量")
    sampled: bool = Field(False, description="是否进行了固定种子降采样")
    note: str = Field("", description="无法检验或降采样说明")


class HistogramResult(BaseModel):
    """直方图分箱结果。"""

    bin_edges: List[float] = Field(default_factory=list, description="分箱边界")
    counts: List[int] = Field(default_factory=list, description="各箱频数")
    density: List[float] = Field(default_factory=list, description="各箱概率密度")


class QqResult(BaseModel):
    """Q-Q 图及参考拟合直线。"""

    points: List[List[float]] = Field(
        default_factory=list,
        description="理论分位数与样本分位点 [[x, y], ...]",
    )
    fit_line: List[List[float]] = Field(
        default_factory=list,
        description="正态参考拟合直线端点 [[x, y], ...]",
    )
    sampled: bool = Field(False, description="是否降采样")
    note: str = Field("", description="降采样说明")


class DistributionMetricResult(BaseModel):
    """单个指标的分布诊断结果。"""

    metric: str
    n: int = 0
    missing: int = 0
    mean: Optional[float] = None
    sd: Optional[float] = None
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None
    min: Optional[float] = None
    p5: Optional[float] = None
    p25: Optional[float] = None
    p50: Optional[float] = None
    p75: Optional[float] = None
    p95: Optional[float] = None
    max: Optional[float] = None
    iqr: Optional[float] = None
    normality: NormalityResult = Field(default_factory=NormalityResult)
    histogram: HistogramResult = Field(default_factory=HistogramResult)
    normal_curve: List[List[float]] = Field(
        default_factory=list,
        description="正态 PDF 拟合曲线采样点 [[x, y], ...]",
    )
    qq: QqResult = Field(default_factory=QqResult)
    warnings: List[str] = Field(default_factory=list)
    error_detail: Optional[str] = None


class DistributionResponse(BaseModel):
    """分布诊断批量响应。"""

    file_id: str
    source: StatsSource = "cleaned"
    rows: int = 0
    group_col: Optional[str] = None
    selected_groups: List[str] = Field(default_factory=list)
    results: List[DistributionMetricResult] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    error_detail: Optional[str] = None
