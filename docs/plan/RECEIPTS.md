# 任务回执

## 回执：T0 环境与测试基线

- 分支：`test/T0-baseline`
- 提交：`bc405b9`（环境与测试基线）；本回执单独提交
- 变更文件：
  - `.gitignore`
  - `backend/requirements-dev.txt`
  - `backend/pytest.ini`
  - `backend/tests/conftest.py`
  - `backend/tests/test_smoke.py`
  - `docs/plan/BASELINE.md`
  - `docs/plan/RECEIPTS.md`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest` → 通过，`2 passed in 0.46s`，覆盖率报告正常输出（当前 TOTAL 21%）。
  - 后端测试前后 `backend/tmp` 文件数均为 89，模板、原始文件和解析文件均未写入真实临时目录。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run build` → 通过，638 个模块完成转换，构建耗时 4.00 秒。
  - 首次未重定向临时目录的 `npm run build` 复现了计划中记录的 esbuild `Access is denied`，属于 Windows 临时目录权限问题。
  - `.\.venv\Scripts\python.exe -m pip check` → `No broken requirements found.`
- 发现的算法/业务 Bug：无。
- 遗留问题：
  - 当前 21% 覆盖率只包含 T0 冒烟测试，由后续 T1–T3 扩充。
  - 前端构建存在主 JS chunk 大于 500 kB 的 Rollup 警告，不影响构建成功，本轮未改业务代码。

## 回执：T1 体检和清洗单测

- 分支：`test/T1-profiler-cleaner`
- 提交：`3d37789`（新增 profiler / cleaner 单测）、`635d540`（补充异常值忽略列覆盖）；本回执单独提交
- 变更文件：
  - `backend/tests/test_profiler.py`
  - `backend/tests/test_cleaner.py`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_profiler.py tests/test_cleaner.py --cov=app.services.profiler --cov=app.services.cleaner --cov-report=term-missing -q`
    → 通过，`52 passed, 4 xfailed in 2.24s`；`profiler.py` 行覆盖率 **94%**，`cleaner.py` 行覆盖率 **95%**。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -q`
    → 通过，`54 passed, 4 xfailed in 2.30s`；全量后端测试无失败，T0 冒烟测试继续通过。
- 发现的算法/业务 Bug：
  - **BUG-T1-01**（对应 P1-3）：整数编码的分组列在 `infer_column_role` 中先进入 numeric 分支，`"分组"` 列被推断为 `numeric`。复现：`infer_column_role("分组", pd.Series([1,1,2,2,3,3]), False, 6)` 返回 `numeric`，期望 `group`。已用 strict xfail 登记，未修。
  - **BUG-T1-02**（对应 P1-4）：规律循环的整数实验因子被误判为 `replicate_id`。复现：`dose = [1,2,3,1,2,3,1,2,3]` 返回 `replicate_id`，期望 `numeric` 且不得被自动剔除。已用 strict xfail 登记，未修。
  - **BUG-T1-03**（对应 P1-1）：CSV 前言行导致解析失败，分号分隔符未被嗅探。复现：三行中文前言加 `区域;温度;湿度` 表格时无法稳定读成 2×3 DataFrame。已用 strict xfail 登记，未修。
  - **BUG-T1-04**（对应 P1-2）：Excel 合并标题被当作列名，真实表头进入第一行数据。复现：A1:D1 合并标题、下一行才是字段名时，列名错误且有效行数膨胀。已用 strict xfail 登记，未修。
- 遗留问题：
  - 上述 4 项均按 T1 约束只登记不修，留待 T3 去 xfail 并修复。
  - 本次只新增测试，未修改 `backend/app/` 下任何业务代码。

### 缺陷汇总

- `BUG-T1-01`：整数编码分组列被误判为 `numeric`；已在 T3 修复。
- `BUG-T1-02`：循环整数实验因子被误判为 `replicate_id`；已在 T3 修复。
- `BUG-T1-03`：CSV 前言行和分号分隔符无法稳定解析；已在 T3 修复。
- `BUG-T1-04`：Excel 合并标题被误当成列名；已在 T3 修复。
- `BUG-T2-01`：每组仅 1 个观测时 η² 被错误计算为 1.0；已在 T3 修复。
- `BUG-T2-02`：常数因变量仍返回一元拟合对象，未显式标记退化；已在 T3 修复。
- `BUG-T5-01`：前端本地 CSS 入口缺失，Tailwind 工具类依赖 Play CDN；已在 T5 修复。
- `BUG-T5-02`：`safeFileName` 对纯空白文件名返回 `_` 而不是 fallback；已在 T5 修复。
- `BUG-T5-03`：Axios 错误拦截器无法规范化 FastAPI 结构化 `detail`；已在 T5 修复。
- `BUG-T3-01`：`AsyncOpenAI` 构造期异常未进入兜底；已在 T3 修复。
- `BUG-T3-02`：报告紧凑摘要未过滤不显著结果；已在 T3 修复。
- `BUG-T7-01`：默认 `/api/analyze/{file_id}` 结果尚未接入报告字段语义摘要；T7 发现、T8 复现，已在 R2 修复。
- `BUG-T6-01`：T4 锁文件中的 NumPy/SciPy 版本与 Python 3.11 矩阵不兼容；已在 T6 修复。
- `BUG-T6-02`：前端 Dockerfile 未使用锁文件且缺少 `.dockerignore`；已在 T6 修复。
- `BUG-T8-01`：报告使用 `v-html` 直接渲染 `marked.parse` 结果且无 HTML sanitizer，存在 XSS 风险；待后续修复。
- `BUG-T8-02`：ECharts 生产依赖命中 moderate 安全公告 GHSA-fgmj-fm8m-jvvx；待独立依赖升级任务处理。

## 回执：T2 统计引擎正确性测试

- 分支：`test/T2-stats-engine`
- 提交：`162b565`（统计引擎参考值对拍与回归测试）；本回执单独提交
- 变更文件：
  - `backend/tests/conftest.py`
  - `backend/tests/test_stats_regression.py`
  - `backend/tests/test_stats_difference.py`
  - `backend/tests/test_stats_correlation_pca.py`
  - `backend/tests/test_sanitize_and_analyzer.py`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_stats_*.py tests/test_sanitize_and_analyzer.py --cov=app.services.stats_engine --cov=app.services.analyzer --cov-report=term-missing` → 通过，`26 passed, 2 xfailed`；`stats_engine.py` 行覆盖率 86%，`analyzer.py` 行覆盖率 91%。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest` → 通过，`28 passed, 2 xfailed`；测试前后真实 `backend/tmp` 文件数均为 0，隔离夹具未污染真实临时目录。
  - 回归与 SciPy / statsmodels 对拍覆盖一元线性、二次拟合、多元 OLS、标准误、P 值、R²、调整 R²、VIF、随机森林重要性。
  - 差异分析与 SciPy / statsmodels 对拍覆盖 Shapiro-Wilk、Levene、ANOVA、Kruskal-Wallis、η²、Welch t 检验 + FDR-BH、Tukey HSD、CLD；另验证 `test_mode` 自动/强制分支、大样本 Shapiro 截断和分组顺序。
  - 相关与 PCA 对拍覆盖 Pearson / Spearman 矩阵及精确 P 值、Top 相关对排序、标准化 PCA 方差解释率、累计解释率、载荷与分组得分；NaN、常数列和 JSON 非有限值均有断言。
  - 旧分析器覆盖 `sanitize_json`、字段分类、描述统计、Welch t 检验、ANOVA、四类默认图表、>500 点时序降采样、清洗后示例 2 的 ANOVA `p < 0.0001`，以及自选分析的六类图表、对照组置顶、排序和非法输入分支。
- 发现的算法/业务 Bug（均未修改业务代码，已加 `xfail(strict=True)`）：
  - `BUG-T2-01`：每组仅 1 个观测时 `df_within=0`，但 `ss_total > 0` 分支仍计算 η²。复现：A=[1]、B=[2]；期望 `eta_squared=None`，实际 `eta_squared=1.0`，造成“分组解释 100% 变异”的伪结论。定位：`backend/app/services/stats_engine.py:1034-1039`。原因：缺少 `df_within >= 1` 守卫。
  - `BUG-T2-02`：常数因变量未显式标记为退化模型。复现：x=0..7、y 恒为 5；期望返回 `error_detail` 或一元拟合为 `None`，实际返回 `slope=0.0, intercept=5.0`，同时 R²/P 值为 `None`，用户可能误读为有效拟合。定位：`backend/app/services/stats_engine.py:510-514`。原因：一元模型只检查样本量和自变量方差，未检查因变量是否零方差。
- 遗留问题：
  - 上述两项统计退化守卫应由后续缺陷修复任务处理，修复后 strict xfail 会自动变为 XPASS，从而提醒移除 xfail 标记。
  - 常数因变量路径会触发 statsmodels `RuntimeWarning: divide by zero`；已由 xfail 固化，不影响当前退出码。
## 回执：T5 前端质量

- 分支：`test/T5-frontend`
- 提交：`e910ab0`（前端单测、SFC/构建门禁与本地 Tailwind 修复）；本回执单独提交
- 变更文件：
  - `.gitignore`
  - `frontend/index.html`
  - `frontend/package.json`
  - `frontend/package-lock.json`
  - `frontend/vite.config.js`
  - `frontend/scripts/check-sfc.mjs`
  - `frontend/scripts/check-build.mjs`
  - `frontend/src/style.css`
  - `frontend/src/main.js`
  - `frontend/src/api/client.js`
  - `frontend/src/api/__tests__/client.spec.js`
  - `frontend/src/components/stats/shared/statsFormat.js`
  - `frontend/src/components/stats/shared/__fixtures__/deep-stats-api.json`
  - `frontend/src/components/stats/shared/__tests__/statsFormat.spec.js`
  - `frontend/src/components/stats/shared/__tests__/buildStatsSummary.spec.js`
- 验收命令与结果：
  - `cd frontend; npm ci` → 通过，按锁文件安装 170 个包。
  - `npm run verify` → 通过；10 个 SFC 全部编译通过，16 个 Vitest 用例全部通过，
    639 个模块完成构建，`dist` CSS 为 42.73 kB；构建产物门禁确认 5 个关键 Tailwind
    工具类均存在，且未引用 Tailwind CDN。
  - `npm run test:coverage` → 通过；`statsFormat.js` 与 `buildStatsSummary.js`
    合并覆盖率为 statements 100% / branches 91.04% / functions 100% / lines 100%。
  - 首次直接构建复现计划 §1.1 中的 Windows esbuild 临时目录权限错误；将
    `TEMP`/`TMP` 指向 `frontend/.tmp` 后重试成功。
- 发现的算法/业务 Bug（若有）：
  - P0-1：前端没有本地 CSS 入口，Tailwind 工具类完全依赖 Play CDN，离线构建产物
    只有组件局部样式。已新增 `src/style.css`、移除 CDN，并增加构建产物断言。
  - `safeFileName` 对纯空白文件名返回 `_` 而不是 fallback。已修正并增加回归测试。
  - Axios 错误拦截器原先无法把 FastAPI 的校验数组/对象 `detail` 转成可读文本。
    已统一规范化字符串、数组和对象错误详情，并补测试。
- 遗留问题：
  - 主 JS chunk 约 1.33 MB，构建仍有大于 500 kB 的 Rollup 警告；不影响 G4 退出码，
    后续可单独做 ECharts 懒加载或手动分包。
  - `npm ci` 报告 `glob@7`、`inflight` 的传递依赖弃用提示，以及 esbuild 安装脚本
    审核提示；安装和全部验证均成功，本轮未擅自升级依赖链。
## 回执：T3 API 集成测试 + 报告兜底 + 缺陷修复

- 分支：`fix/T3-api-e2e`
- 提交：
  - `7a37b5a`：增加 API 全流程、上传边界与报告兜底测试；清理 reporter 重复格式化函数，补齐 LLM 构造/调用异常兜底与显著结果 P 值过滤。
  - `1a83284`：修复 **BUG-T1-01**。
  - `ff72e6b`：修复 **BUG-T1-02**。
  - `e8f057a`：修复 **BUG-T1-03**。
  - `25d33fc`：修复 **BUG-T1-04**。
  - `5d6fb07`：修复 **BUG-T2-01**。
  - `4658582`：修复 **BUG-T2-02**。
- 变更文件：
  - `backend/tests/test_api_e2e.py`
  - `backend/tests/test_api_upload.py`
  - `backend/tests/test_reporter.py`
  - `backend/tests/test_profiler.py`
  - `backend/tests/test_stats_difference.py`
  - `backend/tests/test_stats_regression.py`
  - `backend/app/services/profiler.py`
  - `backend/app/services/reporter.py`
  - `backend/app/services/stats_engine.py`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest tests\test_api_e2e.py tests\test_api_upload.py tests\test_reporter.py -q`
    → 通过，`13 passed`；覆盖两份内置样例的完整 API 闭环、CSV/XLSX 上传分支、无 Key 兜底与 mock LLM 流式路径。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing`
    → 通过，`99 passed in 11.00s`；`backend/app` 总覆盖率 **91%**，其中 `stats_engine.py` 87%、`analyzer.py` 91%、`cleaner.py` 95%、`profiler.py` 92%、`reporter.py` 85%。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -rxs -q`
    → 通过，`99 passed in 10.98s`；无 xfail、无 skip 残留。
  - `Select-String -Path backend/app/services/reporter.py -Pattern '^def _fmt_(pct|num)'`
    → `_fmt_pct`、`_fmt_num` 各命中 1 次。
- 发现的算法/业务 Bug（均已修复并移除 strict xfail）：
  - `BUG-T1-01`：整数编码分组关键词优先识别为 `group`。
  - `BUG-T1-02`：命名循环整数实验因子不再被误删为 `replicate_id`。
  - `BUG-T1-03`：CSV 解析支持前言行、分号分隔符和常见替代分隔符。
  - `BUG-T1-04`：Excel 合并标题不再被当作表头。
  - `BUG-T2-01`：`df_within=0` 时不再计算 η²，避免错误的 100% 解释率。
  - `BUG-T2-02`：常数因变量在回归前显式拦截，避免伪有效模型与除零警告。
  - reporter 额外缺陷：`AsyncOpenAI` 构造期异常现已进入统一兜底；显著结果只保留 `p < 0.05` 的条目。
- 遗留问题：无。

## 回执：T4 工程加固

- 分支：`feat/T4-hardening`
- 提交：
  - `3c6294c`：集中运行时配置、临时文件 TTL 清理、上传限制、file_id 校验、CORS 配置、依赖锁定与加固测试。
  - 本回执单独提交。
- 变更文件：
  - `.env.example`
  - `.gitignore`
  - `backend/.env.example`
  - `backend/Dockerfile`
  - `backend/app/api/routes.py`
  - `backend/app/core/__init__.py`
  - `backend/app/core/config.py`
  - `backend/app/main.py`
  - `backend/app/services/analyzer.py`
  - `backend/app/services/cleaner.py`
  - `backend/app/services/profiler.py`
  - `backend/app/services/reporter.py`
  - `backend/app/services/stats_engine.py`
  - `backend/app/services/storage.py`
  - `backend/requirements.txt`
  - `backend/requirements.lock.txt`
  - `backend/tests/conftest.py`
  - `backend/tests/test_config.py`
  - `backend/tests/test_hardening.py`
  - `backend/tests/test_storage.py`
  - `docker-compose.yml`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing -q`
    → 通过，`122 passed in 11.37s`；`backend/app` 总覆盖率 **91%**，
    `stats_engine.py` 87%、`analyzer.py` 91%、`cleaner.py` 95%、
    `profiler.py` 92%、`reporter.py` 85%。
  - `cd backend; .\.venv\Scripts\python.exe -m pip check`
    → `No broken requirements found.`
  - `cd backend; .\.venv\Scripts\python.exe -m compileall -q app tests`
    → 通过，无语法错误。
  - `cd backend; .\.venv\Scripts\python.exe -c "...比对 pip freeze 与 requirements.lock.txt..."`
    → `lock_match= True`，锁文件与当前验证环境完全一致。
  - `docker compose config --quiet`
    → 通过，Compose 配置可解析。
  - `git diff --check`
    → 通过，无空白错误。
  - `docker compose build`
    → 未完成：本机 Docker CLI 存在，但 Docker Desktop 引擎服务
    `com.docker.service` 处于 `Stopped` 状态，连接
    `dockerDesktopLinuxEngine` 失败。按计划该容器构建留待 T6 CI 补验。
- 加固结果：
  - 新增集中配置，支持 `CORS_ORIGINS`、`MAX_UPLOAD_MB`、
    `TMP_TTL_HOURS`、`TMP_CLEAN_INTERVAL_MIN`、`TMP_DIR` 与 LLM 配置；
    显式环境变量优先于 `backend/.env`。
  - 上传改为按 1 MB 分块累计读取，超限立即返回 413；直接传入字节流的内部入口
    同样执行上限校验。
  - 所有接收 `file_id` 的 API 入口统一校验 32 位小写十六进制格式，非法值返回
    400；格式合法但不存在的文件继续返回 404。
  - 新增同组临时文件（原始文件、`.meta`、`_parsed.csv`、`_cleaned.csv`）合并清理；
    以同组最新 mtime 判断 TTL，启动时清理一次，并按间隔在后台清理。
  - CORS 默认仅允许 `localhost:5173` 与 `localhost:8080`，可通过环境变量覆盖；
    `*` 模式自动关闭 credentials，避免不合规组合。
  - `tests/conftest.py` 改为只覆盖一个 `TMP_DIR` 环境变量，不再多点 monkeypatch
    各服务模块。
- 发现的算法/业务 Bug（若有）：无新增业务 Bug。
- 遗留问题：
  - 本机 Docker 引擎未运行，`docker compose build` 未能在本地完成，需由 T6
    GitHub Actions 构建 Docker 镜像补验。
  - `requirements.lock.txt` 为当前验证环境的完整 `pip freeze`，因此包含测试依赖；
    不改变运行时兼容范围，但会增大仅运行时镜像的安装集合，可在后续单独拆分
    runtime/dev 锁文件。

## 回执：T7 文档同步

- 分支：`docs/T7-readme-sync`
- 提交：`af49307`（同步 0.5.0 使用说明与界面截图）；本回执单独提交。
- 变更文件：
  - `README.md`
  - `CHANGELOG.md`
  - `frontend/package.json`
  - `frontend/package-lock.json`
  - `docs/images/01-profile.jpg`
  - `docs/images/02-clean.jpg`
  - `docs/images/03-analysis.jpg`
  - `docs/images/04-report.jpg`
  - `scripts/check_doc_links.py`
  - `docs/plan/RECEIPTS.md`
- 文档同步：
  - README 目录树按当前代码重写，覆盖 `stats_engine.py`、`schemas/stats.py`、
    `core/config.py`、`storage.py`、统计子面板与 `tests/`。
  - 架构图补齐 `/api/stats/*`、`/api/switch-sheet`、`/api/analyze/custom`
    与 `StatsEngine`。
  - 新增完整 API 一览、环境变量、本地开发、测试和加固说明。
  - 删除失效的 `docs/demo.gif` 引用，改为用内置分组实验数据实际生成的
    4 张关键页面截图。
  - 新增 Keep a Changelog 格式的 `CHANGELOG.md`；前端 `package.json` 与
    锁文件版本同步为 `0.5.0`。
- 验收命令与结果：
  - `backend\.venv\Scripts\python.exe scripts\check_doc_links.py README.md`
    → `PASS: checked=4, missing=0`。
  - 路由对照脚本解析 `routes.py` 并检查 README →
    `routes=13, documented=13, missing=[]`，覆盖全部 13 个 API。
  - 环境变量对照脚本检查 `config.py` 与 README →
    `CORS_ORIGINS`、`MAX_UPLOAD_MB`、`TMP_TTL_HOURS`、
    `TMP_CLEAN_INTERVAL_MIN`、`TMP_DIR`、`LLM_API_KEY`、
    `LLM_BASE_URL`、`LLM_MODEL` 全部为 `readme=True config=True`。
  - `npm pkg get version` → `"0.5.0"`。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run verify`
    → 通过；10 个 SFC、16 个 Vitest 用例、639 个模块构建和生产产物检查全部通过；
    CSS 42.73 kB，未引用 Tailwind CDN。
  - 浏览器实际走查两份内置示例：
    - 传感器时序：GBK 体检 → 组内 IQR 清洗 → Pearson 相关 → 规则模式报告。
    - 分组实验：UTF-8-SIG 体检 → 组内 IQR 清洗 → ANOVA/η²/Tukey → 规则模式报告。
  - `git diff --check` → 通过，无空白错误。
- 发现的算法/业务 Bug：
  - 走查中复现既有 P1-7：报告“字段语义结构”仍显示数值列、时间列和分组列均为 0，
    因为默认 `/api/analyze/{file_id}` 结果尚未接入报告摘要。该问题不在 T7
    文档任务范围内，本轮未修改业务代码。
- 遗留问题：
  - 主 JS chunk 约 1.33 MB，构建仍有大于 500 kB 的 Rollup 警告，不影响
    `npm run verify` 退出码。
  - P1-7 建议在独立修复任务或 T8 验收前处理。
## 回执：T6 CI 流水线

- 分支：`ci/T6-github-actions`
- 提交：`efaa178`（GitHub Actions 流水线与兼容依赖锁定）；本回执单独提交
- 变更文件：
  - `.github/workflows/ci.yml`
  - `README.md`
  - `backend/requirements.lock.txt`
  - `backend/.dockerignore`
  - `frontend/.dockerignore`
  - `frontend/Dockerfile`
- 验收命令与结果：
  - `actionlint`
    → 通过，退出码 0，workflow 无语法或表达式错误（actionlint 1.7.12）。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest --cov=app
    --cov-fail-under=80 --cov-report=term-missing --cov-report=xml`
    → 通过，`122 passed`；总覆盖率 **91.40%**，`coverage.xml` 已生成。
  - 在 `python:3.11-slim` 干净容器中安装锁定依赖并运行同一 pytest 门禁
    → 通过，`122 passed`；Python 3.11.15；总覆盖率 **91.40%**。
  - 在 `python:3.12-slim` 干净容器中安装锁定依赖并运行同一 pytest 门禁
    → 通过，`122 passed`；Python 3.12.16；总覆盖率 **91.40%**。
  - `cd frontend; npm ci --dry-run` → 通过，锁文件与 `package.json` 一致。
  - `cd frontend; npm run verify`
    → 通过；10 个 SFC 校验通过，16 个 Vitest 用例通过，639 个模块完成构建，
    CSS 构建产物门禁与 Tailwind CDN 检查通过。
  - `docker compose config --quiet` → 通过，Compose 配置可解析。
  - `docker compose build` → 通过；`t6-backend:latest` 与
    `t6-frontend:latest` 均成功构建。
- CI 流水线内容：
  - `backend`：Python 3.11 / 3.12 矩阵；pip 缓存；锁定依赖安装；
    `--cov-fail-under=80` 与 `coverage.xml` artifact 上传。
  - `frontend`：Node 20；npm 缓存；`npm ci`；`npm run verify`。
  - `docker`：依赖 backend 与 frontend 两个 job，执行 `docker compose build`，
    不推送镜像。
  - README 顶部新增指向 `acdemi/dirty-data-savior` 的 CI 徽章。
- 发现的集成问题（均已修复）：
  - **BUG-T6-01**：T4 锁文件中的 `numpy==2.5.5` 与 `scipy==1.18.1`
    仅支持 Python 3.12，导致计划要求的 Python 3.11 矩阵及
    Python 3.11 后端镜像在安装阶段失败。已改为同时支持 3.11/3.12 的
    `numpy==2.4.6` 与 `scipy==1.17.1`，并以两套干净容器全量测试验证。
  - **BUG-T6-02**：前端 Dockerfile 使用 `npm install` 且无 `.dockerignore`，
    镜像构建可能绕过锁文件并把宿主 `node_modules` 带入构建上下文。已改为
    `npm ci`，补齐前后端 `.dockerignore`。
- 遗留问题：
  - 按任务约束未推送到远程，GitHub Actions 的远程运行状态为
    **待用户授权推送后验证**；本地 actionlint、矩阵测试和 Docker 构建均已通过。
  - `requirements.lock.txt` 仍包含测试依赖，后续可拆分 runtime/dev 锁文件。
  - 前端主 JS chunk 约 1.33 MB，构建存在 Rollup 大 chunk 警告，不影响 CI 门禁。

## 回执：T8 独立验收

- 分支：`qa/T8-acceptance`
- 提交：`d1400be`（独立验收报告与证据截图）；本回执单独提交
- 变更文件：
  - `docs/ACCEPTANCE_REPORT.md`
  - `docs/images/acceptance/01-profile-clean.png`
  - `docs/images/acceptance/02-correlation.png`
  - `docs/images/acceptance/03-pca.png`
  - `docs/images/acceptance/04-report.png`
  - `docs/plan/RECEIPTS.md`
- 总体结论：**CONDITIONAL PASS**。A1–A10、A12、A13 通过；A11 因 GitHub
  当前没有远程 workflow 运行记录而保留为待远程补验。
- 验收命令与结果：
  - 干净环境：创建全新 `backend/.venv`，按锁定文件从 PyPI 安装 56 个包；
    `npm ci` 安装 170 个包；`pip check` 输出
    `No broken requirements found.`。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term`
    → `122 passed`；总覆盖率 91%；`stats_engine.py` 87%。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -rxs -q`
    → `122 passed`；无 xfail、无 skip。
  - 独立 scipy / statsmodels 对拍：ANOVA F `333.0464`、η² `0.913591`；
    三组 Tukey meandiff 与 p-adj 全部匹配。
  - 真实 HTTP 全流程：两份示例各 10 次请求全部 200；两份报告分别
    2496 / 1980 字符，均含“演示模式”。
  - 浏览器走查：回归、差异、相关、PCA 四模式均完成；CSV 192 B、
    PNG 170,948 B、Markdown 5,964 B 均成功导出并验证；浏览器 error 日志为空。
  - `cd frontend; npm run verify` → 10 个 SFC、16 个 Vitest、639 个模块生产构建、
    产物 CSS 门禁全部通过。
  - 加固：51 MiB 上传 413；非法 `file_id` 400；CORS 允许/拒绝分支符合配置；
    `TMP_TTL_HOURS=0` 启动清理生效。
  - 非破坏性：清洗前后原始文件与 `_parsed.csv` SHA256 均为
    `995e9c5746ba04cb084913aec2599696ed24a349c205a8a4c1fe5fcac7bc8eaa`。
  - 安全：Git 历史未发现具体密钥值；`.env`、`backend/tmp` 未被跟踪。
  - 文档：README 链接 `checked=4, missing=0`；API `13/13`；环境变量 `8/8`。
  - CI：workflow YAML 与 backend/frontend/docker 三 job 结构检查通过；
    GitHub Actions API 返回 0 次运行，远程门禁待补验。
  - Docker：`docker compose up -d --build` 成功；8080 返回 200，
    8000/docs 返回 200，`/api/health` 返回 `status=ok`。
- 发现的缺陷（本轮只记录，未修）：
  - **P1 BUG-T8-01**：报告“字段语义结构”仍显示数值列、时间列、分组列均为 0；
    同页体检结果为 3 个数值列与 1 个分组列。定位：`analysisResult` 未接入默认分析链路。
  - **P1 BUG-T8-02**：报告使用 `v-html` 直接渲染 `marked.parse` 输出，
    未配置 HTML sanitizer，存在恶意列名或模型输出触发 XSS 的风险。
  - **P2 BUG-T8-03**：`npm audit --omit=dev` 报告 ECharts moderate XSS 公告
    `GHSA-fgmj-fm8m-jvvx`；修复需要主版本升级。
  - **P3 BUG-T8-04**：主 JS chunk 约 1.33 MB，构建非阻断但影响首屏体积。
- 遗留问题：
  - GitHub Actions 远程运行状态待推送授权后补验。
  - A11 是总体结论为 CONDITIONAL PASS 的唯一验收项原因；其余硬性检查均已通过。

## v0.5.1

## 回执：R0 推送与远程 CI 补验

- 分支：`ci/R0-remote-fix`
- 提交：待合并时记录
- 变更文件：
  - `docs/ACCEPTANCE_REPORT.md`
  - `docs/plan/RECEIPTS.md`
- 门禁：Q6（v0.5.0 部分）
- 验收命令与结果：
  - `git push origin main:release/v0.5.1` → 成功创建远程集成分支，未推送或改写 `master`。
  - `gh run watch 47069236441 --exit-status` → 通过，CI overall conclusion=`success`。
  - `gh run view 47069236441 --json status,conclusion,url,jobs` → Backend (Python 3.11)、Backend (Python 3.12)、Frontend、Docker images 四个 job 全部 success。
- 运行 URL：https://github.com/acdemi/dirty-data-savior/actions/runs/47069236441
- 发现的算法/业务 Bug：无。
- 遗留问题：无；v0.5.0 的 A11 已关闭。
### 回执：R1 统计口径守卫（P1-5、P1-6）

- 分支：`fix/R1-stats-guards`
- 提交：`8268954`（统计口径守卫实现与回归测试）；本回执单独提交。
- 变更文件：
  - `backend/app/services/stats_engine.py`
  - `backend/app/services/analyzer.py`
  - `backend/app/schemas/stats.py`
  - `backend/app/schemas/data.py`
  - `backend/tests/test_stats_difference.py`
  - `backend/tests/test_sanitize_and_analyzer.py`
  - `frontend/src/components/stats/shared/statsFormat.js`
  - `frontend/src/components/stats/DifferencePanel.vue`
  - `frontend/src/components/stats/shared/__tests__/statsFormat.spec.js`
  - `docs/plan/RECEIPTS.md`
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest tests\test_stats_difference.py::test_control_group_fdr_only_counts_and_adjusts_executed_comparisons tests\test_sanitize_and_analyzer.py::test_default_analysis_api_keeps_unestimable_correlations_null -q`
    → 改实现前按预期失败，确认先有红灯：未执行比较仍为 `ns`，API 未提供相关矩阵 `null`/`warnings` 契约。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term-missing`
    → 通过，`124 passed`，无 xfail / skip；总覆盖率 **92%**，
    `stats_engine.py` **88%**，`analyzer.py` **91%**。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run verify`
    → 通过；10 个 SFC、16 个 Vitest 用例、639 个模块生产构建和产物检查全部通过；
    CSS 42.73 kB。
  - `git diff --check` → 通过，无空白错误。
- Q1（P1-5）结果：
  - 构造对照组 `A`、单观测组 `B` 和有效组 `C`；`B` 的 `p_value`、`p_adj`
    均为 `null`，`sig_label` 为 `"-"`，并返回“检验未执行”warning。
  - FDR-BH 仅对实际执行的比较校正；单次有效比较的校正结果与
    `multipletests(method="fdr_bh")` 一致。
  - `posthoc.note` 的“共执行 N 次”按非空 p 值计数，并单独说明未执行比较数。
- Q2（P1-6）结果：
  - `GET /api/analyze/{file_id}` 对常数列和有效配对不足 3 的指标对返回 `null`，
    对角线仍为 `1.0`，热力图 points 不再伪造 `0.0`。
  - `AnalyzeResponse` 返回非空 `warnings`，分别包含“零方差”和“有效配对”原因。
  - 现有深度相关面板本就对 `null` 使用 `—` 标签、无着色并在 tooltip 显示
    “无法计算”；共享显著性格式化现也将 `"-"` 统一为中性 `—`。
    默认 `/api/analyze` 图表尚未接入前端渲染入口，该接回工作由 R2 负责。
- API 口径变化（供 R5 写入 CHANGELOG）：
  - `sig_label`：仅当比较实际执行且 p ≥ 0.05 时为 `"ns"`；未执行或无法计算时为
    `"-"`。`PosthocComparison` 与 `TukeyPairItem` 的默认值同步改为 `"-"`。
  - `AnalyzeResponse` 新增可选字段 `warnings: List[str]`，默认空列表。
  - 默认分析的相关矩阵、热力图 points 和对应坐标现在允许 `null`，不再用 `0.0`
    表示无法计算。
- 发现的算法/业务 Bug（已修）：
  - P1-5：未执行比较被标成 `ns`，且比较次数和 FDR 校正集合可能包含未执行的比较。
  - P1-6：默认分析把零方差或有效配对不足的相关系数静默写成 `0.0`。
- 遗留问题：
  - 默认分析图表的前端渲染与报告接入属于 R2；本任务只锁定后端契约和共享格式化。
  - 主 JS chunk 约 1.33 MB 的 Rollup 警告仍存在，不影响门禁。

## 回执：R3 报告 XSS 防护（P1-8）

- 分支：`fix/R3-report-xss`
- 提交：`2a06a64`（后端转义、前端 DOMPurify 与攻击载荷测试）；本回执单独提交
- 门禁：**Q4**
- 变更文件：
  - `backend/app/services/reporter.py`
  - `backend/tests/test_reporter.py`
  - `frontend/src/utils/renderMarkdown.js`
  - `frontend/src/utils/__tests__/renderMarkdown.spec.js`
  - `frontend/src/components/ReportPanel.vue`
  - `frontend/package.json`
  - `frontend/package-lock.json`
- 修复内容：
  - 规则报告新增 `_escape_md_inline`，对 HTML、反引号、竖线、换行、
    `javascript:` 与 `on*=` 形式做文本化处理，并覆盖文件名、列名、组名、
    清洗日志和深度统计摘要中的用户可控字符串。发送给 LLM 的 JSON 摘要保持原值。
  - 新增 `src/utils/renderMarkdown.js`；`ReportPanel.vue` 的 `v-html`
    只能接收 `marked.parse` 经 DOMPurify 消毒后的 HTML。复制和导出仍使用原始 Markdown。
  - 新增上传 → 清洗 → 规则报告 XSS 集成回归测试，并覆盖 `<script>`、
    `<img onerror>`、`<svg onload>`、`javascript:` 链接、`<iframe>`、
    `on*` 属性、`style` 与 `form` 等前端载荷。
- 先红后绿：
  - 修复前规则报告测试失败，报告中出现原样 `<img`、`<script` 等载荷；
  - 修复后同一测试出现 `&lt;img` 等实体化文本，原样可执行载荷消失。
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term-missing`
    → 通过，`124 passed`；后端总覆盖率 **92%**，`reporter.py` 覆盖率 **88%**。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run verify`
    → 通过；10 个 SFC、**25 个 Vitest 用例**、641 个模块生产构建及
    CSS/Tailwind CDN 门禁全部通过。
- 发现的算法/业务 Bug：无；本轮修复的是已登记的 `P1-8` 安全边界缺陷。
- 遗留问题：
  - 可选的流式 Markdown 节流未纳入本轮，避免扩大 UI 行为变更范围。
  - 未推送远端，等待协调者复核并合并。

### 回执：R4 切换 Sheet 的状态重置（门禁 Q5）

- 分支：`fix/R4-sheet-reset`
- 提交：`b9dd263`（切换 Sheet 时重置前端分析状态）
- 变更文件：
  - `frontend/src/App.vue`
  - `frontend/src/components/stats/AnalysisPanel.vue`
  - `frontend/src/components/stats/RegressionPanel.vue`
  - `frontend/src/components/stats/DifferencePanel.vue`
  - `frontend/src/components/stats/CorrelationPanel.vue`
  - `frontend/src/components/stats/PcaPanel.vue`
  - `frontend/src/components/stats/__tests__/datasetReset.spec.js`
  - `frontend/package.json`
  - `frontend/package-lock.json`
  - `docs/images/v0.5.1/R4-sheet1-analysis.png`
  - `docs/images/v0.5.1/R4-sheet2-reset.png`
  - `docs/images/v0.5.1/R4-sheet2-analysis.png`
  - `docs/plan/RECEIPTS.md`
- 实现结果：
  - `App.vue` 新增 `datasetKey = fileId#activeSheet#cleanVersion`，Excel 切换
    Sheet 时即使 `file_id` 复用，数据集身份也会改变。
  - `AnalysisPanel` 收到 `datasetKey` 变化后清空分组列、已选分组、搜索词和四种
    统计结果，并向父级发出四项均为 `null` 的 `stats-updated`，徽章和
    `stats_summary` 同步失效。
  - 四个统计子面板收到同一变化后清空本地结果、错误、加载状态和指标选择，并
    通知父级清除对应结果。
  - 子面板请求携带发起时的 `datasetKey`；切换 Sheet 后才返回的旧响应会被丢弃，
    不再把旧表结果写回新表。
  - 后端和 `/api/switch-sheet` 契约未修改。
- 验收命令与结果：
  - `cd frontend; npm test -- --run src/components/stats/__tests__/datasetReset.spec.js`
    → 通过，`5 passed`。覆盖父级分组/结果/徽章清零、四个子面板清空本地选择并
    发出 `null`，以及新表重新选组后可再次发布结果。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run verify`
    → 通过；10 个 SFC、21 个 Vitest 用例、639 个模块生产构建和产物门禁全部通过。
  - esbuild 默认 Windows 临时目录权限错误按 §1.1 重定向后通过。
- 多 Sheet 手工冒烟：
  - 现场生成 `Field trial` / `Lab confirmation` 两 Sheet 的 xlsx。
  - `Field trial` 使用 `site` 分组和 `yield` 指标运行差异分析；
    `/api/upload` 与 `/api/stats/difference` 均为 200。
  - 切换至 `Lab confirmation` 后，`/api/switch-sheet` 为 200；分组列显示
    “未选择”，组别 `0/0`，旧“已运行”徽章和整体差异结果均消失。
  - 重新选择 `treatment` 分组和 `yield` 指标后，第二次
    `/api/stats/difference` 为 200，未出现 400。
- 证据：
  - `docs/images/v0.5.1/R4-sheet1-analysis.png`
  - `docs/images/v0.5.1/R4-sheet2-reset.png`
  - `docs/images/v0.5.1/R4-sheet2-analysis.png`
- 遗留问题：
  - 前端主 JS chunk 大包体警告仍存在，不影响 Q5。
  - 未推送远程，等待协调者复核并合并。

### 回执：R2 默认分析接回报告（门禁 Q3）

- 分支：`fix/R2-analyze-to-report`
- 提交：`72da77a`（默认分析接线、报告回退与浏览器证据）；本回执单独提交。
- 门禁：**Q3**
- 变更文件：
  - `backend/app/services/reporter.py`
  - `backend/tests/test_api_e2e.py`
  - `backend/tests/test_reporter.py`
  - `frontend/src/App.vue`
  - `frontend/src/api/__tests__/client.spec.js`
  - `frontend/src/components/stats/AnalysisPanel.vue`
  - `frontend/src/composables/useDefaultAnalysis.js`
  - `frontend/src/composables/__tests__/useDefaultAnalysis.spec.js`
  - `docs/images/v0.5.1/R2-sample1-default-analysis-report.png`
  - `docs/images/v0.5.1/R2-sample2-default-analysis-report.png`
  - `docs/plan/RECEIPTS.md`
- 实现结果：
  - 新增 `useDefaultAnalysis`，以 `datasetKey = fileId#activeSheet#cleanVersion`
    为请求身份；体检、换 Sheet、每次清洗后自动请求默认分析。
  - 请求携带数据集键并在响应落地前再次核对；换表后才返回的旧响应会被丢弃。
    同一数据集正在执行时复用同一 Promise，进入报告页时仅在结果过期或缺失后补请求。
  - `App.vue` 将默认分析结果接到 `ReportPanel`，报告入口不再要求先运行四种深度统计。
  - 分析 Tab 顶部新增轻量默认分析概览，显示分析行数、数值/时间/分组列数和
    `warnings`；请求失败时显示原因并允许重试。
  - `build_compact_summary` 的 `analyzed_rows` 使用
    `analysis.rows → analysis.filtered_rows → after_stats.rows → before_stats.rows`
    回退链，并保留 `0` 作为有效行数。
  - 规则报告字段计数直接使用 `AnalyzeResponse.column_types`；结果缺失时明确写
    “未执行默认分析”，不再伪造三列均为 0。新增“分析限制说明”章节并转义、
    展示 `analysis.warnings`。
- 验收命令与结果：
  - `cd backend; .\.venv\Scripts\python.exe -m pytest tests/test_reporter.py tests/test_api_e2e.py -q`
    → 通过，`12 passed`。
  - `cd backend; .\.venv\Scripts\python.exe -m pytest -rxs -q`
    → 通过，`129 passed`，无 xfail / skip；总覆盖率 **92%**，
    `reporter.py` **88%**。
  - `cd frontend; npm test`
    → 通过，6 个测试文件、`33 passed`；新增默认分析获取、竞态丢弃、
    同键去重和过期重取用例。
  - `cd frontend; $env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP; npm run verify`
    → 通过；10 个 SFC、33 个 Vitest 用例、642 个模块生产构建及
    CSS/Tailwind CDN 门禁全部通过；CSS 43.24 kB。
  - `git diff --check` → 通过，无空白错误。
- Q3 结果：
  - 示例 1 未清洗、未运行深度统计，直接生成报告：分析 **70** 行，
    数值列 **3**、时间列 **1**、分组列 **1**，与 `/api/analyze` 完全一致。
  - 示例 2 推荐清洗后、未运行深度统计，直接生成报告：分析 **66** 行，
    数值列 **3**、时间列 **0**、分组列 **1**。
  - 示例 2 报告包含 3 项显著组间差异：`yield_g` ANOVA
    `F=333.0464, p=0`、`growth_rate` `F=121.0013, p=0`、
    `water_ml` `F=202.7021, p=0`。
  - 后端参数化 E2E 直接断言
    `analyzed_rows == after_stats.rows`、字段计数与 `column_types` 一致、
    示例 2 显著项非空；`analysis_result=None` 单测覆盖非零行数回退和
    “未执行默认分析”文案。
- 证据：
  - `docs/images/v0.5.1/R2-sample1-default-analysis-report.png`
  - `docs/images/v0.5.1/R2-sample2-default-analysis-report.png`
  - 浏览器 console error 日志：`[]`
- 遗留问题：
  - 主 JS chunk 约 1.37 MB 的 Rollup 大包体警告仍存在，不影响 Q3。
  - 未推送远程，等待协调者复核并合并。

### 回执：R5 文档与审计闭环（门禁 Q7、Q8）

- 分支：`docs/R5-audit-closure`
- 提交：`dfc4dc4`（审计处置表、CHANGELOG、README 数据流与版本同步）；本回执单独提交
- 门禁：**Q7、Q8**
- 变更文件：
  - `docs/CURRENT_STATE_AUDIT.md`
  - `CHANGELOG.md`
  - `README.md`
  - `frontend/package.json`
  - `frontend/package-lock.json`
  - `docs/plan/RECEIPTS.md`
- Q7 结果：
  - 新增“§11 处置状态（v0.5.1 回填）”，共 24 条：P0-1 至 P0-3、
    P1-1 至 P1-9、P2-1 至 P2-12 全部覆盖。
  - 状态为 ✅ 已修 14 条、⏸ 延后 10 条、❎ 不修 0 条；
    所有延后项均指向 `docs/ROADMAP_V0.5.1.md` §7 或明确列出剩余工作。
  - 表中 12 个实现提交均通过 `git cat-file -e <sha>^{commit}` 存在性检查。
  - 抽查并逐项核验 10 个 Python 回归测试名称，均存在于对应测试文件；
    前端测试路径与自动化门禁脚本也均存在。
- Q8 结果：
  - `CHANGELOG.md` 已新增 `[0.5.1]` 的 Fixed、Changed、Security 小节。
  - `frontend/package.json`、`package-lock.json` 顶层版本与根包版本均为
    `0.5.1`。
  - `npm ci --dry-run --ignore-scripts --no-audit --no-fund` 通过；
    锁文件与依赖声明一致。
  - README 版本徽章更新为 `0.5.1`；架构图明确 `/api/analyze` 的默认分析结果
    接入 Reporter；API 表补充 `warnings`；报告章节说明默认分析接入与
    DOMPurify 消毒。
- 文档对照：
  - `python scripts/check_doc_links.py README.md docs/ACCEPTANCE_REPORT.md
    docs/CURRENT_STATE_AUDIT.md docs/ROADMAP_TO_ACCEPTANCE.md
    docs/ROADMAP_V0.5.1.md docs/plan/BASELINE.md docs/plan/RECEIPTS.md
    CHANGELOG.md` → **PASS: checked=12, missing=0**。
  - README API 表 ↔ `backend/app/api/routes.py`：**13/13，MATCH=True**，
    无文档独有或代码独有项。
  - README 环境变量表 ↔ `backend/app/core/config.py`：**8/8，MATCH=True**，
    无文档独有或代码独有项。
  - 审计表编号集合：期望 24、实际 24、唯一 24、缺失 0。
  - `git diff --check` → 通过，无空白错误。
- 变更边界：本任务只修改文档与前端版本元数据，未修改业务代码或测试代码。
- 遗留问题：
  - 10 个 P2 项按本轮范围延后，已集中列入 §7；R6 应验证 §11 的
    SHA 与测试引用抽查，而不是要求本轮关闭 P2。
  - 未推送远程，等待协调者复核并合并。

### 回执：R6 v0.5.1 独立验收（门禁 Q0–Q8）

- 分支：`qa/R6-acceptance`
- 验收基线：`8ff4f2e`（与 `origin/release/v0.5.1` 同一 SHA）
- 验收报告提交：`e9fb5f9`（独立验收报告与 6 张浏览器证据截图）
- 本回执单独提交
- 总体结论：**PASS（v0.5.1）**；V1–V13 全部通过
- 变更文件：
  - `docs/ACCEPTANCE_REPORT_v0.5.1.md`
  - `docs/images/acceptance-v0.5.1/V7-report-xss.png`
  - `docs/images/acceptance-v0.5.1/V8-sheet1-analysis.png`
  - `docs/images/acceptance-v0.5.1/V8-sheet2-reset.png`
  - `docs/images/acceptance-v0.5.1/V8-sheet2-analysis.png`
  - `docs/images/acceptance-v0.5.1/V9-sample1-default-report.png`
  - `docs/images/acceptance-v0.5.1/V9-sample2-default-report.png`
  - `docs/plan/RECEIPTS.md`

验收命令与结果：

- V1：干净 venv 安装 56 个包；`pytest -rxs --cov=app --cov-report=term-missing`
  → `129 passed`，总覆盖率 92%，`stats_engine.py` 88%，无 xfail/skip。
- V2：`npm ci` 安装 236 个包；`npm run verify` → 10 SFC、6 个测试文件、
  33 个 Vitest 用例、642 个模块构建、CSS/Tailwind 产物门禁全部通过。
- V3：独立 urllib 脚本完成两份示例的 sample → clean → download → analyze →
  report 全链路，全部 HTTP 200。示例 1 字段计数 `3/1/1`、分析 65 行；
  示例 2 字段计数 `3/0/1`、分析 66 行，并含 3 个 `p<0.05` 显著项。
- V4：独立 AST 比较 `c50bce5..8ff4f2e` 的成功响应模型，删除/改名项为 0；
  仅新增 `AnalyzeResponse.warnings`。
- V5：独立构造对照组 + `n=1` 组，真实调用 `/api/stats/difference`：
  未执行项 `p_value=null`、`p_adj=null`、`sig_label="-"`；
  note 执行次数为 2；FDR 结果 `[1e-06, 0.0]` 与 statsmodels
  `multipletests(method="fdr_bh")` 完全一致。
- V6：独立构造常数列与仅 2 个有效配对的数据；对应矩阵单元为 `null`，
  对角线为 `1.0`，warnings 包含零方差/有效配对不足原因。
- V7：后端恶意文件名/列名/清洗日志报告无原样可执行标签且含 HTML 实体；
  浏览器真实上传、清洗、生成报告，弹窗 0、`img[onerror]` 0、
  `svg[onload]` 0、`on*` 属性 0。前端 8 类载荷测试通过。
- V8：浏览器上传双 Sheet XLSX；`Field trial` 差异分析 200，切换
  `Lab confirmation` 后旧结果、徽章和分组选择清空；重新分析 200，
  无“指定分组列不存在”错误。
- V9：浏览器不运行深度统计直接生成两份示例报告；字段计数分别为
  `3/1/1` 和 `3/0/1`，均非 0。
- V10：`gh run view 47078405946` → overall success；Backend 3.11、
  Backend 3.12、Frontend、Docker images 四个 job 全部 success。
  https://github.com/acdemi/dirty-data-savior/actions/runs/47078405946
- V11：独立解析审计 §11：24 条齐全，14 已修、10 延后、0 不修；
  18 个提交引用（12 个唯一 SHA）与 21 个测试引用全部可解析。
- V12：CHANGELOG 0.5.1、package/lock 版本 0.5.1、README API 13/13、
  环境变量 8/8、文档链接 `checked=18, missing=0`。
- V13：Git 历史具体密钥 0、`sk-*` 0、`.env`/`backend/tmp` 未跟踪；
  `npm audit --omit=dev` 仅 ECharts 已知 moderate 公告，
  high=0、critical=0。

浏览器证据：

- `docs/images/acceptance-v0.5.1/V7-report-xss.png`
- `docs/images/acceptance-v0.5.1/V8-sheet1-analysis.png`
- `docs/images/acceptance-v0.5.1/V8-sheet2-reset.png`
- `docs/images/acceptance-v0.5.1/V8-sheet2-analysis.png`
- `docs/images/acceptance-v0.5.1/V9-sample1-default-report.png`
- `docs/images/acceptance-v0.5.1/V9-sample2-default-report.png`

发现的非阻断问题：

- `n=1` 对照组比较的 warning 已返回组名并说明检验未执行，但没有显式写出
  `n=1`/`n<2` 原因。V5 要求的 null、标签、计数和 FDR 均通过，建议后续补文案。
- ECharts `GHSA-fgmj-fm8m-jvvx` 仍是已知 moderate，已在 v0.6 候选项中。
- 生产主 JS chunk 1,370.44 kB，Rollup 大包体警告仍存在。

变更边界：

- 只新增验收报告、审计截图和本回执；未修改业务代码或测试代码。
- 未推送、未创建 PR、未合并 `master`。

## v0.6.0

### 回执：V3 分类变量列联表检验（门禁 M0、M3、M9）

- 分支：`feat/V3-contingency-chi2`
- 提交：`a6ae667cb95b353c8f352670dd59e057ef3077ea`
- 变更文件：
  - `backend/app/schemas/stats_contingency.py`
  - `backend/app/services/stats_contingency.py`
  - `backend/tests/test_stats_contingency.py`
  - `frontend/src/components/stats/ContingencyPanel.vue`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `135 passed`，总覆盖率 92%，`stats_contingency.py` 92%，无 xfail/skip。
  - `npm run verify` → 33 个 Vitest 用例、11 个 SFC、production build 和
    `check:build` 全部通过。
  - `git diff --check` → 通过。
- M3：Pearson χ²、Yates、Fisher、Cramér's V 与 SciPy 独立对拍通过；
  2×2 最小期望频数 `<5` 自动选择 Fisher；支持标准化残差、行列百分比和
  100% 堆叠图；期望频数 `<5` 比例超过 20% 时产生 warning。
- 发现的算法/业务 Bug：无。
- 遗留问题：接口挂载、Tab2 导航、报告摘要联动按计划留给 V7。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V1 科研精度 P2 收口与多组差异补强（门禁 M0、M1、M9）

- 分支：`feat/V1-precision-and-multigroup`
- 提交：`2a12c9954fd6406fd798a62e998626012b4b3264`
- 变更文件：
  - `backend/app/services/stats_engine.py`
  - `backend/app/services/analyzer.py`
  - `backend/app/schemas/stats.py`
  - `backend/tests/test_stats_difference.py`
  - `backend/tests/test_stats_correlation_pca.py`
  - `backend/tests/test_sanitize_and_analyzer.py`
  - `frontend/src/components/stats/DifferencePanel.vue`
  - `frontend/src/components/stats/StatsChartCard.vue`
  - `frontend/src/components/stats/__tests__/v1Precision.spec.js`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `135 passed`，总覆盖率 92%，`stats_engine.py` 88%，
    `analyzer.py` 92%，无 xfail/skip。
  - `npm run verify` → 35 个 Vitest 用例、production build 和
    `check:build` 全部通过。
- M1：PCA 零方差列剔除与 warning、`n=1` SD/SE 为 null 且 warning 含
  `n<2`、数值分组 `"1.0"` 匹配 `"1"`、折叠态非空 PNG 导出、
  Welch ANOVA 与 statsmodels 对拍、Dunn tie 校正 + BH-FDR + CLD
  与独立公式对拍，六条全部通过。
- 发现的算法/业务 Bug：无未处理项。
- 遗留问题：既有前端大 chunk 警告不属于 M1 验收项。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V2 T 检验工作台（门禁 M0、M2、M9）

- 分支：`feat/V2-ttest-workbench`
- 提交：`d2309ac2528eba9912d8f1329a5109466e50ba5c`
- 变更文件：
  - `backend/app/schemas/stats_ttest.py`
  - `backend/app/services/stats_ttest.py`
  - `backend/tests/test_stats_ttest.py`
  - `frontend/src/components/stats/TTestPanel.vue`
  - `frontend/src/components/stats/__tests__/ttestPanelReset.spec.js`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `138 passed`，总覆盖率 92%，`stats_ttest.py` 88%，无 xfail/skip。
  - `npm run verify` → 34 个 Vitest 用例、11/11 SFC、production build
    和 `check:build` 全部通过。
- M2：Student/Welch t、Mann-Whitney U、配对 t、Wilcoxon、单样本 t
  与 SciPy 对拍；95% CI、Cohen's d、Hedges' g、d_z 与公式对拍；
  双侧/单侧和样本不足、常量差值退化均通过。
- 发现的算法/业务 Bug：无。
- 遗留问题：路由挂载、Tab2 导航和报告摘要联动留给 V7。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V4 双因素方差分析（门禁 M0、M4、M9）

- 分支：`feat/V4-twoway-anova`
- 提交：`a34069c37db45480abf273fb58a6e81763639d3e`
- 变更文件：
  - `backend/app/schemas/stats_twoway.py`
  - `backend/app/services/stats_twoway.py`
  - `backend/tests/test_stats_twoway.py`
  - `frontend/src/components/stats/TwoWayAnovaPanel.vue`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `137 passed`，总覆盖率 92%，`stats_twoway.py` 88%，无 xfail/skip。
  - `npm run verify` → 33 个 Vitest 用例、11/11 SFC、production build
    和 `check:build` 全部通过。
- M4：平衡、非平衡和 Type III 设计的主效应、交互作用、F/p、
  均方、偏 η² 与 statsmodels `anova_lm` 对拍通过；中文括号列名、
  空单元、单水平和残差自由度不足分支通过；n=1 时 SD/SE 为 null。
- 发现的算法/业务 Bug：无。
- 遗留问题：接口路由挂载和 Tab2 导航留给 V7。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V5 分布探索与正态诊断（门禁 M0、M5、M9）

- 分支：`feat/V5-distribution-diagnostics`
- 提交：`d409806e25a3abf5c7e00a9376a1e054111cb441`
- 变更文件：
  - `backend/app/schemas/stats_distribution.py`
  - `backend/app/services/stats_distribution.py`
  - `backend/tests/test_stats_distribution.py`
  - `frontend/src/components/stats/DistributionPanel.vue`
  - `frontend/src/components/stats/__tests__/distributionPanelReset.spec.js`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `135 passed`，总覆盖率 92%，`stats_distribution.py` 93%，
    无 xfail/skip。
  - `npm run verify` → 34 个 Vitest 用例、11/11 SFC、production build
    和 `check:build` 全部通过。
- M5：偏度、超额峰度、P5/P25/P50/P75/P95 与 SciPy / NumPy 对拍；
  直方图与正态拟合曲线、Q-Q 理论分位数与样本分位点对拍通过；
  Q-Q 超 3000 点等距降采样；Shapiro-Wilk 超 5000 点固定种子 42
  无放回抽样；常数列和有效值不足时无 NaN/Inf。
- 发现的算法/业务 Bug：无。
- 遗留问题：接口挂载、Tab2 导航和报告摘要联动留给 V7。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V6 二分类逻辑回归（门禁 M0、M6、M9）

- 分支：`feat/V6-logistic-regression`
- 提交：`0f91572dc826d18d3f3eb14c0c365d9ffd7dfe40`
- 变更文件：
  - `backend/app/schemas/stats_logistic.py`
  - `backend/app/services/stats_logistic.py`
  - `backend/tests/test_stats_logistic.py`
  - `frontend/src/components/stats/LogisticPanel.vue`
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `140 passed`，总覆盖率 92%，`stats_logistic.py` 93%，
    无 xfail/skip。
  - `npm run verify` → 33 个 Vitest 用例、11/11 SFC、production build
    和 `check:build` 全部通过。
- M6：Logit 系数、标准误、Wald z/p、OR 与 95% CI、McFadden
  伪 R²、AIC/BIC 与 statsmodels 对拍；混淆矩阵、ROC/AUC 与
  sklearn.metrics 对拍；0/1、中英文标签和正类回显通过；
  完美分离、奇异矩阵、非二分类 Y、样本不足均友好退化。
- 发现的算法/业务 Bug：无。
- 遗留问题：接口挂载、Tab2 导航和报告摘要联动留给 V7；
  既有大 chunk 警告不在 M6 范围。
- M9：未推送；由协调者在第 2 波完成后统一推送。

### 回执：V7 全链路集成、报告联动与个人提效导出（门禁 M0、M7、M9）

- 分支：`feat/V7-integration-and-export`
- 提交：`780c61a6f241ce72ab66fe8835863ccb2b9f81bc`
- 变更文件：21 个；包括 `routes.py`、`schemas/data.py`、
  `services/exporter.py`、`services/reporter.py`、5 个新统计面板接线、
  9 面板重置测试、报告摘要/复制格式化测试、`StatsTable.vue`、
  `ReportPanel.vue` 与 `client.js`。
- 验收命令与结果：
  - `.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term`
    → `177 passed`，总覆盖率 92%，`exporter.py` 92%，无 xfail/skip。
  - `npm run verify` → 44 个 Vitest 用例、15/15 SFC、production build
    和 `check:build` 全部通过。
- M7：
  - 5 个新接口挂在 `/api/stats/{ttest,contingency,twoway,distribution,logistic}`；
    路由总数 19，原有 13 个路径未删除、未改名。
  - 9 个统计面板按三组接入，`datasetKey` 变化时全部 `emit('result', null)`，
    清除选择和父级摘要。
  - 规则报告含 5 类新统计摘要，用户字符串经 `_escape_md_inline`。
  - `StatsTable.vue` 支持复制 TSV 与 Markdown，Vitest 覆盖通过。
  - `POST /api/export/bundle` 返回合法 ZIP，解压含数据 CSV、
    `diagnostic_report.md`、`stats_summary.json`、`stats_summary.csv` 和
    `cleaning_audit.txt`。
- 发现的算法/业务 Bug：无。
- 遗留问题：既有 Vite 大 chunk 警告约 1.45 MB，不在 M7 阻断范围。
- M9：本地尚未推送；协调者合并后推送 `release/v0.6.0`。

### 回执：V8 发布文档与审计闭环（门禁 M8）

- 分支：`docs/V8-release-docs`
- 提交：`7e1be4da6882f0bf6d7acac7d355d73e6afbf3b6`
- 变更文件：
  - `docs/CURRENT_STATE_AUDIT.md`
  - `CHANGELOG.md`
  - `README.md`
  - `frontend/package.json`
  - `frontend/package-lock.json`
- 验收命令与结果：
  - `backend\.venv\Scripts\python.exe scripts\check_doc_links.py`
    → `PASS: checked=4, missing=0`。
  - OpenAPI 路径与 README API 表 → `actual=19, readme=19`，
    missing 0、extra 0。
  - `npm run verify` → version 0.6.0；44 个 Vitest 用例、15/15 SFC、
    production build 和 `check:build` 全部通过。
- M8：`CURRENT_STATE_AUDIT.md` §11 回填四项 V1 P2，均引用
  `2a12c99` 和真实测试名；`CHANGELOG.md` 新增 `[0.6.0]`；
  `package.json`/`package-lock.json` 均为 0.6.0；README 目录树、
  架构、统计矩阵和 19 个 API 已同步。
- 发现的算法/业务 Bug：无。
- 遗留问题：既有 Vite 主 JS 大 chunk 警告约 1.45 MB，不在 M8 范围。


### 回执：V9 v0.6.0 独立验收（门禁 M0–M9）

- 分支：`qa/V9-acceptance`
- 提交：验收报告、截图与回执提交
- 变更文件：
  - `docs/ACCEPTANCE_REPORT_v0.6.0.md`
  - `docs/images/acceptance-v0.6.0/X12-distribution-qq.png`
  - `docs/images/acceptance-v0.6.0/X12-ttest.png`
  - `docs/images/acceptance-v0.6.0/X12-contingency.png`
  - `docs/images/acceptance-v0.6.0/X12-twoway-anova.png`
  - `docs/images/acceptance-v0.6.0/X12-logistic.png`
  - `docs/images/acceptance-v0.6.0/X12-multisheet-reset.png`
  - `docs/plan/RECEIPTS.md`
- 验收命令与结果：
  - 干净 venv：`pytest -rxs --cov=app --cov-report=term`
    → `177 passed`，xfail/skip 均为 0，总覆盖率 92%，统计模块 88%–93%。
  - `npm run verify` → 15 个 SFC、44 个 Vitest、生产构建与 CSS 门禁通过。
  - X4–X9 独立 SciPy / statsmodels / sklearn 对拍 → 全部通过。
  - X10 无 Key 报告与 ZIP → 新版摘要、HTML 转义和归档结构全部通过。
  - X11 5000 行 GBK 真实脏表 → 上传、清洗、9 个统计接口、报告和 ZIP 全程无 5xx。
  - X13 → README 链接 4/4；API 19/19；审计 SHA 与测试名抽查有效。
  - X14 → GitHub Actions run `47106131830` 四 job 全部 success。
  - X12 → T 检验、卡方、双因素 ANOVA、分布 Q-Q、逻辑回归实机通过并保存截图；
    独立 CDP 浏览器注入两 Sheet XLSX，运行分布诊断后切到“实验二”：
    Sheet 名称正确、分析 8 行、指标选择 `0/2`、运行按钮禁用、可见结果表 0，
    前端 10 个 reset 测试同时通过。
- 发现的算法/业务 Bug：无新增 P0/P1。
- 遗留问题：原生扩展仍受文件 URL 权限限制；CDP 注入已完成同等实机验证。
- 结论：`PASS`。

## v0.7.0

### 回执：U1 设计系统、科研底座与 ECharts 拆包（门禁 U-G1、U-G4、U-G5）

- 分支：`ui/U1-design-system-and-charts`
- 提交：`28d57d423d345225023cf5ad827400a7e8c135c0`
- 变更文件：
  - `frontend/src/style.css`
  - `frontend/vite.config.js`
  - `frontend/src/utils/chartTheme.js`
  - `frontend/src/utils/echarts.js`
  - `frontend/src/components/stats/StatsTable.vue`
  - `frontend/src/components/stats/StatsChartCard.vue`
  - `frontend/src/components/stats/StatsVerdictBanner.vue`
  - `frontend/src/components/stats/shared/statsFormat.js`
  - 对应 `statsFormat.spec.js`、`statsBase.spec.js`、`v1Precision.spec.js`
- 验收命令与结果：
  - `cd frontend; npm run verify` → 16 SFC、10 个测试文件、
    49 个 Vitest 用例、production build 与 `check:build` 全部通过。
  - 专项 Vitest → 3 个测试文件、15 个用例通过。
  - `git diff e79f716..HEAD -- backend/` → 空。
- U-G1：冷灰画布、深靛蓝主色、语义色、`tabular-nums`、细滚动条和
  `.academic-table` 出版级三线表落地。
- U-G4：`fmtInt`、`fmtCi` 已实现；`StatsTable` 支持
  `int/num/p/ci`、首列冻结和横向滚动阴影；`StatsChartCard` 增加全屏模态、
  ESC 关闭、resize 与 PNG 导出。
- U-G5：ECharts 按需注册并拆包；业务主 chunk 从 1,460,049 B 降至
  226,651 B，减少约 84.5%；ECharts vendor 666,324 B，最大 chunk
  满足 ≤ 750 kB。
- 发现的算法/业务 Bug：无。
- 遗留问题：9 个业务面板实际替换整数/CI 格式由 U3 完成。
- 未推送。

### 回执：U4 报告阅读器与流式节流（门禁 U-G6）

- 分支：`ui/U4-report-reader`
- 提交：`58ff23eb02b96c3ed88f322cebdf6abf2a1a3cb1`
- 变更文件：
  - `frontend/src/components/ReportPanel.vue`
  - `frontend/src/components/__tests__/ReportPanel.spec.js`
  - `frontend/src/utils/markdownToc.js`
  - `frontend/src/utils/__tests__/markdownToc.spec.js`
  - `frontend/src/utils/renderMarkdown.js`
  - `frontend/src/utils/__tests__/renderMarkdown.spec.js`
- 验收命令与结果：
  - `cd frontend; npm run verify` → 16 SFC、12 个测试文件、
    55 个 Vitest 用例、production build 与 `check:build` 通过。
  - 专项 Vitest → 3 个测试文件、15 个用例通过。
  - `git diff dc4f3b2..HEAD -- backend/` → 空。
- U-G6：报告区改为 220px 自动 TOC + `max-w-3xl` 论文阅读器，
  操作条固定；空态展示数据来源；流式渲染 100ms 节流且结束立即 flush。
- 安全：标题 id 只在 DOMPurify 消毒后注入，且格式限定 `h-*`；
  原 8 类 XSS 载荷与新增 heading id 安全测试全部通过。
- 发现的 P0/P1 问题：无。
- 遗留问题：最终双视口肉眼验收由 U6 统一执行。
- 未推送。

### 回执：U2 单行 Topbar 与 Tab1 美化（门禁 U-G2、U-G6）

- 分支：`ui/U2-shell-and-ingest`
- 提交：`4a5c01202a9a741f5f5c3b72624ea97d6f2084a2`
- 变更文件：
  - `frontend/src/App.vue`
  - `frontend/src/components/CleanPanel.vue`
  - `frontend/src/components/__tests__/appShell.spec.js`
  - `frontend/src/components/__tests__/CleanPanel.spec.js`
- 验收命令与结果：
  - `cd frontend; npm run verify` → 16 SFC、12 个测试文件、
    51 个 Vitest 用例、production build 与 `check:build` 通过。
  - 专项 Vitest → 3 个测试文件、12 个用例通过。
  - `git diff dc4f3b2..HEAD -- backend/` → 空。
- U-G2：Topbar 固定 `h-14`，品牌、步骤切换、文件/Sheet、行数及后端状态
  同排；Tab2/Tab3 重复返回/下一步横条移除；Tab2 容器放宽至
  `max-w-[1600px]`。
- U-G6：Tab1 欢迎区、双示例卡片、单行 KPI、学术预览表、清洗前后 Diff
  和可折叠日志完成；计数使用 `tabular-nums` 整数。
- 包体：业务主 chunk 207,371 B，最大 ECharts vendor 666,324 B。
- 发现的阻断问题：无。
- 遗留问题：双视口视觉终验由 U6 统一执行。
- 未推送。

### 回执：U3 统计工作台与九面板统一升级（门禁 U-G2、U-G3、U-G4）

- 分支：`ui/U3-stats-workbench`
- 提交：`8591992`
- 变更文件：`AnalysisPanel.vue`、9 个统计面板、
  `shared/autoPreset.js` 与 `shared/__tests__/autoPreset.spec.js`。
- 验收命令与结果：
  - `cd frontend; npm run verify` → 16 SFC、11 个测试文件、
    54 个 Vitest 用例、production build 与 `check:build` 通过。
  - 专项 Vitest → 3 个测试文件、18 个用例通过。
  - `git diff dc4f3b2..HEAD -- backend/` → 空。
- U-G2：Tab2 改为 240px 可折叠左栏 + 右侧主画布，小屏为顶部方法菜单；
  分组筛选收为紧凑条。
- U-G3：3 组 9 方法、运行绿点、选型向导、9 面板统一结论横幅；
  `autoPreset.js` 对 9 类分析提供默认变量/分组，不自动运行且不覆盖用户选择。
- U-G4：T 检验 CI 使用 `fmtCi`；计数列整数格式；Q-Q 图例/轴名与直方图
  双轴留白修复；分组芯片支持完整换行。
- `datasetReset.spec.js` 与 `v1Precision.spec.js` 全部保持通过。
- 发现的 P0/P1 问题：无。
- 遗留问题：双视口视觉终验由 U6 执行。
- 未推送。
