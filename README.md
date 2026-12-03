<div align="center">

# 🛡️ Dirty Data Savior（脏数据一键救星）

[![CI](https://github.com/acdemi/dirty-data-savior/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/acdemi/dirty-data-savior/actions/workflows/ci.yml)

**面向科研实验与工程传感场景的数据体检、非破坏性清洗、深度统计分析与 AI 诊断报告平台**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pandas & SciPy](https://img.shields.io/badge/Pandas_%26_SciPy-Statistical_Engine-150458?logo=pandas&logoColor=white)](https://scipy.org/)
[![Vue 3](https://img.shields.io/badge/Vue.js-3.4-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![ECharts](https://img.shields.io/badge/Apache_ECharts-5.5-AA344D?logo=apacheecharts&logoColor=white)](https://echarts.apache.org/)
[![Version](https://img.shields.io/badge/version-0.6.0-6D5EF6)](./CHANGELOG.md)

</div>

---

## 界面预览

以下截图由本项目本地启动后，使用内置「分组对照实验表」实际完成
“体检 → 清洗 → ANOVA/Tukey → AI 报告演示模式”流程生成。

| 数据接入与清洗 | 组间差异与效应量 |
| :---: | :---: |
| [![数据接入与清洗](./docs/images/01-profile.jpg)](./docs/images/01-profile.jpg) | [![组间差异分析](./docs/images/03-analysis.jpg)](./docs/images/03-analysis.jpg) |

| 清洗配置与审计 | AI 流式诊断报告 |
| :---: | :---: |
| [![清洗配置](./docs/images/02-clean.jpg)](./docs/images/02-clean.jpg) | [![AI 诊断报告](./docs/images/04-report.jpg)](./docs/images/04-report.jpg) |

---

## 核心能力

### 1. 自动编码识别与非破坏性清洗

- 自动识别 `UTF-8`、`UTF-8-SIG` 与 `GBK/GB18030` 编码。
- 支持 CSV 前言行、常见替代分隔符与 Excel 多 Sheet、合并标题行。
- 自动清理 `ND`、`N/A`、`未检出` 等占位符，并剥离数值中的单位。
- 在独立副本上执行去重、缺失值填充与 IQR/Z-Score 异常值处理；原始文件保持不变。
- 支持组内独立清洗，减少“不同处理组被全局阈值误判为异常”的风险。
- 清洗后统一导出 `UTF-8-SIG` CSV，Windows Excel 可直接打开中文内容。

### 2. 深度统计分析工作台

- **回归与 R²**：一元线性、二次多项式、多元 OLS、VIF 共线性诊断与随机森林特征重要性。
- **组间差异**：Shapiro-Wilk、Levene、ANOVA/η²、Welch ANOVA、Kruskal-Wallis、Welch 事后比较、Dunn 事后比较（tie 校正 + BH-FDR）、Tukey HSD 与紧凑字母标记。
- **T 检验**：独立样本 Student/Welch t 与 Mann-Whitney U、配对 t 与 Wilcoxon、单样本 t 与 Wilcoxon，并给出 95% CI 和 Cohen's d / Hedges' g / d_z。
- **分类变量**：Pearson χ²、Yates 校正、2×2 小样本自动 Fisher、Cramér's V、标准化残差与堆叠百分比图。
- **双因素 ANOVA**：Type II/III 主效应、交互作用、偏 η²、单元均值与交互作用折线图。
- **分布诊断**：直方图与正态拟合、Q-Q 图、分位数、偏度/峰度与 Shapiro-Wilk。
- **逻辑回归**：OR 与 95% CI、Wald p、McFadden 伪 R²、混淆矩阵、ROC 曲线与 AUC。
- **相关性**：Pearson/Spearman 相关系数矩阵、P 值、r²、显著性矩阵与 Top 相关字段对。
- **PCA**：标准化后计算方差解释率、累计解释率、载荷矩阵与分组得分。

所有统计结果由 Python 后端计算；图表由 ECharts 渲染，并支持 CSV 与 3 倍像素比 PNG 导出。三线表可一键复制为 TSV 或 Markdown；完整分析可通过 ZIP 一次打包。

#### 统计方法能力矩阵

| 面板 | 主要方法 | 关键输出 | 配套图 |
| :--- | :--- | :--- | :--- |
| 分布诊断 | 偏度、峰度、分位数、Shapiro-Wilk、Q-Q | 偏峰度、P5–P95、正态检验 | 直方图 + 正态拟合、Q-Q |
| T 检验 | Student/Welch t、Mann-Whitney U、配对/单样本 t、Wilcoxon | t/U/W、df、p、95% CI、效应量 | 均值 ± SD、配对散点、样本分布 |
| 列联表检验 | Pearson χ²、Yates、Fisher、Cramér's V | 观测/期望频数、标准化残差、行列百分比 | 100% 堆叠柱状图 |
| 组间差异 | ANOVA、Welch ANOVA、Kruskal-Wallis、Tukey、Dunn | F/H、p、η²、事后 p、CLD | 组间分布与均值误差棒 |
| 双因素 ANOVA | Type II/III 主效应与交互作用 | F/p、偏 η²、单元 Mean ± SD | 交互作用折线图 |
| PCA | 标准化 PCA | 特征值、解释率、载荷、分组得分 | 载荷与得分图 |
| 相关性 | Pearson / Spearman | r、p、r²、Top 相关对 | 相关热力图 |
| 回归 | 一元/二次/多元 OLS、VIF、随机森林 | 系数、R²、adj R²、VIF、特征重要性 | 拟合与重要性图 |
| 逻辑回归 | Logit | OR 与 95% CI、伪 R²、混淆矩阵、AUC | ROC、OR 森林图 |

### 3. 零明细注入的 AI 诊断报告

- 后端仅向大模型发送文件名、清洗审计日志、描述统计、显著检验结果、强相关字段对和深度统计摘要。
- 不向模型发送原始明细行。
- 数据体检完成和每次清洗后自动执行默认分析，字段分类、检验结果与分析限制直接接入报告摘要。
- 规则报告摘要接入 T 检验、列联表、双因素 ANOVA、分布诊断和逻辑回归的关键结论；ROC、矩阵与图点等大数组不进入摘要。
- 支持兼容 OpenAI API 格式的服务；未配置 `LLM_API_KEY` 时自动切换到内置规则演示模式。
- 报告以流式 Markdown 输出，可复制或导出 `.md`；渲染前统一经过 DOMPurify 消毒，规则报告中的用户可控字符串也会转义。
- 一键分析包使用标准库 `zipfile` 生成，包含清洗 CSV（或解析 CSV）、报告 MD、统计摘要 JSON/CSV 与清洗审计。

---

## 系统架构

```mermaid
flowchart TB
    subgraph Frontend["Vue 3 + Vite + Tailwind CSS + ECharts"]
        Upload["上传 / 内置示例"]
        Profile["数据体检与角色推断"]
        Clean["清洗配置、前后对比与审计日志"]
        Stats["9 面板统计工作台\n分布 / T / χ² / ANOVA\nPCA / 相关 / 回归 / Logit"]
        Report["AI 诊断报告流式渲染"]
    end

    subgraph API["FastAPI 路由层"]
        UploadAPI["/api/upload\n/api/samples/{name}\n/api/switch-sheet"]
        CleanAPI["/api/clean\n/api/download/{file_id}"]
        AnalyzeAPI["/api/analyze/{file_id}\n/api/analyze/custom"]
        StatsAPI["/api/stats/regression\n/api/stats/difference\n/api/stats/correlation\n/api/stats/pca\n/api/stats/ttest\n/api/stats/contingency\n/api/stats/twoway\n/api/stats/distribution\n/api/stats/logistic"]
        ExportAPI["/api/export/bundle\nZIP 分析包"]
        ReportAPI["/api/report\nStreamingResponse"]
    end

    subgraph Services["业务服务"]
        Profiler["Profiler\n编码 / 解析 / 字段语义"]
        Cleaner["Cleaner\n去重 / 插补 / 异常处理"]
        Analyzer["Analyzer\n默认检验与图表数据"]
        StatsEngine["统计服务模块\nOLS / ANOVA / Welch / Dunn\nT / χ² / 分布 / Logit / PCA"]
        Exporter["Exporter\nzipfile / 摘要展开"]
        Reporter["Reporter\n紧凑摘要 + LLM/规则报告"]
    end

    subgraph Storage["可配置临时存储"]
        Raw["原始文件与解析副本"]
        Cleaned["清洗后副本\nUTF-8-SIG CSV"]
        Meta["元数据与 TTL 清理"]
    end

    Upload --> UploadAPI --> Profiler
    Profiler --> Raw
    Profiler --> Meta
    Profile --> Upload
    Clean --> CleanAPI --> Cleaner
    Raw --> Cleaner --> Cleaned
    Stats --> StatsAPI --> StatsEngine
    Cleaned --> StatsEngine
    StatsAPI -->|"数据 + 报告 + 摘要"| ExportAPI --> Exporter
    AnalyzeAPI --> Analyzer
    Raw --> Analyzer
    AnalyzeAPI -->|"默认分析结果"| Reporter
    Report --> ReportAPI --> Reporter
    Reporter -->|"Markdown chunks"| Report
```

---

## 项目结构

```text
dirty-data-savior/
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   ├── core/config.py
│   │   ├── schemas/
│   │   │   ├── data.py
│   │   │   ├── stats.py
│   │   │   ├── stats_ttest.py
│   │   │   ├── stats_contingency.py
│   │   │   ├── stats_twoway.py
│   │   │   ├── stats_distribution.py
│   │   │   └── stats_logistic.py
│   │   ├── services/
│   │   │   ├── profiler.py
│   │   │   ├── cleaner.py
│   │   │   ├── analyzer.py
│   │   │   ├── stats_engine.py
│   │   │   ├── stats_ttest.py
│   │   │   ├── stats_contingency.py
│   │   │   ├── stats_twoway.py
│   │   │   ├── stats_distribution.py
│   │   │   ├── stats_logistic.py
│   │   │   ├── reporter.py
│   │   │   ├── exporter.py
│   │   │   └── storage.py
│   │   └── main.py
│   ├── sample_data/
│   │   ├── sensor_logs_dirty.csv
│   │   └── experiment_groups_dirty.csv
│   ├── tests/
│   ├── Dockerfile
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── requirements.lock.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js
│   │   ├── components/
│   │   │   ├── CleanPanel.vue
│   │   │   ├── ReportPanel.vue
│   │   │   └── stats/
│   │   │       ├── AnalysisPanel.vue
│   │   │       ├── RegressionPanel.vue
│   │   │       ├── DifferencePanel.vue
│   │   │       ├── CorrelationPanel.vue
│   │   │       ├── PcaPanel.vue
│   │   │       ├── TTestPanel.vue
│   │   │       ├── ContingencyPanel.vue
│   │   │       ├── TwoWayAnovaPanel.vue
│   │   │       ├── DistributionPanel.vue
│   │   │       ├── LogisticPanel.vue
│   │   │       ├── StatsChartCard.vue
│   │   │       ├── StatsTable.vue
│   │   │       └── shared/
│   │   ├── App.vue
│   │   ├── main.js
│   │   └── style.css
│   ├── scripts/
│   │   ├── check-build.mjs
│   │   └── check-sfc.mjs
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── images/
│   │   ├── 01-profile.jpg
│   │   ├── 02-clean.jpg
│   │   ├── 03-analysis.jpg
│   │   └── 04-report.jpg
│   ├── plan/
│   │   ├── BASELINE.md
│   │   └── RECEIPTS.md
│   ├── ROADMAP_TO_ACCEPTANCE.md
│   └── ROADMAP_V0.6.md
├── .env.example
├── CHANGELOG.md
├── docker-compose.yml
├── start.bat
├── start.ps1
└── README.md
```

---

## API 一览

| 方法 | 路径 | 用途 | 主要参数 |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | 服务健康检查 | 无 |
| `POST` | `/api/upload` | 上传 CSV/XLSX 并自动体检 | `multipart/form-data: file`；可选查询参数 `sheet_name` |
| `POST` | `/api/switch-sheet` | 切换 Excel Sheet 并重新体检 | JSON：`file_id`、`sheet_name` |
| `POST` | `/api/samples/{sample_name}` | 加载内置脏数据示例 | 路径参数 `sample_name` |
| `POST` | `/api/clean` | 执行清洗流水线 | `CleanRequest`：`file_id`、去重、缺失值、异常值与分组选项 |
| `GET` | `/api/download/{file_id}` | 下载清洗后 CSV | 路径参数 `file_id` |
| `GET` | `/api/analyze/{file_id}` | 默认字段推断、基础检验与图表数据；自动接入报告，并返回 `warnings` 说明跳过或无法计算的项目 | 路径参数 `file_id` |
| `POST` | `/api/analyze/custom` | 自定义分组、对照组与图表分析 | `CustomAnalyzeRequest` |
| `POST` | `/api/stats/regression` | 一元/二次/多元回归、VIF 与特征重要性 | `RegressionRequest` |
| `POST` | `/api/stats/difference` | 前提检查、ANOVA/Kruskal-Wallis、Welch ANOVA、Tukey/Dunn 事后比较 | `DifferenceRequest` |
| `POST` | `/api/stats/correlation` | Pearson/Spearman 相关分析 | `CorrelationRequest` |
| `POST` | `/api/stats/pca` | 标准化 PCA 与分组得分 | `PcaRequest` |
| `POST` | `/api/stats/ttest` | 独立/配对/单样本参数与非参数检验、CI 与效应量 | `TTestRequest` |
| `POST` | `/api/stats/contingency` | 列联表 χ²/Yates/Fisher、Cramér's V 与残差 | `ContingencyRequest` |
| `POST` | `/api/stats/twoway` | 双因素 ANOVA、交互作用与偏 η² | `TwoWayAnovaRequest` |
| `POST` | `/api/stats/distribution` | 分布、分位数、正态检验与 Q-Q 数据 | `DistributionRequest` |
| `POST` | `/api/stats/logistic` | 二分类 Logit、OR/CI、混淆矩阵与 ROC/AUC | `LogisticRequest` |
| `POST` | `/api/export/bundle` | 打包数据 CSV、报告、统计摘要与清洗审计 ZIP | `ExportBundleRequest` |
| `POST` | `/api/report` | 流式生成 Markdown 诊断报告 | `ReportRequest` |

启动后端后可访问 `http://localhost:8000/docs` 查看完整 OpenAPI 契约。

---

## 环境变量

| 变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | 逗号分隔的允许来源；设为 `*` 时允许全部来源 |
| `MAX_UPLOAD_MB` | `50` | 单个上传文件上限，超过时返回 `413` |
| `TMP_TTL_HOURS` | `24` | 临时文件保留时长，`0` 表示启动时清理已有文件 |
| `TMP_CLEAN_INTERVAL_MIN` | `60` | 后台清理间隔；`0` 表示只在启动时清理 |
| `TMP_DIR` | `backend/tmp` | 临时文件目录；相对路径以 `backend/` 为基准 |
| `LLM_API_KEY` | 空 | OpenAI 兼容接口密钥；为空时启用规则演示模式 |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI 兼容 API 地址 |
| `LLM_MODEL` | `deepseek-chat` | 报告模型名称 |

根目录 `.env.example` 供 Docker Compose 使用；`backend/.env.example` 供本地后端使用。

---

## 快速启动

### Docker Compose

```powershell
Copy-Item .env.example .env
# 可选：在 .env 中填写 LLM_API_KEY
docker compose up -d --build
```

启动后访问：

- 前端：<http://localhost:8080>
- Swagger API：<http://localhost:8000/docs>

### Windows 本地开发

```powershell
.\start.ps1
```

脚本会准备虚拟环境、安装依赖、启动前后端并打开浏览器。也可以手动启动：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

另开一个终端：

```powershell
cd frontend
npm ci
npm run dev
```

本地前端地址为 <http://localhost:5173>。

---

## 内置示例

| 示例 | 文件 | 场景 | 建议验证 |
| :--- | :--- | :--- | :--- |
| 传感器时序 | `sensor_logs_dirty.csv`（GBK） | 环境传感器日志，包含重复上报、断联空值和极端毛刺 | 编码识别、IQR 清洗、时序图与相关性图 |
| 分组对照实验 | `experiment_groups_dirty.csv`（UTF-8-SIG） | 三组实验数据，包含缺失值、重复行和组间梯度 | 组内清洗、ANOVA/η²、Tukey 字母标记与 AI 报告 |

---

## 开发与测试

后端：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

前端：

```powershell
cd frontend
npm ci
npm test
npm run build
npm run verify
```

`npm run verify` 依次执行 SFC 编译检查、Vitest、生产构建和构建产物检查。

如果在 Windows 下遇到 esbuild 的临时目录权限错误：

```powershell
$env:TEMP = "$PWD\.tmp"
$env:TMP = $env:TEMP
npm run build
```

---

## 数据安全与非破坏性说明

- `file_id` 必须为 32 位小写十六进制字符串；格式非法返回 `400`，合法但不存在返回 `404`。
- 上传采用分块读取，超过 `MAX_UPLOAD_MB` 时返回 `413`。
- 临时文件按 TTL 和同组关联关系清理，可通过 `TMP_DIR` 指向隔离目录。
- 清洗结果写入独立副本，上传原文件不会因清洗操作被覆盖。
- 默认 CORS 仅允许本地开发端口；生产部署应通过 `CORS_ORIGINS` 显式收紧来源。

---

## 开源协议

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。
