import json
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError
from scipy import stats

from app.schemas.stats_distribution import DistributionRequest
from app.services.stats_distribution import run_distribution


def test_distribution_metrics_match_scipy_and_numpy(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    values = rng.normal(10.0, 2.0, 120)
    frame = pd.DataFrame(
        {
            "group": np.repeat(["A", "B", "C"], 40),
            "value": values,
            "other": values[::-1],
        }
    )
    result = run_distribution(
        DistributionRequest(
            file_id=register_df(frame),
            metrics=["value"],
            bins=16,
            group_col="group",
            selected_groups=["C", "A"],
        )
    )

    assert result["rows"] == 80
    assert result["selected_groups"] == ["C", "A"]
    assert result["error_detail"] is None
    item = result["results"][0]
    subset = values[80:120].tolist() + values[0:40].tolist()
    quantiles = np.percentile(subset, [5, 25, 50, 75, 95])

    assert item["n"] == 80
    assert item["missing"] == 0
    assert item["mean"] == pytest.approx(round(float(np.mean(subset)), 6))
    assert item["sd"] == pytest.approx(round(float(np.std(subset, ddof=1)), 6))
    assert item["skewness"] == pytest.approx(
        round(float(stats.skew(subset, bias=False)), 6)
    )
    assert item["kurtosis"] == pytest.approx(
        round(float(stats.kurtosis(subset, bias=False)), 6)
    )
    assert [
        item["p5"],
        item["p25"],
        item["p50"],
        item["p75"],
        item["p95"],
    ] == pytest.approx([round(float(value), 6) for value in quantiles])
    assert item["iqr"] == pytest.approx(round(float(quantiles[3] - quantiles[1]), 6))

    counts, edges = np.histogram(subset, bins=16)
    assert item["histogram"]["counts"] == counts.tolist()
    assert item["histogram"]["bin_edges"] == pytest.approx(
        [round(float(value), 6) for value in edges]
    )
    assert len(item["normal_curve"]) == 40
    assert all(len(point) == 2 for point in item["normal_curve"])

    theoretical, sample = stats.probplot(subset, dist="norm")[0]
    assert len(item["qq"]["points"]) == 80
    assert item["qq"]["points"][0] == pytest.approx(
        [round(float(theoretical[0]), 6), round(float(sample[0]), 6)]
    )
    assert item["qq"]["points"][-1] == pytest.approx(
        [round(float(theoretical[-1]), 6), round(float(sample[-1]), 6)]
    )

    shapiro = stats.shapiro(subset)
    assert item["normality"]["statistic"] == pytest.approx(
        round(float(shapiro.statistic), 6)
    )
    assert item["normality"]["p_value"] == pytest.approx(
        round(float(shapiro.pvalue), 6)
    )
    assert item["normality"]["sampled"] is False
    json.dumps(result, allow_nan=False)


def test_skewed_distribution_and_custom_bins(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = np.random.default_rng(7).exponential(scale=3.0, size=200)
    result = run_distribution(
        DistributionRequest(
            file_id=register_df(pd.DataFrame({"x": values})),
            metrics=["x"],
            bins=12,
        )
    )
    item = result["results"][0]
    assert item["skewness"] > 0
    assert len(item["histogram"]["bin_edges"]) == 13
    assert len(item["histogram"]["counts"]) == 12
    assert sum(item["histogram"]["counts"]) == 200
    assert item["histogram"]["density"] == pytest.approx(
        [
            count / (200 * (edges[1] - edges[0]))
            for count, edges in zip(
                item["histogram"]["counts"],
                zip(
                    item["histogram"]["bin_edges"][:-1],
                    item["histogram"]["bin_edges"][1:],
                ),
            )
        ],
        rel=1e-5,
        abs=1e-6,
    )


def test_constant_and_insufficient_values_are_json_safe(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    frame = pd.DataFrame(
        {
            "constant": [4.0] * 8,
            "short": [1.0, 2.0] + [np.nan] * 6,
        }
    )
    result = run_distribution(
        DistributionRequest(
            file_id=register_df(frame),
            metrics=["constant", "short"],
        )
    )
    by_metric = {item["metric"]: item for item in result["results"]}

    constant = by_metric["constant"]
    assert constant["sd"] == 0.0
    assert constant["normal_curve"] == []
    assert any("零方差" in warning for warning in constant["warnings"])

    short = by_metric["short"]
    assert short["n"] == 2
    assert short["n"] == 2
    assert short["missing"] == 6
    assert short["error_detail"]
    assert short["histogram"]["counts"] == []
    assert short["qq"]["points"] == []
    json.dumps(result, allow_nan=False)


def test_large_sample_downsampling_is_deterministic(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = np.random.default_rng(123).normal(size=6000)
    file_id = register_df(pd.DataFrame({"x": values}))
    request = DistributionRequest(file_id=file_id, metrics=["x"])
    first = run_distribution(request)["results"][0]
    second = run_distribution(request)["results"][0]

    assert first["normality"]["sampled"] is True
    assert first["normality"]["sample_n"] == 5000
    assert first["normality"] == second["normality"]
    assert len(first["qq"]["points"]) == 3000
    assert first["qq"]["points"] == second["qq"]["points"]
    assert first["qq"]["points"][0] != first["qq"]["points"][-1]


def test_missing_metric_degrades_without_losing_valid_metrics(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    result = run_distribution(
        DistributionRequest(
            file_id=register_df(pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0]})),
            metrics=["missing", "x", "missing"],
        )
    )
    assert [item["metric"] for item in result["results"]] == ["missing", "x"]
    assert result["results"][0]["error_detail"]
    assert result["results"][1]["error_detail"] is None


def test_request_limits() -> None:
    with pytest.raises(ValidationError):
        DistributionRequest(file_id="f", metrics=[], bins=20)
    with pytest.raises(ValidationError):
        DistributionRequest(file_id="f", metrics=[f"x{i}" for i in range(11)])
    with pytest.raises(ValidationError):
        DistributionRequest(file_id="f", metrics=["x"], bins=4)
    with pytest.raises(ValidationError):
        DistributionRequest(file_id="f", metrics=["x"], bins=61)
