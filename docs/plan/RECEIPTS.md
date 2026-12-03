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
