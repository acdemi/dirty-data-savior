# Dirty Data Savior v0.7.0：前端体验与视觉全面重构 · 路线图、验收门禁与 Agent Prompts

> 版本：v1.0 · 制定日期：2026-12-03 · 基线：`master` / `main` = `80f6dcf`（PR #1 已合并 v0.6.0）
>
> 目标：在不改动后端统计内核与 API 契约的前提下，对前端进行**结构级易用性与美学重构**，将当前“上下堆叠的表单卡片页”升级为**科研工作台级应用（JASP / Prism × Linear 风格）**，并顺手解决 v0.6.0 截图中暴露的 5 类视觉/格式瑕疵与 1.45 MB 主包体积问题。
>
> 工程基础约定沿用 [`ROADMAP_TO_ACCEPTANCE.md` §1](./ROADMAP_TO_ACCEPTANCE.md) 与 [`ROADMAP_V0.6.md` §1](./ROADMAP_V0.6.md)。

---

## 0. 本轮要解决的真实痛点（来自 v0.6.0 实机截图）

1. **顶部纵向堆叠过重**：Sticky Header + 重复的“返回/下一步”横条 + 3×3 九宫格（占半屏）+ 分组筛选卡片 + 参数卡片，运行后必须滚动两屏才能看到结果。
2. **图表标签打架**：Q-Q 图图例压住 Y 轴标题“样本分位数”，X 轴标题“理论分位数”被右侧裁切；直方图右下角刻度与轴名重叠。
3. **科研排版细节粗糙**：计数列显示 4 位小数（`n = 67.0000`、`缺失 = 4.0000`）；Mann-Whitney U 的 95% CI 显示 `[-∞, ∞]`；分组芯片被截成 `A_对...`；宽表右侧列被截断且无滚动提示。
4. **视觉缺乏统一设计语言**：9 个面板配色、按钮风格、卡片间距各自为政，缺少“一眼看懂统计结论”的视觉锚点。
5. **包体与流式体验**：全量引入 ECharts 导致主 JS chunk 达 1.45 MB；流式报告每次增量全量重解析 Markdown 偶有闪烁（审计 P2-4）。

---

## 1. v0.7.0 验收门禁（全部满足才算 PASS）

**回归门禁（不能倒退）**
- **U0-a**：后端代码**零破坏性变更**（原则上不改后端；若确需微调，必须说明理由），后端全量 `pytest` 仍保持 177+ passed、覆盖率 ≥ 92%。
- **U0-b**：`cd frontend; npm run verify` 退出码 0（全部 SFC、Vitest、production build、`check:build` 通过），且所有现有前端测试（44+）继续通过。
- **U0-c**：DOMPurify XSS 防护、多 Sheet `datasetKey` 全量重置、9 面板报告摘要联动、TSV/Markdown 复制、ZIP 打包导出全部保持正常。
- **U0-d**：**不引入重型 UI 组件库**（如 Element Plus / Ant Design Vue），继续基于 Tailwind CSS v4 + 自定义 Design Token。

**UI / UX 与工程门禁**

| 编号 | 门禁 | 可执行判据 |
|---|---|---|
| **U-G1** | 视觉与设计系统 | `style.css` 定义统一语义 Token（冷灰画布 `#F6F7F9`、克制深靛蓝主色、显著性语义色、全局数字 `tabular-nums`）；三线表符合学术规范（顶底 1.5px、表头 1px、无竖线、首列冻结、宽表有横向滚动阴影提示） |
| **U-G2** | 布局减负 | ① 顶部仅保留单行精简 Topbar（高度 ≤ 60px），彻底移除页面内重复的“返回上一步 / 前往第三步”横条；② Tab2 改为**左侧可折叠方法栏（220–250px）+ 右侧主画布**，在 `1440×900` 桌面视口下，运行 T 检验或分布诊断后**首屏可见参数区 + 结论横幅 + 核心表头** |
| **U-G3** | 9 面板统一骨架与智能预填 | 9 个面板全部采用“紧凑参数条 → `StatsVerdictBanner` 一句话结论卡 → 出版级 `StatsTable` → 双列 `StatsChartCard`”；切到未运行面板时按字段角色自动预填默认变量；分组筛选条不再把 `A_对照组` 截断成 `A_对...` |
| **U-G4** | 细节缺陷清零 | ① 全部计数类列（`n`、`缺失`、频数、样本量）显示整数，不带 `.0000`；② 非有限或无意义 CI（如 Mann-Whitney U 的 `[-∞, ∞]`）统一显示 `—`；③ Q-Q 图、直方图及其他图表均无图例压轴名、无轴名裁切；④ 图表卡片支持**全屏放大弹窗查看** |
| **U-G5** | ECharts 统一主题与拆包 | 抽离 `src/utils/chartTheme.js`（Okabe-Ito 色盲友好学术配色 + 统一 grid/legend 留白）；改为 ECharts 按需引入 + Vite `manualChunks` 拆包，**业务主 chunk（非 echarts vendor）≤ 350 kB，单个 JS chunk 显著小于 1.45 MB（目标 ≤ 750 kB）** |
| **U-G6** | Tab1 & Tab3 体验升级 | ① Tab1 清洗前后采用直观 Diff 对比条与更清晰的体检 KPI；② Tab3 报告区采用**左侧自动 TOC 大纲（点击跳转）+ 右侧论文级阅读器 + 右上角固定操作条**，流式渲染增加节流防闪烁 |
| **U-G7** | 响应式与无错 | 在 `1440×900` 和 `1280×800` 两种视口下实机浏览器抽查全部 3 个 Tab 和代表性统计面板，Console 0 error、无明显横向溢出或文字重叠 |
| **U-G8** | 文档与远程 CI | 版本升至 `0.7.0`，更新 `CHANGELOG.md`、替换 `README.md` 截图为新版 UI、回填审计 P2-4；推送 `release/v0.7.0` 后 GitHub Actions 4 个 job 全绿 |

---

## 2. 增量防冲突约定

1. **后端只读原则**：本轮 U1–U5 **不得修改 `backend/` 目录**（如发现 `[-∞, ∞]` 等由后端产生的值，先在前端格式化层兜底为 `—`，并将线索记入回执）。
2. **文件边界（防冲突）**：
   - **U1（第 1 波）** 拥有：`frontend/src/style.css`、`frontend/vite.config.js`、`frontend/src/utils/chartTheme.js`（新建）、`frontend/src/utils/echarts.js`（新建按需注册入口）、`frontend/src/components/stats/StatsTable.vue`、`frontend/src/components/stats/StatsChartCard.vue`、`frontend/src/components/stats/StatsVerdictBanner.vue`（新建）、`frontend/src/components/stats/shared/statsFormat.js`。
   - **U2（第 2 波，与 U4 并行）** 拥有：`frontend/src/App.vue`、`frontend/src/components/CleanPanel.vue`。
   - **U3（第 2 波，与 U2/U4 并行）** 拥有：`frontend/src/components/stats/AnalysisPanel.vue` 及 9 个 `*Panel.vue`、新建 `frontend/src/components/stats/shared/autoPreset.js`（智能预填纯函数 + 单测）。
   - **U4（第 2 波，与 U2/U3 并行）** 拥有：`frontend/src/components/ReportPanel.vue`、新建 `frontend/src/utils/markdownToc.js`（大纲提取纯函数 + 单测）。
3. **分支与推送**：本地分支 `ui/U1-...` 到 `qa/U6-acceptance`，由协调者 `git merge --no-ff` 进本地 `main`；仅协调者推送 `git push origin main:release/v0.7.0`，**严禁推送 `master`**。
4. **回执**：追加到 `docs/plan/RECEIPTS.md` 的 `## v0.7.0` 小节。

---

## 3. 任务波次与依赖

```mermaid
flowchart LR
    U1["U1 设计系统·科研底座·ECharts拆包"] --> U2["U2 顶部框架与Tab1美化"]
    U1 --> U3["U3 Tab2左侧栏与9面板统一重构"]
    U1 --> U4["U4 Tab3报告阅读器与TOC"]
    U2 --> U5["U5 文档与新版截图同步"]
    U3 --> U5
    U4 --> U5
    U5 --> U6["U6 视觉与交互独立验收+CI"]
```

| ID | 任务 | 依赖 | 波次 | 预估 | 门禁 |
|---|---|---|---|---|---|
| U1 | 设计系统 Token + 出版级三线表 + 统一图表主题/全屏放大 + ECharts 拆包 | — | 第 1 波 | 1 天 | U-G1 U-G4 U-G5 |
| U2 | 单行 Topbar 主框架 + Tab1（接入/体检/清洗 Diff）美化 | U1 | 第 2 波（并行） | 1 天 | U-G2 U-G6 |
| U3 | Tab2 左栏导航 + 紧凑分组筛选 + 9 面板统一骨架 + 智能预填 + 细节 Bug 修复 | U1 | 第 2 波（并行） | 1.5–2 天 | U-G2 U-G3 U-G4 |
| U4 | Tab3 报告阅读器（左侧 TOC 大纲 + 右侧排版 + 流式节流） | U1 | 第 2 波（并行） | 1 天 | U-G6 |
| U5 | 版本 0.7.0 + CHANGELOG + README 新版截图替换 + 审计回填 | U2 U3 U4 | 第 3 波 | 0.5 天 | U-G8 |
| U6 | 独立视觉/交互验收（1440×900 & 1280×800）+ 远程 CI | U5 | 第 4 波 | 0.5–1 天 | U0–U-G8 |

---

## 4. 协调者 Prompt

```text
你是 Dirty Data Savior v0.7.0（前端大改）的交付协调者。仓库：E:\knowledge_database\files\dirty-data-savior。
任务说明书：docs/ROADMAP_V0.7_UI.md（下称"计划"）。请先完整阅读计划，并确认本地 main 位于 80f6dcf 之上。

职责：
1. 按计划 §3 波次派发：
   - 第 1 波派发 U1；合并通过后再并行派发第 2 波 U2、U3、U4（严守 §2 文件边界，零冲突）。
   - 第 3 波派发 U5；第 4 波派发 U6。
   派发时附上对应任务的 Prompt 原文与 §2 增量约定。
2. 每收到一份回执，亲自运行验收命令（至少 `cd frontend; npm run verify` 与涉及的 vitest），
   确认未改动 backend/，通过后 `git merge --no-ff` 进本地 main 并更新计划 §7 进度表。
3. 推送策略：第 2 波全部合并后与 U6 合并后，各推送一次 `git push origin main:release/v0.7.0`
   （严禁推送 master），用 `gh run list --branch release/v0.7.0` 验证 4 个 CI job 全绿。
4. U6 判定 PASS 且远程 CI 全绿后，向用户提交总结：U0–U-G8 门禁状态、构建包体前后对比、
   新版核心截图路径、远程 CI URL、建议的 PR（release/v0.7.0 → master）标题与描述。
```

---

## 5. 任务详情与 Prompts

### U1 设计系统 Token、科研底座组件与 ECharts 拆包

**目标**：先打好统一的视觉底座、图表主题与拆包架构，让第 2 波 3 个并行任务开箱即用。

**工作内容**
1. **`frontend/src/style.css`**：
   - 定义现代浅色科研风 Design Token（`@theme` / CSS 变量）：画布背景 `#F6F7F9`、卡片纯白 `#FFFFFF`、细边框 `#E2E8F0`、主色深靛蓝 `#3730A3` / `#4F46E5`、语义色（显著绿 `#059669`、提示琥珀 `#D97706`、错误玫瑰 `#DC2626`）。
   - 全局数值实用类 `.tabular-nums`（`font-variant-numeric: tabular-nums;`），以及精致的细滚动条样式。
   - 出版级三线表样式（`.academic-table`：表顶 `1.5px solid #1E293B`，表头底 `1px solid #334155`，表底 `1.5px solid #1E293B`，无竖边框，紧凑行高与悬停高亮）。
2. **ECharts 按需引入 + 统一科研主题**：
   - 新建 `frontend/src/utils/echarts.js`：使用 `echarts/core` 仅注册项目实际用到的图表（`BarChart`, `LineChart`, `ScatterChart`, `BoxplotChart`, `HeatmapChart`, `CustomChart`）与组件（`TitleComponent`, `TooltipComponent`, `GridComponent`, `LegendComponent`, `VisualMapComponent`, `DataZoomComponent`, `MarkLineComponent`, `MarkPointComponent`）及 `CanvasRenderer`。
   - 新建 `frontend/src/utils/chartTheme.js`：导出 Okabe-Ito 科研调色板 `SCI_PALETTE`、统一基础 option 构造器 `withSciChartDefaults(option)`（安全 `grid` 留白：`top: 44, right: 28, bottom: 48, left: 60, containLabel: true`；图例默认放顶部 `top: 6` 且不与轴标题冲突；统一坐标轴 `nameLocation: 'middle'` 与 `nameGap` 防裁切）。
   - `frontend/vite.config.js`：配置 `build.rollupOptions.output.manualChunks`，将 `echarts`、`marked`+`dompurify` 拆分为独立 vendor chunk，显著降低主包体积。
3. **`frontend/src/components/stats/shared/statsFormat.js`**：
   - 新增 `fmtInt(val)`（用于 `n`、`缺失`、频数等整数列，绝不输出 `.0000`）与 `fmtCi(low, high, digits = 4)`（任一端为 `null`/非有限/`±Infinity` 时返回 `—`，彻底消除 `[-∞, ∞]`）。
   - 补充 `statsFormat.spec.js` 单测。
4. **`frontend/src/components/stats/StatsTable.vue`**：
   - 采用 `.academic-table` 样式 + `tabular-nums`；支持列定义 `format: 'int' | 'num' | 'p' | 'ci'`；首列 `sticky left-0 bg-white` 冻结；容器增加横向可滚动阴影指示；优化复制 TSV / Markdown / 导出 CSV 按钮为紧凑工具组。
5. **`frontend/src/components/stats/StatsChartCard.vue`**：
   - 改用 `src/utils/echarts.js` 和 `withSciChartDefaults`；
   - 新增**“全屏放大查看”按钮与模态框**（支持 ESC 关闭、模态内自动 resize，导出高清 PNG 按钮同样可用）。
6. **新建 `frontend/src/components/stats/StatsVerdictBanner.vue`**：
   - Props：`status`（`'significant' | 'nonsignificant' | 'warning' | 'info'`）、`title`（主结论一句话）、`detail`（补充统计量，如 `t = -1.65, p = 0.1072, d = -0.49`）、`badge`（如推荐检验名）。
   - 统一的高对比度科研结论横幅，供 U3 的 9 个面板复用。

**验收标准**：`npm run verify` 通过；`dist/assets/` 下业务主 chunk ≤ 350 kB，且无超过 750 kB 的单 chunk（或实测显著下降并记录在回执）；新增 `fmtInt`/`fmtCi` 单测通过。

**Prompt**

```text
【任务 U1：设计系统 Token、科研底座与 ECharts 拆包】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新 main。
先阅读 docs/ROADMAP_V0.7_UI.md 的 §1、§2 和 §5 U1。

1. 新建分支 ui/U1-design-system-and-charts。不得修改 backend/ 任何文件。
2. 升级 frontend/src/style.css（浅色科研风 Token、tabular-nums、出版级三线表 .academic-table）。
3. 新建 frontend/src/utils/echarts.js（按需注册）与 frontend/src/utils/chartTheme.js（Okabe-Ito 科研配色 + 防重叠默认 grid/legend），
   并在 vite.config.js 配置 manualChunks 拆包。
4. 在 statsFormat.js 新增 fmtInt 与 fmtCi（过滤 ±Infinity / null 为 "—"）并补 Vitest。
5. 升级 StatsTable.vue（出版级三线表、首列冻结、横向滚动提示、支持 format:'int'）、
   StatsChartCard.vue（接入按需 echarts 与主题、新增全屏放大查看模态框），新建 StatsVerdictBanner.vue。
6. 运行 cd frontend; npm run verify 并记录 dist/assets 各 chunk 大小，提交后按 §1.4 输出回执（门禁 U-G1、U-G5）。
```

---

### U2 单行 Topbar 主框架与 Tab1（数据接入与清洗）美化

**目标**：清理顶部冗余导航，打造干净的“导入 → 体检 → 清洗 Diff”第一屏体验。

**工作内容**
1. **`frontend/src/App.vue`**：
   - 重构顶部 Header 为**单行精简 Topbar（高度 ≤ 56px）**：左侧紧凑品牌标识 → 中间 3 步分段切换器（`1 数据接入与清洗` / `2 统计分析` / `3 诊断报告`，带完成态小勾）→ 右侧当前文件胶囊（含多 Sheet 下拉快切、行数徽章、后端在线绿点）。
   - **彻底移除** Tab1/Tab2/Tab3 顶部重复的“返回数据接入 / 前往第三步”独立横条。
   - 主画布背景切到设计 Token 冷灰，内容区合理控制最大宽度（Tab2 工作台支持更宽视口如 `max-w-[1600px]`，充分利用桌面宽屏）。
2. **`frontend/src/components/CleanPanel.vue`** + `App.vue` Tab1：
   - 未上传文件时，呈现居中清爽的科研工作台欢迎区：拖拽上传框 + 两份内置示例数据卡片（带场景标签，一键体验）。
   - 体检 KPI（行数、列数、缺失率、重复行、编码）改为紧凑单行仪表条 + `tabular-nums` 整数显示；数据预览表采用轻量三线表风格。
   - 清洗策略配置与结果对比：左侧/顶部策略开关紧凑排布，清洗完成后用**高可读 Diff 对比条**展示前后变化（如 `71 → 65 行 (-6)`、`缺失 12 → 0`），审计日志支持折叠/展开，保留原文件只读提示与“下载清洗后 CSV”按钮。

**验收标准**：`npm run verify` 通过；不破坏 `useDefaultAnalysis` 和切 Sheet 逻辑；不修改 `AnalysisPanel.vue`、`ReportPanel.vue`、`backend/`。

**Prompt**

```text
【任务 U2：主框架与 Tab1 美化】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 U1 的最新 main。
先阅读 docs/ROADMAP_V0.7_UI.md 的 §1、§2（文件边界）和 §5 U2。

1. 新建分支 ui/U2-shell-and-ingest。只修改 App.vue 与 CleanPanel.vue（及对应测试），不得触碰 AnalysisPanel / ReportPanel / backend。
2. 将 App.vue 顶部重构为单行精简 Topbar（≤ 56px），移除各 Tab 顶部重复的"返回/下一步"横条；Tab2 区域放宽容器宽度适配桌面宽屏。
3. 美化 Tab1 上传欢迎区、体检 KPI 仪表条与 CleanPanel 清洗前后 Diff 对比条，所有计数使用 tabular-nums 整数显示。
4. 运行 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 U-G2、U-G6）。
```

---

### U3 Tab2 左侧工作台重构 + 9 面板统一骨架 + 智能预填 + 细节 Bug 清零

**目标**：彻底解决“占满半屏的九宫格”、“文字截断”、“图例压轴名”、“`.0000` 与 `[-∞, ∞]`”四大痛点。

**工作内容**
1. **`frontend/src/components/stats/AnalysisPanel.vue`**：
   - 将顶部 3×3 九宫格重构为**左侧 240px 固定/可折叠侧边栏 + 右侧主画布**（小屏自动折为顶部下拉/抽屉）：
     - 侧边栏按 3 组展示 9 个分析方法，带紧凑图标、简短副标题、已运行状态绿点。
     - 侧边栏底部加一个可折叠的**“选哪个检验？”微型向导**（点击条目直接切对应面板，如“2 组均值对比 → T 检验”、“≥3 组 → 组间差异”、“分类×分类 → 列联表”、“2 因子 → 双因素 ANOVA”）。
   - 公共**分组子集筛选条**：收进右侧画布顶部的一行紧凑条（显示当前分组列与已选组数，点击展开选择面板；组名芯片取消过窄截断，`A_对照组` / `B_标准组` / `C_强化组` 完整可读）。
   - 默认分析概览（分析行数 / 数值列 / 时间列 / 分组列）以轻量信息条集成在侧栏顶部或筛选条右侧。
2. **新建 `frontend/src/components/stats/shared/autoPreset.js` + 单测**：
   - 纯函数 `suggestPanelPreset(mode, columnsInfo, groupCol, groups)`：根据字段角色自动为未运行的面板预选合理默认值（例如 T 检验预选第 1 个数值列和前 2 个组、分布诊断预选前 3 个数值列、相关性预选前 4 个数值列等）。
   - 仅在面板当前未选变量时填入，用户手动修改后绝不覆盖；切换 Sheet / `datasetKey` 变化时仍彻底清空结果再按新列预填，确保 `datasetReset.spec.js` 全过。
3. **统一 9 个统计面板**（`TTestPanel`、`DifferencePanel`、`ContingencyPanel`、`TwoWayAnovaPanel`、`DistributionPanel`、`CorrelationPanel`、`RegressionPanel`、`PcaPanel`、`LogisticPanel`）：
   - 全部接入 `StatsVerdictBanner`（运行后顶部一眼给出“显著/不显著 + 推荐检验 + 关键数值”）。
   - 全部改用 `StatsTable` 的 `format: 'int'` 处理计数列（`n`、`缺失`、观测频数等不再出现 `.0000`），用 `fmtCi` 处理置信区间（彻底消除 `TTestPanel` 的 `[-∞, ∞]`）。
   - 全部 ECharts option 清理多余硬编码样式并适配 `chartTheme.js`：重点修复 `DistributionPanel` 的 Q-Q 图（图例放顶部、Y 轴名 `nameLocation: 'middle', nameGap: 42`、X 轴名 `nameLocation: 'middle', nameGap: 30`，彻底无重叠无裁切）和直方图（双 Y 轴标题与刻度留足 `grid` 边距）。
   - 参数配置区压缩为紧凑横排网格，运行按钮视觉统一。

**验收标准**：`npm run verify` 通过（含 `autoPreset.spec.js`、`datasetReset.spec.js`、`v1Precision.spec.js` 等全部测试）；9 个面板全部符合统一骨架。

**Prompt**

```text
【任务 U3：Tab2 左侧栏重构与 9 面板统一升级】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 U1 的最新 main。
先阅读 docs/ROADMAP_V0.7_UI.md 的 §0、§1（U-G2/U-G3/U-G4）、§2（文件边界）和 §5 U3。

1. 新建分支 ui/U3-stats-workbench。只修改 components/stats/ 下文件，不得修改 App.vue、CleanPanel.vue、ReportPanel.vue、backend/。
2. 重构 AnalysisPanel.vue 为"左侧 240px 可折叠导航栏（3 组 9 方法 + 已运行绿点 + 选型向导）+ 顶部紧凑分组筛选条（修复组名芯片截断）+ 右侧主画布"。
3. 新建 shared/autoPreset.js 及单测，实现未运行面板的智能变量预填（不破坏 datasetKey 切换重置）。
4. 统一升级 9 个统计面板：接入 StatsVerdictBanner 一句话结论、计数列 format:'int' 去掉 .0000、TTestPanel 用 fmtCi 消除 [-∞, ∞]、
   所有图表适配 chartTheme.js 并彻底修复 Q-Q 图和直方图的图例/轴名重叠与裁切。
5. 运行 cd frontend; npm run verify（确认全部 Vitest 与 SFC 通过），提交后按 §1.4 输出回执（门禁 U-G2、U-G3、U-G4）。
```

---

### U4 Tab3（AI 诊断报告）阅读器级重构与流式节流

**目标**：把报告 Tab 做成清爽耐读的“论文/排查文档阅读器”，并关闭流式 O(n²) 重解析闪烁问题。

**工作内容**
1. **新建 `frontend/src/utils/markdownToc.js` + 单测**：
   - 从 Markdown 文本提取 `##` / `###` 标题生成结构化目录树（含唯一稳定 anchor id），并配合渲染后的 DOM 给标题注入对应 id（确保仍经过 DOMPurify，不能绕过 XSS 消毒）。
2. **`frontend/src/components/ReportPanel.vue`**：
   - 重构为**左侧目录栏（220px，仅在有报告内容时展示，点击平滑滚动定位）+ 右侧舒适阅读区（`max-w-3xl`，优化标题层次、表格、引用块、代码块排版）**。
   - 右上角固定操作栏：主按钮“生成/重新生成报告”，次按钮“复制 Markdown”、“导出 `.md`”、“一键打包 ZIP”（图标化+清晰分组）。
   - 空态展示“即将纳入报告的数据来源摘要”（已执行的清洗日志条数 + 默认分析状态 + 已运行的深度统计面板徽章），让用户清楚报告里会写什么。
   - **流式渲染节流**（约 80–100 ms 节流更新渲染文本，流结束时立刻 flush 最终全文），解决长报告流式输出时的重解析卡顿与闪烁，同时保持 DOMPurify 消毒与 8 类 XSS 测试全过。

**验收标准**：`npm run verify` 通过（含 `markdownToc.spec.js` 与原有 `renderMarkdown.spec.js`）；不修改 `App.vue`、`AnalysisPanel.vue`、`backend/`。

**Prompt**

```text
【任务 U4：Tab3 报告阅读器重构与流式节流】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 U1 的最新 main。
先阅读 docs/ROADMAP_V0.7_UI.md 的 §1（U-G6）、§2（文件边界）和 §5 U4。

1. 新建分支 ui/U4-report-reader。只修改 ReportPanel.vue、renderMarkdown.js（如需支持安全 heading id）及新建 markdownToc.js + 单测，
   不得修改 App.vue、AnalysisPanel.vue、backend/。
2. 实现左侧自动 TOC 大纲（点击平滑定位）+ 右侧论文级阅读排版 + 右上角固定操作条 + 空态数据来源预览。
3. 为流式打字机渲染增加 ~100ms 节流并在结束时 flush 最终全文，严格保持 DOMPurify XSS 防护不变。
4. 运行 cd frontend; npm run verify（确保 renderMarkdown.spec.js 全部 XSS 载荷仍通过），提交后按 §1.4 输出回执（门禁 U-G6）。
```

---

### U5 版本 0.7.0 文档同步与新版截图更新

**工作内容**
1. 启动前后端，用两份内置示例截取新版核心界面，替换 `docs/images/01-profile.jpg`、`02-clean.jpg`、`03-analysis.jpg`、`04-report.jpg`（保持文件名不变或同步更新 `README.md` 链接）。
2. 更新 `CHANGELOG.md`（新增 `[0.7.0]`：前端科研工作台布局重构、设计系统与出版级三线表、ECharts 科研主题与拆包、智能预填、报告阅读器与流式节流、修复 5 类视觉格式瑕疵）。
3. `frontend/package.json` 与 `package-lock.json` 版本升至 `0.7.0`。
4. `docs/CURRENT_STATE_AUDIT.md` §11 回填 P2-4（流式报告 O(n²) 重解析）为已修，填写真实 SHA。
5. 运行 `python scripts/check_doc_links.py` 确认零坏链。

**Prompt**

```text
【任务 U5：文档与新版截图同步】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 U1–U4 的最新 main。
先阅读 docs/ROADMAP_V0.7_UI.md 的 §1（U-G8）和 §5 U5。

1. 新建分支 docs/U5-ui-release-docs。
2. 启动前后端，截取新版 UI 的 4 张主界面图替换 docs/images/ 下旧图。
3. 更新 CHANGELOG.md（0.7.0）、frontend/package.json & package-lock.json（0.7.0）、CURRENT_STATE_AUDIT.md §11（回填 P2-4 真实 SHA）。
4. 运行 python scripts/check_doc_links.py 和 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 U-G8）。
```

---

### U6 独立视觉与交互验收 + 远程 CI

由**未参与 U1–U5 开发的新 Agent** 执行，不修改任何代码。

**验收清单**

| # | 门禁 | 检查方法 |
|---|---|---|
| Y1 | U0-a | `git diff 80f6dcf..main -- backend/` 为空（或仅含经批准的极小改动）；后端 `pytest -rxs --cov=app` 全过、覆盖率 ≥ 92% |
| Y2 | U0-b、U-G5 | `npm ci && npm run verify` 通过；检查 `dist/assets/*.js` 各 chunk 大小，确认业务主 chunk ≤ 350 kB、单 chunk 显著小于原 1.45 MB |
| Y3 | U-G2、U-G7 | 浏览器以 `1440×900` 与 `1280×800` 打开应用：核对单行 Topbar ≤ 60px、无重复“返回/下一步”条、Tab2 左侧栏可折叠、首屏可见配置与结论 |
| Y4 | U-G3、U-G4 | 依次实测 T 检验、分布诊断（Q-Q + 直方图）、组间差异、双因素 ANOVA、逻辑回归：确认**无 `.0000` 整数**、**无 `[-∞, ∞]`**、**Q-Q 图例与轴名无重叠裁切**、**分组芯片完整可读**、**全屏看图弹窗正常**、**未运行面板自动预填正常** |
| Y5 | U-G6、U0-c | 实测 Tab1 清洗 Diff 条；Tab3 报告 TOC 点击跳转、复制 MD、导出 ZIP；恶意列名 XSS 仍被拦截；多 Sheet 切换 9 面板全量重置无 400 |
| Y6 | 截图留证 | 保存新版验收截图到 `docs/images/acceptance-v0.7.0/`（含 `1440×900` 的 T 检验、分布 Q-Q、报告 TOC、Tab1 Diff、全屏看图弹窗） |
| Y7 | U-G8 | `scripts/check_doc_links.py` 0 坏链；版本号 `0.7.0`；推送 `release/v0.7.0` 后 `gh run view` 显示 4 个远程 CI job 全绿 |

**产出**：`docs/ACCEPTANCE_REPORT_v0.7.0.md`，给出 PASS / CONDITIONAL PASS / FAIL。

**Prompt**

```text
【任务 U6：v0.7.0 视觉与交互独立验收】仓库 E:\knowledge_database\files\dirty-data-savior，U1–U5 已全部合并进 main 并推送到 release/v0.7.0。
你是独立验收工程师，未参与开发。请用真实浏览器逐项实测并肉眼审查每一张截图。

1. 阅读 docs/ROADMAP_V0.7_UI.md 全文，重点是 §1 门禁和 §5 U6 的 Y1–Y7。
2. 新建分支 qa/U6-acceptance，逐项执行 Y1–Y7，保存验收截图到 docs/images/acceptance-v0.7.0/ 并亲自检查截图是否存在文字重叠、截断、.0000 或 [-∞, ∞]。
3. 不修改任何业务与测试代码；发现视觉或交互问题按严重度记录。
4. 生成 docs/ACCEPTANCE_REPORT_v0.7.0.md，提交后按 §1.4 输出回执。不要推送，交由协调者处理。
```

---

## 6. 风险与应对

| 风险 | 应对 |
|---|---|
| ECharts 按需引入漏注册某个组件（如 `MarkLine`、`VisualMap`、`Boxplot`）导致某面板白屏 | U1 一次性列全 9 个面板实际用到的全部 chart/component；U6 浏览器逐一打开 9 个面板抽查 Console 0 error |
| 左侧栏在 1280px 笔记本屏幕显得偏窄 | 侧栏支持一键折叠（按钮置顶），且在 `< 1024px` 自动切换为顶部抽屉 |
| 智能预填破坏“切 Sheet 后状态清空”测试 | `autoPreset.js` 只填表单选项，**绝不自动发起请求**，且 `result` 与 `stats_summary` 在 `datasetKey` 变化时仍清空为 `null` |
| DOMPurify 过滤掉 TOC 需要的 heading `id` 属性 | 在 `renderMarkdown.js` 的 DOMPurify 配置中显式 `ADD_ATTR: ['id']`（且仅限白名单格式 `h-xxx`），同时用现有 8 类 XSS 测试守住安全边界 |

---

## 7. 进度跟踪（由协调者维护）

| ID | 门禁 | 状态 | 分支 | 合并提交 | 备注 |
|---|---|---|---|---|---|
| U1 | U-G1 U-G4 U-G5 | ✅ 已合并 | `ui/U1-design-system-and-charts` | `28d57d4` | 49 tests；业务主 chunk 226,651 B；最大 chunk 666,324 B |
| U2 | U-G2 U-G6 | ✅ 已合并 | `ui/U2-shell-and-ingest` | `4a5c012` | 51 tests；Topbar `h-14`；Tab1 KPI/Diff 完成 |
| U3 | U-G2 U-G3 U-G4 | ✅ 已合并 | `ui/U3-stats-workbench` | `8591992` | 54 tests；240px 左栏；9 面板统一骨架与智能预填 |
| U4 | U-G6 | ✅ 已合并 | `ui/U4-report-reader` | `58ff23e` | 55 tests；220px TOC；100ms 节流；XSS 测试保持通过 |
| U5 | U-G8 | ⬜ | | | |
| U6 | U0–U-G8 | ⬜ | | | |
| 推送 | U-G8 | ⬜ | `release/v0.7.0` | | U2–U4 合并后与 U6 合并后推送 |

状态图例：⬜ 待开始 · 🔄 进行中 · 🔍 待复核 · ✅ 已合并 · ❌ 阻塞
