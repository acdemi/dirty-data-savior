import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, AsyncGenerator, Dict, List

import pytest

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


def test_build_compact_summary_never_includes_raw_rows_and_filters_results() -> None:
    request = ReportRequest(
        filename="compact.csv",
        analysis_result={
            "source": "cleaned",
            "rows": 42,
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
