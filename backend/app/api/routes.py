from typing import Optional
from fastapi import APIRouter, File, Query, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app.schemas.data import (
    AnalyzeResponse,
    CleanRequest,
    CleanResponse,
    CustomAnalyzeRequest,
    CustomAnalyzeResponse,
    DataProfileResponse,
    ReportRequest,
    SwitchSheetRequest,
)
from app.services.analyzer import run_analysis_pipeline, run_custom_analysis_pipeline
from app.services.cleaner import get_cleaned_file_path, run_cleaning_pipeline
from app.services.profiler import (
    load_and_profile_sample,
    save_and_profile_file,
    switch_excel_sheet,
)
from app.schemas.stats import (
    CorrelationRequest,
    CorrelationResponse,
    DifferenceRequest,
    DifferenceResponse,
    PcaRequest,
    PcaResponse,
    RegressionRequest,
    RegressionResponse,
)
from app.services.reporter import stream_diagnostic_report
from app.services.stats_engine import (
    run_correlation,
    run_difference,
    run_pca,
    run_regression,
)
from app.services.storage import validate_file_id

router = APIRouter()


@router.get("/health", summary="健康检查")
async def health_check():
    return {
        "status": "ok",
        "service": "dirty-data-savior-backend",
    }


@router.post("/upload", response_model=DataProfileResponse, summary="上传数据文件并自动体检（支持多Sheet与复杂合并单元格Excel）")
async def upload_and_profile(
    file: UploadFile = File(..., description="支持 .csv 或 .xlsx 文件"),
    sheet_name: Optional[str] = Query(None, description="可选：指定读取的 Excel Sheet 名称"),
):
    return await save_and_profile_file(file, sheet_name=sheet_name)


@router.post("/switch-sheet", response_model=DataProfileResponse, summary="切换已上传 Excel 的 Sheet 并重新体检")
async def switch_sheet_endpoint(req: SwitchSheetRequest):
    validate_file_id(req.file_id)
    return switch_excel_sheet(req.file_id, req.sheet_name)


@router.post("/samples/{sample_name}", response_model=DataProfileResponse, summary="一键加载内置示例脏数据并自动体检")
async def load_sample_data(sample_name: str):
    return load_and_profile_sample(sample_name)


@router.post("/clean", response_model=CleanResponse, summary="执行自动数据清洗流水线（支持按组内独立清洗与忽略列）")
async def clean_data(req: CleanRequest):
    validate_file_id(req.file_id)
    return run_cleaning_pipeline(req)


@router.get("/download/{file_id}", summary="下载清洗后的 CSV 文件")
async def download_cleaned_file(file_id: str):
    validate_file_id(file_id)
    cleaned_path = get_cleaned_file_path(file_id)
    download_filename = f"cleaned_{file_id[:8]}.csv"
    return FileResponse(
        path=str(cleaned_path),
        media_type="text/csv; charset=utf-8-sig",
        filename=download_filename,
    )


@router.get("/analyze/{file_id}", response_model=AnalyzeResponse, summary="默认一键自动字段推断、统计检验与可视化图表生成")
async def analyze_data(file_id: str):
    validate_file_id(file_id)
    return run_analysis_pipeline(file_id)


@router.post("/analyze/custom", response_model=CustomAnalyzeResponse, summary="自选分组、对照组显著性检验与自选图表生成")
async def analyze_custom_data(req: CustomAnalyzeRequest):
    validate_file_id(req.file_id)
    return run_custom_analysis_pipeline(req)


@router.post(
    "/stats/regression",
    response_model=RegressionResponse,
    summary="回归与 R² 解释度分析（一元线性 / 二次多项式 / 多元 OLS / VIF / 特征重要性）",
)
async def stats_regression(req: RegressionRequest):
    validate_file_id(req.file_id)
    return run_regression(req)


@router.post(
    "/stats/difference",
    response_model=DifferenceResponse,
    summary="组间差异、前提体检与效应量分析（ANOVA / Kruskal-Wallis / FDR 事后比较 / Tukey CLD）",
)
async def stats_difference(req: DifferenceRequest):
    validate_file_id(req.file_id)
    return run_difference(req)


@router.post(
    "/stats/correlation",
    response_model=CorrelationResponse,
    summary="深度相关性分析（Pearson / Spearman 相关系数、P 值、r² 与显著性矩阵）",
)
async def stats_correlation(req: CorrelationRequest):
    validate_file_id(req.file_id)
    return run_correlation(req)


@router.post(
    "/stats/pca",
    response_model=PcaResponse,
    summary="PCA 主成分降维与载荷分析（特征值、方差解释率、载荷矩阵与分组得分）",
)
async def stats_pca(req: PcaRequest):
    validate_file_id(req.file_id)
    return run_pca(req)


@router.post("/report", summary="流式生成 AI 数据质量诊断与异常排查 Markdown 报告")
async def generate_report(req: ReportRequest):
    return StreamingResponse(
        stream_diagnostic_report(req),
        media_type="text/plain; charset=utf-8",
    )
