"""分类变量列联表检验的数据契约。"""

from typing import List, Optional

from pydantic import BaseModel, Field


class ContingencyRequest(BaseModel):
    """列联表独立性检验请求。"""

    file_id: str = Field(..., description="已上传文件的唯一 ID")
    row_col: str = Field(..., description="列联表的行分类变量")
    col_col: str = Field(..., description="列联表的列分类变量")
    group_col: Optional[str] = Field(
        None, description="可选：先按该分组列筛选数据子集"
    )
    selected_groups: List[str] = Field(
        default_factory=list,
        description="可选：参与分析的分组列表；为空表示分组列下全部分组",
    )


class ContingencyTestResult(BaseModel):
    """单个独立性检验的结果。"""

    method: str = Field(..., description="检验名称")
    statistic: Optional[float] = Field(None, description="检验统计量或比值比")
    p_value: Optional[float] = Field(None, description="检验 P 值")
    dof: Optional[int] = Field(None, description="卡方检验自由度")
    odds_ratio: Optional[float] = Field(None, description="Fisher 检验比值比")
    is_significant: Optional[bool] = Field(None, description="P 值是否小于 0.05")
    sig_label: str = Field("-", description="显著性标记")
    note: str = Field("", description="检验说明")


class ContingencyStackedItem(BaseModel):
    """堆叠百分比柱状图的一行数据。"""

    category: str = Field(..., description="行分类名称")
    values: dict[str, float] = Field(
        default_factory=dict, description="各列分类的百分比（0–1）"
    )


class ContingencyResponse(BaseModel):
    """列联表分析响应。"""

    file_id: str = Field(..., description="文件唯一 ID")
    source: str = Field("cleaned", description="数据来源")
    rows: int = Field(0, description="分组过滤后的数据行数")
    row_col: str = Field(..., description="行分类变量")
    col_col: str = Field(..., description="列分类变量")
    group_col: Optional[str] = Field(None, description="生效的分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效分组")
    row_levels: List[str] = Field(default_factory=list, description="行分类水平")
    col_levels: List[str] = Field(default_factory=list, description="列分类水平")
    n_obs: int = Field(0, description="进入列联表的有效样本量")
    observed: List[List[int]] = Field(default_factory=list, description="观测频数矩阵")
    expected: List[List[Optional[float]]] = Field(
        default_factory=list, description="期望频数矩阵"
    )
    standardized_residuals: List[List[Optional[float]]] = Field(
        default_factory=list, description="标准化残差 (O-E)/sqrt(E)"
    )
    row_percentages: List[List[Optional[float]]] = Field(
        default_factory=list, description="按行计算的列百分比"
    )
    col_percentages: List[List[Optional[float]]] = Field(
        default_factory=list, description="按列计算的行百分比"
    )
    primary_test: Optional[ContingencyTestResult] = Field(
        None, description="自动选择的主检验"
    )
    pearson: Optional[ContingencyTestResult] = Field(
        None, description="Pearson 卡方检验"
    )
    yates: Optional[ContingencyTestResult] = Field(
        None, description="Yates 连续性校正卡方检验"
    )
    fisher: Optional[ContingencyTestResult] = Field(
        None, description="Fisher 精确检验"
    )
    cramers_v: Optional[float] = Field(None, description="Cramér's V 效应量")
    min_expected: Optional[float] = Field(None, description="最小期望频数")
    expected_lt5_ratio: Optional[float] = Field(
        None, description="期望频数小于 5 的单元格比例"
    )
    stacked_percent: List[ContingencyStackedItem] = Field(
        default_factory=list, description="100% 堆叠柱状图数据"
    )
    warnings: List[str] = Field(default_factory=list, description="分析提示")
    error_detail: Optional[str] = Field(None, description="无法计算时的原因")
