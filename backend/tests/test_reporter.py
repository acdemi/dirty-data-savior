import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, AsyncGenerator, Dict, List

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.schemas.data import ReportRequest
from app.services import reporter


async def _collect(generator: AsyncGenerator[str, None]) -> str:
    return "".join([chunk async for chunk in generator])


def _chunk(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=content))]
    )


def test_report_without_key_streams_fallback_markdown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")

    request = ReportRequest(filename="sample.csv")
    output = asyncio.run(_collect(reporter.stream_diagnostic_report(request)))

    assert "演示模式 - 未配置 API Key" in output
    assert output.startswith("> **")
    assert "# " in output
    assert "## " in output
    assert "## 一、数据质量与清洗评估" in output


def test_build_compact_summary_falls_back_when_default_analysis_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    request = ReportRequest(
        filename="no-analysis.csv",
        after_stats={"rows": 37, "cols": 4, "total_missing": 0, "duplicate_rows": 0},
    )

    summary = reporter.build_compact_summary(request)
    assert summary["analyzed_rows"] == 37
    assert summary["column_types"] == {}
    assert summary["analysis_warnings"] == []

    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")
    output = asyncio.run(_collect(reporter.stream_diagnostic_report(request)))
    assert "字段语义结构**：未执行默认分析" in output
    assert "## 二、分析限制说明" in output


def test_build_compact_summary_never_includes_raw_rows_and_filters_results() -> None:
    request = ReportRequest(
        filename="compact.csv",
        analysis_result={
            "source": "cleaned",
            "rows": 42,
            "column_types": {
                "numeric": ["温度"],
                "datetime": [],
                "categorical": ["组别"],
                "excluded_id": [],
            },
            "warnings": ["零方差列已跳过"],
            "raw_detail_rows": [{"sensor": "should-not-leak", "value": 999}],
            "preview": [{"sensor": "should-not-leak"}],
            "stat_tests": [
                {
                    "method": "ANOVA",
                    "group_col": "组别",
                    "target_col": "温度",
                    "group_count": 3,
                    "statistic": 8.1,
                    "p_value": 0.01,
                    "is_significant": True,
                    "conclusion": "显著",
                },
                {
                    "method": "ANOVA",
                    "group_col": "组别",
                    "target_col": "湿度",
                    "group_count": 3,
                    "statistic": 0.4,
                    "p_value": 0.52,
                    "is_significant": True,
                    "conclusion": "标记错误",
                },
            ],
            "charts": [
                {
                    "chart_type": "correlation_heatmap",
                    "data": {
                        "columns": ["A", "B", "C"],
                        "matrix": [
                            [1.0, 0.51, -0.7],
                            [0.51, 1.0, 0.5],
                            [-0.7, 0.5, 1.0],
                        ],
                    },
                }
            ],
        },
    )

    summary = reporter.build_compact_summary(request)

    assert summary["analyzed_rows"] == 42
    assert summary["column_types"]["numeric"] == ["温度"]
    assert summary["analysis_warnings"] == ["零方差列已跳过"]
    assert "raw_detail_rows" not in summary
    assert "preview" not in summary
    assert "should-not-leak" not in str(summary)
    assert [
        item["pearson_r"] for item in summary["strong_correlations_gt_0_5"]
    ] == [-0.7, 0.51]
    significant = summary["hypothesis_testing"]["significant_items_p_lt_0_05"]
    assert [item["target_col"] for item in significant] == ["温度"]
    assert all(
        item["p_value"] is not None and item["p_value"] < 0.05
        for item in significant
    )


def test_escape_md_inline_escapes_html_and_markdown_structure() -> None:
    result = reporter._escape_md_inline(
        '`field|name`\n<img src="x" onerror=alert(1)>\njavascript:alert(1)'
    )

    assert result == (
        "&#96;field&#124;name&#96;<br>"
        "&lt;img src&#61;&quot;x&quot; onerror&#61;alert(1)&gt;<br>"
        "javascript&#58;alert(1)"
    )


def test_rule_report_includes_five_new_stats_summaries_and_escapes_names(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")
    malicious = "<img src=x onerror=alert(1)>"
    request = ReportRequest(
        filename="v7.csv",
        stats_summary={
            "included_modes": [
                "T 检验工作台",
                "列联表与卡方",
                "双因素 ANOVA",
                "分布与正态诊断",
                "二分类逻辑回归",
            ],
            "ttest": {
                "mode": "independent",
                "alternative": "two-sided",
                "metric": malicious,
                "parametric": {
                    "method": "Welch t",
                    "statistic_name": "t",
                    "statistic": 2.5,
                    "p_value": 0.02,
                },
                "nonparametric": {
                    "method": "Mann-Whitney",
                    "statistic_name": "U",
                    "statistic": 110,
                    "p_value": 0.03,
                },
                "effect_sizes": {"cohen_d": 0.7, "hedges_g": 0.69},
            },
            "contingency": {
                "row_col": malicious,
                "col_col": "组别",
                "n_obs": 100,
                "primary_test": {
                    "method": "Fisher",
                    "statistic": 3.2,
                    "p_value": 0.01,
                },
                "cramers_v": 0.3,
                "min_expected": 4.5,
            },
            "twoway": {
                "factor_a": malicious,
                "factor_b": "处理",
                "metric": "产率",
                "ss_type": 2,
                "terms": [
                    {
                        "term": "interaction",
                        "label": "交互作用",
                        "f_stat": 4.8,
                        "p_value": 0.01,
                        "partial_eta_sq": 0.12,
                    }
                ],
            },
            "distribution": {
                "results": [
                    {
                        "metric": malicious,
                        "n": 50,
                        "missing": 0,
                        "skewness": 0.2,
                        "kurtosis": -0.1,
                        "p5": 1.0,
                        "p50": 2.0,
                        "p95": 3.0,
                        "normality": {"p_value": 0.08},
                    }
                ]
            },
            "logistic": {
                "target_y": "结局",
                "feature_xs": [malicious],
                "positive_label": "阳性",
                "model": {"n": 50, "pseudo_r2": 0.2},
                "metrics": {"auc": 0.82, "accuracy": 0.78, "f1": 0.75},
                "coefficients": [
                    {
                        "variable": malicious,
                        "odds_ratio": 1.8,
                        "or_ci_low": 1.1,
                        "or_ci_high": 2.9,
                        "p_value": 0.02,
                    }
                ],
            },
        },
    )
    output = asyncio.run(_collect(reporter.stream_diagnostic_report(request)))

    assert "T 检验（independent" in output
    assert "列联表检验" in output
    assert "双因素 ANOVA" in output
    assert "分布诊断" in output
    assert "二分类逻辑回归" in output
    assert "AUC = 0.8200" in output
    assert "&lt;img" in output
    assert "<img" not in output
    assert "onerror=" not in output


def test_report_with_key_injects_system_prompt_and_forwards_chunks(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    captured: Dict[str, Any] = {}

    async def create(**kwargs: Any) -> Any:
        captured.update(kwargs)

        async def response() -> AsyncGenerator[SimpleNamespace, None]:
            yield _chunk("## 一、")
            yield _chunk("数据质量")

        return response()

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )

    def fake_openai(**kwargs: Any) -> Any:
        captured["client_kwargs"] = kwargs
        return fake_client

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")
    monkeypatch.setattr(reporter, "AsyncOpenAI", fake_openai)

    output = asyncio.run(
        _collect(reporter.stream_diagnostic_report(ReportRequest(filename="llm.csv")))
    )

    assert output == "## 一、数据质量"
    assert captured["messages"][0] == {
        "role": "system",
        "content": reporter.SYSTEM_PROMPT,
    }
    assert captured["stream"] is True
    assert captured["client_kwargs"]["api_key"] == "test-key"


@pytest.mark.parametrize("failure_stage", ["constructor", "create"])
def test_report_llm_failure_falls_back_to_markdown(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    failure_stage: str,
) -> None:
    async def create(**_: Any) -> Any:
        raise RuntimeError("mock LLM outage")

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )

    def fake_openai(**_: Any) -> Any:
        if failure_stage == "constructor":
            raise RuntimeError("mock client construction failure")
        return fake_client

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")
    monkeypatch.setattr(reporter, "AsyncOpenAI", fake_openai)

    output = asyncio.run(
        _collect(reporter.stream_diagnostic_report(ReportRequest(filename="llm.csv")))
    )

    assert "大模型 API 调用异常" in output
    assert "应急兜底模式 - API 调用失败自动切换" in output
    assert "# " in output
    assert "## " in output


def test_rule_report_escapes_user_controlled_markdown(
    client: TestClient,
    make_csv: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """恶意文件名、列名、组名和摘要字段在规则报告中只能作为文本出现。"""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")

    malicious_col = "<img src=x onerror=alert(1)>"
    source = pd.DataFrame(
        {
            "组别": ["A", "B"] * 3,
            malicious_col: [1.0, 2.0, None, 4.0, 5.0, 100.0],
        }
    )
    malicious_filename = '"><script>alert(1)</script>.csv'
    upload = client.post(
        "/api/upload",
        files={"file": (malicious_filename, make_csv(source), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    profile = upload.json()

    clean = client.post(
        "/api/clean",
        json={
            "file_id": profile["file_id"],
            "drop_duplicates": True,
            "missing_strategy": "mean",
            "outlier_method": "iqr",
            "outlier_action": "clip",
            "ignore_cols": [],
        },
    )
    assert clean.status_code == 200, clean.text
    clean_data = clean.json()
    assert any(malicious_col in log for log in clean_data["logs"])

    request = ReportRequest(
        filename=malicious_filename,
        clean_logs=clean_data["logs"],
        before_stats=clean_data["before_stats"],
        after_stats=clean_data["after_stats"],
        analysis_result={
            "source": "cleaned",
            "rows": clean_data["after_stats"]["rows"],
            "column_types": {
                "numeric": [malicious_col],
                "datetime": [],
                "categorical": ["<svg onload=alert(2)>"],
                "excluded_id": [],
            },
            "descriptive_stats": [
                {
                    "column": malicious_col,
                    "count": 6,
                    "mean": 18.6667,
                    "median": 4.5,
                    "std": 37.4038,
                    "min": 1.0,
                    "max": 100.0,
                    "q1": 2.0,
                    "q3": 50.25,
                }
            ],
            "stat_tests": [
                {
                    "method": "ANOVA",
                    "group_col": "<svg onload=alert(2)>",
                    "target_col": malicious_col,
                    "group_count": 2,
                    "statistic": 4.2,
                    "p_value": 0.01,
                    "is_significant": True,
                    "conclusion": "mock",
                }
            ],
            "charts": [
                {
                    "chart_type": "correlation_heatmap",
                    "data": {
                        "columns": [malicious_col, "<iframe src=javascript:alert(3)>"],
                        "matrix": [[1.0, 0.9], [0.9, 1.0]],
                    },
                }
            ],
        },
        stats_summary={
            "included_modes": ["regression", "difference", "correlation", "pca"],
            "regression": {
                "target_y": malicious_col,
                "feature_xs": ["<iframe src=javascript:alert(3)>"],
                "n_obs": 6,
                "model": {"r2": 0.8, "adj_r2": 0.75, "f_stat": 4.2, "f_pvalue": 0.01},
                "coefficients": [
                    {
                        "variable": "<form action=javascript:alert(4)>",
                        "coef": 1.2,
                        "p_value": 0.02,
                        "vif": 12.0,
                        "collinearity_warning": True,
                    }
                ],
            },
            "difference": {
                "group_col": "<div onclick=alert(5)>组别</div>",
                "metric": malicious_col,
                "rows": 6,
                "control_group": "<a href=javascript:alert(6)>对照</a>",
                "anova": {"f_stat": 4.2, "p_value": 0.01, "eta_squared": 0.7},
                "kruskal": {"h_stat": 3.0, "p_value": 0.04},
                "posthoc": {
                    "method": "Welch",
                    "comparisons": [
                        {
                            "group": "<details open ontoggle=alert(7)>组A</details>",
                            "mean": 3.0,
                            "sd": 1.0,
                            "p_adj": 0.01,
                            "sig_label": "*",
                        }
                    ],
                },
                "cld": {
                    "available": True,
                    "groups": [{"group": "<svg onload=alert(8)>", "letters": "a"}],
                },
            },
            "correlation": {
                "method": "Pearson",
                "top_pairs": [
                    {
                        "var1": malicious_col,
                        "var2": "<a href=javascript:alert(9)>x</a>",
                        "r": 0.9,
                        "r2": 0.81,
                        "p_value": 0.01,
                        "sig_label": "**",
                    }
                ],
            },
            "pca": {
                "n_samples": 6,
                "n_features": 2,
                "components_summary": [
                    {
                        "component": "PC1",
                        "explained_variance_ratio": 0.9,
                        "cumulative_ratio": 0.9,
                    }
                ],
                "dominant_loadings": {
                    "pc1": {
                        "variable": "<img src=x onerror=alert(10)>",
                        "loading": 0.95,
                    }
                },
            },
        },
    )

    output = asyncio.run(_collect(reporter.stream_diagnostic_report(request)))

    assert "&lt;img" in output
    assert "&lt;script" in output
    assert "&lt;svg" in output
    assert "<img" not in output
    assert "<script" not in output
    assert "<svg" not in output
    assert "<iframe" not in output
    assert "<form" not in output
    assert "<details" not in output
    assert "onerror=" not in output.lower()
    assert "onload=" not in output.lower()
    assert "onclick=" not in output.lower()
    assert "ontoggle=" not in output.lower()
    assert "javascript:" not in output.lower()
