from typing import List, Literal, Optional

from pydantic import BaseModel, Field


StatsSource = Literal["cleaned", "parsed", "raw"]
TestMode = Literal["auto", "parametric", "nonparametric"]
TestModeUsed = Literal["parametric", "nonparametric"]


# ==================== 请求模型 ====================


class StatsRequestBase(BaseModel):
    file_id: str = Field(..., description="已上传文件的唯一 ID")
    group_col: Optional[str] = Field(
        None, description="可选：先按该分组列筛选数据子集，再执行分析"
    )
    selected_groups: List[str] = Field(
        default_factory=list,
        description="可选：参与分析的分组列表（保持传入顺序；为空表示该分组列下的全部分组）",
    )


class RegressionRequest(StatsRequestBase):
    target_y: str = Field(..., description="因变量 Y 的列名")
    feature_xs: List[str] = Field(
        ..., min_length=1, description="自变量 X 的列名列表（1 个或多个，自动去重）"
    )


class DifferenceRequest(StatsRequestBase):
    group_col: str = Field(..., description="分组列名称（必填）")
    selected_groups: List[str] = Field(
        default_factory=list,
        description="参与差异比较的分组列表（为空表示全部分组）",
    )
    metric: str = Field(..., description="待比较的数值指标列名")
    control_group: Optional[str] = Field(
        None, description="对照组名称；指定后与其余各组做 FDR 校正后的两两比较"
    )
    test_mode: TestMode = Field(
        "auto",
        description="检验模式：auto(依据前提假设自动选择) / parametric(强制参数检验) / nonparametric(强制非参数检验)",
    )


class CorrelationRequest(StatsRequestBase):
    metrics: List[str] = Field(
        ..., min_length=2, description="参与相关性分析的指标列（至少 2 个）"
    )
    method: Literal["pearson", "spearman"] = Field(
        "pearson", description="相关系数类型：pearson(线性) / spearman(秩相关)"
    )


class PcaRequest(StatsRequestBase):
    metrics: List[str] = Field(
        ..., min_length=2, description="参与 PCA 主成分分析的指标列（至少 2 个）"
    )


# ==================== 回归与 R² 解释度 ====================


class UnivariateFit(BaseModel):
    r2: Optional[float] = Field(None, description="决定系数 R²")
    adj_r2: Optional[float] = Field(None, description="调整后决定系数")
    rmse: Optional[float] = Field(None, description="均方根误差")
    p_value: Optional[float] = Field(None, description="模型整体显著性 P 值")
    formula: Optional[str] = Field(None, description="拟合公式字符串")
    slope: Optional[float] = Field(None, description="一次项系数")
    intercept: Optional[float] = Field(None, description="常数项")
    points: List[List[float]] = Field(
        default_factory=list, description="拟合曲线采样点 [[x, y], ...]"
    )


class UnivariateComparison(BaseModel):
    x: str = Field(..., description="自变量名称")
    linear: Optional[UnivariateFit] = Field(None, description="一元线性回归结果")
    quadratic: Optional[UnivariateFit] = Field(None, description="二次多项式回归结果")
    error_detail: Optional[str] = Field(None, description="一元拟合失败原因")


class RegressionCoefficient(BaseModel):
    variable: str = Field(..., description="变量名（const 表示截距项）")
    coef: Optional[float] = Field(None, description="回归系数 β")
    std_err: Optional[float] = Field(None, description="系数标准误")
    t_stat: Optional[float] = Field(None, description="t 统计量")
    p_value: Optional[float] = Field(None, description="系数显著性 P 值")
    vif: Optional[float] = Field(None, description="方差膨胀因子 VIF（截距项为 null）")
    collinearity_warning: bool = Field(False, description="VIF > 10 时为 true")


class RegressionModelMetrics(BaseModel):
    r2: Optional[float] = Field(None, description="模型决定系数 R²")
    adj_r2: Optional[float] = Field(None, description="调整后 R²")
    f_stat: Optional[float] = Field(None, description="模型整体 F 统计量")
    f_pvalue: Optional[float] = Field(None, description="模型整体 F 检验 P 值")
    rmse: Optional[float] = Field(None, description="均方根误差")
    aic: Optional[float] = Field(None, description="赤池信息准则 AIC")
    n_obs: Optional[int] = Field(None, description="进入模型的有效样本量")
    df_model: Optional[float] = Field(None, description="模型自由度")
    df_resid: Optional[float] = Field(None, description="残差自由度")
    condition_number: Optional[float] = Field(None, description="设计矩阵条件数")


class MultipleRegressionResult(BaseModel):
    model: Optional[RegressionModelMetrics] = Field(None, description="OLS 整体指标")
    coefficients: List[RegressionCoefficient] = Field(
        default_factory=list, description="系数表（含截距项）"
    )
    actual_vs_predicted: List[List[float]] = Field(
        default_factory=list, description="真实值 vs 预测值散点 [[actual, predicted], ...]"
    )
    residuals: List[List[float]] = Field(
        default_factory=list, description="预测值 vs 残差散点 [[predicted, residual], ...]"
    )
    collinearity_warning: bool = Field(False, description="是否存在 VIF > 10 的变量")
    error_detail: Optional[str] = Field(None, description="OLS 失败原因")


class FeatureImportanceItem(BaseModel):
    variable: str = Field(..., description="自变量名称")
    importance: Optional[float] = Field(None, description="随机森林特征重要性百分比")


class RegressionResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: StatsSource = Field("cleaned", description="数据来源")
    rows: int = Field(0, description="分组过滤后的数据行数")
    n_obs: int = Field(0, description="进入回归的有效完整样本量")
    target_y: str = Field(..., description="因变量 Y")
    feature_xs: List[str] = Field(default_factory=list, description="实际进入模型的自变量")
    group_col: Optional[str] = Field(None, description="分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效的分组子集")
    univariate: Optional[UnivariateComparison] = Field(
        None, description="一元线性/二次拟合对比（仅单自变量时返回）"
    )
    multiple: MultipleRegressionResult = Field(
        default_factory=MultipleRegressionResult, description="多元线性回归结果"
    )
    feature_importances: List[FeatureImportanceItem] = Field(
        default_factory=list, description="随机森林特征重要性（≥2 个自变量时返回）"
    )
    warnings: List[str] = Field(default_factory=list, description="分析过程中的中文提示")
    error_detail: Optional[str] = Field(None, description="失败时的中文原因")


# ==================== 组间差异、前提体检与效应量 ====================


class GroupDescriptive(BaseModel):
    group: str = Field(..., description="分组名称")
    n: int = Field(0, description="有效样本量")
    mean: Optional[float] = Field(None, description="均值")
    sd: Optional[float] = Field(None, description="标准差")
    median: Optional[float] = Field(None, description="中位数")
    q1: Optional[float] = Field(None, description="25% 分位数")
    q3: Optional[float] = Field(None, description="75% 分位数")
    min: Optional[float] = Field(None, description="最小值")
    max: Optional[float] = Field(None, description="最大值")


class NormalityTestItem(BaseModel):
    group: str = Field(..., description="分组名称")
    n: int = Field(0, description="有效样本量")
    statistic: Optional[float] = Field(None, description="Shapiro-Wilk W 统计量")
    p_value: Optional[float] = Field(None, description="Shapiro-Wilk P 值")
    is_normal: Optional[bool] = Field(None, description="p ≥ 0.05 时为 true")
    note: str = Field("", description="备注（样本量不足或检验失败原因）")


class NormalityReport(BaseModel):
    tests: List[NormalityTestItem] = Field(default_factory=list, description="各分组正态性检验")
    all_normal: Optional[bool] = Field(None, description="是否所有可检验分组均通过正态性")
    skipped_groups: List[str] = Field(default_factory=list, description="因样本量不足跳过的分组")
    note: str = Field("", description="正态性体检结论文案")


class LeveneReport(BaseModel):
    stat: Optional[float] = Field(None, description="Levene 方差齐性 F 统计量")
    p_value: Optional[float] = Field(None, description="Levene 检验 P 值")
    is_homogeneous: Optional[bool] = Field(None, description="p ≥ 0.05 时为 true")
    note: str = Field("", description="方差齐性说明")


class AssumptionsReport(BaseModel):
    normality: NormalityReport = Field(default_factory=NormalityReport)
    levene: LeveneReport = Field(default_factory=LeveneReport)
    recommendation: str = Field("", description="基于前提假设体检的中文方法建议")


class AnovaResult(BaseModel):
    f_stat: Optional[float] = Field(None, description="ANOVA F 统计量")
    p_value: Optional[float] = Field(None, description="ANOVA P 值")
    eta_squared: Optional[float] = Field(None, description="效应量 η² = SS_between / SS_total")
    df_between: Optional[int] = Field(None, description="组间自由度")
    df_within: Optional[int] = Field(None, description="组内自由度")
    is_significant: Optional[bool] = Field(None, description="p < 0.05")
    note: str = Field("", description="备注")


class KruskalResult(BaseModel):
    h_stat: Optional[float] = Field(None, description="Kruskal-Wallis H 统计量")
    p_value: Optional[float] = Field(None, description="Kruskal-Wallis P 值")
    is_significant: Optional[bool] = Field(None, description="p < 0.05")
    note: str = Field("", description="备注")


class PosthocComparison(BaseModel):
    group: str = Field(..., description="比较组名称")
    n: int = Field(0, description="该组有效样本量")
    mean: Optional[float] = Field(None, description="该组均值")
    sd: Optional[float] = Field(None, description="该组标准差")
    median: Optional[float] = Field(None, description="该组中位数")
    statistic: Optional[float] = Field(None, description="t 统计量或 U 统计量")
    p_value: Optional[float] = Field(None, description="未校正 P 值")
    p_adj: Optional[float] = Field(None, description="FDR-BH 校正后 P 值")
    sig_label: str = Field(
        "-", description="显著性标记：*** / ** / * / ns（不显著） / -（未执行或无法计算）"
    )


class PosthocResult(BaseModel):
    method: str = Field("", description="事后比较方法")
    control_group: Optional[str] = Field(None, description="生效的对照组")
    control_mean: Optional[float] = Field(None, description="对照组均值")
    control_sd: Optional[float] = Field(None, description="对照组标准差")
    control_median: Optional[float] = Field(None, description="对照组中位数")
    alpha: float = Field(0.05, description="显著性水平")
    comparisons: List[PosthocComparison] = Field(
        default_factory=list, description="各比较组 vs 对照组"
    )
    note: str = Field("", description="备注")


class TukeyPairItem(BaseModel):
    group1: str = Field(..., description="分组 1")
    group2: str = Field(..., description="分组 2")
    meandiff: Optional[float] = Field(None, description="均值差 (group2 - group1)")
    p_adj: Optional[float] = Field(None, description="Tukey 校正后 P 值")
    reject: Optional[bool] = Field(None, description="是否拒绝无差异原假设")
    sig_label: str = Field(
        "-", description="显著性标记：*** / ** / * / ns（不显著） / -（无法计算）"
    )


class CldGroupItem(BaseModel):
    group: str = Field(..., description="分组名称")
    mean: Optional[float] = Field(None, description="分组均值")
    n: int = Field(0, description="有效样本量")
    letters: str = Field("", description="紧凑字母标记，如 a / ab / b")


class CldResult(BaseModel):
    available: bool = Field(False, description="是否成功执行 Tukey HSD 字母标记")
    method: str = Field("Tukey HSD", description="事后比较方法")
    alpha: float = Field(0.05, description="显著性水平")
    groups: List[CldGroupItem] = Field(
        default_factory=list, description="按均值降序排列的分组字母标记"
    )
    pairwise: List[TukeyPairItem] = Field(default_factory=list, description="Tukey 两两比较明细")
    note: str = Field("", description="备注")


class WelchAnovaResult(BaseModel):
    f_stat: Optional[float] = Field(None, description="Welch ANOVA F 统计量")
    df_num: Optional[float] = Field(None, description="Welch ANOVA 分子自由度")
    df_denom: Optional[float] = Field(None, description="Welch-Satterthwaite 分母自由度")
    p_value: Optional[float] = Field(None, description="Welch ANOVA P 值")
    is_significant: Optional[bool] = Field(None, description="p < 0.05")
    note: str = Field("", description="适用条件与解释说明")


class DifferenceResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: StatsSource = Field("cleaned", description="数据来源")
    rows: int = Field(0, description="分组过滤后的数据行数")
    group_col: str = Field(..., description="分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效的分组")
    metric: str = Field(..., description="待比较指标")
    control_group: Optional[str] = Field(None, description="生效的对照组")
    test_mode: TestMode = Field("auto", description="请求的检验模式")
    test_mode_used: Optional[TestModeUsed] = Field(None, description="实际采用的检验模式")
    descriptives: List[GroupDescriptive] = Field(
        default_factory=list, description="各分组描述统计"
    )
    assumptions: AssumptionsReport = Field(default_factory=AssumptionsReport)
    anova: AnovaResult = Field(default_factory=AnovaResult)
    kruskal: KruskalResult = Field(default_factory=KruskalResult)
    posthoc: PosthocResult = Field(default_factory=PosthocResult)
    cld: CldResult = Field(default_factory=CldResult)
    welch_anova: Optional[WelchAnovaResult] = Field(
        None, description="方差不齐时参考的 Welch ANOVA 结果"
    )
    dunn_cld: Optional[CldResult] = Field(
        None, description="非参数 Dunn 事后比较与 BH-FDR 紧凑字母标记"
    )
    warnings: List[str] = Field(default_factory=list, description="分析过程中的中文提示")
    error_detail: Optional[str] = Field(None, description="失败时的中文原因")


# ==================== 深度相关性分析 ====================


class CorrelationTopPair(BaseModel):
    var1: str = Field(..., description="指标 1")
    var2: str = Field(..., description="指标 2")
    r: Optional[float] = Field(None, description="相关系数")
    r2: Optional[float] = Field(None, description="决定系数 r²")
    p_value: Optional[float] = Field(None, description="P 值")
    sig_label: str = Field("", description="显著性标记：*** / ** / * / 空字符串")
    n: int = Field(0, description="该指标对的有效配对样本量")


class CorrelationResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: StatsSource = Field("cleaned", description="数据来源")
    rows: int = Field(0, description="分组过滤后的数据行数")
    group_col: Optional[str] = Field(None, description="分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效的分组")
    method: Literal["pearson", "spearman"] = Field("pearson", description="相关系数类型")
    metrics: List[str] = Field(default_factory=list, description="参与分析的指标")
    r_matrix: List[List[Optional[float]]] = Field(
        default_factory=list, description="相关系数矩阵"
    )
    p_matrix: List[List[Optional[float]]] = Field(default_factory=list, description="精确 P 值矩阵")
    r2_matrix: List[List[Optional[float]]] = Field(
        default_factory=list, description="决定系数 r² 矩阵"
    )
    sig_matrix: List[List[str]] = Field(
        default_factory=list, description="显著性标记矩阵（对角线为空字符串）"
    )
    top_pairs: List[CorrelationTopPair] = Field(
        default_factory=list, description="按 |r| 降序的前 10 个指标对"
    )
    warnings: List[str] = Field(default_factory=list, description="分析过程中的中文提示")
    error_detail: Optional[str] = Field(None, description="失败时的中文原因")


# ==================== PCA 主成分降维与载荷分析 ====================


class PcaComponent(BaseModel):
    component: str = Field(..., description="主成分名称，如 PC1")
    eigenvalue: Optional[float] = Field(None, description="特征值（主成分方差）")
    explained_variance_ratio: Optional[float] = Field(None, description="方差解释率")
    cumulative_ratio: Optional[float] = Field(None, description="累计方差解释率")


class PcaLoading(BaseModel):
    variable: str = Field(..., description="原始指标名称")
    pc1: Optional[float] = Field(None, description="PC1 载荷")
    pc2: Optional[float] = Field(None, description="PC2 载荷")
    pc3: Optional[float] = Field(None, description="PC3 载荷")


class PcaGroupScore(BaseModel):
    group: str = Field(..., description="分组名称")
    points: List[List[float]] = Field(
        default_factory=list, description="该分组的 [PC1, PC2] 散点坐标"
    )


class PcaResponse(BaseModel):
    file_id: str = Field(..., description="文件唯一ID")
    source: StatsSource = Field("cleaned", description="数据来源")
    rows: int = Field(0, description="分组过滤后的数据行数")
    group_col: Optional[str] = Field(None, description="分组列")
    selected_groups: List[str] = Field(default_factory=list, description="生效的分组")
    metrics: List[str] = Field(default_factory=list, description="参与 PCA 的指标")
    n_samples: int = Field(0, description="有效样本量")
    n_features: int = Field(0, description="指标数量")
    components_summary: List[PcaComponent] = Field(
        default_factory=list, description="各主成分特征值与方差解释率"
    )
    loadings: List[PcaLoading] = Field(default_factory=list, description="指标载荷矩阵")
    scores: List[PcaGroupScore] = Field(
        default_factory=list, description="按分组归类的 PC1/PC2 得分散点"
    )
    warnings: List[str] = Field(default_factory=list, description="分析过程中的中文提示")
    error_detail: Optional[str] = Field(None, description="失败时的中文原因")
