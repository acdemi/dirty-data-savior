<div align="center">

# 🛡️ Dirty Data Savior（脏数据一键救星）

[![CI](https://github.com/acdemi/dirty-data-savior/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/acdemi/dirty-data-savior/actions/workflows/ci.yml)

**面向科研实验与工程传感场景的自动化数据体检、非破坏性清洗、统计假设检验与 AI 流式诊断全栈平台**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pandas & SciPy](https://img.shields.io/badge/Pandas_%26_SciPy-Statistical_Engine-150458?logo=pandas&logoColor=white)](https://scipy.org/)
[![Vue 3](https://img.shields.io/badge/Vue.js-3.4_(Script_Setup)-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![ECharts](https://img.shields.io/badge/Apache_ECharts-5.5_(3x_HD_Export)-AA344D?logo=apacheecharts&logoColor=white)](https://echarts.apache.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose_Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

</div>

---

## 🎬 在线演示与界面预览

> 💡 **内置两份真实业务脏数据**（GBK 传感器时序日志 & UTF-8-BOM 分组对照实验表），无需准备本地文件即可一键走完**“体检 → 清洗 → 统计检验与绘图 → AI 诊断报告”**全流程闭环。

![Demo](./docs/demo.gif)

---

## 🎯 核心痛点与工程亮点

在日常科研实验记录、工业物联网（IIoT）传感器采集以及业务报表流转中，原始 CSV/Excel 数据往往充斥着**中文编码乱码、重复上报、传感器瞬时断联缺失、极端毛刺离群值**等问题。传统手工编写脚本或使用 Excel 处理不仅效率低下，而且极易破坏原文件。

**Dirty Data Savior** 采用模块化全栈架构，针对性解决以下四大工程痛点：

1. **🔤 零乱码自适应编码引擎（进出双向保障）**
   - **读取端**：结合 BOM 头嗅探、`chardet` 字节流采样与多编码回退队列（`UTF-8-SIG` → `GB18030/GBK` → `UTF-8`），彻底解决国内仪器/旧系统导出的 GBK CSV 乱码崩溃问题。
   - **导出端**：清洗后统一采用 `UTF-8-SIG`（带 BOM）编码生成 CSV，确保 Windows Excel 双击直接打开中文完美显示。

2. **🔄 非破坏性反复清洗流水线（Non-Destructive Pipeline）**
   - 严格实行**“原文件只读隔离 + 清洗副本独立落盘 (`{file_id}_cleaned.csv`)”**策略。
   - 支持**去重**、**多种缺失值插补**（均值/中位数/前向填充/剔除，非数值列自动以众数或 `Unknown` 兜底）以及 **IQR 四分位距法 / Z-Score ($3\sigma$) 异常值截断 (`Clip`) 或剔除 (`Drop`)**。用户可无限次调整策略组合，实时对比清洗前后指标变化与中文审计日志。

3. **📐 自动字段语义识别、假设检验与 3 倍超清科研绘图**
   - **智能字段分类**：自动剔除无统计意义的自增主键/ID 列，精准划分**数值列 (`Numeric`)**、**时间序列列 (`Datetime`，解析率 $>80\%$)** 与**分组维度列 (`Categorical`，唯一值 $2\sim 10$)**。
   - **自动化假设检验 (`scipy.stats`)**：当检测到分组列与数值列时，2 组自动执行 **Welch 独立样本 t 检验 (`ttest_ind`)**，3~10 组自动执行 **单因素方差分析 (`f_oneway`)**，自动高亮标注 $p < 0.05$ 的显著差异项。
   - **ECharts 动态图表匹配与 3x DPI 导出**：按数据特征动态生成 **Pearson 相关性热力图**、**五数分布箱线图**、**带 `dataZoom` 与 500 点等距降采样的时序趋势图**、**带标准差提示 (`Mean ± SD`) 的分组均值对比图**，支持一键导出 `pixelRatio: 3` 白底高清 PNG。

4. **🧠 “计算归 Python，解读归 LLM” 的零幻觉流式报告架构**
   - **防幻觉与省 Token 设计**：绝不向大模型发送原始明细行！后端先将清洗审计日志、描述统计量、$|r| > 0.5$ 的强相关特征对、以及 $p < 0.05$ 的假设检验结果浓缩为紧凑的 JSON 摘要，再注入强约束 System Prompt。
   - **双模流式输出**：兼容所有 OpenAI 格式接口（DeepSeek / OpenAI / OpenRouter）；**即使未配置 `LLM_API_KEY`，系统也会自动无缝切换至内置规则流式引擎**，前端通过 `ReadableStream` + `marked` 呈现丝滑的打字机渲染效果，支持一键复制与导出 `.md` 报告。

---

## 🏗️ 系统架构与数据流转图

```mermaid
flowchart TB
    subgraph Frontend["前端工作台 (Vue 3 + Vite + Tailwind CSS + ECharts + Marked)"]
        UI_Upload["拖拽上传 / 一键加载内置脏数据"]
        UI_Profile["数据体检看板\n(编码/行列数/缺失率分布/前10行预览)"]
        UI_Clean["智能清洗配置与对比面板\n(策略组合/前后指标Delta/审计日志/CSV下载)"]
        UI_Analyze["统计检验与可视化工作台\n(t-test & ANOVA显著性/4类ECharts/3x高清PNG导出)"]
        UI_Report["AI 诊断报告流式终端\n(Fetch ReadableStream打字机渲染/一键复制与导出.md)"]
    end

    subgraph Backend["后端服务引擎 (FastAPI + Pandas + SciPy + AsyncOpenAI)"]
        API_Upload["POST /api/upload\nPOST /api/samples/{name}"]
        API_Clean["POST /api/clean\nGET /api/download/{id}"]
        API_Analyze["GET /api/analyze/{id}"]
        API_Report["POST /api/report (StreamingResponse)"]

        Svc_Profiler["Profiler 体检引擎\n(Chardet编码识别 + NaN/Inf安全清洗)"]
        Svc_Cleaner["Cleaner 清洗流水线\n(去重 -> 缺失值插补 -> IQR/Z-Score异常值收敛)"]
        Svc_Analyzer["Analyzer 统计与图表引擎\n(ID列剔除/语义分类/SciPy假设检验/500点降采样)"]
        Svc_Reporter["Reporter 零幻觉报告引擎\n(紧凑JSON摘要提取 + LLM流式/无Key规则兜底)"]
    end

    subgraph Storage["本地隔离存储 (backend/tmp & sample_data)"]
        RawFile[("原始文件只读副本\n{file_id}.csv / .xlsx")]
        CleanedFile[("清洗后结果文件\n{file_id}_cleaned.csv (UTF-8-SIG)")]
    end

    UI_Upload --> API_Upload --> Svc_Profiler
    Svc_Profiler --> RawFile
    Svc_Profiler --> UI_Profile

    UI_Clean --> API_Clean --> Svc_Cleaner
    RawFile -.->|"只读加载 (不破坏原文件)"| Svc_Cleaner
    Svc_Cleaner --> CleanedFile
    Svc_Cleaner --> UI_Clean

    UI_Analyze --> API_Analyze --> Svc_Analyzer
    CleanedFile -.->|"优先读取清洗后数据"| Svc_Analyzer
    RawFile -.->|"未清洗时自动回退"| Svc_Analyzer
    Svc_Analyzer --> UI_Analyze

    UI_Report --> API_Report --> Svc_Reporter
    Svc_Reporter ==>|"text/plain 流式 Chunk (proxy_buffering off)"| UI_Report
```

---

## 📂 项目目录结构

```text
dirty-data-savior/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI 入口，配置 CORS 与路由挂载
│   │   ├── api/
│   │   │   └── routes.py          # RESTful 路由与 StreamingResponse 流式接口
│   │   ├── services/
│   │   │   ├── profiler.py        # 自动编码检测、样本暂存、内置脏数据加载与体检
│   │   │   ├── cleaner.py         # 非破坏性三步清洗引擎（去重/缺失插补/异常值处理）
│   │   │   ├── analyzer.py        # 字段语义分类、SciPy 假设检验与 4 类图表数据生成
│   │   │   └── reporter.py        # 防幻觉摘要提取、AsyncOpenAI 流式生成与无 Key 兜底
│   │   └── schemas/
│   │       └── data.py            # Pydantic v2 请求与响应数据契约
│   ├── sample_data/               # 内置两份真实业务脏数据（GBK & UTF-8-BOM）
│   │   ├── sensor_logs_dirty.csv
│   │   └── experiment_groups_dirty.csv
│   ├── .env.example               # 大模型 API 环境变量模板
│   ├── Dockerfile                 # 后端生产容器镜像构建文件
│   └── requirements.txt           # Python 依赖清单
├── frontend/
│   ├── src/
│   │   ├── App.vue                # 主工作台：导航栏、上传区、示例快捷加载与体检看板
│   │   ├── main.js                # Vue 3 应用挂载入口
│   │   ├── api/
│   │   │   └── client.js          # Axios 统一封装与错误拦截器
│   │   └── components/
│   │       ├── CleanPanel.vue     # 第二阶段：清洗策略配置、前后对比卡片与审计日志
│   │       ├── AnalysisPanel.vue  # 第三阶段：描述统计、显著性检验与 ECharts 高清绘图
│   │       └── ReportPanel.vue    # 第四阶段：流式 Markdown 打字机渲染与报告导出
│   ├── nginx.conf                 # Nginx 静态托管与 /api/ 无缓冲流式反向代理配置
│   ├── Dockerfile                 # 前端多阶段构建 (Node 20 Build -> Nginx Alpine)
│   ├── vite.config.js             # Vite 开发服务器与 /api 代理配置
│   └── package.json
├── docker-compose.yml             # 前后端一键容器化编排配置
├── start.bat / start.ps1          # Windows 本地开发环境一键启动脚本
└── README.md
```

---

## 🚀 快速启动指南

### 方式一：Docker Compose 一键容器化部署（推荐）

无需在宿主机安装 Python 或 Node.js 环境，一行命令即可启动完整服务：

```bash
# 1. （可选）配置大模型 API Key；若跳过此步，系统将自动以【规则演示模式】流式输出报告
cp .env.example .env
# 编辑 .env 填入 LLM_API_KEY=sk-xxx

# 2. 构建并后台启动前后端容器
docker compose up -d --build
```

启动完成后访问：
- **前端可视化工作台**：[http://localhost:8080](http://localhost:8080)
- **后端 Swagger API 文档**：[http://localhost:8000/docs](http://localhost:8000/docs)

---

### 方式二：本地开发环境启动

#### 1. 使用 Windows 一键脚本启动
在项目根目录下直接双击或终端运行：
```powershell
.\start.bat
# 或在 PowerShell 中运行：
.\start.ps1
```
脚本将自动创建 Python 虚拟环境、安装前后端依赖、启动双服务窗口并打开浏览器。

#### 2. 手动分步启动前后端

**启动后端（FastAPI，端口 `8000`）：**
```bash
cd backend
python -m venv .venv

# Windows 激活虚拟环境:
.venv\Scripts\activate
# macOS / Linux 激活虚拟环境:
# source .venv/bin/activate

pip install -r requirements.txt

# （可选）配置大模型环境变量
cp .env.example .env

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**启动前端（Vue 3 + Vite，端口 `5173`）：**
```bash
cd frontend
npm install
npm run dev
```
然后在浏览器访问 [http://localhost:5173](http://localhost:5173)。

---

## 🧪 内置示例数据一键体验指南

进入页面后，无需寻找本地测试文件，直接点击上传框下方的两个快捷体验按钮：

| 示例按钮 | 文件名与编码 | 模拟场景与埋入的脏数据特征 | 推荐体验亮点 |
| :--- | :--- | :--- | :--- |
| **加载示例 1：传感器时序脏数据** | `sensor_logs_dirty.csv`<br>(`GBK / GB18030` 编码) | 模拟温室/机房环境传感器连续采样日志（含 `timestamp`、`sensor_zone`、`temperature`、`humidity`、`light_lux`），埋入 5 行重复上报、随机断联空值，以及 `999.9℃` / `-40.0℃` 极端离群值。 | 验证 **GBK 编码自动识别无乱码** → **IQR 截断极端温度毛刺** → **时序趋势折线图 (`dataZoom`)** 与 **相关性热力图**。 |
| **加载示例 2：分组对照实验表** | `experiment_groups_dirty.csv`<br>(`UTF-8-SIG` 编码) | 模拟 `A_对照组` / `B_标准组` / `C_强化组` 三组生物对照实验（含 `group`、`yield_g`、`growth_rate`、`water_ml`），埋入重复记录、缺失值与离群干扰值，且三组真实均值具有显著梯度差异。 | 验证 **非数值列众数兜底填充** → **单因素方差分析 (One-way ANOVA) 检出 $p < 0.0001$ 显著差异** → **分组均值对比柱状图 (`Mean ± SD`)** → **AI 流式排查报告**。 |

---

## 📜 开源协议

本项目基于 [MIT License](https://opensource.org/licenses/MIT) 开源。
