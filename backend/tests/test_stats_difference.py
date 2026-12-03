from typing import Callable

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scipy import stats
from scipy.stats import norm, rankdata
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.multicomp import pairwise_tukeyhsd
from statsmodels.stats.multitest import multipletests

from app.schemas.stats import DifferenceRequest
from app.services import stats_engine


def _groups_frame(groups: dict[str, np.ndarray]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "group": np.concatenate(
                [np.repeat(name, len(values)) for name, values in groups.items()]
            ),
            "metric": np.concatenate(list(groups.values())),
        }
    )


def _run_difference(
    register_df: Callable[[pd.DataFrame], str],
    groups: dict[str, np.ndarray],
    **kwargs,
) -> dict:
    file_id = register_df(_groups_frame(groups))
    request = DifferenceRequest(
        file_id=file_id,
        group_col="group",
        metric="metric",
        test_mode=kwargs.pop("test_mode", "parametric"),
        **kwargs,
    )
    return stats_engine.run_difference(request)


def test_difference_tests_match_scipy_and_manual_eta_squared(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    groups = {
        "A": rng.normal(10.0, 1.0, 30),
        "B": rng.normal(11.2, 1.1, 30),
        "C": rng.normal(12.8, 1.2, 30),
    }
    result = _run_difference(register_df, groups)

    for item in result["assumptions"]["normality"]["tests"]:
        statistic, p_value = stats.shapiro(groups[item["group"]])
        assert item["statistic"] == pytest.approx(round(float(statistic), 4), abs=1e-4)
        assert item["p_value"] == pytest.approx(round(float(p_value), 6), abs=1e-6)

    levene_stat, levene_p = stats.levene(*groups.values(), center="mean")
    assert result["assumptions"]["levene"]["stat"] == pytest.approx(
        round(float(levene_stat), 4), abs=1e-4
    )
    assert result["assumptions"]["levene"]["p_value"] == pytest.approx(
        round(float(levene_p), 6), abs=1e-6
    )

    f_stat, f_p = stats.f_oneway(*groups.values())
    assert result["anova"]["f_stat"] == pytest.approx(round(float(f_stat), 4), abs=1e-4)
    assert result["anova"]["p_value"] == pytest.approx(round(float(f_p), 6), abs=1e-6)

    grand_mean = np.concatenate(list(groups.values())).mean()
    ss_between = sum(
        len(values) * (values.mean() - grand_mean) ** 2 for values in groups.values()
    )
    ss_within = sum(((values - values.mean()) ** 2).sum() for values in groups.values())
    expected_eta = ss_between / (ss_between + ss_within)
    assert result["anova"]["eta_squared"] == pytest.approx(
        round(float(expected_eta), 6), abs=1e-6
    )
    assert result["anova"]["df_between"] == 2
    assert result["anova"]["df_within"] == 87

    h_stat, h_p = stats.kruskal(*groups.values())
    assert result["kruskal"]["h_stat"] == pytest.approx(round(float(h_stat), 4), abs=1e-4)
    assert result["kruskal"]["p_value"] == pytest.approx(round(float(h_p), 6), abs=1e-6)


def test_auto_and_forced_test_modes(register_df: Callable[[pd.DataFrame], str]) -> None:
    rng = np.random.default_rng(42)
    normal_groups = {
        "A": rng.normal(0.0, 1.0, 40),
        "B": rng.normal(0.2, 1.0, 40),
    }
    assert _run_difference(register_df, normal_groups, test_mode="auto")[
        "test_mode_used"
    ] == "parametric"

    skew_groups = {
        "A": rng.exponential(1.0, 80),
        "B": rng.exponential(2.0, 80),
    }
    assert _run_difference(register_df, skew_groups, test_mode="auto")[
        "test_mode_used"
    ] == "nonparametric"
    assert _run_difference(register_df, normal_groups, test_mode="nonparametric")[
        "test_mode_used"
    ] == "nonparametric"
    assert _run_difference(register_df, skew_groups, test_mode="parametric")[
        "test_mode_used"
    ] == "parametric"


def test_control_group_order_and_fdr_bh_correction(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    groups = {
        "B": rng.normal(11.0, 1.0, 25),
        "A": rng.normal(10.0, 1.0, 25),
        "C": rng.normal(13.0, 1.2, 25),
    }
    result = _run_difference(
        register_df,
        groups,
        selected_groups=["B", "A", "C"],
        control_group="A",
    )
    assert result["selected_groups"] == ["B", "A", "C"]
    assert result["control_group"] == "A"

    raw_p = [
        stats.ttest_ind(groups["B"], groups["A"], equal_var=False).pvalue,
        stats.ttest_ind(groups["C"], groups["A"], equal_var=False).pvalue,
    ]
    _, expected_adjusted, _, _ = multipletests(raw_p, alpha=0.05, method="fdr_bh")
    actual = {item["group"]: item for item in result["posthoc"]["comparisons"]}
    assert actual["B"]["p_value"] == pytest.approx(round(float(raw_p[0]), 6), abs=1e-6)
    assert actual["B"]["p_adj"] == pytest.approx(
        round(float(expected_adjusted[0]), 6), abs=1e-6
    )
    assert actual["C"]["p_adj"] == pytest.approx(
        round(float(expected_adjusted[1]), 6), abs=1e-6
    )
    assert "FDR" in result["posthoc"]["method"]


def test_control_group_fdr_only_counts_and_adjusts_executed_comparisons(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    groups = {
        "A": rng.normal(10.0, 1.0, 8),
        "B": np.array([11.0]),
        "C": rng.normal(13.0, 1.0, 8),
    }
    result = _run_difference(
        register_df,
        groups,
        control_group="A",
    )

    comparisons = {
        item["group"]: item for item in result["posthoc"]["comparisons"]
    }
    singleton = comparisons["B"]
    assert singleton["p_value"] is None
    assert singleton["p_adj"] is None
    assert singleton["sig_label"] == "-"

    expected_p = float(
        stats.ttest_ind(groups["C"], groups["A"], equal_var=False).pvalue
    )
    _, expected_adjusted, _, _ = multipletests(
        [expected_p], alpha=0.05, method="fdr_bh"
    )
    executed = comparisons["C"]
    assert executed["p_value"] == pytest.approx(round(expected_p, 6), abs=1e-6)
    assert executed["p_adj"] == pytest.approx(
        round(float(expected_adjusted[0]), 6), abs=1e-6
    )
    assert "共执行 1 次" in result["posthoc"]["note"]
    assert any("B" in warning and "未执行" in warning for warning in result["warnings"])


def test_tukey_hsd_matches_statsmodels(register_df: Callable[[pd.DataFrame], str]) -> None:
    rng = np.random.default_rng(42)
    groups = {
        "A": rng.normal(10.0, 0.8, 20),
        "B": rng.normal(11.0, 0.8, 20),
        "C": rng.normal(13.0, 0.8, 20),
    }
    result = _run_difference(register_df, groups)

    labels = np.concatenate([np.repeat(name, len(values)) for name, values in groups.items()])
    values = np.concatenate(list(groups.values()))
    expected = pairwise_tukeyhsd(values, labels, alpha=0.05)

    expected_group_order = [str(name) for name in expected.groupsunique]
    expected_pairs: dict[frozenset[str], tuple[float, float]] = {}
    pair_index = 0
    for left in range(len(expected_group_order)):
        for right in range(left + 1, len(expected_group_order)):
            expected_pairs[frozenset((expected_group_order[left], expected_group_order[right]))] = (
                float(expected.meandiffs[pair_index]),
                float(expected.pvalues[pair_index]),
            )
            pair_index += 1

    assert result["cld"]["available"] is True
    for item in result["cld"]["pairwise"]:
        ref_diff, ref_p = expected_pairs[frozenset((item["group1"], item["group2"]))]
        assert item["meandiff"] == pytest.approx(round(ref_diff, 4), abs=1e-4)
        assert item["p_adj"] == pytest.approx(round(ref_p, 6), abs=1e-6)


def test_compact_letter_helpers() -> None:
    ordered, letters = stats_engine._compact_letter_display(
        ["A", "B", "C"],
        [3.0, 2.0, 1.0],
        [
            [False, False, True],
            [False, False, False],
            [True, False, False],
        ],
    )
    assert ordered == ["A", "B", "C"]
    assert letters == {"A": "a", "B": "ab", "C": "b"}
    assert stats_engine._column_to_letters(0) == "a"
    assert stats_engine._column_to_letters(25) == "z"
    assert stats_engine._column_to_letters(26) == "aa"
    assert stats_engine._column_to_letters(27) == "ab"
    assert stats_engine._column_to_letters(701) == "zz"
    assert stats_engine._absorb_columns([{1, 2}, {2}, {2}, {3}]) == [{1, 2}, {3}]


def test_single_selected_group_returns_friendly_error(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    result = _run_difference(
        register_df,
        {"A": np.arange(5.0), "B": np.arange(5.0) + 2.0},
        selected_groups=["A"],
    )
    assert "有效分组不足 2 个" in result["error_detail"]


def test_shapiro_large_sample_is_truncated_without_error(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(42)
    result = _run_difference(
        register_df,
        {
            "A": rng.normal(size=stats_engine.MAX_SHAPIRO_SAMPLE + 1),
            "B": rng.normal(0.5, size=stats_engine.MAX_SHAPIRO_SAMPLE + 1),
        },
    )
    assert result["assumptions"]["normality"]["tests"][0]["p_value"] is not None
    assert result["assumptions"]["normality"]["tests"][1]["p_value"] is not None


def test_single_observation_each_group_has_no_eta_squared(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    result = _run_difference(
        register_df,
        {"A": np.array([1.0]), "B": np.array([2.0])},
    )
    assert result["anova"]["df_within"] == 0
    assert result["anova"]["eta_squared"] is None


def test_welch_anova_matches_statsmodels_when_variances_differ(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    rng = np.random.default_rng(2026)
    groups = {
        "A": rng.normal(0.0, 1.0, 20),
        "B": rng.normal(1.0, 4.0, 25),
        "C": rng.normal(2.0, 8.0, 30),
    }
    result = _run_difference(register_df, groups, test_mode="parametric")

    reference = anova_oneway(list(groups.values()), use_var="unequal")
    assert result["assumptions"]["levene"]["is_homogeneous"] is False
    assert result["welch_anova"]["f_stat"] == pytest.approx(
        round(float(reference.statistic), 4), abs=1e-4
    )
    assert result["welch_anova"]["df_num"] == pytest.approx(
        round(float(reference.df_num), 4), abs=1e-4
    )
    assert result["welch_anova"]["df_denom"] == pytest.approx(
        round(float(reference.df_denom), 4), abs=1e-4
    )
    assert result["welch_anova"]["p_value"] == pytest.approx(
        round(float(reference.pvalue), 6), abs=1e-6
    )
    assert result["welch_anova"]["is_significant"] == (
        float(reference.pvalue) < 0.05
    )


def test_dunn_tie_correction_bh_fdr_and_cld_match_independent_formula(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    groups = {
        "A": np.array([1.0, 2.0, 2.0, 3.0, 4.0]),
        "B": np.array([2.0, 3.0, 4.0, 4.0, 5.0]),
        "C": np.array([6.0, 7.0, 8.0, 8.0, 9.0]),
    }
    result = _run_difference(register_df, groups, test_mode="nonparametric")

    names = list(groups)
    values = np.concatenate([groups[name] for name in names])
    ranks = rankdata(values, method="average")
    offsets = np.cumsum([0] + [len(groups[name]) for name in names[:-1]])
    mean_ranks = {
        name: float(ranks[offset : offset + len(groups[name])].mean())
        for name, offset in zip(names, offsets)
    }
    tie_counts = np.unique(values, return_counts=True)[1]
    tie_correction = float(np.sum(tie_counts**3 - tie_counts))
    variance = (
        len(values) * (len(values) + 1) / 12.0
        - tie_correction / (12.0 * (len(values) - 1))
    )

    pair_names: list[tuple[str, str]] = []
    raw_p_values: list[float] = []
    for left_index, left in enumerate(names):
        for right in names[left_index + 1 :]:
            z_value = (mean_ranks[left] - mean_ranks[right]) / np.sqrt(
                variance * (1.0 / len(groups[left]) + 1.0 / len(groups[right]))
            )
            raw_p_values.append(float(2.0 * norm.sf(abs(z_value))))
            pair_names.append((left, right))
    _, adjusted, _, _ = multipletests(raw_p_values, alpha=0.05, method="fdr_bh")

    dunn = result["dunn_cld"]
    assert dunn["available"] is True
    assert dunn["method"] == "Dunn (BH-FDR)"
    actual = {(item["group1"], item["group2"]): item for item in dunn["pairwise"]}
    for (left, right), expected_p in zip(pair_names, adjusted):
        assert actual[(left, right)]["p_adj"] == pytest.approx(
            round(float(expected_p), 6), abs=1e-6
        )
    assert {item["group"] for item in dunn["groups"]} == set(groups)
    assert all(item["letters"] for item in dunn["groups"])
    assert result["cld"]["method"] == "Tukey HSD"


def test_group_filter_normalizes_integer_float_labels(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    df = pd.DataFrame(
        {
            "group": [1.0, 1.0, 2.0, 2.0, 3.0, 3.0],
            "metric": [10.0, 11.0, 20.0, 21.0, 30.0, 31.0],
        }
    )
    result = stats_engine.run_difference(
        DifferenceRequest(
            file_id=register_df(df),
            group_col="group",
            metric="metric",
            selected_groups=["1", "2"],
            test_mode="parametric",
        )
    )
    assert result["selected_groups"] == ["1", "2"]
    assert result["rows"] == 4


def test_difference_api_accepts_integer_string_groups(
    client: TestClient,
) -> None:
    source = pd.DataFrame(
        {
            "group": [1.0, 1.0, 2.0, 2.0, 3.0],
            "metric": [10.0, 11.0, 20.0, 21.0, 30.0],
        }
    )
    upload = client.post(
        "/api/upload",
        files={
            "file": (
                "numeric-groups.csv",
                source.to_csv(index=False).encode("utf-8-sig"),
                "text/csv",
            )
        },
    )
    assert upload.status_code == 200, upload.text
    file_id = upload.json()["file_id"]

    response = client.post(
        "/api/stats/difference",
        json={
            "file_id": file_id,
            "group_col": "group",
            "selected_groups": ["1", "2"],
            "metric": "metric",
            "test_mode": "parametric",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["selected_groups"] == ["1", "2"]


def test_group_descriptives_return_null_sd_for_singleton(
    register_df: Callable[[pd.DataFrame], str],
) -> None:
    result = _run_difference(
        register_df,
        {"A": np.array([1.0]), "B": np.array([2.0, 3.0])},
        test_mode="parametric",
        control_group="B",
    )
    singleton = next(item for item in result["descriptives"] if item["group"] == "A")
    assert singleton["sd"] is None
    assert any("n<2" in warning for warning in result["warnings"])
