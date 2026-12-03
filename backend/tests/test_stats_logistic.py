from typing import Callable

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from fastapi import HTTPException
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from app.schemas.stats_logistic import LogisticRequest
from app.services import stats_logistic
from app.services.stats_logistic import run_logistic


def _logistic(
    register_df: Callable[[pd.DataFrame], str],
    df: pd.DataFrame,
    *,
    target: str,
    features: list[str],
    positive_label: str | None = None,
    group_col: str | None = None,
    selected_groups: list[str] | None = None,
) -> dict:
    request = LogisticRequest(
        file_id=register_df(df),
        target_y=target,
        feature_xs=features,
        positive_label=positive_label,
        group_col=group_col,
        selected_groups=selected_groups or [],
    )
    return run_logistic(request)


def test_logistic_matches_statsmodels_and_sklearn(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    n = 180
    x1 = rng.normal(0.0, 1.0, n)
    x2 = rng.uniform(-1.5, 2.0, n)
    latent = -0.4 + 1.2 * x1 - 0.75 * x2
    probability = 1.0 / (1.0 + np.exp(-latent))
    y = rng.binomial(1, probability)
    df = pd.DataFrame({"x1": x1, "x2": x2, "结局": y})

    result = _logistic(register_df, df, target="结局", features=["x1", "x2"])

    design = sm.add_constant(df[["x1", "x2"]], has_constant="add")
    expected = sm.Logit(df["结局"], design).fit(disp=False)
    coefficients = {item["variable"]: item for item in result["coefficients"]}
    for index, name in enumerate(["const", "x1", "x2"]):
        ref = expected.conf_int().iloc[index]
        actual = coefficients[name]
        assert actual["coef"] == pytest.approx(expected.params.iloc[index], abs=1e-4)
        assert actual["std_err"] == pytest.approx(expected.bse.iloc[index], abs=1e-4)
        assert actual["z_stat"] == pytest.approx(expected.tvalues.iloc[index], abs=1e-4)
        assert actual["p_value"] == pytest.approx(expected.pvalues.iloc[index], abs=1e-4)
        assert actual["odds_ratio"] == pytest.approx(
            np.exp(expected.params.iloc[index]), abs=1e-4
        )
        assert actual["or_ci_low"] == pytest.approx(np.exp(ref.iloc[0]), abs=1e-4)
        assert actual["or_ci_high"] == pytest.approx(np.exp(ref.iloc[1]), abs=1e-4)

    model = result["model"]
    assert result["error_detail"] is None
    assert result["positive_label"] == "1"
    assert result["negative_label"] == "0"
    assert model["n"] == n
    assert model["pseudo_r2"] == pytest.approx(
        round(float(expected.prsquared), 4), abs=1e-4
    )
    assert model["llr_p"] == pytest.approx(
        round(float(expected.llr_pvalue), 4), abs=1e-4
    )
    assert model["aic"] == pytest.approx(round(float(expected.aic), 4), abs=1e-4)
    assert model["bic"] == pytest.approx(round(float(expected.bic), 4), abs=1e-4)
    assert model["converged"] is True

    scores = expected.predict(design)
    predicted = (scores >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    matrix = result["confusion_matrix"]
    assert matrix == {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}
    assert result["metrics"]["accuracy"] == pytest.approx(
        round(accuracy_score(y, predicted), 4), abs=1e-4
    )
    assert result["metrics"]["precision"] == pytest.approx(
        round(precision_score(y, predicted, zero_division=0), 4), abs=1e-4
    )
    assert result["metrics"]["recall"] == pytest.approx(
        round(recall_score(y, predicted, zero_division=0), 4), abs=1e-4
    )
    assert result["metrics"]["f1"] == pytest.approx(
        round(f1_score(y, predicted, zero_division=0), 4), abs=1e-4
    )

    ref_fpr, ref_tpr, _ = roc_curve(y, scores)
    assert result["metrics"]["auc"] == pytest.approx(
        round(roc_auc_score(y, scores), 4), abs=1e-4
    )
    assert result["roc"]["points"][0] == [0.0, 0.0]
    assert result["roc"]["points"][-1] == [1.0, 1.0]
    assert len(result["roc"]["points"]) <= 500
    assert result["roc"]["n_points"] == len(ref_fpr)
    assert result["warnings"] == []


def test_chinese_string_labels_and_positive_label_selection(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(7)
    n = 90
    x = rng.normal(size=n)
    labels = np.where(x + rng.normal(scale=0.8, size=n) > 0, "合格", "不合格")
    df = pd.DataFrame({"指标": x, "结果": labels})

    automatic = _logistic(register_df, df, target="结果", features=["指标"])
    assert automatic["error_detail"] is None
    assert automatic["positive_label"] == "合格"
    assert automatic["negative_label"] == "不合格"

    explicit = _logistic(
        register_df,
        df,
        target="结果",
        features=["指标"],
        positive_label="不合格",
    )
    assert explicit["error_detail"] is None
    assert explicit["positive_label"] == "不合格"
    assert explicit["negative_label"] == "合格"


def test_boolean_like_positive_label_has_priority(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(11)
    x = rng.normal(size=80)
    labels = ["No" if value < 0 else "Yes" for value in x + rng.normal(scale=0.5, size=80)]
    result = _logistic(
        register_df,
        pd.DataFrame({"x": x, "group": labels}),
        target="group",
        features=["x"],
    )
    assert result["positive_label"] == "Yes"
    assert result["negative_label"] == "No"


def test_group_filter_is_applied_before_model(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(21)
    n = 160
    x = rng.normal(size=n)
    y = (x + rng.normal(scale=0.7, size=n) > 0).astype(int)
    group = np.where(np.arange(n) % 2 == 0, "A", "B")
    df = pd.DataFrame({"x": x, "y": y, "batch": group})

    result = _logistic(
        register_df,
        df,
        target="y",
        features=["x"],
        group_col="batch",
        selected_groups=["A"],
    )
    assert result["rows"] == 80
    assert result["model"]["n"] == 80
    assert result["selected_groups"] == ["A"]


def test_perfect_separation_returns_friendly_error(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame({"x": np.arange(-10, 11, dtype=float)})
    df["y"] = (df["x"] > 0).astype(int)
    result = _logistic(register_df, df, target="y", features=["x"])
    assert result["error_detail"]
    assert "分离" in result["error_detail"] or "不收敛" in result["error_detail"]
    assert result["coefficients"] == []


def test_non_binary_target_returns_friendly_error(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame({"x": np.arange(15.0), "y": ["甲", "乙", "丙"] * 5})
    result = _logistic(register_df, df, target="y", features=["x"])
    assert "恰好包含 2 个" in result["error_detail"]
    assert result["coefficients"] == []


def test_guardrails_and_missing_values(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    constant = _logistic(
        register_df,
        pd.DataFrame({"x": [1.0] * 20, "y": [0, 1] * 10}),
        target="y",
        features=["x"],
    )
    assert constant["error_detail"]

    invalid_positive = _logistic(
        register_df,
        pd.DataFrame({"x": np.arange(20.0), "y": [0, 1] * 10}),
        target="y",
        features=["x"],
        positive_label="不存在",
    )
    assert invalid_positive["error_detail"]
    assert "正类标签" in invalid_positive["error_detail"]

    only_one_class = _logistic(
        register_df,
        pd.DataFrame({"x": np.arange(20.0), "y": [1] * 20}),
        target="y",
        features=["x"],
    )
    assert only_one_class["error_detail"]
    assert only_one_class["unique_labels"] == ["1"]


def test_duplicate_features_are_deduplicated_and_all_rows_with_missing_dropped(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(99)
    n = 80
    x1 = rng.normal(size=n)
    x2 = rng.normal(size=n)
    y = (x1 - x2 + rng.normal(scale=0.5, size=n) > 0).astype(int)
    x1[[3, 10]] = np.nan
    df = pd.DataFrame({"x1": x1, "x2": x2, "y": y})

    result = _logistic(
        register_df,
        df,
        target="y",
        features=["x1", "x1", "x2"],
    )
    assert result["error_detail"] is None
    assert result["feature_xs"] == ["x1", "x2"]
    assert result["model"]["n"] == n - 2
    assert any("剔除" in warning for warning in result["warnings"])


def test_label_normalization_and_downsampling_helpers() -> None:
    assert stats_logistic._label_text(None) is None
    assert stats_logistic._label_text(np.nan) is None
    assert stats_logistic._label_text(True) == "True"
    assert stats_logistic._label_text(False) == "False"
    assert stats_logistic._label_text(np.int64(3)) == "3"
    assert stats_logistic._label_text(2.0) == "2"
    assert stats_logistic._label_text(np.inf) is None
    assert stats_logistic._label_text("1.0") == "1"
    assert stats_logistic._label_text("阳性") == "阳性"
    assert stats_logistic._label_text("nan") is None

    fpr = np.linspace(0.0, 1.0, 650)
    tpr = np.sqrt(fpr)
    points = stats_logistic._downsample_roc(fpr, tpr)
    assert len(points) == 500
    assert points[0] == [0.0, 0.0]
    assert points[-1] == [1.0, 1.0]


def test_invalid_columns_target_as_feature_and_short_samples(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    file_id = register_df(
        pd.DataFrame(
            {
                "x1": [0.1, 0.2, 1.2, 1.3],
                "x2": [1.0, 2.0, 3.0, 4.0],
                "y": [0, 0, 1, 1],
            }
        )
    )
    with pytest.raises(HTTPException) as missing:
        run_logistic(
            LogisticRequest(
                file_id=file_id,
                target_y="y",
                feature_xs=["不存在"],
            )
        )
    assert missing.value.status_code == 400

    same_column = run_logistic(
        LogisticRequest(file_id=file_id, target_y="y", feature_xs=["y"])
    )
    assert "不能同时" in same_column["error_detail"]

    short_df = pd.DataFrame({"x1": [0.0, 1.0], "x2": [1.0, 2.0], "y": [0, 1]})
    short = _logistic(
        register_df,
        short_df,
        target="y",
        features=["x1", "x2"],
    )
    assert "样本量不足" in short["error_detail"]


def test_perfect_collinearity_returns_friendly_error(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    x = np.linspace(-2.0, 2.0, 40)
    df = pd.DataFrame(
        {
            "x1": x,
            "x2": 2.0 * x,
            "y": ([0] * 20) + ([1] * 20),
        }
    )
    result = _logistic(
        register_df,
        df,
        target="y",
        features=["x1", "x2"],
    )
    assert "奇异" in result["error_detail"] or "共线" in result["error_detail"]
