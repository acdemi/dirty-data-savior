import json
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from app.schemas.stats import CorrelationRequest, PcaRequest
from app.services import stats_engine


def _correlation_frame() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    z1 = rng.normal(size=90)
    z2 = rng.normal(size=90)
    z3 = rng.normal(size=90)
    return pd.DataFrame(
        {
            "group": np.repeat(["C", "A", "B"], 30),
            "x1": z1,
            "x2": 0.9 * z1 + 0.2 * z2,
            "x3": -0.7 * z1 + 0.5 * z3,
            "x4": z2 + 0.3 * z3,
        }
    )


@pytest.mark.parametrize("method", ["pearson", "spearman"])
def test_correlation_matrices_match_scipy(
    register_df: Callable[[pd.DataFrame], str], method: str
) -> None:
    df = _correlation_frame()
    file_id = register_df(df)
    result = stats_engine.run_correlation(
        CorrelationRequest(
            file_id=file_id,
            metrics=["x1", "x2", "x3", "x4"],
            method=method,
            group_col="group",
            selected_groups=["B", "A"],
        )
    )
    metrics = result["metrics"]
    assert result["rows"] == 60
    assert result["selected_groups"] == ["B", "A"]

    subset = df[df["group"].isin(["B", "A"])]
    for row, left in enumerate(metrics):
        for column, right in enumerate(metrics):
            if row == column:
                assert result["r_matrix"][row][column] == 1.0
                assert result["p_matrix"][row][column] == 0.0
                continue
            if method == "pearson":
                ref_r, ref_p = stats.pearsonr(subset[left], subset[right])
            else:
                ref_r, ref_p = stats.spearmanr(subset[left], subset[right])
            assert result["r_matrix"][row][column] == pytest.approx(
                round(float(ref_r), 4), abs=1e-4
            )
            assert result["p_matrix"][row][column] == pytest.approx(
                round(float(ref_p), 6), abs=1e-6
            )

    magnitudes = [abs(item["r"]) for item in result["top_pairs"]]
    assert magnitudes == sorted(magnitudes, reverse=True)
    assert len(result["top_pairs"]) <= 10
    assert all(item["var1"] != item["var2"] for item in result["top_pairs"])


def test_correlation_nan_and_constant_pairs_are_json_safe(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame(
        {
            "x": [1.0, 2.0, np.nan, 4.0, 5.0, 6.0],
            "y": [2.0, 4.0, 6.0, np.nan, 10.0, 12.0],
            "constant": [3.0] * 6,
        }
    )
    result = stats_engine.run_correlation(
        CorrelationRequest(file_id=register_df(df), metrics=["x", "y", "constant"])
    )
    constant_index = result["metrics"].index("constant")
    other_index = 0 if constant_index != 0 else 1
    assert result["r_matrix"][other_index][constant_index] is None
    assert any("零方差" in warning for warning in result["warnings"])
    json.dumps(result, allow_nan=False)


def test_standardized_pca_matches_sklearn(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = _correlation_frame()
    metrics = ["x1", "x2", "x3", "x4"]
    result = stats_engine.run_pca(
        PcaRequest(
            file_id=register_df(df),
            metrics=metrics,
            group_col="group",
            selected_groups=["A", "B", "C"],
        )
    )

    scaled = StandardScaler().fit_transform(df[metrics])
    reference = PCA().fit(scaled)
    actual_ratios = [
        item["explained_variance_ratio"] for item in result["components_summary"]
    ]
    assert actual_ratios == pytest.approx(
        [round(float(value), 6) for value in reference.explained_variance_ratio_],
        abs=1e-6,
    )
    actual_cumulative = [item["cumulative_ratio"] for item in result["components_summary"]]
    assert actual_cumulative == pytest.approx(
        [round(float(value), 6) for value in np.cumsum(reference.explained_variance_ratio_)],
        abs=1e-6,
    )

    reference_loadings = reference.components_.T * np.sqrt(
        reference.explained_variance_
    )
    actual_loadings = np.array(
        [
            [item["pc1"], item["pc2"], item["pc3"], None]
            for item in result["loadings"]
        ],
        dtype=float,
    )
    for component in range(3):
        actual = actual_loadings[:, component]
        expected = reference_loadings[:, component]
        if np.sign(actual[0]) != np.sign(expected[0]):
            expected = -expected
        assert actual == pytest.approx(expected, abs=1e-6)

    assert result["n_samples"] == 90
    assert result["n_features"] == 4
    assert {item["group"] for item in result["scores"]} == {"A", "B", "C"}
    assert sum(len(item["points"]) for item in result["scores"]) == 90
    json.dumps(result, allow_nan=False)


def test_pca_handles_nan_and_constant_column_without_nonfinite_output(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    df = pd.DataFrame(
        {
            "x": rng.normal(size=20),
            "y": rng.normal(size=20),
            "constant": [7.0] * 20,
        }
    )
    df.loc[3, "x"] = np.nan
    result = stats_engine.run_pca(
        PcaRequest(file_id=register_df(df), metrics=["x", "y", "constant"])
    )
    assert result["n_samples"] == 19
    assert any("constant" in warning for warning in result["warnings"])
    assert "constant" not in result["metrics"]
    assert result["n_features"] == 2
    assert all(
        item["eigenvalue"] is not None and item["eigenvalue"] > 0
        for item in result["components_summary"]
    )
    assert len(result["components_summary"]) == 2
    json.dumps(result, allow_nan=False)


def test_correlation_and_pca_guardrails(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    short_id = register_df(pd.DataFrame({"x": [1.0, 2.0], "y": [2.0, 3.0]}))
    correlation = stats_engine.run_correlation(
        CorrelationRequest(file_id=short_id, metrics=["x", "y"])
    )
    assert "样本量不足" in correlation["error_detail"]

    pca = stats_engine.run_pca(
        PcaRequest(file_id=short_id, metrics=["x", "y"])
    )
    assert "样本量不足" in pca["error_detail"]

    constant_pca = stats_engine.run_pca(
        PcaRequest(
            file_id=register_df(
                pd.DataFrame(
                    {
                        "x": [1.0] * 6,
                        "y": [2.0] * 6,
                        "z": [3.0] * 6,
                    }
                )
            ),
            metrics=["x", "y", "z"],
        )
    )
    assert "有效变异指标不足" in constant_pca["error_detail"]
