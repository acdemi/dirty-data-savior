# Dirty Data Savior：推进到验收的执行计划与 Agent Prompts

> 版本：v1.0 · 制定日期：2026-12-03 · 基线提交：`fdcdc98`（feat: 新增深度统计分析引擎与四模式统计工作台）
>
> 本文件是**交给执行 Agent 的唯一任务说明书**。每个任务都附可直接复制的 Prompt。执行 Agent 只需要读本文件和对应源码，不需要其他上下文。

---

## 0. 背景与目标

### 0.1 项目现状（基线事实，已核实）

| 维度 | 现状 |
|---|---|
| 技术栈 | 后端 FastAPI + Pandas + SciPy + statsmodels + scikit-learn + AsyncOpenAI；前端 Vue 3.4 + Vite 5 + Tailwind 4 + ECharts 5 + marked |
| 代码规模 | 后端 `backend/app` 约 5,300 行（`stats_engine.py` 1475、`analyzer.py` 1044、`reporter.py` 768、`cleaner.py` 656、`profiler.py` 556）；前端 `frontend/src` 约 4,100 行 |
| 接口 | `GET /api/health`、`POST /api/upload`、`POST /api/switch-sheet`、`POST /api/samples/{name}`、`POST /api/clean`、`GET /api/download/{file_id}`、`GET /api/analyze/{file_id}`、`POST /api/analyze/custom`、`POST /api/stats/{regression,difference,correlation,pca}`、`POST /api/report`（流式） |
| 测试 | **零**：没有 `tests/` 目录，也没有 pytest/vitest 配置 |
| CI | 无 |
| 文档 | README 引用了不存在的 `docs/demo.gif`；目录树、架构图、接口列表都没更新到"深度统计"版本 |
| 存储 | `backend/tmp` 只写不删（现在已有 31 个残留文件），没有上传大小限制 |
| 安全 | CORS `allow_origins=["*"]`；`file_id` 只用 `Path(file_id).name` 做了基本净化，没有格式校验 |
| 已知代码异味 | `reporter.py` 里 `_fmt_pct`、`_fmt_num` 各**重复定义两次**（L254/L268、L261/L275） |
| 依赖 | `requirements.txt` 全部是 `>=`，没有锁定版本；`backend/.venv` 还没创建（`start.ps1` 会自动建） |
| 环境 | Windows + PowerShell；本机 Python 是 Anaconda 3.12.7；Node 已安装，`frontend/node_modules` 已存在 |

### 0.2 验收目标（Definition of Done，整体）

项目同时满足下面 **8 条硬性标准**，才算"验收通过"：

1. **G1 测试**：后端 `pytest` 全部通过，`backend/app` 行覆盖率 ≥ **80%**，其中 `services/stats_engine.py` ≥ **85%**。
2. **G2 统计正确性**：回归、差异、相关、PCA 四个模块的关键数值，和 SciPy / statsmodels / scikit-learn 的参考实现一致（相对误差 ≤ 1e-6，或按返回值的舍入位数比较）。
3. **G3 端到端**：两份内置示例数据都能通过 API 跑完"体检 → 清洗 → 默认分析 → 四类深度统计 → 报告（无 Key 兜底模式）"，全程没有 5xx。
4. **G4 前端**：`npm run build` 成功；前端单测（vitest）通过；所有 `.vue` 文件通过 `check-sfc` 校验。
5. **G5 工程加固**：tmp 文件按 TTL 自动清理；超过上传上限返回 413；非法 `file_id` 返回 400/404；CORS 来源可以通过环境变量配置。
6. **G6 CI**：GitHub Actions 对 push/PR 自动跑后端测试、前端构建与单测、Docker 镜像构建，并且全部变绿。
7. **G7 文档**：README 和代码完全一致（目录树、架构图、接口表、环境变量表），没有坏链接；新增 `CHANGELOG.md`。
8. **G8 验收报告**：独立验收 Agent 产出 `docs/ACCEPTANCE_REPORT.md`，逐条给出 G1–G7 的证据（命令 + 输出摘要），结论为 PASS。

### 0.3 非目标（本轮不做）

- 不新增业务功能（PDF 导出、策略模板、用户系统等留到下一轮，见 §7）。
- 不改 UI 视觉设计和交互流程（只修 Bug）。
- 不更换技术栈，不升级大版本（Vue/Vite/FastAPI/Pandas 主版本不动）。
- 不重构统计算法逻辑；**如果测试发现算法 Bug，要单独记录、最小化修复，并在提交信息里说明**。

---

## 1. 全局约定（所有执行 Agent 必须遵守）

> 把本节原文附在每个 Prompt 前面，或者要求 Agent 先读本节。

### 1.1 工作目录与环境

- 仓库根目录：`E:\knowledge_database\files\dirty-data-savior`（下文简称 `<ROOT>`）。
- 操作系统 Windows，Shell 是 PowerShell 7（`pwsh`）。命令要写成 PowerShell 语法。
- **Python 一律使用 `<ROOT>\backend\.venv`**。禁止 `pip install` 到全局或 Anaconda base 环境。
  - 创建：`python -m venv backend\.venv`
  - 调用：`backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt`
  - 运行测试：`cd backend; .\.venv\Scripts\python.exe -m pytest`
- 前端在 `<ROOT>\frontend` 下执行 `npm ci` / `npm run build` / `npm test`。
- 如果 `npm run build` 报 `esbuild ... Temp ... Access is denied`，这是沙箱临时目录权限问题，不是代码问题：先设置 `$env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP` 再重试，并在报告里注明。

### 1.2 Git 规范

- 每个任务在独立分支上完成：`feat/<task-id>-<slug>`，例如 `test/T2-stats-engine`。
- 提交信息用 Conventional Commits，中文描述即可：`test(stats): 增加差异分析与 scipy 参考值对照测试`。
- **禁止**：`git push --force`、改写 `main` 历史、提交 `.env`、提交 `backend/tmp/` 里的任何文件、提交 `node_modules`。
- 任务完成后**不要自行合并到 main**。在任务回执里写上分支名，由协调者合并。

### 1.3 代码规范

- 不改变现有 API 的路径、请求字段、响应字段名（只能**新增**可选字段）。前端依赖这些契约。
- 新增 Python 代码要有类型注解；新增配置项统一从 `app/core/config.py` 读取（T4 创建）。
- 注释和日志保持中文风格，和现有代码一致。
- 发现与当前任务无关的 Bug：**不要顺手修**。写进回执的"遗留问题"一节。

### 1.4 任务回执格式（每个任务完成后必须输出）

```markdown
## 回执：<任务 ID> <任务名>
- 分支：<branch>
- 提交：<sha 列表>
- 变更文件：<列表>
- 验收命令与结果：
  - `<命令>` → <通过/失败 + 关键输出摘要（如 "48 passed, coverage 83%"）>
- 发现的算法/业务 Bug（若有）：<描述 + 复现 + 是否已修>
- 遗留问题：<列表或"无">
```

回执同时追加到 `docs/plan/RECEIPTS.md`（没有就新建）。

---

## 2. 里程碑与依赖

```mermaid
flowchart LR
    T0["T0 环境与测试基线"] --> T1["T1 体检和清洗单测"]
    T0 --> T2["T2 统计引擎正确性测试"]
    T0 --> T5["T5 前端质量"]
    T1 --> T3["T3 API 集成测试和报告兜底"]
    T2 --> T3
    T3 --> T4["T4 工程加固"]
    T4 --> T6["T6 CI 流水线"]
    T5 --> T6
    T4 --> T7["T7 文档同步"]
    T6 --> T8["T8 独立验收"]
    T7 --> T8
```

| ID | 任务 | 依赖 | 可并行 | 预估 | 对应验收标准 |
|---|---|---|---|---|---|
| T0 | 环境与测试基线 | — | — | 0.5 天 | 前置 |
| T1 | 体检和清洗单测（profiler / cleaner） | T0 | 与 T2、T5 并行 | 1 天 | G1 |
| T2 | 统计引擎正确性测试（stats_engine / analyzer） | T0 | 与 T1、T5 并行 | 1.5 天 | G1 G2 |
| T3 | API 集成测试 + 报告兜底 + 小缺陷修复 | T1 T2 | — | 1 天 | G1 G3 |
| T4 | 工程加固（配置、TTL、上传限制、file_id 校验、依赖锁定） | T3 | 与 T5 并行 | 1 天 | G5 |
| T5 | 前端质量（build、vitest、SFC 校验） | T0 | 与 T1–T4 并行 | 1 天 | G4 |
| T6 | CI 流水线 | T4 T5 | — | 0.5 天 | G6 |
| T7 | 文档同步 | T4 | 与 T6 并行 | 0.5 天 | G7 |
| T8 | 独立验收 | T6 T7 | — | 0.5 天 | G8 |

**关键路径**：T0 → T2 → T3 → T4 → T6 → T8，约 5 个工作日。

---

## 3. 协调者（Orchestrator）Prompt

> 交给负责调度的主 Agent。它不写业务代码，只负责派发、合并、跟踪。

```text
你是 Dirty Data Savior 项目的交付协调者。仓库：E:\knowledge_database\files\dirty-data-savior。
唯一任务说明书：docs/ROADMAP_TO_ACCEPTANCE.md（下称"计划"）。请先完整阅读计划。

你的职责：
1. 按计划 §2 的依赖图派发任务 T0–T8 给执行 Agent。每次派发时，把计划 §1「全局约定」和对应任务的
   「Prompt」原文一起发过去。互相没有依赖的任务（T1/T2/T5，T4/T5，T6/T7）要并行派发。
2. 收到回执后，按该任务的「验收标准」逐条复核：亲自运行回执里的验收命令，不要只信回执文字。
   - 通过：用 `git merge --no-ff <branch>` 合并进 main，并在计划 §6 的进度表里把状态改成 ✅，填上提交 SHA。
   - 不通过：把失败的命令和输出原样退回给原 Agent 修复，最多两轮；还不通过就标 ❌ 并向用户报告。
3. 合并冲突以 main 为准，由你解决；涉及业务逻辑的冲突要退回给相关 Agent。
4. 执行 Agent 报告的"算法/业务 Bug"，汇总到 docs/plan/RECEIPTS.md 的"缺陷汇总"一节。
5. T8 通过后，向用户提交最终总结：各任务状态、覆盖率、发现并修复的缺陷、遗留问题、下一轮建议。

约束：不要 force push；不要推送到远程，除非用户明确要求；不要跳过验收复核。
```

---

## 4. 任务详情与 Prompts

### T0 环境与测试基线

**目标**：建立可重复的开发与测试环境，让后续任务"开箱即测"。

**产出**
- `backend/.venv`（不提交）
- `backend/requirements-dev.txt`：`pytest`、`pytest-cov`、`httpx`、`pytest-asyncio`（版本用 `>=` 下限，并写上兼容的主版本上限）
- `backend/pytest.ini` 或 `backend/pyproject.toml` 中的 `[tool.pytest.ini_options]`：`testpaths = ["tests"]`，默认带上 `--cov=app --cov-report=term-missing`
- `backend/tests/conftest.py`，至少提供这些 fixture：
  - `isolated_tmp`（autouse）：把**所有模块里引用的 `TMP_DIR`** 都 monkeypatch 到 `tmp_path`。这些模块至少包括 `app.services.profiler`、`app.services.cleaner`，执行时要 `grep -rn "TMP_DIR" app` 找全，因为 `cleaner` 是 `from profiler import TMP_DIR` 引入的模块级常量，只 patch profiler 不够。
  - `client`：`fastapi.testclient.TestClient(app.main.app)`
  - `sample_sensor_bytes` / `sample_experiment_bytes`：读取 `backend/sample_data/` 下的两个 CSV
  - `make_csv(df, encoding)`：把 DataFrame 写成指定编码的字节串，方便构造用例
- `backend/tests/test_smoke.py`：`/api/health` 返回 200，并能导入 `app.main`
- `.gitignore` 增加例外：`!backend/tests/fixtures/*.csv`，否则 `*.csv` 规则会忽略测试数据
- `docs/plan/BASELINE.md`：记录 Python/Node 版本、`pip freeze` 摘要、首次 `npm run build` 的结果

**验收标准**
- `cd backend; .\.venv\Scripts\python.exe -m pytest` 退出码为 0，至少 2 个用例通过，并能输出覆盖率报告。
- 测试过程中 `backend/tmp/` 的文件数**不变**（证明隔离生效）。
- `cd frontend; npm run build` 成功（如遇 Temp 权限问题按 §1.1 处理）。

**Prompt**

```text
【任务 T0：环境与测试基线】仓库 E:\knowledge_database\files\dirty-data-savior。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 全局约定和 §4 T0 小节，严格按「产出」和「验收标准」执行。

步骤：
1. 新建分支 test/T0-baseline。
2. 在 backend 下创建 .venv，安装 requirements.txt 和新建的 requirements-dev.txt。不得使用全局 pip。
3. 配置 pytest 和覆盖率；编写 tests/conftest.py。重点：用 `Select-String -Path app -Pattern TMP_DIR -Recurse`
   找出所有引用 TMP_DIR 的模块，在 autouse fixture 里逐一 monkeypatch 到 tmp_path，并确保目录存在。
4. 编写 tests/test_smoke.py。
5. 修改 .gitignore，让 backend/tests/fixtures/*.csv 可以提交。
6. 运行前端构建，记录结果。
7. 测试前后各统计一次 backend/tmp 文件数，证明测试没有写入真实 tmp。
8. 编写 docs/plan/BASELINE.md，提交，并按 §1.4 输出回执。

不要修改 app/ 下任何业务代码。
```

---

### T1 体检和清洗单测（profiler / cleaner）

**目标**：覆盖编码识别、文件解析、字段角色推断、清洗流水线各分支。

**测试清单（至少）**

`tests/test_profiler.py`
- `detect_csv_encoding`：UTF-8、UTF-8-SIG（BOM）、GBK/GB18030 中文字节都能正确识别；空字节串不崩溃。
- `read_dataframe` / `read_dataframe_with_meta`：CSV 和 XLSX 都能读；多 Sheet 时能选指定 Sheet；有合并单元格的 xlsx 能展开（用 openpyxl 在测试里现场生成 fixture）。
- `infer_column_role`：数值、日期时间（解析率 > 80%）、分类（唯一值 2–10）、ID 列各取典型样本，断言角色。
- `sanitize_preview_records`：NaN/Inf/Timestamp 能被序列化成 JSON 安全值。
- `load_and_profile_sample`：两个内置示例都能成功体检；示例名非法时返回 HTTPException 404/400。
- 不支持的扩展名（如 `.txt`）被拒绝。

`tests/test_cleaner.py`
- `_preprocess_dirty_cells`：`MISSING_PLACEHOLDERS` 里的占位符（`nd`、`N/A`、`未检出`、`--` 等，大小写混合）转成 NaN；`"1,200.5 g"`、`"46.3cm"`、`"-12.4%"` 提取出数值。
- `_handle_duplicates`：开启/关闭两种情况。
- `_handle_missing_values`：mean / median / ffill / drop 各一个用例；非数值列走众数或 `Unknown` 兜底。
- `_calculate_bounds`：IQR 与 Z-Score 的上下界和手算值一致；数据点 < 4 或方差为 0 时的退化行为。
- `_handle_outliers`：clip 与 drop 两种模式；"按组内独立清洗"和"忽略列"参数生效（字段名以 `CleanRequest` 实际定义为准）。
- `run_cleaning_pipeline`：清洗后生成 `{file_id}_cleaned.csv`，编码是 UTF-8-SIG（检查 BOM 头 `EF BB BF`）；**原始文件和 `_parsed.csv` 的字节哈希在清洗前后不变**（非破坏性承诺）；连续两次不同策略清洗，结果互不干扰。
- 审计日志（logs）非空，并且包含中文描述。

**验收标准**
- `pytest tests/test_profiler.py tests/test_cleaner.py` 全部通过。
- `profiler.py` 与 `cleaner.py` 各自行覆盖率 ≥ 80%。

**Prompt**

```text
【任务 T1：体检和清洗单测】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T0 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T1 小节。

1. 从 main 新建分支 test/T1-profiler-cleaner。
2. 先通读 backend/app/services/profiler.py、cleaner.py、schemas/data.py，弄清 CleanRequest 的真实字段名，
   以计划「测试清单」为最低要求编写 tests/test_profiler.py 和 tests/test_cleaner.py。
3. 测试数据优先在测试内用 pandas/openpyxl 现场构造；需要固定文件时放 tests/fixtures/。
4. 断言要具体（具体数值、具体编码名、具体行数），不要只断言"不报错"。
5. 如果测试暴露出业务 Bug：先写一个会失败的测试，标上 @pytest.mark.xfail(reason="BUG-xxx: 描述", strict=True)，
   记入回执；不要修改业务代码（修复统一放到 T3）。
6. 运行 `.\.venv\Scripts\python.exe -m pytest tests/test_profiler.py tests/test_cleaner.py --cov=app.services.profiler --cov=app.services.cleaner --cov-report=term-missing`，
   达到覆盖率要求后提交，并按 §1.4 输出回执。
```

---

### T2 统计引擎正确性测试（stats_engine / analyzer）

**目标**：证明"计算归 Python"这部分的数值正确，这是本项目的核心卖点。

**测试方法**：用固定随机种子构造合成数据（`numpy.random.default_rng(42)`），写成 CSV 放进隔离的 tmp 目录，生成一个 file_id；然后调用 `run_regression / run_difference / run_correlation / run_pca`，把结果和**测试内独立计算的参考值**比对。参考值由 scipy / statsmodels / sklearn 直接算出，不能复用 `stats_engine` 的内部函数。

**测试清单（至少）**

`tests/test_stats_regression.py`
- 一元线性：斜率、截距、R² 和 `scipy.stats.linregress` 一致。
- 二次拟合：系数和 `numpy.polyfit(deg=2)` 一致；一元/二次对比结论合理（构造真实二次关系的数据时，应推荐二次模型）。
- 多元 OLS：系数、标准误、p 值、R²、adj R² 和 `statsmodels.OLS` 一致；VIF 和 `variance_inflation_factor` 一致；构造共线特征时 VIF > `VIF_THRESHOLD`，并且有对应的警示标志。
- 随机森林特征重要性：返回所有特征，重要性之和约等于 1，真实强相关特征排第一。
- 退化场景：Y 是常数、只有 1 行有效数据、X 和 Y 是同一列、列名不存在 → 返回 `error_detail` 或 4xx，**不能出现未捕获异常**。

`tests/test_stats_difference.py`
- Shapiro-Wilk、Levene、单因素 ANOVA（F、p）、Kruskal-Wallis（H、p）和 `scipy.stats` 一致。
- eta²（η²）= SS_between / SS_total，与手算值一致。
- `test_mode`：`auto` 下正态且方差齐时走参数检验，构造明显偏态数据时走非参数检验；`parametric` / `nonparametric` 强制生效。
- 指定 `control_group` 时，两两比较的 p 值经过 FDR（Benjamini-Hochberg）校正，和 `statsmodels.stats.multitest.multipletests(method="fdr_bh")` 一致。
- Tukey HSD：成对的 meandiff 和 p-adj 与 `statsmodels.stats.multicomp.pairwise_tukeyhsd` 一致。
- 紧凑字母标记（CLD）：构造 A≈B、B≈C、A≠C 的三组数据时，字母应为 A:"a"、B:"ab"、C:"b"（或语义等价的标注）；单独测 `_compact_letter_display`、`_absorb_columns`、`_column_to_letters`（含 26 以上的列号）。
- `selected_groups` 保持传入顺序；只有 1 组时给出友好错误。
- `MAX_SHAPIRO_SAMPLE` 截断逻辑：样本 > 5000 时不崩溃。

`tests/test_stats_correlation_pca.py`
- pearson / spearman 矩阵和精确 p 值与 `scipy.stats.pearsonr / spearmanr` 一致；前 10 强相关对按 |r| 降序排列，且不包含自相关。
- PCA：解释方差比与 `sklearn.decomposition.PCA`（先标准化，以实现为准）一致；载荷**允许整体符号翻转**（比较绝对值或按符号对齐后比较）；分组得分的组数正确。
- 含 NaN 的列、常数列的处理符合预期，不会产生 NaN/Inf 进入 JSON。

`tests/test_sanitize_and_analyzer.py`
- `sanitize_json`：嵌套 dict/list 里的 `np.nan`、`np.inf`、`np.float64`、`np.int64`、`pd.Timestamp` 都转成 JSON 安全值。
- `analyzer.classify_columns`：自增 ID 列被剔除；数值、时间、分组划分正确。
- `analyzer.run_group_significance_tests`：2 组走 Welch t 检验（`ttest_ind(equal_var=False)`），3–10 组走 `f_oneway`，结果一致。
- `analyzer.build_charts_data`：时序数据超过 500 点时降采样到 500 点。
- `run_analysis_pipeline` 跑示例 2（分组实验）时，ANOVA p < 0.0001（README 承诺）。

**验收标准**
- 以上测试全部通过。
- `stats_engine.py` 行覆盖率 ≥ 85%，`analyzer.py` ≥ 80%。
- 数值比对统一用 `pytest.approx(ref, rel=1e-6)`；如果实现做了舍入（如 `_safe_float(digits=4)`），按相同位数舍入后再比较，并在测试注释里说明。

**Prompt**

```text
【任务 T2：统计引擎正确性测试】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T0 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T2 小节。

1. 从 main 新建分支 test/T2-stats-engine。
2. 通读 backend/app/services/stats_engine.py、analyzer.py、schemas/stats.py，弄清四个 run_* 函数的输入（Request 模型）
   和返回 dict 的结构。在 conftest.py 里新增 fixture `register_df(df) -> file_id`：
   把 DataFrame 按 UTF-8-SIG 写到隔离后的 TMP_DIR/{file_id}.csv。
3. 按「测试清单」编写 4 个测试文件。参考值必须在测试内用 scipy/statsmodels/sklearn/numpy 独立计算，
   禁止调用 stats_engine 的私有函数来生成"期望值"（CLD 相关辅助函数的单元测试除外）。
4. 所有随机数据使用固定种子。
5. 如果数值和参考实现不一致：先确认是不是自由度、ddof、标准化方式、舍入这些口径差异。确实是 Bug 的，
   写 xfail(strict=True) 测试并在回执中详细说明（期望值、实际值、怀疑原因、所在行号），不要修改业务代码。
6. 运行 `.\.venv\Scripts\python.exe -m pytest tests/test_stats_*.py tests/test_sanitize_and_analyzer.py --cov=app.services.stats_engine --cov=app.services.analyzer --cov-report=term-missing`，
   达到覆盖率要求后提交，并按 §1.4 输出回执。
```

---

### T3 API 集成测试 + 报告兜底 + 缺陷修复

**目标**：从 HTTP 层验证完整业务闭环；修复 T1/T2 暴露的缺陷和已知代码异味。

**工作内容**
1. `tests/test_api_e2e.py`：对两份内置示例，用 `TestClient` 依次调用
   `POST /api/samples/{name}` → `POST /api/clean` → `GET /api/download/{id}` → `GET /api/analyze/{id}` → `POST /api/analyze/custom` → 四个 `POST /api/stats/*` → `POST /api/report`。
   断言每一步状态码为 200、响应能通过对应的 Pydantic 响应模型校验、关键字段存在。
2. `tests/test_api_upload.py`：上传 GBK CSV（中文列名不乱码）、UTF-8-SIG CSV、多 Sheet XLSX + `switch-sheet`、空文件、非法扩展名、损坏的 xlsx。
3. `tests/test_reporter.py`：
   - 无 `LLM_API_KEY` 时（用 monkeypatch 清掉环境变量，并确保不会读到 `backend/.env`），流式输出兜底 Markdown，内容包含"演示模式"标记，且完整拼接后是合法 Markdown（至少包含一级/二级标题）。
   - `build_compact_summary`：**不包含原始明细行**（零幻觉承诺）；强相关对只收 |r| > 0.5；显著性结果只收 p < 0.05。
   - 有 Key 时 mock `AsyncOpenAI`，验证 System Prompt 被注入、流式分块被转发；LLM 抛异常时自动降级为兜底输出。
   - **测试中禁止真实调用任何外部 LLM 接口。**
4. 修复：
   - 删除 `reporter.py` 中重复定义的 `_fmt_pct` / `_fmt_num`（保留语义正确的那一份，先确认两份实现是否一致；不一致时以被调用处的期望行为为准，并补测试）。
   - 修复 T1/T2 回执中登记的 xfail 缺陷：每个修复单独提交，修复后把 xfail 去掉变成正常通过的测试。
   - 如果某个缺陷修复会改变 API 响应结构或统计口径，**暂停并上报协调者**，不要擅自修改。

**验收标准**
- 全量 `pytest` 通过，**没有 xfail 残留**（或剩余的 xfail 都经过协调者书面同意）。
- `backend/app` 整体覆盖率 ≥ 80%。
- `Select-String -Path backend/app/services/reporter.py -Pattern '^def _fmt_(pct|num)'` 各只命中 1 次。

**Prompt**

```text
【任务 T3：API 集成测试 + 报告兜底 + 缺陷修复】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T1、T2 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1、§4 T3 小节，以及 docs/plan/RECEIPTS.md 中 T1/T2 登记的缺陷。

1. 从 main 新建分支 fix/T3-api-e2e。
2. 编写 test_api_e2e.py、test_api_upload.py、test_reporter.py，覆盖「工作内容」第 1–3 项。
   reporter 测试必须隔离环境变量和 .env 文件，并 mock AsyncOpenAI，不得访问网络。
3. 处理 reporter.py 中 _fmt_pct/_fmt_num 的重复定义。
4. 逐个修复登记的 xfail 缺陷，每个缺陷一个提交（fix(<module>): BUG-xxx ...）。改变 API 契约或统计口径的修复要先上报，不要直接改。
5. 运行全量 `.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing`，满足验收标准后提交，并按 §1.4 输出回执。
```

---

### T4 工程加固

**目标**：满足 G5，让服务可以安全地部署和演示。

**工作内容**
1. 新建 `backend/app/core/config.py`（基于 `pydantic-settings` 或 `os.getenv` + dataclass，二选一，倾向不新增依赖），集中管理：
   | 变量 | 默认值 | 说明 |
   |---|---|---|
   | `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | 逗号分隔；值为 `*` 时允许全部 |
   | `MAX_UPLOAD_MB` | `50` | 超过时返回 413 |
   | `TMP_TTL_HOURS` | `24` | 超过 TTL 的 tmp 文件被清理 |
   | `TMP_CLEAN_INTERVAL_MIN` | `60` | 后台清理间隔 |
   | `TMP_DIR` | `backend/tmp` | 可覆盖（方便测试和 Docker） |
   | `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | 现有行为 | 从 reporter 迁移过来，行为不变 |
   - `profiler`、`cleaner` 等模块改为从 config 读取 `TMP_DIR`。同步更新 T0 的 conftest：改成通过环境变量或 settings 覆盖 TMP_DIR，替换原来的多点 monkeypatch。
2. tmp 清理：`app/services/storage.py` 提供 `purge_expired(now=None) -> int`，按文件 mtime 删除过期文件，同一 `file_id` 的相关文件（`.csv/.xlsx/.meta/_parsed.csv/_cleaned.csv`）一起删。FastAPI `lifespan` 启动时执行一次，之后按间隔在后台执行。
3. 上传限制：分块读取上传流，累计超过 `MAX_UPLOAD_MB` 立即返回 413（不要先整块读进内存再判断）。
4. `file_id` 校验：所有接收 `file_id` 的入口统一校验 `^[0-9a-f]{32}$`，不合法返回 400；保留现有 404 语义（合法但不存在时）。
5. CORS 改为读取 `CORS_ORIGINS`。
6. 依赖锁定：给 `requirements.txt` 加上主版本上限（如 `pandas>=2.2,<3`），并生成 `requirements.lock.txt`（`pip freeze` 结果，CI 和 Docker 使用）。
7. 更新 `.env.example`、`backend/.env.example`、`docker-compose.yml`，补齐新变量。
8. 补测试：`tests/test_config.py`、`tests/test_storage.py`（用 `os.utime` 构造过期文件）、413 测试、非法 `file_id`（`../etc/passwd`、`abc`、带空格、大写十六进制）测试、CORS 预检请求测试。

**验收标准**
- 全量 `pytest` 通过，整体覆盖率仍 ≥ 80%。
- 上传 `MAX_UPLOAD_MB + 1` MB 的文件返回 413；`GET /api/analyze/..%2F..%2Fx` 和 `GET /api/analyze/abc` 返回 400。
- 设置 `TMP_TTL_HOURS=0` 启动服务后，tmp 中旧文件被清理（测试里验证）。
- 前端在 `http://localhost:5173` 下功能正常（CORS 默认值覆盖开发端口）。
- `docker compose build` 成功（如果本机没有 Docker，在回执中注明，由 T6 的 CI 补验）。

**Prompt**

```text
【任务 T4：工程加固】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T3 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T4 小节。

1. 从 main 新建分支 feat/T4-hardening。
2. 按「工作内容」1–7 实施。原则：不改变现有 API 的成功响应契约；只新增 400/413 等错误分支。
   优先不新增运行时依赖；确实需要 pydantic-settings 时，加进 requirements 并在回执中说明理由。
3. 重构 TMP_DIR 来源后，同步简化 tests/conftest.py 的隔离方式，确保现有测试全部继续通过。
4. 按第 8 项补测试。
5. 运行全量 pytest（带覆盖率），尝试 `docker compose build`，提交，并按 §1.4 输出回执。
```

---

### T5 前端质量

**目标**：满足 G4，给前端纯逻辑加上单测保护，把 SFC 校验纳入脚本。

**工作内容**
1. 确认 `npm ci && npm run build` 成功；修复构建警告中的真实问题（例如未使用的导入）。
2. 引入 `vitest`（devDependency，版本兼容 Vite 5）。在 `package.json` 增加：
   - `"test": "vitest run"`
   - `"check:sfc": "node scripts/check-sfc.mjs src/App.vue src/components/**/*.vue"`（Windows 下 glob 不展开，必要时改写脚本，让它自己递归扫描 `src/`）
   - `"verify": "npm run check:sfc && npm run test && npm run build"`
3. 单测（`frontend/src/**/__tests__/*.spec.js`）：
   - `components/stats/shared/statsFormat.js`：p 值格式化（< 0.001、边界 0.05）、小数位、null/undefined/NaN 兜底、显著性星号。
   - `components/stats/shared/buildStatsSummary.js`：传入四类统计结果样例（从 T2/T3 的真实 API 响应里截取，保存为 `__fixtures__/*.json`），断言生成的 `stats_summary` 结构和后端 `ReportRequest` 期望的字段一致。
   - `api/client.js`：mock axios，验证错误拦截器把后端 `detail` 转成可读消息。
4. （可选，时间允许再做）用 `@vue/test-utils` 给 `StatsTable.vue` 写一个挂载渲染测试。

**验收标准**
- `cd frontend; npm run verify` 退出码为 0。
- `statsFormat.js` 和 `buildStatsSummary.js` 的 vitest 覆盖率 ≥ 80%（`vitest run --coverage`，需要 `@vitest/coverage-v8`）。

**Prompt**

```text
【任务 T5：前端质量】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T0 已合并到 main，可以和后端任务并行。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T5 小节。

1. 从 main 新建分支 test/T5-frontend。
2. 在 frontend 下执行 npm ci 和 npm run build。如遇 esbuild Temp 权限错误，按 §1.1 设置 TEMP/TMP 后重试。
3. 引入 vitest 和 @vitest/coverage-v8（兼容 Vite 5 的版本），配置 package.json 脚本 test / check:sfc / verify。
   check-sfc 脚本要能在 Windows 上递归扫描 src 下全部 .vue 文件。
4. 为 statsFormat.js、buildStatsSummary.js、api/client.js 编写单测。buildStatsSummary 的输入样例：
   本地启动后端（backend\.venv），用两份示例数据实际请求 /api/stats/* 得到响应，保存为 fixtures。
5. 只修复构建或测试暴露的真实问题；不改 UI 视觉和交互。
6. 运行 npm run verify 和覆盖率，提交，并按 §1.4 输出回执。
```

---

### T6 CI 流水线

**目标**：满足 G6。

**工作内容**：新建 `.github/workflows/ci.yml`，触发条件为 `push` 和 `pull_request`，包含 3 个 job：
1. `backend`：ubuntu-latest + Python 3.11 与 3.12 矩阵；`pip install -r requirements.lock.txt -r requirements-dev.txt`；运行 `pytest --cov=app --cov-fail-under=80`；上传 `coverage.xml` 作为 artifact。
2. `frontend`：Node 20；`npm ci`；`npm run verify`。
3. `docker`：依赖前两个 job；运行 `docker compose build`（不推送镜像）。
- 开启 pip / npm 缓存。
- README 顶部加上 CI 状态徽章（仓库 `acdemi/dirty-data-savior`）。

**验收标准**
- 用 `act` 在本地跑通，或者推到一个**非 main** 的远程分支看 Actions 是否全绿。**推送前必须征得用户同意**；没有获得许可时，至少要用 `actionlint` 或 YAML 语法检查确认 workflow 有效，并在回执中注明"待远程验证"。
- `--cov-fail-under=80` 已生效。

**Prompt**

```text
【任务 T6：CI 流水线】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T4、T5 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T6 小节。

1. 从 main 新建分支 ci/T6-github-actions。
2. 编写 .github/workflows/ci.yml（backend 矩阵 / frontend / docker 三个 job，带缓存），在 README 顶部加徽章。
3. 用 actionlint（或同类工具）校验 workflow；如果本机有 act，就本地运行。
4. 不得自行推送到远程。需要远程验证时，在回执中写明"待用户授权推送"，由协调者向用户申请。
5. 提交，并按 §1.4 输出回执。
```

---

### T7 文档同步

**目标**：满足 G7。

**工作内容**
1. README：
   - 目录树按真实结构重写：包括 `services/stats_engine.py`、`schemas/stats.py`、`core/config.py`、`services/storage.py`、`components/stats/*`、`tests/`。
   - 架构图（mermaid）补上 `/api/stats/*`、`/api/switch-sheet`、`/api/analyze/custom`，以及 StatsEngine 节点。
   - 新增"API 一览"表：方法、路径、用途、主要参数。
   - 新增"环境变量"表（对齐 T4 的 config）。
   - 新增"开发与测试"一节：如何跑 pytest、vitest、`npm run verify`。
   - 处理 `docs/demo.gif`：如果能录屏就录（≤ 5 MB）；不能的话，改为本地启动后用浏览器截 3–4 张关键页面截图放到 `docs/images/`，并替换引用。**最终不能有坏链接。**
   - 核心亮点一节补上"深度统计"（回归 / 差异 / 相关 / PCA）的描述，并和实际能力一致（例如 FDR、Tukey CLD、VIF），不能夸大。
2. 新建 `CHANGELOG.md`（Keep a Changelog 格式）：`0.4.0`（深度统计，基线）和 `0.5.0`（本轮：测试、加固、CI、文档）。同步把 `frontend/package.json` 的 version 改为 `0.5.0`。
3. 链接检查：用脚本扫描 README 中所有相对路径链接和图片，逐一确认文件存在。

**验收标准**
- README 中每个相对路径都存在（附检查脚本的输出）。
- README 列出的接口和 `routes.py` 中的 `@router` 一一对应（附对照表）。
- README 列出的环境变量和 `config.py` 一一对应。

**Prompt**

```text
【任务 T7：文档同步】仓库 E:\knowledge_database\files\dirty-data-savior，前置 T4 已合并到 main。
先阅读 docs/ROADMAP_TO_ACCEPTANCE.md 的 §1 和 §4 T7 小节。

1. 从 main 新建分支 docs/T7-readme-sync。
2. 以代码为准更新 README（目录树、架构图、API 一览、环境变量、开发与测试、亮点描述），不能夸大能力。
3. 处理 demo.gif：能录就录；否则启动前后端，用两份示例数据走完流程，截取关键页面截图放到 docs/images/ 并替换引用。
4. 新建 CHANGELOG.md，前端版本号改为 0.5.0。
5. 写一个简单的 PowerShell 或 Python 片段，检查 README 中的相对链接和图片都存在，并把输出附进回执。
6. 附上「README 接口表 ↔ routes.py」和「README 环境变量表 ↔ config.py」的对照结果，提交，并按 §1.4 输出回执。
```

---

### T8 独立验收

**目标**：满足 G8。由**没有参与 T0–T7 开发**的新 Agent 执行，保持独立性。

**验收清单（逐条执行，记录命令和输出摘要）**

| # | 检查项 | 命令 / 方法 | 通过条件 |
|---|---|---|---|
| A1 | 干净环境安装 | 删掉 `backend/.venv` 和 `frontend/node_modules` 后重新安装（用 lock 文件） | 无报错 |
| A2 | 后端测试 + 覆盖率 | `pytest --cov=app --cov-report=term` | 全部通过；总覆盖率 ≥ 80%；`stats_engine` ≥ 85% |
| A3 | 无 xfail、无 skip 滥用 | `pytest -rxs` | xfail = 0；skip 都有合理原因 |
| A4 | 统计正确性抽查 | 独立写一段脚本，对示例 2 用 scipy 计算 ANOVA 和 Tukey，和 `/api/stats/difference` 的返回比对 | 一致 |
| A5 | 端到端（API） | 启动 uvicorn，用 PowerShell `Invoke-RestMethod` 对两份示例走完全流程（含 `/api/report` 流式） | 全程 200，报告包含"演示模式"标记 |
| A6 | 端到端（UI） | 启动前后端，用浏览器走完 4 个 Tab，导出 CSV、PNG、MD 各一次 | 无控制台报错，导出文件可以打开，中文不乱码 |
| A7 | 前端质量 | `npm run verify` | 退出码为 0 |
| A8 | 加固 | 51 MB 文件上传 → 413；`/api/analyze/abc` → 400；`CORS_ORIGINS=http://a.com` 时来自 5173 的预检被拒；`TMP_TTL_HOURS=0` 时旧文件被清理 | 全部符合 |
| A9 | 非破坏性 | 清洗前后对原始文件、`_parsed.csv` 计算 SHA256 | 一致 |
| A10 | 安全 | `git log -p` 里搜索 `sk-`、`LLM_API_KEY=` 后面跟非空值；确认 `backend/tmp`、`.env` 没有被跟踪 | 无泄露 |
| A11 | CI | 查看 workflow 最近一次运行（或 T6 回执中的本地验证证据） | 全绿，或明确标注"待远程验证" |
| A12 | 文档 | README 链接检查；接口表、环境变量表和代码对照 | 一致，无坏链接 |
| A13 | Docker | `docker compose up -d --build`，访问 8080 和 8000/docs | 可以访问（本机没有 Docker 时标注 N/A 并引用 CI 结果） |

**产出**：`docs/ACCEPTANCE_REPORT.md`，包含：总体结论（PASS / CONDITIONAL PASS / FAIL）、A1–A13 每项的状态和证据、发现的问题（按严重度 P0/P1/P2 排列）、下一轮建议。

**判定规则**：A1–A10 和 A12 必须全部通过才能判 PASS；A11、A13 因环境原因没法验证时可以判 CONDITIONAL PASS，并写明补验方法。

**Prompt**

```text
【任务 T8：独立验收】仓库 E:\knowledge_database\files\dirty-data-savior，T0–T7 已全部合并到 main。
你是独立验收工程师，没有参与过开发。请以怀疑的态度验证，不要信任任何回执里的结论。

1. 阅读 docs/ROADMAP_TO_ACCEPTANCE.md 全文，重点是 §0.2 的验收目标和 §4 T8 的验收清单。
2. 从 main 新建分支 qa/T8-acceptance，逐项执行 A1–A13。每一项都要实际运行命令，并记录命令和关键输出摘要。
   A4 的比对脚本要你自己独立编写，不能复用 tests/ 目录里的代码。
   A6 需要浏览器操作时，交给浏览器能力完成，并保存截图到 docs/images/acceptance/。
3. 验收过程中不修改任何业务代码和测试代码。发现问题时只记录（严重度 + 复现步骤 + 定位线索）。
4. 生成 docs/ACCEPTANCE_REPORT.md，按 §4 T8 的「产出」和「判定规则」给出结论，提交，并按 §1.4 输出回执。
```

---

## 5. 风险与应对

| 风险 | 可能性 | 影响 | 应对 |
|---|---|---|---|
| 测试暴露统计口径与教科书/参考库不一致（ddof、标准化方式、舍入） | 中 | 中 | T2 先区分"口径差异"和"Bug"；口径差异写进测试注释和 README，Bug 走 T3 修复；改变口径前先上报 |
| `TMP_DIR` 是模块级常量，测试隔离不彻底，污染真实 tmp | 中 | 低 | T0 验收要求比较测试前后的文件数；T4 改为集中配置 |
| Windows 沙箱下 esbuild Temp 权限问题 | 高 | 低 | §1.1 给出 TEMP/TMP 重定向方案 |
| 并行分支（T1/T2/T5）同时修改 `conftest.py` 产生冲突 | 中 | 低 | T1/T2 只**追加** fixture；冲突由协调者合并 |
| Anaconda 全局 Python 和 venv 混用，导致依赖漂移 | 中 | 中 | 强制使用 `backend\.venv\Scripts\python.exe` 的完整路径 |
| CI 远程验证需要推送权限 | 高 | 低 | T6 和 T8 允许"待远程验证"，由用户决定是否授权推送 |
| 修复 Bug 时意外改变 API 契约，导致前端出错 | 低 | 高 | §1.3 禁止改契约；T3/T4 遇到需要改契约的情况先上报；T8 的 A6 用 UI 端到端兜底 |

---

## 6. 进度跟踪（由协调者维护）

| ID | 状态 | 分支 | 合并提交 | 负责人 | 备注 |
|---|---|---|---|---|---|
| T0 | ✅ 已合并 | test/T0-baseline | d084a64 | 执行 Agent T0 | 2 个冒烟用例通过；前端构建通过；真实 tmp 文件数保持 89 |
| T1 | ✅ 已合并 | test/T1-profiler-cleaner | 2e83c14 | 执行 Agent T1 | 52 passed、4 xfailed；profiler 94%、cleaner 95%；4 个缺陷待 T3 修复 |
| T2 | ✅ 已合并 | test/T2-stats-engine | e97a73d | 执行 Agent T2 | 26 passed、2 xfailed；stats_engine 86%、analyzer 91%；2 个退化缺陷待 T3 修复 |
| T3 | ✅ 已合并 | fix/T3-api-e2e | 1d0aed4 | 执行 Agent T3 | 99 passed；总覆盖率 91%；无 xfail/skip；6 个缺陷已修复 |
| T4 | ✅ 已合并 | feat/T4-hardening | d3a1008 | 执行 Agent T4 | 122 passed；覆盖率 91%；413/400/TTL/CORS 通过；Docker build 待 CI 补验 |
| T5 | ✅ 已合并 | test/T5-frontend | 48f49fd | 执行 Agent T5 | npm verify 通过；16 tests；SFC 10/10；lines 100%、branches 91.04% |
| T6 | ✅ 已合并 | ci/T6-github-actions | d1428d1 | 执行 Agent T6 | 3.11/3.12 测试 122 passed、91.40%；前端 verify 与 Docker build 通过；远程 Actions 待授权 |
| T7 | ✅ 已合并 | docs/T7-readme-sync | 04a689f | 执行 Agent T7 | 13/13 API、8/8 环境变量；链接 4/4；4 张实景截图；npm verify 通过 |
| T8 | ✅ 已合并 | qa/T8-acceptance | c50bce5 | 独立验收 Agent T8 | CONDITIONAL PASS；A1–A10、A12、A13 通过；A11 待授权推送后补验 |

状态图例：⬜ 待开始 · 🔄 进行中 · 🔍 待复核 · ✅ 已合并 · ❌ 阻塞

---

## 7. 下一轮候选（验收后再规划，本轮不做）

- 报告导出 PDF/Word（含图表和三线表）
- 清洗策略保存为模板，可以复用
- 大文件支持（分块读取、后台任务 + 进度条）
- 效应量（Cohen's d、ω²）和统计功效分析
- 多用户隔离和文件访问令牌（替代"知道 file_id 就能访问"）
- Playwright UI 端到端测试纳入 CI
