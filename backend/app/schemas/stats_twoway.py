"""双因素方差分析请求与响应模型。"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.stats import StatsRequestBase


class TwoWayAnovaRequest(StatsRequestBase):
    """双因素实验设计请求。"""

    factor_a: str = Field(..., description="第一个分类因子列名")
    factor_b: str = Field(..., description="第二个分类因子列名")
    metric: str = Field(..., description="待分析的数值指标列名")
    ss_type: Literal[2, 3] = Field(2, description="平方和类型：Type II 或 Type III")


class AnovaTermResult(BaseModel):
    """ANOVA 表中一个效应项。"""

    term: str
    label: str
    sum_sq: Optional[float] = None
    df: Optional[float] = None
    mean_sq: Optional[float] = None
    f_stat: Optional[float] = None
    p_value: Optional[float] = None
    sig_label: str = "-"
    partial_eta_sq: Optional[float] = None


class CellDescriptive(BaseModel):
    """因子 A × 因子 B 单元描述统计。"""

    factor_a: str
    factor_b: str
    n: int
    mean: Optional[float] = None
    sd: Optional[float] = None
    se: Optional[float] = None


class InteractionPoint(BaseModel):
    """交互图上的一个均值点。"""

    factor_a: str
    n: int
    mean: Optional[float] = None
    sd: Optional[float] = None
    se: Optional[float] = None
    mean_minus_sd: Optional[float] = None
    mean_plus_sd: Optional[float] = None


class InteractionSeries(BaseModel):
    """一条因子 B 水平对应的折线。"""

    factor_b: str
    points: List[InteractionPoint] = Field(default_factory=list)


class InteractionChart(BaseModel):
    """交互作用折线图数据。"""

    factor_a_levels: List[str] = Field(default_factory=list)
    factor_b_levels: List[str] = Field(default_factory=list)
    series: List[InteractionSeries] = Field(default_factory=list)


class TwoWayAnovaResponse(BaseModel):
    """双因素方差分析结果。"""

    file_id: str
    source: str
    rows: int
    factor_a: str
    factor_b: str
    metric: str
    ss_type: Literal[2, 3]
    factor_a_levels: List[str] = Field(default_factory=list)
    factor_b_levels: List[str] = Field(default_factory=list)
    anova: List[AnovaTermResult] = Field(default_factory=list)
    cell_stats: List[CellDescriptive] = Field(default_factory=list)
    interaction_chart: InteractionChart = Field(default_factory=InteractionChart)
    warnings: List[str] = Field(default_factory=list)
    error_detail: Optional[str] = None
