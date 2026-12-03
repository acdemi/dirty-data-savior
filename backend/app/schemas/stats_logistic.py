"""二分类逻辑回归请求与响应模型。"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.stats import StatsRequestBase


class LogisticRequest(StatsRequestBase):
    """二分类 Logit 模型请求。"""

    target_y: str = Field(..., description="二分类因变量列名")
    feature_xs: List[str] = Field(
        ..., min_length=1, description="一个或多个数值自变量；重复列名会自动去重"
    )
    positive_label: Optional[str] = Field(
        None, description="正类标签；未指定时自动识别 1/true/yes 或排序后的第二类"
    )


class LogisticCoefficient(BaseModel):
    """单个 Logit 系数及 OR 推断结果。"""

    variable: str = Field(..., description="变量名；const 表示截距")
    coef: Optional[float] = Field(None, description="Logit 系数 β")
    std_err: Optional[float] = Field(None, description="系数标准误")
    z_stat: Optional[float] = Field(None, description="Wald z 统计量")
    p_value: Optional[float] = Field(None, description="Wald 检验 p 值")
    sig_label: str = Field("-", description="显著性标记")
    odds_ratio: Optional[float] = Field(None, description="比值比 exp(β)")
    or_ci_low: Optional[float] = Field(None, description="OR 95% CI 下限")
    or_ci_high: Optional[float] = Field(None, description="OR 95% CI 上限")


class LogisticModelMetrics(BaseModel):
    """Logit 模型整体指标。"""

    n: int = Field(0, description="进入模型的有效样本量")
    positive_count: int = Field(0, description="正类样本数")
    negative_count: int = Field(0, description="负类样本数")
    pseudo_r2: Optional[float] = Field(None, description="McFadden 伪 R²")
    llr_p: Optional[float] = Field(None, description="似然比检验 p 值")
    aic: Optional[float] = Field(None, description="赤池信息准则 AIC")
    bic: Optional[float] = Field(None, description="贝叶斯信息准则 BIC")
    converged: bool = Field(False, description="优化器是否收敛")


class ConfusionMatrix(BaseModel):
    """0.5 阈值下的混淆矩阵。"""

    tn: int = Field(0, description="真阴性")
    fp: int = Field(0, description="假阳性")
    fn: int = Field(0, description="假阴性")
    tp: int = Field(0, description="真阳性")


class ClassificationMetrics(BaseModel):
    """0.5 阈值下的分类与判别能力指标。"""

    accuracy: Optional[float] = Field(None, description="准确率")
    precision: Optional[float] = Field(None, description="精确率")
    recall: Optional[float] = Field(None, description="召回率")
    f1: Optional[float] = Field(None, description="F1")
    auc: Optional[float] = Field(None, description="ROC AUC")


class RocCurve(BaseModel):
    """ROC 曲线及降采样信息。"""

    points: List[List[float]] = Field(
        default_factory=list, description="[[FPR, TPR], ...]"
    )
    n_points: int = Field(0, description="降采样前完整曲线点数")


class LogisticResponse(BaseModel):
    """逻辑回归完整响应。"""

    file_id: str
    source: Literal["cleaned", "parsed", "raw"] = "cleaned"
    rows: int = 0
    target_y: str
    feature_xs: List[str] = Field(default_factory=list)
    group_col: Optional[str] = None
    selected_groups: List[str] = Field(default_factory=list)
    unique_labels: List[str] = Field(default_factory=list)
    positive_label: Optional[str] = None
    negative_label: Optional[str] = None
    coefficients: List[LogisticCoefficient] = Field(default_factory=list)
    model: LogisticModelMetrics = Field(default_factory=LogisticModelMetrics)
    confusion_matrix: ConfusionMatrix = Field(default_factory=ConfusionMatrix)
    metrics: ClassificationMetrics = Field(default_factory=ClassificationMetrics)
    # OR 和 p 值已按系数表返回；前端据此绘制森林图。
    roc: RocCurve = Field(default_factory=RocCurve)
    warnings: List[str] = Field(default_factory=list)
    error_detail: Optional[str] = None
