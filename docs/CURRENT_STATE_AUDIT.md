# 现状审计报告 · Dirty Data Savior

> 基线提交：`fdcdc98`（feat: 新增深度统计分析引擎与四模式统计工作台）· 审计日期：2026-12-03
> 方式：只读审计（项目源码改动 0 处；探针脚本全部在仓库外或已删除）· 执行者：lead + 两个只读子代理（统计内核 / 前端）
> 后端运行基线：`python -m uvicorn app.main:app --port 8010`（避开开发端口 8000），全部结论来自真实 HTTP 调用与真实构建产物

## 1. 结论摘要

功能面完成度高、统计内核数值可信；但存在 **3 个 P0** 和一批「静默出错」缺陷，且仓库 **零测试、零 CI**，当前状态不具备验收条件。

| 等级 | 数量 | 性质 |
|---|---|---|
| P0 | 3 | 部署即不可用 / 静默空响应 / 统计量伪正确 |
| P1 | 9 | 特定输入或操作下出错、静默错误、安全问题 |
| P2 | 12 | 体验与技术债 |

最关键三条：
1. **前端没有任何本地 CSS 入口**，样式 100% 依赖 `https://cdn.tailwindcss.com`；`npm run build` 的产物里 CSS 只有 2.63 kB（无 `.flex` `.grid` `.bg-slate-50`），离线/内网/容器部署打开就是裸 HTML。
2. **`/api/report` 的大模型分支在客户端构造阶段抛异常时返回 200 空流**：实测 HTTP 200 + `Transfer-Encoding: chunked` + 0 字节，用户看不到任何提示，也没有兜底报告。
3. **每组只有 1 个观测时 η² 输出 1.0**（`df_within=0`），用户会看到「分组因素解释 100% 变异」，而同一响应里 F 与 p 都是 `null`。

## 2. 审计方法与可复现性

- 后端：`uvicorn app.main:app --port 8010` 后台启动，用 urllib / raw socket 打真实路由；Excel、CSV 边界样本现场构造（含合并表头、前言行、分号/制表符分隔）。
- 前端门禁：`node scripts/check-sfc.mjs`（10 个 SFC 全 OK）；`npm run build` 在系统 `%TEMP%` 下因 esbuild 删除临时文件被宿主沙箱拒绝，改用工作区内 TEMP 后构建成功：638 modules，`dist` JS 1331.42 kB（gzip 443.51 kB）、**CSS 仅 2.63 kB**。
- 统计正确性：新增脚本在仓库外运行，与 statsmodels / scipy / scikit-learn 逐值对拍（回归、ANOVA、Welch 事后 + FDR-BH、Tukey、Kruskal、CLD、Pearson/Spearman、PCA）。
- 性能：200 000 行 × 5 列（16.7 MB）全链路：upload 1.44 s、clean 3.83 s、analyze 0.79 s、pca 0.42 s。

## 3. 规模与形态现状（实测，非估算）

`backend/app` 共 **5 288 行 / 9 个文件**：`stats_engine.py` 1475、`analyzer.py` 1044、`reporter.py` 768、`cleaner.py` 656、`profiler.py` 556、`schemas/stats.py` 365、`schemas/data.py` 260、`api/routes.py` 136、`main.py` 28。

`frontend/src` 共 **4 545 行 / 14 个文件**：`App.vue` 805、`CleanPanel.vue` 507、`DifferencePanel.vue` 431、`AnalysisPanel.vue` 399、`RegressionPanel.vue` 388、`ReportPanel.vue` 386、`PcaPanel.vue` 266、`CorrelationPanel.vue` 261、`StatsChartCard.vue` 162、`StatsTable.vue` 123、`buildStatsSummary.js` 190、`client.js` 115、`statsFormat.js` 104、`main.js` 3。

接口 13 个：`GET /api/health`、`POST /api/upload`、`POST /api/switch-sheet`、`POST /api/samples/{name}`、`POST /api/clean`、`GET /api/download/{file_id}`、`GET /api/analyze/{file_id}`、`POST /api/analyze/custom`、`POST /api/stats/{regression,difference,correlation,pca}`、`POST /api/report`。

工程面：无 `tests/`、无 pytest/vitest 配置、无 `.github/`；`README.md` 165 行引用的 `docs/demo.gif` 不存在，目录树未覆盖 5 个 stats 面板；`backend/tmp/` 只写不删（实测 42 个文件 / 2.22 MB，横跨 11-28 至 12-03）；`frontend/package-lock.json` 存在但 `frontend/Dockerfile:6-7` 只 COPY `package.json` 后 `npm install`。

## 4. P0 · 交付阻断

### P0-1 前端无任何本地 CSS 入口，样式完全依赖 Tailwind Play CDN

- 证据：`frontend/src/main.js` 全文 3 行，不 import 任何 `.css`；`frontend/src/**/*.css` 为空；`frontend/index.html:8` 是唯一样式来源 `<script src="https://cdn.tailwindcss.com"></script>`。
- 构建实测：`dist/assets/index-*.css` 仅 2.63 kB，且 `has .flex=False / .grid=False / .bg-slate-50=False` —— 产物里只有组件 scoped 样式，工具类一个都没有。
- 根因：`frontend/vite.config.js:7` 接了 `@tailwindcss/vite`，但 v4 插件只处理「被 import 且含 `@import "tailwindcss"` 的 CSS 文件」；没有 CSS 入口 = 构建期不生成任何工具类。
- 加重项：CDN 提供 Tailwind **v3**，源码用了 **13 处 v4 专有类**（`shadow-2xs` / `shadow-xs`：`App.vue:4,35,67,101,219,231,570,614`、`ReportPanel.vue:72`、`CorrelationPanel.vue:41,42`、`AnalysisPanel.vue:170`、`DifferencePanel.vue:48`）：联网时这些 class 静默失效（无阴影层级），离线时全部样式消失。
- 修复：新增 `frontend/src/style.css`（`@import "tailwindcss";`）并在 `main.js` 首行引入；删除 CDN script；把 10 处 v4 类纳入构建校验。

### P0-2 `/api/report` 大模型分支：客户端构造异常导致 200 空流，无提示无兜底

- 证据：设 `LLM_API_KEY` 为占位值、`LLM_BASE_URL=http://127.0.0.1:9/v1`，raw socket 请求返回 `HTTP/1.1 200 OK` + `content-type: text/plain; charset=utf-8` + `Transfer-Encoding: chunked` + **0 字节正文**；urllib 侧表现为 `IncompleteRead(0 bytes read)`。
- 根因：`backend/app/services/reporter.py:733` 的 `AsyncOpenAI(...)` 位于 `try`（:739）之外，构造期异常直接冒泡出生成器；FastAPI 已发出 200 头，因此无法再表达错误。
- 实测触发的具体异常：`httpx.InvalidURL: Invalid port: ':1]'`，来源是本机 `NO_PROXY=localhost,127.0.0.1,::1,[::1]` 中的方括号 IPv6 项（httpx 解析代理排除列表时报错）——即「Windows + Clash 类代理环境」的常见配置。清空代理环境变量后，同一路径恢复为「⚠️ 大模型 API 调用异常（APIConnectionError）+ 应急兜底报告 2503 字符」，说明兜底逻辑本身是对的，只是被 try 覆盖范围漏掉了。
- 影响：任何 `LLM_BASE_URL` 写法错误、证书/端口异常、代理拦截都会让报告页空白，且日志里只有一条未处理异常。
- 修复：把 client 构造纳入 try；或在流开始前做一次极轻量的可用性校验（失败即输出提示 + 规则兜底），保证「已发出 200」之后永远有内容。

### P0-3 每组仅 1 个观测时 η² 输出 1.0（统计量伪正确）

- 位置：`backend/app/services/stats_engine.py:1024-1050`。`ss_within=0` ⇒ `ss_total=ss_between` ⇒ `eta_squared = ss_between / ss_total = 1.0`；同一响应中 `f_stat=None`、`p_value=None`、`df_within=0`。
- 触发场景：脏数据里「有分组列、每组只有 1 行」极为常见（正是本项目目标用户的数据形态）。
- 影响：用户读到「分组因素解释了 100% 的变异」，而实际上根本做不了方差分析。
- 修复：`stats_engine.py:1034` 的 `if ss_total > 0` 增加 `df_within >= 1` 守卫，否则走 else 只输出 note。

## 5. P1 · 特定输入或操作下出错 / 静默错误 / 安全问题

### P1-1 CSV 解析层脆弱：前言行直接 400，分号/制表符分隔静默塌成 1 列
- `profiler.py` 的 `read_dataframe_with_meta` 固定 `header=0` 且不嗅探分隔符。实测：`项目：…/导出时间：…/单位：…/区域,温度,湿度,光照` 这类中文导出常见前言 → `400 CSV 文件解析失败… Error tokenizing data. C error: Expected 1 fields in line 4, saw 4`；`区域;温度;湿度` → 200 但只有 1 列（整行当表头，其余全塞进同一列）；制表符同理。
- 影响：产品名是「脏数据救星」，却在最典型的脏 CSV 上失败或静默产出单列。

### P1-2 Excel 合并表头被展开成垃圾列名，真表头沉入数据行
- `profiler.py:202-209` 把 `merged_cells` 用左上角值回填。实测 A1:D1 合并为大标题的工作表：列名变成「标题」「标题_2」「标题_3」「标题_4」，真正的表头 `区域,温度,湿度,光照` 成为第 1 行数据（rows 7 / cols 4），且 4 列全被判 `group`。

### P1-3 整数编码的分组列被判 numeric，`/api/analyze` 一条组间检验都不做
- `profiler.py:297-328`：数值分支先 `return "numeric"`，`is_group_keyword` 只用于抑制 `replicate_id`。实测 `infer_column_role("分组", int64 1/1/2/2/3/3) = numeric`；`analyzer.run_group_significance_tests` 只遍历 categorical 列 ⇒ 无任何检验、无任何提示。

### P1-4 规律循环的整数因子被误判 `replicate_id` 并剔除
- `profiler.py:310-326` 的启发式：`[1,2,3,1,2,3]` 形态的 `dose` / `level` 列被判 `replicate_id` 并从分析中剔除，实验因子静默消失；同列 `[1,1,2,2,3,3]` 才判 numeric。零提示。

### P1-5 未执行的比较被标成「ns」，note 计数失真
- `stats_engine.py:108-109`：`_sig_label(None)` 返回 `"ns"`；`:1128-1140` 占位行的初始 `sig_label` 也是 `"ns"`；`:1166-1168` 的 note 用 `len(comparisons)` 计数。实测对照组某组 n<2 时得到 `{'p_value': None, 'p_adj': None, 'sig_label': 'ns'}` 与 note「共执行 2 次…比较」，而实际只跑了 1 次。
- 口径冲突旁证：`analyzer.py:40-50` 的 `_p_to_sig_label(None)` 返回 `"-"`，前端 `DifferencePanel.vue:294` 也按 `null` 显示 `—`。

### P1-6 `/api/analyze` 的相关系数把「无法计算」伪造成 0.0
- `analyzer.py:179-215`：配对不足、零方差、取值失败三条路径统一 `val = 0.0`，且 `AnalyzeResponse` 无 warnings 字段承载原因。实测常量列 → `[[1.0,0.0,-1.0],[0.0,1.0,0.0],[-1.0,0.0,1.0]]`，与真实「完全无关」不可区分。
- 同一仓库里 `stats_engine.run_correlation`（:1182-1322）口径是对的（`None` + warning），两处实现不一致。

### P1-7 `/api/analyze` 全链路是死代码，报告里的 `analyzed_rows` 恒为 0
- `App.vue:732` 的 `onDataAnalyzed` 定义后没有任何模板绑定；`client.js:87/95` 的 `analyzeDataFile` / `customAnalyzeDataFile` 无调用点（全仓 grep 仅定义行命中）⇒ `analysisResult` 恒为 `null`。
- 后果：`ReportPanel` 提交 `analysis_result: null` ⇒ `reporter.build_compact_summary` 的 `descriptive_statistics` / `strong_correlations_gt_0_5` / `linear_regressions` / `hypothesis_testing` 全为空；`:424` 的 `analyzed_rows` 退化为 0，未清洗时报告正文会写「直接基于原始数据（共 **0** 行）」。

### P1-8 报告 `v-html` 无消毒，XSS 可由恶意列名经清洗日志注入
- `ReportPanel.vue:131/183`：`marked.parse(markdownText)` 直出 `v-html`；marked 实测 12.0.2（v8 起不再内置 sanitize），`dompurify` 未安装。
- 注入面：`reporter.py:498` 把清洗日志原样内联、`:470` 内联 `filename`，而 `cleaner.py:283/540/565` 的日志直接拼列名。上传 `<img src=x onerror=...>` 作列名 + 清洗 + 生成报告即可执行（无 API Key 的规则引擎同样成立）。

### P1-9 切换 Excel Sheet 不改变 `file_id`，下游面板陈旧结果串台
- `profiler.py:512` 的 `switch_excel_sheet` 复用同一 `file_id`；`App.vue:794-803` 只重置 `cleanData/analysisResult/statsResults` 与 `cleanVersion`，`fileId` 不变。
- `AnalysisPanel.vue:407-414` 只在 `fileId` 变化时清分组与结果；四个子面板 watch 的键是 `[fileId, groupCol, groups]`（`RegressionPanel.vue:415-422`、`DifferencePanel.vue:457-464`、`CorrelationPanel.vue:275-282`、`PcaPanel.vue:285-292`），切表时三者都不变 ⇒ 旧表数字继续渲染、徽章仍亮、旧结果仍进报告摘要。
- 同源缺陷：`selectedGroupCol` 残留旧列名时，请求仍带旧列 → `stats_engine.py:194-198` 返回 400「指定的分组列 … 在数据表中不存在」，界面持续报错直到手动重选。

## 6. P2 · 体验与技术债

- `check-sfc.mjs` 孤立：`package.json` scripts 无 check-sfc，`@vue/compiler-sfc` 未声明（靠 `@vitejs/plugin-vue` 传递依赖提升），构建与 CI 都不会跑。
- 折叠态导出可能得到空白图：`StatsChartCard.vue:31` 容器 `v-show`，`:120-130` 导出时 `ensureChart()` 对 `display:none` 容器 init（0×0），`getDataURL` 产物为空。
- 无 `ResizeObserver`：`StatsChartCard.vue:163` 只挂 window resize，父容器宽度变化不触发 `chart.resize()`。
- 流式报告 O(n²) 重解析：`ReportPanel.vue:183` computed 每次增量都对全文 `marked.parse`（后端打点 18 字符/15 ms），长报告未闭合表格/代码块会中途闪烁。
- 「已选 0 / N 组」语义陷阱：`AnalysisPanel.vue:308` 空数组等于全部分组。
- 子面板清空只清本地不发 `emit('result', null)`，父级徽章与报告摘要脱钩。
- `/api/analyze` 的检验静默丢弃无告警通道（`analyzer.py:244-253/267-268/288-289`，`AnalyzeResponse` 无 warnings 字段）。
- n=1 组的标准差写成 0.0（`stats_engine.py:582`、`analyzer.py:587`），误差棒会画成 0。
- 数值分组列 `astype(str)` 后回显 `['1.0','2.0']`，前端回传 `['1']` 得 400（`stats_engine.py:202`）。
- PCA 保留零方差列，输出 eigenvalue=0.0 的伪主成分（`stats_engine.py:1377-1391`，`varying` 算而未用）。
- 无对照组时 `posthoc.method` 为空串、`comparisons` 为空，只靠 warnings 文本（`stats_engine.py:1074-1083/1164-1168`）；重复 `feature_xs` 静默去重。
- 工程债：`requirements.txt` 全 `>=` 无锁；`main.py:15-18` CORS `allow_origins=["*"]` 且 `allow_credentials=True`（规范下互斥）；无上传大小上限；`async def` 路由内跑同步 pandas/scipy（20 万行清洗 3.83 s 会阻塞事件循环）；`reporter.py:254/268` 与 `:261/275` 的 `_fmt_pct` / `_fmt_num` 各重复定义两次；后端镜像无 HEALTHCHECK、非 root、未开 workers。

## 7. 经复核确认正确的部分（避免误伤）

- 统计内核数值与参考实现逐值一致：OLS 系数/R²/adj·R²/F/VIF、Welch 事后 + BH-FDR、Tukey（含**非字母序输入**的配对映射）、Kruskal、η² 定义、Pearson/Spearman、PCA（`components_.T × sqrt(eigenvalue)`，未犯「未标准化直接 PCA」）、Piepho 插入-吸收 CLD（7 种结构 0 违约）。
- 数值卫生到位：`sanitize_json` + `_safe_float` 把 NaN/Inf 统一转 None，20+ 恶意载荷响应均无非法 JSON，`response_model` 全部通过。
- 路径穿越已消毒：`Path(file_id).name`，`../../etc/passwd` → 404。
- 流式代理配置正确：`nginx.conf:17-28` 的 `proxy_buffering off` / `proxy_cache off` / `chunked_transfer_encoding on` / `proxy_read_timeout 180s`；Vite 代理一致。
- 大文件可用：20 万行上传 1.44 s、清洗 3.83 s、分析 0.79 s、PCA 0.42 s。
- ECharts 生命周期基本正确：init/dispose 成对、3× 导出、空态遮罩不崩溃。
- 分组清洗（group_wise）实测行为与日志一致：70→65 行、12 缺失清零、IQR 组内各列独立截断；三组样例 CLD 字母分离正确（`C_强化组:a / B_标准组:b / A_对照组:c`）。

## 8. 与 `docs/ROADMAP_TO_ACCEPTANCE.md` 的差异

- 基线数字：该文档 0.1 节的规模（后端约 5 300 行、前端约 4 100 行）与实测（5 288 / 4 545）基本吻合，可直接沿用。
- **该文档的 G4 门禁拦不住 P0-1**：`npm run build` 成功、`check-sfc` 通过都无法发现「产物里没有工具类」。建议 G4 增加「`dist` 内 CSS ≥ N kB 且包含 `.flex` / `.bg-slate-50` 等关键 utility」（或直接断言不存在 CDN script）。
- 该文档未列出本次新发现的 P0-2（报告空流）、P0-3（η²）、P1-1/P1-2（解析层）、P1-5/P1-6（静默伪造显著性/相关系数）、P1-8（XSS）、P1-9（切表串台）。T4「工程加固」应扩为「解析层健壮性 + 上传上限 + tmp TTL」。

## 9. 建议修复顺序（按投入产出）

1. **P0-1** 补 CSS 入口 + 移除 CDN + 修 13 处 v4 类 —— 一条链恢复「可部署」。
2. **P0-3 / P1-5 / P1-6** 统计口径守卫（三处小改 + 与 scipy/statsmodels 的对拍回归）。
3. **P0-2** client 构造移入 try，保证 200 之后必有内容。
4. **P1-8** 报告统一 sanitize（前端 DOMPurify 或后端转义）。
5. **P1-1 / P1-2 / P1-3 / P1-4** 解析层：分隔符嗅探、header 探测、合并表头还原、分组列语义。
6. **P1-9 / P1-7** 前端失效键改为 `file_id#sheet`；决定 `/api/analyze` 是接回还是下线。
7. 测试与 CI：把本次对拍脚本固化为 `backend/tests/`，`check-sfc` 挂进 scripts，补 `dist` CSS 断言。

## 10. 环境备注

- 审计机 Python 3.12.7（Anaconda，依赖全局安装：fastapi 0.165.0 / pandas 2.3.0 / scipy 1.15.1 / statsmodels 0.14.4 / sklearn 1.6.1），Node 26.8.2；`backend/.venv` 与 `backend/.env` 均不存在，因此报告链路实测走的是「演示模式」与「构造 key」两条路径。
- 宿主限制（非项目缺陷）：esbuild 在系统 `%TEMP%` 下删除临时文件被拒（需把 TEMP 指到工作区才能构建）；python 子进程写系统临时目录报 `PermissionError [WinError 5]`。

## 11. 处置状态（v0.5.1 回填，v0.6.0 更新）

状态口径：✅ 已修；⏸ 延后（部分完成也归入此项，并在备注中说明）；❎ 不修。提交 SHA 均从本地 Git 历史核实，测试名称均对应当前测试文件。v0.6.0 已关闭与科研精度直接相关、或可在同一图表生命周期修复的 P2；仍未处理的 P2 继续保留延后状态。

| 编号 | 标题 | 状态 | 修复提交 | 回归测试（文件::用例） | 备注 |
|---|---|---|---|---|---|
| P0-1 | 前端缺少本地 Tailwind CSS 入口 | ✅ 已修 | `e910ab0` | `frontend/scripts/check-build.mjs`（CSS utility 与 CDN 断言） | 已新增本地 CSS 入口、移除 Play CDN，并纳入 `npm run verify` |
| P0-2 | LLM 客户端构造异常导致 200 空流 | ✅ 已修 | `7a37b5a` | `backend/tests/test_reporter.py::test_report_llm_failure_falls_back_to_markdown` | 客户端构造和调用异常统一进入规则报告兜底 |
| P0-3 | 每组仅 1 个观测时 η² 伪值为 1.0 | ✅ 已修 | `5d6fb07` | `backend/tests/test_stats_difference.py::test_single_observation_each_group_has_no_eta_squared` | `df_within=0` 时不再计算 η² |
| P1-1 | CSV 前言与替代分隔符解析失败 | ✅ 已修 | `e8f057a` | `backend/tests/test_profiler.py::test_read_csv_with_preamble_and_semicolon_delimiter` | 支持常见前言行和分号等替代分隔符 |
| P1-2 | Excel 合并标题被当作表头 | ✅ 已修 | `25d33fc` | `backend/tests/test_profiler.py::test_excel_merged_title_is_not_treated_as_header` | 跳过合并标题并重新识别真实表头 |
| P1-3 | 整数编码分组列被判为数值列 | ✅ 已修 | `1a83284` | `backend/tests/test_profiler.py::test_infer_column_role_keeps_integer_group_column_as_group` | 分组关键词优先于数值类型推断 |
| P1-4 | 循环整数实验因子被误删为重复编号 | ✅ 已修 | `ff72e6b` | `backend/tests/test_profiler.py::test_infer_column_role_does_not_drop_repeated_integer_factor` | 命名实验因子不再被自动剔除 |
| P1-5 | 未执行比较被标为 `ns`，FDR 与计数失真 | ✅ 已修 | `8268954` | `backend/tests/test_stats_difference.py::test_control_group_fdr_only_counts_and_adjusts_executed_comparisons` | 未执行比较使用 `null`/`"-"`，FDR 仅校正实际执行的比较 |
| P1-6 | 无法估计的相关系数被伪装为 0.0 | ✅ 已修 | `8268954` | `backend/tests/test_sanitize_and_analyzer.py::test_default_analysis_api_keeps_unestimable_correlations_null` | 相关单元改为 `null`，对角线保持 1.0，并返回原因 |
| P1-7 | `/api/analyze` 未接入报告，行数恒为 0 | ✅ 已修 | `72da77a` | `backend/tests/test_api_e2e.py::test_default_analysis_drives_report_without_deep_statistics`；`frontend/src/composables/__tests__/useDefaultAnalysis.spec.js` | 体检和清洗后自动分析，报告字段计数与行数使用真实默认分析结果 |
| P1-8 | 报告 Markdown 未经消毒直接进入 `v-html` | ✅ 已修 | `2a06a64` | `backend/tests/test_reporter.py::test_rule_report_escapes_user_controlled_markdown`；`frontend/src/utils/__tests__/renderMarkdown.spec.js` | 后端转义用户可控文本，前端 DOMPurify 消毒 Markdown HTML |
| P1-9 | 切换 Sheet 后旧统计结果串台 | ✅ 已修 | `b9dd263` | `frontend/src/components/stats/__tests__/datasetReset.spec.js::clears group selection, panel results, and upstream badges when datasetKey changes` | `datasetKey` 包含 Sheet 身份；旧请求响应与面板状态均失效 |
| P2-1 | `check-sfc.mjs` 孤立且编译器为传递依赖 | ⏸ 延后 | `e910ab0` | `frontend/scripts/check-sfc.mjs` | `check:sfc` 已接入 `verify`/CI；`@vue/compiler-sfc` 仍未显式声明，列入 §7 |
| P2-2 | 折叠态导出可能得到空白图 | ✅ 已修 | `2a12c99` | `frontend/src/components/stats/__tests__/v1Precision.spec.js::expands a collapsed chart and exports a rendered PNG` | 导出前临时展开并等待 `nextTick`/动画帧与 `resize`，确保容器具备非零尺寸后再取 PNG |
| P2-3 | 缺少 `ResizeObserver` 自动重排 | ✅ 已修 | `2a12c99` | `frontend/src/components/stats/__tests__/v1Precision.spec.js::expands a collapsed chart and exports a rendered PNG` | `StatsChartCard.vue` 监听父容器尺寸变化并触发 `chart.resize()`；既有 window resize 监听保留 |
| P2-4 | 流式报告每次增量全文重解析 | ⏸ 延后 | — | — | 不影响安全边界，列入 §7 |
| P2-5 | “已选 0 / N 组”等于全部分组的语义陷阱 | ⏸ 延后 | — | — | 本轮未处理，列入 §7 |
| P2-6 | 子面板清空后未同步父级徽章/摘要 | ✅ 已修 | `b9dd263` | `frontend/src/components/stats/__tests__/datasetReset.spec.js::clears group selection, panel results, and upstream badges when datasetKey changes` | Sheet 切换时四个子面板发出 `null` 并清理父级汇总 |
| P2-7 | `/api/analyze` 静默丢弃检验且无告警通道 | ✅ 已修 | `8268954` | `backend/tests/test_stats_difference.py::test_control_group_fdr_only_counts_and_adjusts_executed_comparisons`；`backend/tests/test_sanitize_and_analyzer.py::test_default_analysis_api_keeps_unestimable_correlations_null` | 新增 `warnings`，覆盖样本不足、零方差和相关系数无法估计等路径 |
| P2-8 | n=1 组的标准差写成 0.0 | ✅ 已修 | `2a12c99` | `backend/tests/test_stats_difference.py::test_group_descriptives_return_null_sd_for_singleton` | 单例组 `sd`/`se` 返回 `null`，跳过比较的 warning 明确包含 `n<2` |
| P2-9 | 数值分组列回显 `1.0` 而回传 `1` 导致 400 | ✅ 已修 | `2a12c99` | `backend/tests/test_stats_difference.py::test_group_filter_normalizes_integer_float_labels`；`backend/tests/test_stats_difference.py::test_difference_api_accepts_integer_string_groups` | 整数值浮点分组标签规范化为字符串整数；真实 API 传 `["1","2"]` 返回 200 |
| P2-10 | PCA 保留零方差列产生伪主成分 | ✅ 已修 | `2a12c99` | `backend/tests/test_stats_correlation_pca.py::test_pca_handles_nan_and_constant_column_without_nonfinite_output` | 估计前剔除零方差列并返回列名 warning；不再输出 `eigenvalue=0` 的伪主成分 |
| P2-11 | 无对照组事后比较为空且重复因子静默去重 | ⏸ 延后 | `8268954` | — | R1 已为样本不足比较补充 warning；对照组结构和重复因子去重仍待 §7 处理 |
| P2-12 | 依赖、CORS、上传、事件循环与镜像工程债 | ⏸ 延后 | `3c6294c`；`7a37b5a` | `backend/tests/test_config.py`；`backend/tests/test_hardening.py`；`backend/tests/test_storage.py` | 已补锁文件、上传上限、可配置 CORS、TTL、file_id 校验和格式化去重；同步 pandas/scipy 线程池与镜像 HEALTHCHECK/非 root 等仍待 §7 |
