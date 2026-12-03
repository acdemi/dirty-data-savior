"""T 检验工作台数值正确性与边界测试。"""
from typing import Callable

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from app.schemas.stats_ttest import TTestRequest
from app.services.stats_ttest import run_ttest


def _independent_df(
    group_a: np.ndarray,
    group_b: np.ndarray,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": np.concatenate(
                [np.repeat("A", len(group_a)), np.repeat("B", len(group_b))]
            ),
            "score": np.concatenate([group_a, group_b]),
        }
    )


def _request(
    file_id: str,
    mode: str,
    **kwargs,
) -> TTestRequest:
    return TTestRequest(file_id=file_id, mode=mode, **kwargs)


def test_independent_tests_match_scipy_and_textbook_formulas(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    a = np.array([9.1, 9.8, 10.2, 10.7, 9.9, 10.5, 9.4, 10.1, 9.6, 10.3])
    b = np.array([11.0, 12.8, 10.5, 13.6, 11.7, 12.1, 10.9, 13.0, 11.4, 12.5])
    file_id = register_df(_independent_df(a, b))

    result = run_ttest(
        _request(
            file_id,
            "independent",
            group_col="group",
            selected_groups=["A", "B"],
            metric="score",
        )
    )

    assert result["error_detail"] is None
    assert result["selected_groups"] == ["A", "B"]
    assert [item["n"] for item in result["groups"]] == [10, 10]

    student = stats.ttest_ind(a, b, equal_var=True, alternative="two-sided")
    welch = stats.ttest_ind(a, b, equal_var=False, alternative="two-sided")
    methods = {item["method"]: item for item in result["parametric_tests"]}

    assert methods["Student t-test"]["statistic"] == pytest.approx(
        round(float(student.statistic), 4), abs=1e-4
    )
    assert methods["Student t-test"]["df"] == 18
    assert methods["Welch t-test"]["statistic"] == pytest.approx(
        round(float(welch.statistic), 4), abs=1e-4
    )

    var_a = np.var(a, ddof=1)
    var_b = np.var(b, ddof=1)
    numerator = (var_a / len(a) + var_b / len(b)) ** 2
    denominator = (var_a / len(a)) ** 2 / (len(a) - 1) + (
        var_b / len(b)
    ) ** 2 / (len(b) - 1)
    welch_df = numerator / denominator
    assert methods["Welch t-test"]["df"] == pytest.approx(round(welch_df, 4), abs=1e-4)

    difference = float(np.mean(a) - np.mean(b))
    pooled_sd = np.sqrt(
        ((len(a) - 1) * var_a + (len(b) - 1) * var_b) / (len(a) + len(b) - 2)
    )
    student_se = pooled_sd * np.sqrt(1 / len(a) + 1 / len(b))
    student_critical = stats.t.ppf(0.975, len(a) + len(b) - 2)
    student_low = difference - student_critical * student_se
    student_high = difference + student_critical * student_se
    assert methods["Student t-test"]["ci_low"] == pytest.approx(
        round(float(student_low), 4), abs=1e-4
    )
    assert methods["Student t-test"]["ci_high"] == pytest.approx(
        round(float(student_high), 4), abs=1e-4
    )

    cohen_d = difference / pooled_sd
    hedges_g = cohen_d * (1 - 3 / (4 * (len(a) + len(b)) - 9))
    assert result["effect_sizes"]["cohen_d"] == pytest.approx(
        round(float(cohen_d), 4), abs=1e-4
    )
    assert result["effect_sizes"]["hedges_g"] == pytest.approx(
        round(float(hedges_g), 4), abs=1e-4
    )

    mann_whitney = stats.mannwhitneyu(a, b, alternative="two-sided")
    assert result["nonparametric"]["statistic"] == pytest.approx(
        round(float(mann_whitney.statistic), 4), abs=1e-4
    )
    assert result["nonparametric"]["p_value"] == pytest.approx(
        round(float(mann_whitney.pvalue), 6), abs=1e-6
    )
    assert result["nonparametric"]["statistic_name"] == "U"
    assert result["plot"]["independent_groups"][0]["values"]


def test_independent_recommendation_and_one_sided_p_values(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    a = rng.normal(10.0, 0.6, 30)
    b = rng.normal(10.4, 2.2, 30)
    file_id = register_df(_independent_df(a, b))
    result = run_ttest(
        _request(
            file_id,
            "independent",
            group_col="group",
            metric="score",
            alternative="greater",
        )
    )

    assert result["levene"]["is_homogeneous"] is False
    assert result["recommended_parametric"] == "welch"
    welch = stats.ttest_ind(a, b, equal_var=False, alternative="greater")
    assert result["parametric"]["method"] == "Welch t-test"
    assert result["parametric"]["p_value"] == pytest.approx(
        round(float(welch.pvalue), 6), abs=1e-6
    )
    assert result["parametric"]["ci_low"] is not None
    assert result["parametric"]["ci_high"] is None


def test_paired_t_and_wilcoxon_match_scipy(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    before = np.array([10.2, 11.8, 9.7, 12.0, 10.5, 11.1, 9.9, 12.4, 10.8])
    after = np.array([11.0, 12.3, 10.2, 13.2, 11.4, 11.9, 10.1, 13.0, 11.7])
    file_id = register_df(pd.DataFrame({"before": before, "after": after}))
    result = run_ttest(
        _request(
            file_id,
            "paired",
            metric_a="before",
            metric_b="after",
            alternative="two-sided",
        )
    )

    differences = before - after
    expected = stats.ttest_rel(before, after, alternative="two-sided")
    expected_wilcoxon = stats.wilcoxon(differences, alternative="two-sided")
    assert result["parametric"]["statistic"] == pytest.approx(
        round(float(expected.statistic), 4), abs=1e-4
    )
    assert result["parametric"]["p_value"] == pytest.approx(
        round(float(expected.pvalue), 6), abs=1e-6
    )
    assert result["nonparametric"]["statistic_name"] == "W"
    assert result["nonparametric"]["statistic"] == pytest.approx(
        round(float(expected_wilcoxon.statistic), 4), abs=1e-4
    )
    assert result["nonparametric"]["p_value"] == pytest.approx(
        round(float(expected_wilcoxon.pvalue), 6), abs=1e-6
    )

    mean_difference = float(np.mean(differences))
    standard_error = float(np.std(differences, ddof=1) / np.sqrt(len(differences)))
    critical = float(stats.t.ppf(0.975, len(differences) - 1))
    assert result["paired_difference"]["mean"] == pytest.approx(
        round(mean_difference, 4), abs=1e-4
    )
    assert result["parametric"]["ci_low"] == pytest.approx(
        round(mean_difference - critical * standard_error, 4), abs=1e-4
    )
    assert result["parametric"]["ci_high"] == pytest.approx(
        round(mean_difference + critical * standard_error, 4), abs=1e-4
    )
    dz = mean_difference / float(np.std(differences, ddof=1))
    assert result["effect_sizes"]["cohen_dz"] == pytest.approx(round(dz, 4), abs=1e-4)


def test_one_sample_t_matches_scipy_and_manual_formulas(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = np.array([12.1, 12.8, 13.4, 12.5, 13.1, 12.9, 13.7, 12.4])
    file_id = register_df(pd.DataFrame({"value": values}))
    result = run_ttest(
        _request(
            file_id,
            "one_sample",
            metric="value",
            test_value=12.0,
            alternative="two-sided",
        )
    )

    expected = stats.ttest_1samp(values, 12.0, alternative="two-sided")
    expected_wilcoxon = stats.wilcoxon(values - 12.0, alternative="two-sided")
    assert result["parametric"]["statistic"] == pytest.approx(
        round(float(expected.statistic), 4), abs=1e-4
    )
    assert result["parametric"]["p_value"] == pytest.approx(
        round(float(expected.pvalue), 6), abs=1e-6
    )
    assert result["nonparametric"]["statistic"] == pytest.approx(
        round(float(expected_wilcoxon.statistic), 4), abs=1e-4
    )

    difference = float(np.mean(values) - 12.0)
    cohen_d = difference / float(np.std(values, ddof=1))
    assert result["effect_sizes"]["cohen_d"] == pytest.approx(
        round(cohen_d, 4), abs=1e-4
    )
    assert result["plot"]["test_value"] == 12.0


def test_large_paired_plot_is_downsampled_but_calculation_uses_all_rows(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    row_count = 251
    rng = np.random.default_rng(7)
    before = rng.normal(10.0, 1.0, row_count)
    after = before + rng.normal(0.4, 0.5, row_count)
    file_id = register_df(pd.DataFrame({"before": before, "after": after}))
    result = run_ttest(
        _request(file_id, "paired", metric_a="before", metric_b="after")
    )

    assert result["paired_difference"]["n"] == row_count
    assert len(result["plot"]["paired_points"]) == 200


def test_invalid_and_constant_inputs_return_soft_errors(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    single_group = register_df(pd.DataFrame({"group": ["A", "A"], "score": [1, 2]}))
    result = run_ttest(
        _request(
            single_group,
            "independent",
            group_col="group",
            metric="score",
        )
    )
    assert result["error_detail"]
    assert result["parametric"] is None

    constant_pairs = register_df(
        pd.DataFrame({"before": [1.0, 2.0, 3.0], "after": [1.0, 2.0, 3.0]})
    )
    result = run_ttest(
        _request(constant_pairs, "paired", metric_a="before", metric_b="after")
    )
    assert result["error_detail"]
    assert any("常量差值" in warning or "全为 0" in warning for warning in result["warnings"])


def test_too_few_values_skip_normality_but_keep_basic_summary(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = np.array([5.0, 5.2])
    file_id = register_df(pd.DataFrame({"value": values}))
    result = run_ttest(
        _request(file_id, "one_sample", metric="value", test_value=5.0)
    )

    assert result["groups"][0]["n"] == 2
    assert result["normality"][0]["is_normal"] is None
    assert "n < 3" in result["normality"][0]["note"]


def test_one_sided_less_and_constant_one_sample_are_soft_failures(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    values = np.array([9.0, 9.5, 10.0, 9.2, 9.8, 9.3])
    file_id = register_df(pd.DataFrame({"value": values}))
    result = run_ttest(
        _request(
            file_id,
            "one_sample",
            metric="value",
            test_value=10.0,
            alternative="less",
        )
    )
    expected = stats.ttest_1samp(values, 10.0, alternative="less")
    assert result["parametric"]["p_value"] == pytest.approx(
        round(float(expected.pvalue), 6), abs=1e-6
    )
    assert result["parametric"]["ci_low"] is None
    assert result["parametric"]["ci_high"] is not None

    constant_id = register_df(pd.DataFrame({"value": [3.0, 3.0, 3.0]}))
    constant = run_ttest(
        _request(constant_id, "one_sample", metric="value", test_value=2.0)
    )
    assert constant["error_detail"]
    assert any("常量" in warning for warning in constant["warnings"])
    assert constant["nonparametric"]["method"] == "Wilcoxon 符号秩检验"


def test_invalid_required_columns_and_missing_test_value_return_soft_errors(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    file_id = register_df(pd.DataFrame({"value": [1.0, 2.0, 3.0]}))
    missing_metric = run_ttest(
        _request(file_id, "one_sample", metric="missing", test_value=1.0)
    )
    assert "不存在" in missing_metric["error_detail"]

    missing_test_value = run_ttest(
        _request(file_id, "one_sample", metric="value")
    )
    assert "μ0" in missing_test_value["error_detail"]

    same_metric = run_ttest(
        _request(file_id, "paired", metric_a="value", metric_b="value")
    )
    assert "两个不同" in same_metric["error_detail"]
