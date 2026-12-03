import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.schemas.data import (
    AnalyzeResponse,
    CleanResponse,
    CustomAnalyzeResponse,
    DataProfileResponse,
    ReportRequest,
)
from app.schemas.stats import (
    CorrelationResponse,
    DifferenceResponse,
    PcaResponse,
    RegressionResponse,
)
from app.schemas.stats_contingency import ContingencyResponse
from app.schemas.stats_distribution import DistributionResponse
from app.schemas.stats_logistic import LogisticResponse
from app.schemas.stats_ttest import TTestResponse
from app.schemas.stats_twoway import TwoWayAnovaResponse
from app.services import reporter


def _validated(response: Any, model: type[Any]) -> Any:
    assert response.status_code == 200, response.text
    return model.model_validate(response.json())


def _analysis_columns(profile: DataProfileResponse) -> tuple[str, list[str]]:
    group_col = next(
        (
            item.name
            for item in profile.columns_info
            if item.suggested_role == "group"
            and len(profile.group_candidates.get(item.name, [])) >= 2
        ),
        "",
    )
    metrics = [
        item.name
        for item in profile.columns_info
        if item.suggested_role == "numeric"
    ]
    assert group_col
    assert len(metrics) >= 2
    return group_col, metrics


@pytest.mark.parametrize(
    "sample_name",
    ["sensor_logs_dirty.csv", "experiment_groups_dirty.csv"],
)
def test_full_api_workflow_for_builtin_samples(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    sample_name: str,
) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")

    profile = _validated(
        client.post(f"/api/samples/{sample_name}"),
        DataProfileResponse,
    )
    assert profile.file_id
    assert profile.rows > 0
    group_col, metrics = _analysis_columns(profile)

    clean = _validated(
        client.post("/api/clean", json={"file_id": profile.file_id}),
        CleanResponse,
    )
    assert clean.file_id == profile.file_id
    assert clean.after_stats["rows"] > 0

    download = client.get(f"/api/download/{profile.file_id}")
    assert download.status_code == 200, download.text
    assert download.content.startswith(b"\xef\xbb\xbf")
    assert "csv" in download.headers["content-type"]

    analysis = _validated(
        client.get(f"/api/analyze/{profile.file_id}"),
        AnalyzeResponse,
    )
    assert analysis.rows > 0
    assert analysis.descriptive_stats

    custom_request = {
        "file_id": profile.file_id,
        "group_col": group_col,
        "selected_groups": profile.group_candidates[group_col],
        "selected_metrics": metrics[:2],
        "chart_types": ["group_bar", "boxplot_strip", "correlation_heatmap"],
        "sort_by": "mean_desc",
    }
    custom = _validated(
        client.post("/api/analyze/custom", json=custom_request),
        CustomAnalyzeResponse,
    )
    assert custom.group_col == group_col
    assert custom.filtered_rows > 0
    assert custom.group_stats

    regression = _validated(
        client.post(
            "/api/stats/regression",
            json={
                "file_id": profile.file_id,
                "target_y": metrics[0],
                "feature_xs": metrics[1:],
            },
        ),
        RegressionResponse,
    )
    assert regression.n_obs > 0

    difference = _validated(
        client.post(
            "/api/stats/difference",
            json={
                "file_id": profile.file_id,
                "group_col": group_col,
                "metric": metrics[0],
                "control_group": profile.group_candidates[group_col][0],
            },
        ),
        DifferenceResponse,
    )
    assert difference.group_col == group_col
    assert difference.descriptives

    correlation = _validated(
        client.post(
            "/api/stats/correlation",
            json={"file_id": profile.file_id, "metrics": metrics},
        ),
        CorrelationResponse,
    )
    assert correlation.r_matrix

    pca = _validated(
        client.post(
            "/api/stats/pca",
            json={"file_id": profile.file_id, "metrics": metrics},
        ),
        PcaResponse,
    )
    assert pca.components_summary
    assert pca.loadings

    report_request = ReportRequest(
        filename=profile.filename,
        clean_logs=clean.logs,
        before_stats=clean.before_stats,
        after_stats=clean.after_stats,
        analysis_result=custom.model_dump(),
        stats_summary={
            "included_modes": ["regression", "difference", "correlation", "pca"],
            "regression": regression.model_dump(),
            "difference": difference.model_dump(),
            "correlation": correlation.model_dump(),
            "pca": pca.model_dump(),
        },
    )
    report = client.post("/api/report", json=report_request.model_dump())
    assert report.status_code == 200, report.text
    assert "演示模式 - 未配置 API Key" in report.text
    assert "# " in report.text
    assert "## " in report.text


@pytest.mark.parametrize(
    "sample_name",
    ["sensor_logs_dirty.csv", "experiment_groups_dirty.csv"],
)
def test_default_analysis_drives_report_without_deep_statistics(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    sample_name: str,
) -> None:
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")

    profile = _validated(client.post(f"/api/samples/{sample_name}"), DataProfileResponse)
    clean = _validated(
        client.post("/api/clean", json={"file_id": profile.file_id}),
        CleanResponse,
    )
    analysis = _validated(
        client.get(f"/api/analyze/{profile.file_id}"),
        AnalyzeResponse,
    )

    request = ReportRequest(
        filename=profile.filename,
        clean_logs=clean.logs,
        before_stats=clean.before_stats,
        after_stats=clean.after_stats,
        analysis_result=analysis.model_dump(),
    )
    summary = reporter.build_compact_summary(request)

    assert summary["analyzed_rows"] == clean.after_stats["rows"]
    assert summary["column_types"] == analysis.column_types.model_dump()
    assert summary["column_types"]["numeric"]
    report = client.post("/api/report", json=request.model_dump())
    assert report.status_code == 200, report.text
    assert (
        f"数值分析列 **{len(analysis.column_types.numeric)}** 个"
        in report.text
    )

    if sample_name == "experiment_groups_dirty.csv":
        significant = summary["hypothesis_testing"]["significant_items_p_lt_0_05"]
        assert significant
        assert all(item["p_value"] < 0.05 for item in significant)


def test_v7_new_stats_routes_and_bundle_export(
    client: TestClient,
    make_csv: Any,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """五个新统计接口可经 HTTP 调用，ZIP 包含数据、报告、摘要与清洗审计。"""
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(reporter, "ENV_PATH", tmp_path / "missing.env")
    rows = []
    for index in range(48):
        rows.append(
            {
                "factor_a": "低" if index % 2 == 0 else "高",
                "factor_b": "对照" if (index // 2) % 2 == 0 else "处理",
                "metric": float(index) + (index % 5) * 0.3,
                "metric_2": float((index * 7) % 11 + 1),
                "outcome": 1 if (index * 5 + index // 3) % 7 < 3 else 0,
                "cat_a": "是" if index % 3 else "否",
                "cat_b": "甲" if index % 4 < 2 else "乙",
            }
        )
    dataframe = pd.DataFrame(rows)
    upload = client.post(
        "/api/upload",
        files={"file": ("v7_stats.csv", make_csv(dataframe), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    profile = upload.json()
    file_id = profile["file_id"]

    ttest = _validated(
        client.post(
            "/api/stats/ttest",
            json={
                "file_id": file_id,
                "mode": "independent",
                "group_col": "factor_a",
                "selected_groups": ["低", "高"],
                "metric": "metric",
            },
        ),
        TTestResponse,
    )
    assert ttest.parametric

    contingency = _validated(
        client.post(
            "/api/stats/contingency",
            json={
                "file_id": file_id,
                "row_col": "cat_a",
                "col_col": "cat_b",
            },
        ),
        ContingencyResponse,
    )
    assert contingency.primary_test

    twoway = _validated(
        client.post(
            "/api/stats/twoway",
            json={
                "file_id": file_id,
                "factor_a": "factor_a",
                "factor_b": "factor_b",
                "metric": "metric",
            },
        ),
        TwoWayAnovaResponse,
    )
    assert twoway.anova

    distribution = _validated(
        client.post(
            "/api/stats/distribution",
            json={"file_id": file_id, "metrics": ["metric", "metric_2"]},
        ),
        DistributionResponse,
    )
    assert distribution.results

    logistic = _validated(
        client.post(
            "/api/stats/logistic",
            json={
                "file_id": file_id,
                "target_y": "outcome",
                "feature_xs": ["metric", "metric_2"],
            },
        ),
        LogisticResponse,
    )
    assert logistic.model.n > 0

    summary = {
        "included_modes": ["T 检验工作台", "列联表与卡方"],
        "ttest": ttest.model_dump(),
        "contingency": contingency.model_dump(),
    }
    report_markdown = "# 测试报告\n\n## 三、核心统计发现\n\n规则报告正文。"
    export = client.post(
        "/api/export/bundle",
        json={
            "file_id": file_id,
            "filename": "v7_stats.csv",
            "report_markdown": report_markdown,
            "stats_summary": summary,
            "cleaning_logs": ["未执行清洗"],
        },
    )
    assert export.status_code == 200, export.text
    assert export.headers["content-type"].startswith("application/zip")
    with zipfile.ZipFile(io.BytesIO(export.content)) as archive:
        names = set(archive.namelist())
        assert {"parsed.csv", "diagnostic_report.md", "stats_summary.json"} <= names
        assert "stats_summary.csv" in names
        assert "cleaning_audit.txt" in names
        assert archive.read("diagnostic_report.md").decode("utf-8") == report_markdown
        assert json.loads(archive.read("stats_summary.json"))["included_modes"]
