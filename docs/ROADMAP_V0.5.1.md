# Dirty Data Savior v0.5.1：审计遗留修复 · 验收门禁与 Agent Prompts

> 版本：v1.0 · 制定日期：2026-12-03 · 基线：本地 `main`（v0.5.0，T8 结论 CONDITIONAL PASS）
>
> 输入文档：
> - [`docs/CURRENT_STATE_AUDIT.md`](./CURRENT_STATE_AUDIT.md)：基线审计，共 3 个 P0、9 个 P1、12 个 P2。
> - [`docs/ACCEPTANCE_REPORT.md`](./ACCEPTANCE_REPORT.md)：v0.5.0 验收报告。
> - [`docs/plan/RECEIPTS.md`](./plan/RECEIPTS.md)：v0.5.0 的回执和缺陷汇总。
>
> 上一轮的全局约定沿用 [`ROADMAP_TO_ACCEPTANCE.md` §1](./ROADMAP_TO_ACCEPTANCE.md)。本文 §1 只写**增量和覆盖项**。

---

## 0. 本轮目标与用户决策

### 0.1 用户已确认的决策

| 决策 | 结论 |
|---|---|
| 远程推送 | **已授权**。只推送到集成分支 `release/v0.5.1`，**禁止推送或强推 `master`**。合并到 `master` 由用户通过 PR 决定 |
| 审计文件 | `CURRENT_STATE_AUDIT.md` 已提交进仓库，作为本轮输入；本轮结束时要回填每一项的处置状态 |
| `/api/analyze` 的去留 | **接回报告链路**，不下线 |
| 范围 | 关闭审计中剩余的 P1（P1-5 到 P1-9），补验 v0.5.0 的 A11 远程 CI |

### 0.2 审计条目处置现状（本轮起点）

| 审计编号 | 内容 | 现状 | 本轮任务 |
|---|---|---|---|
| P0-1 / P0-2 / P0-3 | CDN 样式 / 报告空流 / η² 伪值 | v0.5.0 已修 | 只回填状态 |
| P1-1 到 P1-4 | 解析层与字段语义 | v0.5.0 已修（BUG-T1-01 到 T1-04） | 只回填状态 |
| **P1-5** | 未执行的比较被标成 `ns`，比较次数虚高 | **未修**（`stats_engine.py` 里 `_sig_label(None)` 返回 `"ns"`；L1182 按 `len(comparisons)` 计数） | R1 |
| **P1-6** | `/api/analyze` 把算不出的相关系数写成 0.0 | **未修**（`analyzer.py` L200/L205/L212 是 `val = 0.0`；响应没有 warnings 通道） | R1 |
| **P1-7** | `/api/analyze` 是死链路，报告里字段计数为 0、`analyzed_rows` 为 0 | **已修**（R2：自动接入默认分析、报告回退与竞态保护） | R2 |
| **P1-8** | 报告 `v-html` 没有消毒，可以 XSS | **未修**（`ReportPanel.vue` L131/L183） | R3 |
| **P1-9** | 切换 Sheet 后 `file_id` 不变，面板继续显示旧表结果 | **未修** | R4 |
| A11（v0.5.0） | 远程 GitHub Actions 没有运行记录 | 待补验 | R0 |
| P2 共 12 项 | 体验与技术债 | 本轮**不做**（R1/R2 顺带解决的除外），转入 §7 待办 | — |

### 0.3 v0.5.1 验收门禁（全部满足才算 PASS）

**回归门禁（v0.5.0 的成果不能倒退）**

- **Q0-a**：后端 `pytest` 全部通过，xfail = 0，没有新增 skip；`backend/app` 覆盖率 ≥ 80%，`stats_engine.py` ≥ 85%（CI 中 `--cov-fail-under=80` 保持开启）。
- **Q0-b**：`cd frontend; npm run verify` 退出码为 0（check:sfc、vitest、build、check:build 全部通过）。
- **Q0-c**：两份内置示例数据走完全链路 API（含 `/api/analyze/{id}` 和 `/api/report`），全部返回 200。
- **Q0-d**：v0.5.0 的成功响应字段**没有删除、没有改名**（只允许新增可选字段）。

**本轮功能门禁**

| 编号 | 门禁 | 可执行判据 |
|---|---|---|
| **Q1** P1-5 | 没有执行的比较不能出现显著性标签；比较次数只算实际执行的 | 构造对照组场景，其中一组 n = 1：该比较 `p_value` 和 `p_adj` 都是 `null`，`sig_label` 是 `"-"`（和 `analyzer._p_to_sig_label(None)`、前端 `—` 的口径一致）；note 里的"共执行 N 次"中，N 等于 p 值非空的比较数；BH-FDR 只对实际执行的比较做校正，结果和 `multipletests(method="fdr_bh")` 一致 |
| **Q2** P1-6 | 算不出的相关系数不能伪装成 0 | 包含常数列、有效配对 < 3 的数据集，`GET /api/analyze/{id}` 的相关矩阵对应单元为 `null`（对角线仍为 1.0）；`AnalyzeResponse` 新增可选字段 `warnings: List[str]`，写明原因；前端热力图对 `null` 单元显示为空或"—"，不能当 0 着色 |
| **Q3** P1-7 | 默认分析接回报告 | ① 前端在体检完成和每次清洗完成后自动请求 `/api/analyze/{file_id}`，`App.vue` 的 `analysisResult` 不再始终为 `null`；② 两份示例**不做任何深度统计、直接生成报告**时，规则报告的"字段语义结构"里数值列、时间列、分组列的数量和 `/api/analyze` 返回的 `column_types` 完全一致，且示例 1 的时间列 ≥ 1、示例 2 的分组列 ≥ 1；③ `analyzed_rows` 等于实际参与分析的行数（清洗后取 `after_stats.rows`，未清洗时取原始行数），**不能为 0**；④ 示例 2 的报告"假设检验"一节包含 p < 0.05 的组间差异项 |
| **Q4** P1-8 | 报告渲染无 XSS | 后端：规则报告里内联的用户字符串（文件名、列名、清洗日志）做 HTML 转义，测试断言输出不含原样的 `<img`、`<script`、`onerror=`。前端：`marked.parse` 的输出经 **DOMPurify** 消毒后才能进入 `v-html`；vitest 对至少 6 种载荷（`<script>`、`<img onerror>`、`<svg onload>`、`javascript:` 链接、`<iframe>`、带 `on*` 属性的标签）断言消毒后的 DOM 里没有可执行节点或属性；正常的 Markdown 表格、代码块、标题渲染不受影响 |
| **Q5** P1-9 | 切换 Sheet 后状态完全重置 | 切换 Sheet 后：四个统计子面板的结果、选中的分组列、已选分组、徽章、报告的 `stats_summary` 全部清空；`analysisResult` 按新 Sheet 重新获取；**不会再出现"指定的分组列不存在"的 400**；有组件测试或 vitest 覆盖这个重置逻辑 |
| **Q6** A11 | 远程 CI 全绿 | `release/v0.5.1` 分支最新提交的 GitHub Actions：Backend (3.11)、Backend (3.12)、Frontend、Docker 四个 job 全部 success（附运行 URL 或 `gh run view` 输出） |
| **Q7** 审计闭环 | 审计文档回填 | `CURRENT_STATE_AUDIT.md` 新增"§11 处置状态"表：P0-1 到 P1-9 每一项都有状态（已修 / 不修 + 理由）、修复提交 SHA、对应的测试文件或用例名 |
| **Q8** 文档 | 版本与说明同步 | `CHANGELOG.md` 新增 `0.5.1`；`frontend/package.json` 的 version 是 `0.5.1`；README 中 `/api/analyze` 的说明和报告数据流图反映"已接回报告" |

---

## 1. 增量约定（覆盖或补充上一轮 §1）

1. **分支与推送**
   - 每个任务仍在本地独立分支开发，例如 `fix/R1-stats-guards`，由协调者 `git merge --no-ff` 进本地 `main`。
   - **只有协调者**负责推送：`git push origin main:release/v0.5.1`。执行 Agent 不得推送。
   - 严禁 `git push origin master`、`--force`、`--force-with-lease` 指向 `master`。
2. **API 契约**：只能**新增可选字段**（例如 `AnalyzeResponse.warnings`）。修改字段含义或口径时，要在 CHANGELOG 的 "Changed" 下写明。`sig_label` 由 `"ns"` 改为 `"-"` 属于口径修正，必须写进 CHANGELOG。
3. **Python 环境**：仍然使用 `backend\.venv`。如果导入 pandas 或 scipy 时报 `ImportError: DLL load failed while importing _ctypes`，或进程以 `-1066598274`（0xC06D007E）退出：先在当前会话执行 `$env:PATH="D:\Anaconda;D:\Anaconda\Library\bin;D:\Anaconda\DLLs;$env:PATH"` 再试；还不行就删掉 `.venv`，用 `D:\Anaconda\python.exe -m venv backend\.venv` 重建，然后 `pip install -r requirements.lock.txt -r requirements-dev.txt`。把处理过程写进回执。
4. **新增前端依赖**：只允许为 R3 新增 `dompurify`（运行时依赖）；R4 如果需要组件测试，可以新增 `@vue/test-utils` 和 `jsdom` 或 `happy-dom`（开发依赖）。其他依赖要先上报。
5. **回执**：格式同上一轮 §1.4，追加到 `docs/plan/RECEIPTS.md` 的新小节"## v0.5.1"下；每个回执要写明对应的门禁编号（Q1 到 Q8）。

---

## 2. 任务总览与依赖

```mermaid
flowchart LR
    R0["R0 推送与远程 CI 补验"]
    R1["R1 统计口径守卫：P1-5 和 P1-6"]
    R3["R3 报告 XSS 防护：P1-8"]
    R4["R4 切表状态重置：P1-9"]
    R2["R2 默认分析接回报告：P1-7"]
    R5["R5 文档与审计闭环"]
    R6["R6 独立验收"]
    R1 --> R2
    R3 --> R2
    R4 --> R2
    R2 --> R5
    R0 --> R6
    R5 --> R6
```

| ID | 任务 | 依赖 | 波次 | 预估 | 门禁 |
|---|---|---|---|---|---|
| R0 | 推送与远程 CI 补验（A11） | — | 第 1 波 | 0.5 天 | Q6（v0.5.0 部分） |
| R1 | 统计口径守卫（P1-5、P1-6） | — | 第 1 波 | 0.5–1 天 | Q1 Q2 |
| R3 | 报告 XSS 防护（P1-8） | — | 第 1 波 | 0.5 天 | Q4 |
| R4 | 切换 Sheet 的状态重置（P1-9） | — | 第 1 波 | 0.5 天 | Q5 |
| R2 | 默认分析接回报告（P1-7） | R1 R3 R4 | 第 2 波 | 1 天 | Q3 |
| R5 | 文档与审计闭环 | R2 | 第 3 波 | 0.5 天 | Q7 Q8 |
| R6 | 独立验收 + 最终推送 + 远程 CI | R0 R5 | 第 4 波 | 0.5 天 | Q0–Q8 |

**冲突提示**：R2、R4 都改 `App.vue`，R2、R3 都改 `reporter.py` 和 `ReportPanel.vue`，所以 R2 放在第 2 波，基于已合并的 R1、R3、R4 开发。第 1 波的四个任务修改的文件互不重叠，可以完全并行。

---

## 3. 协调者 Prompt

```text
你是 Dirty Data Savior v0.5.1 的交付协调者。仓库：E:\knowledge_database\files\dirty-data-savior。
任务说明书：docs/ROADMAP_V0.5.1.md（下称"计划"）。请先完整阅读计划，以及它引用的
docs/CURRENT_STATE_AUDIT.md、docs/ROADMAP_TO_ACCEPTANCE.md §1。

职责：
1. 按计划 §2 的波次派发：第 1 波同时派发 R0、R1、R3、R4；第 2 波派发 R2；第 3 波派发 R5；第 4 波派发 R6。
   派发时附上：上一轮 §1 全局约定、本计划 §1 增量约定、对应任务的 Prompt 原文。
2. 每收到一份回执，就亲自运行回执里的验收命令，并对照计划 §0.3 中对应的门禁逐条复核。
   通过：git merge --no-ff 进本地 main，更新计划 §6 的进度表。
   不通过：把失败的命令和输出原样退回，最多两轮；还不通过就标 ❌ 并报告用户。
3. 推送（用户已授权，只能推这个分支）：每波合并完成后执行 `git push origin main:release/v0.5.1`。
   严禁推送或强推 master。推送后用 `gh run list --branch release/v0.5.1` 或访问 GitHub Actions 页面查看 CI 结果；
   CI 失败时，把日志派给对应任务的 Agent 修复。
4. R6 判定 PASS 后：确认 release/v0.5.1 的远程 CI 全绿，然后向用户提交总结：
   门禁 Q0–Q8 的状态、修复的缺陷、远程 CI 的 URL、建议的 PR（release/v0.5.1 → master）标题和描述。
   不要自行合并到 master，也不要自行创建 PR，除非用户明确要求。
```

---

## 4. 任务详情与 Prompts

### R0 推送与远程 CI 补验（A11）

**目标**：在远程跑一次 v0.5.0 的 CI，关闭 A11。

**步骤和判据**
- 执行 `git push origin main:release/v0.5.1`。如果协调者在派发前已经推过，就跳过这一步。
- 查看 Actions 运行结果。优先用 `gh run list --branch release/v0.5.1 --limit 5` 和 `gh run view <id> --log-failed`；没有 `gh` 或没有登录时，用浏览器打开 `https://github.com/acdemi/dirty-data-savior/actions`。
- 四个 job 全绿：把 run URL 写进 `docs/ACCEPTANCE_REPORT.md` 的 A11 一行，状态改为 PASS，结论更新为 **PASS（v0.5.0）**，并注明补验日期。
- 有 job 失败：在本地分支 `ci/R0-remote-fix` 上做**最小修复**（常见原因：Linux 大小写敏感的路径、lock 文件里带 Windows 专属包如 `pywin32`、Docker 构建上下文、npm ci 和 lock 文件不同步），每个修复单独提交。协调者合并、重新推送后再次验证。

**Prompt**

```text
【任务 R0：推送与远程 CI 补验】仓库 E:\knowledge_database\files\dirty-data-savior。
先阅读 docs/ROADMAP_V0.5.1.md 的 §1 和 §4 R0，以及 .github/workflows/ci.yml。

1. 确认本地 main 已包含 docs/ROADMAP_V0.5.1.md 和 docs/CURRENT_STATE_AUDIT.md。
   如果 origin/release/v0.5.1 不存在或落后于本地 main，执行 git push origin main:release/v0.5.1
   （用户已授权，只能推这个分支；严禁推送 master 或使用 --force）。
2. 用 gh CLI（或浏览器打开仓库 Actions 页面）找到这次推送触发的 CI 运行，等它结束。
3. 全绿：更新 docs/ACCEPTANCE_REPORT.md 的 A11 行（附 run URL），总体结论改为 PASS（v0.5.0），在本地分支提交。
4. 有失败：用 `gh run view <id> --log-failed` 取失败日志，在分支 ci/R0-remote-fix 上做最小修复，
   每个根因一个提交。不要推送，交给协调者合并后重推，再复验。
5. 按 §1.4 输出回执（写明门禁 Q6 的 v0.5.0 部分和 run URL）。
```

---

### R1 统计口径守卫（P1-5、P1-6）

**目标**：所有"没有算"或"算不出"的统计量都显式为 `null`，并给出原因，不能伪装成"不显著"或"零相关"。

**修改范围**
- `backend/app/services/stats_engine.py`
  - `_sig_label(None 或非有限值)` 返回 `"-"`（和 `analyzer._p_to_sig_label` 保持一致）。同时检查 `_corr_sig_label` 等同类函数，口径要统一。
  - 差异分析里对照组比较的占位行（审计提到原来约 L1128–1140，以当前代码为准），初始 `sig_label` 改为 `"-"`。
  - note 文案改为"共执行 {executed} 次与对照组的比较（{skipped} 组因样本量不足跳过）"，其中 executed 等于 p 值非空的比较数。
  - BH-FDR 只对实际执行的比较做校正。被跳过的比较 `p_adj = null`，不能参与校正分母。
  - 被跳过的比较追加进 `warnings`，写清组名和原因（例如 "n<2"）。
- `backend/app/services/analyzer.py`
  - `_safe_pearson_corr_matrix`：配对不足、零方差、取值失败这三条路径返回 `None`，替换原来的 `0.0`；对角线保持 1.0。同时收集原因。
  - `run_analysis_pipeline` 和 `run_custom_analysis_pipeline` 汇总 warnings。
  - `run_group_significance_tests` 静默丢弃检验的那些路径（审计 P2 提到 L244–253、L267–268、L288–289 附近）也写入 warnings。这是顺带修复，不扩大范围。
- `backend/app/schemas/data.py`：`AnalyzeResponse`（以及 `CustomAnalyzeResponse`，如果适用）新增 `warnings: List[str] = Field(default_factory=list)`。相关矩阵元素类型允许 `Optional[float]`。
- 前端：`DifferencePanel.vue` 和 `statsFormat.js` 的显著性显示对 `"-"` 和 `null` 显示为 `—`；渲染默认分析相关热力图的组件（以实际代码为准，可能在 `AnalysisPanel.vue` 或 `StatsChartCard.vue` 的 option 构建处）对 `null` 单元不着色，tooltip 显示"无法计算"。如果默认分析在前端还没有渲染入口，就只保证 `buildStatsSummary` 和 `statsFormat` 能处理 `null`，并在回执里说明。

**测试**
- `tests/test_stats_difference.py` 新增：对照组场景中一组 n = 1，断言 Q1 的全部判据，FDR 结果和 `multipletests` 一致（只对已执行的比较做校正）。
- `tests/test_sanitize_and_analyzer.py` 新增：常数列和有效配对 < 3 的情况，断言矩阵单元为 `None`、对角线为 1.0、`warnings` 非空，并且包含列名。
- 现有测试中断言 `"ns"` 用于"未执行比较"的地方要改；断言"已执行但 p ≥ 0.05"仍为 `"ns"` 的不改。
- 前端 `statsFormat.spec.js` 补充 `"-"` 和 `null` 的用例。

**Prompt**

```text
【任务 R1：统计口径守卫 P1-5 和 P1-6】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.5.1.md 的 §0.3 Q1/Q2、§1、§4 R1，以及 docs/CURRENT_STATE_AUDIT.md 的 P1-5、P1-6 和 §7（防止误伤正确部分）。

1. 新建分支 fix/R1-stats-guards。
2. 先写会失败的测试（覆盖 Q1、Q2 的全部判据），确认失败后再改实现（TDD）。
3. 按「修改范围」修改 stats_engine.py、analyzer.py、schemas/data.py 和前端格式化及显示逻辑。
   原则："已执行但不显著"仍然是 ns；"未执行或算不出"一律是 null 或 "-"，并给出 warning。
   不能改动审计 §7 已确认正确的数值内核（OLS、Tukey、CLD、PCA 等）。
4. 运行全量后端测试并检查覆盖率：
   cd backend; .\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term-missing
   以及 cd frontend; npm run verify
5. 在回执中列出 API 口径变化（sig_label "ns" 改为 "-" 的适用条件、新增的 warnings 字段、相关矩阵允许 null），
   供 R5 写进 CHANGELOG。提交后按 §1.4 输出回执（门禁 Q1、Q2）。
```

---

### R3 报告 XSS 防护（P1-8）

**目标**：后端转义和前端消毒双层防护，任何用户可控的字符串都不能在报告中执行。

**修改范围**
- 后端 `backend/app/services/reporter.py`
  - 新增 `_escape_md_inline(text) -> str`：先 `html.escape(text, quote=True)`，再转义 Markdown 中会破坏结构的字符（反引号、`|`、换行）。
  - 规则报告里所有内联用户字符串都要经过它：文件名、列名、组名、清洗日志每一行，以及 deep stats digest 里的变量名和组名。
  - 发给 LLM 的 JSON 摘要**不转义**（保持原值，方便模型理解），LLM 输出由前端消毒负责。在代码注释里说明这个边界。
- 前端 `frontend/src/components/ReportPanel.vue`
  - 引入 `dompurify`。新建 `src/utils/renderMarkdown.js`，导出 `renderMarkdown(md) => DOMPurify.sanitize(marked.parse(md), { USE_PROFILES: { html: true } })`，并禁止 `style`、`iframe`、`form`、`on*`。
  - `v-html` 只能接收 `renderMarkdown` 的结果。复制和导出 `.md` 用原文，不受影响。
- 可选（时间允许再做）：流式渲染做节流（例如 `requestAnimationFrame` 或 100 ms），缓解审计 P2 提到的 O(n²) 重解析。不改变最终结果。

**测试**
- 后端 `tests/test_reporter.py`：列名是 `<img src=x onerror=alert(1)>`，文件名是 `"><script>alert(1)</script>.csv`，走一遍上传 → 清洗 → 规则报告，完整拼接后的输出中**不出现**原样的 `<img`、`<script`、`onerror=`，并出现转义后的形式（例如 `&lt;img`）。
- 前端 `src/utils/__tests__/renderMarkdown.spec.js`（vitest + jsdom 或 happy-dom）：Q4 列出的 6 种载荷，断言消毒后用 `DOMParser` 解析出的 DOM 中没有 `script`、`iframe`、`svg[onload]`、任何 `on*` 属性、`javascript:` 链接；另外断言 GFM 表格、代码块、标题能正常渲染。
- `npm run verify` 通过。

**Prompt**

```text
【任务 R3：报告 XSS 防护 P1-8】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.5.1.md 的 §0.3 Q4、§1、§4 R3，以及 docs/CURRENT_STATE_AUDIT.md 的 P1-8。

1. 新建分支 fix/R3-report-xss。
2. 先写攻击载荷测试（后端 test_reporter.py，前端 renderMarkdown.spec.js），确认在当前代码上能复现注入。
3. 后端：新增 _escape_md_inline，规则报告中所有内联的用户字符串都经过它；发给 LLM 的 JSON 摘要保持原值，在注释里说明这个边界。
4. 前端：npm install dompurify；新建 src/utils/renderMarkdown.js，ReportPanel 的 v-html 只能使用它的输出。
   如果 vitest 需要 DOM 环境，在 vitest 配置里为该测试指定 jsdom 或 happy-dom（作为开发依赖新增）。
5. 不改动 ReportPanel 的 UI 结构和导出、复制的原文行为。
6. 运行后端全量 pytest 和 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 Q4）。
```

---

### R4 切换 Sheet 的状态重置（P1-9）

**目标**：切换 Excel Sheet 等同于"换了一份数据"，所有下游状态都要失效。

**设计（保持 API 契约不变，`file_id` 仍然复用）**
- `App.vue` 维护 `datasetKey = computed(() => \`${fileId}#${sheetName ?? ''}#${cleanVersion}\`)`。也可以是等价的单调递增 `dataVersion`，切换 Sheet、重新上传、加载示例时都加 1。
- `AnalysisPanel.vue` 和四个子面板（Regression / Difference / Correlation / Pca）的 watch 键里加入 `datasetKey`（或 `dataVersion`）。变化时：清空本地结果、清空选中的指标和分组列、`emit('result', null)` 或者 `emit('stats-updated', 全 null)`，让父级徽章和 `stats_summary` 同步清空。
  - 顺带修复审计 P2 的"子面板清空只清本地、不通知父级"问题，但只限于这条重置路径。
- `selectedGroupCol` 在新数据的 `group_candidates` 里不存在时，自动置空，不再带旧列名去请求。

**测试**
- 引入 `@vue/test-utils` 和 `jsdom`（如果 R3 已引入就复用）。为 `AnalysisPanel` 写组件测试：给定初始的 fileId、sheet 和模拟结果，修改 sheet 后断言子面板结果为空、emit 了全 null 的 stats-updated、分组列已重置。
- 或者把重置逻辑抽成纯函数或 composable（例如 `useDatasetReset`），用 vitest 直接测试。
- 手工冒烟：上传一个多 Sheet 的 xlsx（测试 fixture 里有，或者现场用 openpyxl 生成），在 Sheet1 做差异分析 → 切到 Sheet2 → 面板为空，选列后能正常请求，没有 400。回执里附截图或步骤记录。

**Prompt**

```text
【任务 R4：切换 Sheet 的状态重置 P1-9】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.5.1.md 的 §0.3 Q5、§1、§4 R4，以及 docs/CURRENT_STATE_AUDIT.md 的 P1-9。

1. 新建分支 fix/R4-sheet-reset。
2. 按「设计」引入 datasetKey（或 dataVersion），让 AnalysisPanel 和四个子面板在它变化时彻底重置，并通知父级清空徽章和 stats_summary。
   不修改后端，不改变 file_id 复用的契约。
3. 编写组件测试或 composable 单测，覆盖 Q5 的判据。
4. 启动前后端做手工冒烟（多 Sheet xlsx：分析 → 切表 → 重新分析），确认没有旧结果残留、没有 400，记录步骤和截图（存放到 docs/images/v0.5.1/）。
5. cd frontend; npm run verify 通过后提交，按 §1.4 输出回执（门禁 Q5）。
```

---

### R2 默认分析接回报告（P1-7）

**目标**：恢复"体检 → 清洗 → 默认分析 → 报告"的数据流，让规则报告和 LLM 摘要都能拿到字段语义、描述统计、默认检验结果。

**设计**
- **触发时机**（`App.vue`）：
  1. 体检成功后（上传、示例、切换 Sheet 都算），自动调用 `analyzeDataFile(fileId)`。
  2. 每次清洗成功后（`cleanVersion` 变化），重新调用。先确认 `analyzer.load_dataframe_for_analysis` 是否优先读取 `_cleaned.csv`；如果不是，要保证清洗后分析的是清洗后的数据，并补测试。
  3. 进入报告 Tab 时，如果 `analysisResult` 为空或已过期（它对应的 datasetKey 和当前不一致），先补一次请求再允许生成报告。
  4. 竞态保护：每次请求带上发起时的 `datasetKey`，响应回来时如果已经不一致就丢弃。
- **数据绑定**：把 `onDataAnalyzed` 接到上述调用的结果上，`analysisResult` 通过 `:analysis-result` 传给 `ReportPanel`（绑定已存在，确认生效即可）。
- **UI 展示**（尽量小）：在分析 Tab 顶部或报告 Tab 加一个轻量的"默认分析概览"卡片，显示字段语义计数、分析行数，以及 R1 新增的 `warnings`。不新增大块界面。如果现有界面已有合适的位置可以复用，就复用。
- **后端 `reporter.build_compact_summary`**：
  - `analyzed_rows` 的回退顺序：`analysis.rows` → `analysis.filtered_rows` → `after_stats.rows` → `before_stats.rows`。不能出现"有数据但行数为 0"。
  - `column_types` 缺失时，规则报告的"字段语义结构"要写"未执行默认分析"，不能写成 0 个。
  - 把 R1 的 `analysis.warnings` 带进摘要，规则报告里加一节"分析限制说明"。
- **数据契约**：先核对 `AnalyzeResponse` 的字段名（例如 `column_types` 的键是 `numeric` / `datetime` / `categorical` / `id_cols`，还是别的名字），确保 reporter 读取的键名和 analyzer 产出的一致。这很可能就是"字段计数为 0"的另一半原因，要写测试锁住。

**测试**
- 后端 `tests/test_api_e2e.py` 新增：对两份示例，`/api/samples` → `/api/clean` → `/api/analyze/{id}` → 用**真实的 analyze 响应**组装 `ReportRequest` → `/api/report`（无 Key）。断言 Q3 的 ②③④：字段计数和 `column_types` 一致且非 0、`analyzed_rows` 等于 `after_stats.rows`、示例 2 有显著项。
- 后端单测：`build_compact_summary` 在 `analysis_result=None` 时，`analyzed_rows` 回退到 `after_stats.rows`，规则报告写"未执行默认分析"。
- 前端：给竞态丢弃和"过期即重新获取"的逻辑写 vitest（建议抽成 composable，例如 `useDefaultAnalysis`）。
- 手工冒烟：两份示例在浏览器里**不做深度统计**，直接生成报告，截图"字段语义结构"一段。

**Prompt**

```text
【任务 R2：默认分析接回报告 P1-7】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 R1、R3、R4 的最新本地 main。
先阅读 docs/ROADMAP_V0.5.1.md 的 §0.3 Q3、§1、§4 R2，以及 docs/CURRENT_STATE_AUDIT.md 的 P1-7；
阅读 R1、R3、R4 的回执（docs/plan/RECEIPTS.md 的 v0.5.1 小节），了解 warnings 字段、renderMarkdown、datasetKey 的现状。

1. 新建分支 fix/R2-analyze-to-report。
2. 先核对数据契约：AnalyzeResponse.column_types 的实际键名，与 reporter.build_compact_summary 和 _build_fallback_markdown
   读取的键名逐一对照。写一个能复现"字段计数为 0"的失败测试。
3. 后端：修正键名不一致；实现 analyzed_rows 的回退链；处理 column_types 缺失时的文案；把 warnings 带进摘要并在规则报告中呈现。
   确认清洗后的分析读取的是 _cleaned.csv。
4. 前端：按「设计」在体检、清洗、进入报告 Tab 三个时机获取默认分析，并做竞态保护（基于 R4 的 datasetKey）；
   接通 onDataAnalyzed 和 analysisResult；加一个轻量的默认分析概览（尽量复用现有区域）。
5. 补齐后端 e2e 测试、单测和前端 composable 测试；运行后端全量 pytest（带覆盖率）和 npm run verify。
6. 浏览器手工冒烟：两份示例不做深度统计直接生成报告，截图存放到 docs/images/v0.5.1/。
7. 提交后按 §1.4 输出回执（门禁 Q3），附两份示例报告中"字段语义结构"一段的原文。
```

---

### R5 文档与审计闭环

**修改范围**
- `docs/CURRENT_STATE_AUDIT.md` 末尾新增 **§11 处置状态（v0.5.1 回填）** 表，列为：编号 | 标题 | 状态（✅ 已修 / ⏸ 延后 / ❎ 不修）| 修复提交 | 回归测试（文件::用例）| 备注。P0-1 到 P1-9 要全部填写；P2 的 12 项也要逐项写明（已修、延后或不修，延后的指向 §7 待办）。
  - v0.5.0 的修复对应关系：P0-1 → T5，P0-2 → T3，P0-3 → BUG-T2-01，P1-1 到 P1-4 → BUG-T1-01 到 T1-04。具体 SHA 从 `git log` 中核对，不要凭记忆填写。
- `CHANGELOG.md` 新增 `[0.5.1]`：Fixed（P1-5 到 P1-9）、Changed（`sig_label` 口径、相关矩阵允许 `null`、新增 `warnings`）、Security（报告 XSS 防护、DOMPurify）。
- `frontend/package.json` 的 version 改为 `0.5.1`（同步 `package-lock.json`）。
- README：
  - 架构图和数据流里，`/api/analyze` 连到 Reporter；
  - API 一览中 `/api/analyze` 的说明更新，标明响应新增 `warnings`；
  - 报告一节说明"默认分析自动执行并接入报告"，以及"报告渲染经过 HTML 消毒"；
  - 链接检查仍然 100% 通过。

**Prompt**

```text
【任务 R5：文档与审计闭环】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 R1–R4 的最新本地 main。
先阅读 docs/ROADMAP_V0.5.1.md 的 §0.3 Q7/Q8、§4 R5，以及 docs/plan/RECEIPTS.md 中 v0.5.0 和 v0.5.1 的全部回执。

1. 新建分支 docs/R5-audit-closure。
2. 在 CURRENT_STATE_AUDIT.md 中新增 §11 处置状态表，覆盖 P0、P1、P2 的全部条目。提交 SHA 和测试用例名
   必须用 git log、git log -S 和测试文件逐一核实，不能编造。
3. 更新 CHANGELOG（0.5.1）、前端版本号（含 lock 文件）、README（数据流、API 说明、安全说明）。
4. 重新运行 README 链接检查和接口对照，结果附进回执。
5. 提交后按 §1.4 输出回执（门禁 Q7、Q8）。
```

---

### R6 独立验收

由**没有参与 R0–R5 的新 Agent** 执行。不修改业务代码和测试代码。

**验收清单**

| # | 门禁 | 方法 |
|---|---|---|
| V1 | Q0-a | 删掉 `backend\.venv` 后用 lock 文件重建，运行 `pytest -rxs --cov=app --cov-report=term`：全部通过，xfail = 0，总覆盖率 ≥ 80%，stats_engine ≥ 85% |
| V2 | Q0-b | 删掉 `node_modules` 后运行 `npm ci`，再运行 `npm run verify`，退出码为 0 |
| V3 | Q0-c、Q3 | 启动 uvicorn，用 `Invoke-RestMethod` 对两份示例走完全流程（含 `/api/analyze`、`/api/report`）；**自己编写**脚本核对报告里字段语义计数等于 analyze 的 `column_types`、`analyzed_rows` 等于 `after_stats.rows`、示例 2 含显著项 |
| V4 | Q0-d | 对比 `git diff v0.5.0 基线..main -- backend/app/schemas/`（基线用 T8 的合并提交 `c50bce5`）：成功响应字段没有删除或改名 |
| V5 | Q1 | 独立构造"对照组中一组 n = 1"的数据，调用 `/api/stats/difference`，核对 `sig_label`、`p_adj`、note 次数，并用 statsmodels `multipletests` 独立计算 FDR 进行比对 |
| V6 | Q2 | 构造包含常数列的 CSV，调用 `/api/analyze/{id}`：相关矩阵中对应单元为 `null`，对角线为 1.0，`warnings` 非空 |
| V7 | Q4 | 后端：用恶意列名和文件名生成规则报告，检查转义。前端：浏览器中上传恶意列名的 CSV → 清洗 → 生成报告，确认没有弹窗，DevTools 中报告容器里没有 `<img onerror>` 或 `<script>` 节点（截图）。另外核对 `renderMarkdown.spec.js` 至少覆盖 6 种载荷 |
| V8 | Q5 | 浏览器：多 Sheet xlsx 做分析 → 切表，面板和徽章已清空，重新分析没有 400（截图） |
| V9 | Q3（UI） | 浏览器：两份示例不做深度统计直接生成报告，"字段语义结构"计数非 0（截图） |
| V10 | Q6 | 在 `release/v0.5.1` 最新提交上，`gh run view` 显示四个 job 都是 success（附 URL） |
| V11 | Q7 | 抽查审计 §11 中至少 5 条记录：SHA 在 `git log` 中存在，测试用例名在测试文件中存在 |
| V12 | Q8 | CHANGELOG 中有 0.5.1；`package.json` 的版本是 0.5.1；README 链接全部有效 |
| V13 | 安全 | `git log -p release/v0.5.1` 中没有密钥；`.env` 和 `backend/tmp` 没有被跟踪；`npm audit --omit=dev` 列出的结果和已知的 ECharts 公告一致，没有新增 high 或 critical |

**判定规则**：V1–V13 全部通过才是 PASS。V10 的远程 CI 如果因为 GitHub 侧故障暂时无法完成，可以判 CONDITIONAL PASS，但必须写明重试方式。

**产出**：`docs/ACCEPTANCE_REPORT_v0.5.1.md`，格式同 v0.5.0 的验收报告，写明每一项的命令、证据和截图路径。

**Prompt**

```text
【任务 R6：v0.5.1 独立验收】仓库 E:\knowledge_database\files\dirty-data-savior，R0–R5 已全部合并进本地 main，并已推送到 origin/release/v0.5.1。
你是独立验收工程师，没有参与开发。请以怀疑的态度验证，不要相信任何回执里的结论。

1. 阅读 docs/ROADMAP_V0.5.1.md 全文，重点是 §0.3 的门禁和 §4 R6 的验收清单。
2. 新建分支 qa/R6-acceptance，逐项执行 V1–V13。每一项都要实际运行命令或操作浏览器，记录命令和关键输出。
   V3、V5、V6 的核对脚本必须自己独立编写，不能复用 backend/tests 里的代码。
   浏览器验证项（V7、V8、V9）的截图保存到 docs/images/acceptance-v0.5.1/。
3. 不修改任何业务代码和测试代码。发现问题时只记录（严重度、复现步骤、定位线索）。
4. 生成 docs/ACCEPTANCE_REPORT_v0.5.1.md，按判定规则给出 PASS / CONDITIONAL PASS / FAIL，提交后按 §1.4 输出回执。
   不要推送，由协调者合并后推送，并确认远程 CI 结果。
```

---

## 5. 风险与应对

| 风险 | 应对 |
|---|---|
| `sig_label` 由 `"ns"` 改为 `"-"` 影响前端 CLD 或表格展示和报告文案 | R1 同步修改前端格式化和 `buildStatsSummary` 的测试；R5 写进 CHANGELOG "Changed"；R6 的 V4 核对契约 |
| 相关矩阵出现 `null`，导致 ECharts 热力图或报告强相关筛选报错 | R1 前端对 `null` 做兜底；`reporter` 的强相关筛选要跳过 `None`（R2 补测试） |
| 接回 `/api/analyze` 后，每次清洗多一次请求，大文件变慢 | 审计实测 20 万行分析耗时 0.79 s，可以接受；R2 做竞态丢弃，避免重复渲染 |
| R2 和 R3、R4 在 `App.vue`、`reporter.py` 上冲突 | R2 放在第 2 波，基于已合并的 main 开发 |
| Linux CI 和 Windows 本地行为不同（路径大小写、lock 文件里的平台包） | R0 先暴露问题；每波合并后都推送 `release/v0.5.1`，让 CI 提前反馈 |
| DOMPurify 误删正常的 Markdown 元素（表格、代码块） | R3 的 vitest 正向用例锁定表格、代码块、标题的渲染 |
| 本地 venv 的 `_ctypes` DLL 加载失败 | 按 §1 第 3 条处理 |

---

## 6. 进度跟踪（由协调者维护）

| ID | 门禁 | 状态 | 分支 | 合并提交 | 备注 |
|---|---|---|---|---|---|
| R0 | Q6（v0.5.0） | ✅ 已合并 | ci/R0-remote-fix | 448c23b | run 47069236441；四个 job 全绿 |
| R1 | Q1 Q2 | ✅ 已合并 | fix/R1-stats-guards | f888534 | 124 passed；总覆盖 92%、stats_engine 88%；无 xfail/skip |
| R3 | Q4 | ✅ 已合并 | fix/R3-report-xss | bc97fa1 | 124 passed；reporter 88%；25 前端测试；8 类 XSS 载荷已覆盖 |
| R4 | Q5 | ✅ 已合并 | fix/R4-sheet-reset | 6a57e31 | 30 前端测试；多 Sheet 切表清空与重新分析 200 |
| R2 | Q3 | ✅ 已合并 | fix/R2-analyze-to-report | 621b121 | 129 后端、33 前端测试；两份示例直接生成报告 |
| R5 | Q7 Q8 | ✅ 已合并 | docs/R5-audit-closure | d900ea4 | 24/24 审计条目；版本 0.5.1；文档与链接检查通过 |
| R6 | Q0–Q8 | ✅ 已合并 | qa/R6-acceptance | c465a6a | PASS；V1–V13 全通过；129 后端/33 前端测试 |
| 推送 | — | ✅ | `release/v0.5.1` | c465a6a | 每波 CI 均绿；最终 run 47083512831 四个 job success |

状态图例：⬜ 待开始 · 🔄 进行中 · 🔍 待复核 · ✅ 已合并 · ❌ 阻塞

---

## 7. 待办（v0.6 候选，本轮不做）

- **安全**：ECharts 主版本升级（`GHSA-fgmj-fm8m-jvvx`），配合 Vite、Vitest 一起升级。
- **性能**：ECharts 按需引入或动态 import，拆分 1.33 MB 的主包；`async def` 路由里的同步 pandas、scipy 计算改用 `run_in_threadpool`。
- **审计中延后的 P2**：图表折叠状态下导出为空白图、缺少 `ResizeObserver`、"已选 0 / N 组"的语义陷阱、n = 1 组的标准差写成 0.0、数值分组列 `'1.0'` 回传后得到 400、PCA 保留零方差列产生伪主成分、无对照组时 `posthoc.method` 为空串。
- **部署**：后端镜像加 HEALTHCHECK、改为非 root 用户、配置 workers；Playwright UI 端到端测试纳入 CI。
- **功能**：报告导出 PDF/Word、清洗策略模板、效应量和统计功效分析。
