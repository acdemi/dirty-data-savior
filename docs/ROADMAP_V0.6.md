# Dirty Data Savior v0.6.0：个人科研分析全能工作台 · 计划、验收门禁与 Agent Prompts

> 版本：v1.0 · 制定日期：2026-12-03 · 基线：`master` / `main` = `13b0b43`（tag `v0.5.1`）
>
> 定位：**个人本地 / 课题组自用的科研与工程数据分析工作台**。本轮不做鉴权、多租户、分布式任务队列，集中投入在**高频统计检验补齐、进阶建模分析、科研精度收口与个人导出提效**。
>
> 全局工程约定沿用 [`ROADMAP_TO_ACCEPTANCE.md` §1](./ROADMAP_TO_ACCEPTANCE.md) 与 [`ROADMAP_V0.5.1.md` §1](./ROADMAP_V0.5.1.md)，本文 §1 只列增量规则。

---

## 0. 范围总览与验收门禁

### 0.1 本轮功能清单（已获用户确认）

| 类别 | 模块 | 核心统计方法与产物 |
|---|---|---|
| **精度收口 + 差异补强** | V1 | • 4 个科研精度 P2：PCA 跳过零方差列、`n=1` 组 SD 返回 `null`、数值分组列 `'1.0'` 匹配 400 修复、折叠态导出空白 PNG 修复 + `n=1` 跳过比较 warning 文案细化<br>• 方差不齐时补 **Welch ANOVA**；非参数多组补 **Dunn 事后两两比较（BH-FDR 校正 + 紧凑字母标记 CLD）** |
| **刚需统计** | V2 T 检验工作台 | 独立样本（Student t / Welch t + Mann-Whitney U）、配对样本（Paired t + Wilcoxon 符号秩）、单样本（One-sample t vs 目标值 $\mu_0$ + Wilcoxon）；输出 $t/U/W$、$df$、精确 $p$、均值差与 **95% CI**、效应量（**Cohen's $d$ / Hedges' $g$ / $d_z$**）与配套图 |
| **刚需统计** | V3 分类变量检验 | 交叉列联表、Pearson 卡方、Yates 连续性校正、2×2 且最小期望频数 $< 5$ 自动切换 **Fisher 精确检验**、效应量 **Cramér's $V$**、标准化残差、堆叠百分比柱状图 |
| **进阶分析** | V4 双因素 ANOVA | 两个分类因子 + 数值指标：Type II SS 主效应 A、主效应 B、交互作用 A×B 的 $F / p / \eta_p^2$、边际均值表（Mean ± SD）与**交互作用折线图** |
| **进阶分析** | V5 分布与正态诊断 | 直方图 + 正态拟合曲线、**Q-Q 图**（理论分位数 vs 样本分位数）、偏度/峰度、分位数表（Min / P5 / P25 / P50 / P75 / P95 / Max）、Shapiro-Wilk 正态检验 |
| **进阶分析** | V6 二分类逻辑回归 | `statsmodels.Logit` 估计系数、**OR（比值比）与 95% CI**、Wald $p$、McFadden 伪 $R^2$、混淆矩阵（准确率/精确率/召回率/F1）、**ROC 曲线与 AUC**；完美分离/奇异矩阵优雅降级为 `error_detail` |
| **集成与个人提效** | V7 | • 统一挂载 5 个新接口并接入 Tab2 导航与 `datasetKey` 重置<br>• `buildStatsSummary.js` + `reporter.py` 接入 5 类新统计摘要（零幻觉 + XSS 转义）<br>• `StatsTable.vue` 增加**三线表一键复制（TSV / Markdown）**<br>• 新增 `POST /api/export/bundle`（Python 标准库 `zipfile` 零依赖），一键导出 ZIP（清洗后 CSV + 报告 MD + 统计汇总 JSON/CSV） |

### 0.2 v0.6.0 验收门禁（全部满足才算 PASS）

**回归门禁（v0.5.1 成果不能倒退）**
- **M0-a**：后端全量 `pytest -rxs --cov=app --cov-report=term` 通过，xfail = 0，无新增 skip；总覆盖率 ≥ **85%**，`stats_engine.py` 及新增 `stats_*.py` 模块各自覆盖率 ≥ **85%**。
- **M0-b**：`cd frontend; npm run verify` 退出码为 0（全部 SFC、Vitest、production build、`check:build` 通过）。
- **M0-c**：现有 13 个 API 路径与成功响应字段**无删除、无改名**（只允许新增可选字段）。
- **M0-d**：**零新增 Python 运行时依赖**（全部统计方法基于现有 `scipy`、`statsmodels`、`scikit-learn`、`pandas`、`numpy` 和标准库 `zipfile` 实现）。

**功能与数值正确性门禁**

| 编号 | 模块 | 可执行判据（独立参考对拍） |
|---|---|---|
| **M1** | V1 精度与多组补强 | ① 含零方差列的数据跑 PCA，不产出 `eigenvalue = 0` 的伪主成分，且 `warnings` 说明已剔除该列；② `n=1` 组的 `sd` 为 `null`（不再是 `0.0`），跳过比较的 `warnings` 含 `n<2`；③ 数值分组列（如 `1, 2, 3`）传 `selected_groups=["1", "2"]` 正常返回 200；④ 折叠态点击导出 PNG 能得到非空图像（或自动先展开再导出）；⑤ 方差不齐数据返回 Welch ANOVA（与 `statsmodels.stats.oneway.anova_oneway(..., use_var='unequal')` 一致）；⑥ 3 组非参数数据返回 Dunn 事后两两比较（含 tie 校正 + BH-FDR）与 CLD 字母标记，与独立公式对拍相对误差 $\le 10^{-6}$ |
| **M2** | V2 T 检验工作台 | 独立样本 Student/Welch t、Mann-Whitney U、配对 t、Wilcoxon、单样本 t 全部与 `scipy.stats` 独立计算值一致；均值差 95% CI、Cohen's $d$ / Hedges' $g$ / $d_z$ 与教科书公式手算值一致（按返回舍入位数比对）；样本不足或常量差值时退化为 `error_detail` 且不报 500 |
| **M3** | V3 列联表检验 | Pearson $\chi^2$、Yates 校正、Fisher 精确检验（2×2 且最小期望频数 $<5$ 自动触发）、Cramér's $V$ 与 `scipy.stats.chi2_contingency` / `fisher_exact` 独立值一致；期望频数 $<5$ 占比超过 20% 时给出 warning；支持行列百分比与标准化残差 |
| **M4** | V4 双因素 ANOVA | Type II SS 主效应 A、主效应 B、交互作用 A×B 的 $F$、$p$、$\eta_p^2 = SS_{\text{effect}} / (SS_{\text{effect}} + SS_{\text{resid}})$ 与 `statsmodels` `anova_lm(..., typ=2)` 独立计算一致；**中文列名、含空格/括号/百分号的列名**（如 `温度 (℃)`、`处理组-1`）不会导致公式解析报错；缺失单元/单水平因子时优雅降级为 `error_detail` |
| **M5** | V5 分布与正态诊断 | 偏度/峰度与 `scipy.stats.skew` / `kurtosis` 一致；分位数（P5/P25/P50/P75/P95）与 `numpy.percentile` 一致；Q-Q 图理论分位数与 `scipy.stats.probplot` 一致；大样本（> 3000 点）Q-Q 点正确降采样且不卡顿；Shapiro-Wilk 超过 5000 点固定种子降采样 |
| **M6** | V6 二分类逻辑回归 | `statsmodels.Logit` 系数、标准误、Wald $p$、OR（$e^\beta$）、95% CI（$e^{\beta \pm 1.96\,SE}$）、McFadden 伪 $R^2$、AUC/ROC 与独立参考脚本一致；自动识别 0/1 或两类字符串标签并明确回显正类标签；完美分离或非二分类 Y 时返回友好 `error_detail` 而非 500 |
| **M7** | V7 集成与报告联动 | ① 5 个新接口全部挂在 `/api/stats/*`，切换 Excel Sheet 时 9 个统计面板全部重置无残留；② 至少任选 2 个新模块运行后生成无 Key 规则报告，报告正文中包含对应模块的数值摘要，且含恶意列名时仍通过 XSS 消毒；③ `StatsTable.vue` 支持一键复制 TSV 与 Markdown（有 vitest 覆盖）；④ `POST /api/export/bundle` 返回合法 ZIP（可用 `zipfile.ZipFile` 解压验证含清洗 CSV 与报告 MD） |
| **M8** | V8 文档与审计闭环 | `CURRENT_STATE_AUDIT.md` §11 回填 V1 关闭的 4 个 P2；`CHANGELOG.md` 新增 `0.6.0`；`frontend/package.json` 版本升至 `0.6.0`；`README.md` 更新全部新增接口、统计能力表与链接检查 100% 通过 |
| **M9** | V9 远程 CI | 推送到 `release/v0.6.0` 后，GitHub Actions 4 个 job（Backend 3.11 / 3.12、Frontend、Docker）全部 success |

---

## 1. 增量架构与防冲突约定

1. **后端模块化（防冲突铁律）**：
   - **禁止**把 V2–V6 的实现堆进 `backend/app/services/stats_engine.py`（该文件已 ~1500 行）。
   - V2–V6 各自新建独立服务模块与独立 Schema 文件：
     - `backend/app/services/stats_ttest.py` + `backend/app/schemas/stats_ttest.py`
     - `backend/app/services/stats_contingency.py` + `backend/app/schemas/stats_contingency.py`
     - `backend/app/services/stats_twoway.py` + `backend/app/schemas/stats_twoway.py`
     - `backend/app/services/stats_distribution.py` + `backend/app/schemas/stats_distribution.py`
     - `backend/app/services/stats_logistic.py` + `backend/app/schemas/stats_logistic.py`
   - 公共工具（`sanitize_json`、`_safe_float`、`_sig_label`、`_load_stats_dataframe`、`_apply_group_filter`、`_compact_letter_display`）直接从 `app.services.stats_engine` 导入复用，**V2–V6 不得修改 `stats_engine.py`、`routes.py`、`reporter.py`**（路由挂载与报告接线统一在 Wave 2 的 V7 完成）。
2. **前端模块化（防冲突铁律）**：
   - V2–V6 各自新建独立面板组件（`TTestPanel.vue`、`ContingencyPanel.vue`、`TwoWayAnovaPanel.vue`、`DistributionPanel.vue`、`LogisticPanel.vue`），接口调用函数先写在面板内或独立小模块中；**V2–V6 不得修改 `AnalysisPanel.vue`、`App.vue`、`client.js`、`buildStatsSummary.js`**（统一在 V7 接线与收口）。
   - 每个新面板必须遵循相同的 props / emits 契约：
     - Props：`fileId`, `datasetKey`, `columnsInfo`, `groupCol`, `groups`, `active`
     - Emits：`result`（重置或清空时必须 `emit('result', null)`）
     - 统一复用 `StatsTable.vue`、`StatsChartCard.vue` 和 `statsFormat.js`。
3. **分支与推送**：
   - 本地开发分支：`feat/V1-...` 到 `qa/V9-acceptance`，由协调者 `git merge --no-ff` 进本地 `main`。
   - **仅协调者**执行推送：`git push origin main:release/v0.6.0`。**严禁未经用户再次授权直接推送 `master`**。
4. **回执**：追加到 `docs/plan/RECEIPTS.md` 的 `## v0.6.0` 小节，写明门禁编号 M0–M9。

---

## 2. 任务波次与依赖

```mermaid
flowchart LR
    V1["V1 精度P2与多组补强"] --> V7["V7 全链路集成与导出"]
    V2["V2 T检验工作台"] --> V7
    V3["V3 列联表卡方/Fisher"] --> V7
    V4["V4 双因素ANOVA"] --> V7
    V5["V5 分布与正态诊断"] --> V7
    V6["V6 二分类逻辑回归"] --> V7
    V7 --> V8["V8 文档与审计闭环"]
    V8 --> V9["V9 独立验收与CI"]
```

| ID | 任务 | 依赖 | 波次 | 预估 | 对应门禁 |
|---|---|---|---|---|---|
| V1 | 科研精度 P2 收口 + Welch ANOVA + Dunn 事后 | — | 第 1 波（并行） | 1 天 | M1 |
| V2 | T 检验工作台（独立/配对/单样本 + 非参数对照） | — | 第 1 波（并行） | 1 天 | M2 |
| V3 | 分类变量列联表检验（卡方 / Fisher / Cramér's V） | — | 第 1 波（并行） | 0.5–1 天 | M3 |
| V4 | 双因素方差分析（Two-way ANOVA + 交互图） | — | 第 1 波（并行） | 1 天 | M4 |
| V5 | 分布探索与正态诊断（直方图 + Q-Q + 分位数） | — | 第 1 波（并行） | 0.5–1 天 | M5 |
| V6 | 二分类逻辑回归（OR / 95% CI / ROC / AUC） | — | 第 1 波（并行） | 1 天 | M6 |
| V7 | 路由挂载 + Tab2 导航 + 报告联动 + 复制与 ZIP 导出 | V1–V6 | 第 2 波 | 1.5 天 | M7 |
| V8 | 文档同步 + 审计回填 + 版本 0.6.0 | V7 | 第 3 波 | 0.5 天 | M8 |
| V9 | 独立验收 + 真实脏数据抽测 + 远程 CI | V8 | 第 4 波 | 1 天 | M0–M9 |

> 第 1 波 6 个任务按 §1 的模块隔离规则**几乎零文件重叠**，可以全部并行开发，大幅缩短总工期。

---

## 3. 协调者 Prompt

```text
你是 Dirty Data Savior v0.6.0 的交付协调者。仓库：E:\knowledge_database\files\dirty-data-savior。
任务说明书：docs/ROADMAP_V0.6.md（下称"计划"）。请先完整阅读计划，以及它引用的
docs/ROADMAP_TO_ACCEPTANCE.md §1 和 docs/ROADMAP_V0.5.1.md §1。

职责：
1. 按计划 §2 的波次派发：
   - 第 1 波并行派发 V1、V2、V3、V4、V5、V6（严格检查 §1 模块隔离，防止修改共享文件）。
   - 第 2 波派发 V7；第 3 波派发 V8；第 4 波派发 V9。
   派发时附上对应任务的 Prompt 原文和 §1 增量约定。
2. 每收到一份回执，亲自运行验收命令并对照 §0.2 门禁复核：
   - 通过：git merge --no-ff 进本地 main，更新计划 §6 进度表。
   - 不通过：把失败命令与输出原样退回，最多两轮；还不通过则标 ❌ 上报用户。
3. 推送策略：第 2 波（V7）与第 4 波（V9）合并完成后，推送到 `release/v0.6.0`：
   `git push origin main:release/v0.6.0`（严禁推送或强推 master）。
   推送后用 `gh run list --branch release/v0.6.0` 检查 4 个 CI job 是否全绿。
4. V9 判定 PASS 且远程 CI 全绿后，向用户提交总结：M0–M9 状态、新增统计能力清单、远程 CI URL、
   建议的 PR（release/v0.6.0 → master）标题与描述。不要自行合并 master。
```

---

## 4. 任务详情与 Prompts

### V1 科研精度 P2 收口 + 多组差异补强（Welch ANOVA + Dunn）

**目标**：关闭 4 个影响科研准确性的 P2，并补齐多组差异分析的“方差不齐”与“非参数事后”分支。

**修改范围**
1. **4 个精度 P2 收口**：
   - `stats_engine.py`（PCA）：剔除零方差列（`std == 0`），不再输出 `eigenvalue = 0` 的伪主成分，在 `warnings` 中写明被剔除的列名；若剩余有效列 < 2 则返回友好 `error_detail`。
   - `stats_engine.py`（`_describe_group`）与 `analyzer.py`：`n = 1` 组的 `sd` / `se` 返回 `None`（不再写成 `0.0`）；同时在 `DifferenceResponse` 的 `n = 1` 跳过比较 `warnings` 中显式写出 `n < 2` 原因。
   - `stats_engine.py`（`_apply_group_filter`）：数值分组列转字符串时规范化整数浮点尾缀（如 `1.0` → `1`），让前端传 `["1", "2"]` 与后端分组值一致匹配，不再报 400。
   - `StatsChartCard.vue`：折叠态点击导出 PNG 时，若容器尺寸为 0×0，先临时展开/等待 `nextTick` 渲染完成后再 `getDataURL`（或离屏实例导出），避免导出空白图；同时补 `ResizeObserver` 监听父容器宽度变化。
2. **多组差异补强（`stats_engine.py` + `schemas/stats.py` + `DifferencePanel.vue`）**：
   - 新增可选字段 `welch_anova`（`f_stat`, `df_num`, `df_denom`, `p_value`, `is_significant`, `note`）：调用 `statsmodels.stats.oneway.anova_oneway(groups_list, use_var="unequal")`，方差不齐（Levene $p < 0.05$）时自动推荐参考 Welch ANOVA 或 Kruskal-Wallis。
   - 新增可选字段 `dunn_cld`（复用 `CldResult` 结构）：当组数 $\ge 2$ 且无严重样本不足时，实现 **Dunn 事后两两比较（含结/tie 校正 + BH-FDR 校正）**，并复用 `_compact_letter_display` 生成非参数紧凑字母标记（`method = "Dunn (BH-FDR)"`）。
   - `DifferencePanel.vue`：在界面中展示 Welch ANOVA 结果行（方差不齐时高亮提示）与非参数模式下的 Dunn 事后表/字母标记。

**测试**：`tests/test_stats_difference.py`、`tests/test_stats_correlation_pca.py` 新增对拍测试覆盖 M1 ①–⑥；前端新增折叠态导出与 `n=1` SD 显示 `—` 的 Vitest。

**Prompt**

```text
【任务 V1：科研精度 P2 收口与多组差异补强】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M1、§1 和 §4 V1。

1. 新建分支 feat/V1-precision-and-multigroup。
2. 先写失败测试覆盖 M1 ①–⑥（特别是 Welch ANOVA 对拍 statsmodels、Dunn tie 校正 + BH-FDR 对拍手算公式、
   PCA 零方差列、n=1 SD 为 None、数值分组列 "1" 匹配）。
3. 实施后端修改（stats_engine.py、analyzer.py、schemas/stats.py）与前端修改（DifferencePanel.vue、StatsChartCard.vue）。
   保持现有字段向后兼容，只新增可选字段（welch_anova、dunn_cld）。不新增任何第三方依赖。
4. 运行后端全量 pytest（带覆盖率）与 cd frontend; npm run verify，全部通过后提交，按 §1.4 输出回执（门禁 M1）。
```

---

### V2 T 检验工作台（独立 / 配对 / 单样本）

**目标**：提供完整的科研 T 检验及非参数对照能力。

**后端**：新建 `backend/app/schemas/stats_ttest.py` 与 `backend/app/services/stats_ttest.py`，导出 `run_ttest(req: TTestRequest) -> dict`。
- 支持 3 种模式 `mode: Literal["independent", "paired", "one_sample"]`：
  - **`independent`**：选 `group_col` + 恰好 2 个分组（`selected_groups` 或组列恰有 2 组）+ `metric`。
    - 前提体检：两组 Shapiro-Wilk + Levene 方差齐性。
    - 参数检验：同时计算 **Student t**（`equal_var=True`）与 **Welch t**（`equal_var=False`），根据 Levene 自动标注 `recommended_parametric`；输出 $t$、$df$（Welch 用 Welch-Satterthwaite 自由度）、$p$、均值差、`ci_low` / `ci_high`（95% CI）、**Cohen's $d$** 与 **Hedges' $g$**。
    - 非参数对照：**Mann-Whitney U**（`scipy.stats.mannwhitneyu(..., alternative=...)`）+ 秩二列相关 $r$。
  - **`paired`**：选两列数值指标 `metric_a`、`metric_b`（自动按行对齐剔除任一缺失）。
    - 前提体检：差值 $d = A - B$ 的 Shapiro-Wilk 正态性检验。
    - 参数检验：**Paired t-test**（`scipy.stats.ttest_rel`），输出 $t$、$df = n-1$、$p$、平均差值、95% CI、**Cohen's $d_z = \bar{d} / s_d$**。
    - 非参数对照：**Wilcoxon 符号秩检验**（`scipy.stats.wilcoxon`；差值全为 0 时优雅降级为 warning）。
  - **`one_sample`**：选单列 `metric` + 目标基准值 `test_value: float`（$\mu_0$）。
    - 前提体检：Shapiro-Wilk。
    - 参数检验：**One-sample t-test**（`scipy.stats.ttest_1samp`），输出 $t$、$df = n-1$、$p$、均值与 $\mu_0$ 差值、95% CI、Cohen's $d = (\bar{x}-\mu_0)/s$。
    - 非参数对照：差值 $x - \mu_0$ 的 **Wilcoxon 符号秩检验**。
- 支持 `alternative: Literal["two-sided", "greater", "less"] = "two-sided"` 与 `alpha: float = 0.05`。
- 配套绘图数据：
  - `independent`：两组均值 ± SD + 散点/箱线图数据；
  - `paired`：前后配对连线散点数据（超 200 对时等距抽样展示，计算用全量）+ 差值分布；
  - `one_sample`：样本分布 + 基准线 $\mu_0$。
- **不修改 `routes.py`、`stats_engine.py`**。

**前端**：新建 `frontend/src/components/stats/TTestPanel.vue`（遵循 §1 props/emits 契约，模式切换器：独立样本 / 配对样本 / 单样本，三线表展示参数 + 非参数对照结果与效应量，ECharts 绘图卡片；不修改 `AnalysisPanel.vue` / `client.js`）。

**测试**：`backend/tests/test_stats_ttest.py`（3 种模式 × 参数/非参数 × 双侧/单侧 × 边界退化，全部与 `scipy.stats` 独立对拍）；前端可加纯函数测试或 SFC 校验通过。

**Prompt**

```text
【任务 V2：T 检验工作台】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M2、§1（严禁修改共享文件）和 §4 V2。

1. 新建分支 feat/V2-ttest-workbench。
2. 新建 backend/app/schemas/stats_ttest.py 和 backend/app/services/stats_ttest.py，实现 run_ttest，
   复用 stats_engine 的 sanitize_json/_safe_float/_sig_label/_load_stats_dataframe/_apply_group_filter。
   覆盖独立样本（Student + Welch + Mann-Whitney）、配对样本（Paired t + Wilcoxon）、单样本（One-sample t + Wilcoxon），
   含 95% CI、Cohen's d / Hedges' g / d_z、双侧/单侧选项及配套图数据。
3. 编写 backend/tests/test_stats_ttest.py，与 scipy.stats 独立计算值逐项对拍，覆盖率 ≥ 85%。
4. 新建 frontend/src/components/stats/TTestPanel.vue（直接调用 POST /api/stats/ttest，遵守 §1 契约）。
   不要修改 routes.py、stats_engine.py、AnalysisPanel.vue、client.js。
5. 运行 pytest（含 test_stats_ttest.py 覆盖率）和 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M2）。
```

---

### V3 分类变量列联表检验（卡方 / Fisher / Cramér's V）

**目标**：补齐分类 × 分类变量的独立性检验。

**后端**：新建 `backend/app/schemas/stats_contingency.py` 与 `backend/app/services/stats_contingency.py`，导出 `run_contingency(req: ContingencyRequest) -> dict`。
- 输入：`file_id`, `row_col`, `col_col`（不能相同，支持可选 `group_col`/`selected_groups` 先筛子集）。
- 计算：
  - 构造 $R \times C$ 观测频数表（剔除任一列缺失；若 $R < 2$ 或 $C < 2$ 或类别过多 > 30 返回 `error_detail`）。
  - 期望频数矩阵、行百分比、列百分比、标准化残差 $(O - E) / \sqrt{E}$。
  - **Pearson 卡方检验**（`chi2_contingency(table, correction=False)`）；若为 $2 \times 2$ 同步给出 **Yates 连续性校正**（`correction=True`）与 **Fisher 精确检验**（`scipy.stats.fisher_exact`）。
  - 自动推荐策略：`2×2` 且最小期望频数 $< 5$ 时自动推荐 Fisher 精确检验；多维表期望频数 $< 5$ 单元格占比 $> 20\%$ 时写入 `warnings`。
  - 效应量：**Cramér's $V = \sqrt{\chi^2 / (N \cdot \min(R-1, C-1))}$**（$2\times 2$ 时等价于 $\phi$ 系数）。
- 配套绘图数据：按行分组的 **100% 堆叠百分比柱状图**数据。

**前端**：新建 `frontend/src/components/stats/ContingencyPanel.vue`（选择行/列分类变量、展示检验结论卡片 + 观测/期望频数与百分比切换三线表 + 堆叠百分比柱状图；遵守 §1 契约，不修改共享文件）。

**测试**：`backend/tests/test_stats_contingency.py`（2×2 大样本、2×2 小样本自动推荐 Fisher、3×3 多维表、期望频数 < 5 告警、单水平退化，与 `scipy.stats` 独立对拍）。

**Prompt**

```text
【任务 V3：分类变量列联表检验】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M3、§1（严禁修改共享文件）和 §4 V3。

1. 新建分支 feat/V3-contingency-chi2。
2. 新建 backend/app/schemas/stats_contingency.py 和 backend/app/services/stats_contingency.py，实现 run_contingency。
3. 编写 backend/tests/test_stats_contingency.py，与 scipy.stats.chi2_contingency / fisher_exact 独立对拍，覆盖率 ≥ 85%。
4. 新建 frontend/src/components/stats/ContingencyPanel.vue（调用 POST /api/stats/contingency，遵守 §1 契约）。
   不要修改 routes.py、stats_engine.py、AnalysisPanel.vue、client.js。
5. 运行 pytest 与 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M3）。
```

---

### V4 双因素方差分析（Two-way ANOVA）

**目标**：支持双因子实验设计（主效应 + 交互作用）。

**后端**：新建 `backend/app/schemas/stats_twoway.py` 与 `backend/app/services/stats_twoway.py`，导出 `run_twoway_anova(req: TwoWayAnovaRequest) -> dict`。
- 输入：`file_id`, `factor_a`, `factor_b`（不能相同）, `metric`（数值列）, `ss_type: Literal[2, 3] = 2`。
- **中文与特殊列名安全**：构建临时 DataFrame，把列重命名为内部安全别名 `y`, `fa`, `fb` 再喂给 `statsmodels.formula.api.ols("y ~ C(fa) + C(fb) + C(fa):C(fb)", data=work)` + `anova_lm(..., typ=ss_type)`，输出时映射回原列名，彻底避免 patsy 公式解析中文/括号/减号崩溃。
- 输出：
  - ANOVA 表：`factor_a`、`factor_b`、`interaction`、`residual` 的 `sum_sq`, `df`, `mean_sq`, `f_stat`, `p_value`, `sig_label`, `partial_eta_sq`（$\eta_p^2 = SS_{\text{effect}} / (SS_{\text{effect}} + SS_{\text{resid}})$）。
  - 单元描述统计表（`factor_a × factor_b` 每个组合的 $n$、Mean、SD、SE；$n=1$ 时 SD/SE 为 `None`）。
  - 交互作用折线图数据（横轴 `factor_a` 水平，每条折线代表一个 `factor_b` 水平，带 Mean ± SD）。
  - 边界检查：任一因子有效水平 $< 2$、或存在空单元导致交互项不可估计、或残差自由度 $\le 0$ 时，返回清晰 `error_detail` 或退化为主效应并写入 `warnings`，绝不报 500。

**前端**：新建 `frontend/src/components/stats/TwoWayAnovaPanel.vue`（选因子 A、因子 B、数值指标；展示 ANOVA 三线表、单元均值表与交互作用折线图；遵守 §1 契约）。

**测试**：`backend/tests/test_stats_twoway.py`（平衡设计含显著交互、非平衡设计、**中文带括号列名**、空单元/单水平退化，与独立 `statsmodels` 脚本对拍）。

**Prompt**

```text
【任务 V4：双因素方差分析 Two-way ANOVA】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M4、§1（严禁修改共享文件）和 §4 V4。

1. 新建分支 feat/V4-twoway-anova。
2. 新建 backend/app/schemas/stats_twoway.py 和 backend/app/services/stats_twoway.py，实现 run_twoway_anova。
   必须使用内部安全别名（y/fa/fb）避开 patsy 对中文或特殊字符列名的语法冲突。
3. 编写 backend/tests/test_stats_twoway.py，包含中文/特殊列名用例与独立 statsmodels anova_lm 对拍，覆盖率 ≥ 85%。
4. 新建 frontend/src/components/stats/TwoWayAnovaPanel.vue（调用 POST /api/stats/twoway，遵守 §1 契约）。
   不要修改 routes.py、stats_engine.py、AnalysisPanel.vue、client.js。
5. 运行 pytest 与 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M4）。
```

---

### V5 分布探索与正态诊断

**目标**：个人拿到数据清洗后，一键看分布形态、偏峰度、分位数与 Q-Q 图。

**后端**：新建 `backend/app/schemas/stats_distribution.py` 与 `backend/app/services/stats_distribution.py`，导出 `run_distribution(req: DistributionRequest) -> dict`。
- 输入：`file_id`, `metrics: List[str]`（1–10 个数值列）, `bins: int = 20`（限制 5–60）, 可选 `group_col`/`selected_groups`。
- 对每个指标计算：
  - 基础分布量：`n`, `missing`, `mean`, `sd`, `skewness`（`scipy.stats.skew(..., bias=False)`）, `kurtosis`（`scipy.stats.kurtosis(..., bias=False)`，超额峰度）, `min`, `p5`, `p25`, `p50`, `p75`, `p95`, `max`, `iqr`。
  - Shapiro-Wilk 正态检验（> 5000 点固定种子 42 降采样）。
  - 直方图分箱数据（`bin_edges`、`counts`、`density`）+ 叠加正态 PDF 拟合曲线点（30–50 个等距点，便于 ECharts 双系列叠加）。
  - Q-Q 图点（`scipy.stats.probplot(..., dist="norm")` 的理论分位数 `x`、样本值 `y` 及参考拟合直线端点；超 3000 点按排序位置等距降采样）。
  - 常数列或有效值 < 3 时优雅处理，不产生 NaN/Inf。

**前端**：新建 `frontend/src/components/stats/DistributionPanel.vue`（多选数值列，展示分位数与正态性总表 + 选中指标的“直方图 + 正态拟合曲线”与“Q-Q 图”双图卡片；遵守 §1 契约）。

**测试**：`backend/tests/test_stats_distribution.py`（正态分布、右偏指数分布、常数列、超 5000 行大样本，与 `scipy.stats` / `numpy.percentile` 独立对拍）。

**Prompt**

```text
【任务 V5：分布探索与正态诊断】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M5、§1（严禁修改共享文件）和 §4 V5。

1. 新建分支 feat/V5-distribution-diagnostics。
2. 新建 backend/app/schemas/stats_distribution.py 和 backend/app/services/stats_distribution.py，实现 run_distribution。
3. 编写 backend/tests/test_stats_distribution.py，与 scipy.stats.skew/kurtosis/probplot/shapiro 及 numpy.percentile 独立对拍，覆盖率 ≥ 85%。
4. 新建 frontend/src/components/stats/DistributionPanel.vue（调用 POST /api/stats/distribution，遵守 §1 契约）。
   不要修改 routes.py、stats_engine.py、AnalysisPanel.vue、client.js。
5. 运行 pytest 与 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M5）。
```

---

### V6 二分类逻辑回归（OR / 95% CI / ROC / AUC）

**目标**：补齐二分类因变量建模（如 合格/不合格、阳性/阴性、流失/留存）。

**后端**：新建 `backend/app/schemas/stats_logistic.py` 与 `backend/app/services/stats_logistic.py`，导出 `run_logistic(req: LogisticRequest) -> dict`。
- 输入：`file_id`, `target_y`（二分类列）, `feature_xs: List[str]`（≥ 1 个数值自变量，自动去重）, 可选 `positive_label: Optional[str]`（未指定时默认取 `1` / `true` / `yes` / 排序后的第 2 个唯一值并明确返回 `positive_label` 和 `negative_label`）, 可选 `group_col`/`selected_groups`。
- 计算：
  - 验证有效 `target_y` 恰好有 2 个唯一值；否则返回 `error_detail`。
  - 使用 `statsmodels.api.Logit(y, sm.add_constant(X)).fit(disp=False)`：
    - 系数表（含截距）：`variable`, `coef`, `std_err`, `z_stat`, `p_value`, `sig_label`, `odds_ratio`（$\exp(\beta)$）, `or_ci_low`, `or_ci_high`（基于 `conf_int()` 取指数）。
    - 模型指标：`n`, `positive_count`, `negative_count`, `pseudo_r2`（McFadden `prsquared`）, `llr_p`（似然比检验 $p$）, `aic`, `bic`, `converged`。
  - 预测与评估（阈值 0.5）：混淆矩阵 `tn/fp/fn/tp`、`accuracy`、`precision`、`recall`、`f1`；`sklearn.metrics.roc_curve` + `roc_auc_score` 输出 `auc` 与 ROC 曲线点（超 500 点降采样）。
  - 完美分离 / 奇异矩阵 / 不收敛：捕获 `PerfectSeparationError`、`LinAlgError` 等异常，返回友好 `error_detail` 或 `warnings`，绝不返回 500。

**前端**：新建 `frontend/src/components/stats/LogisticPanel.vue`（选因变量 Y、可选正类标签、多选数值自变量 X；展示模型指标卡、OR 与 95% CI 三线表、混淆矩阵、ROC 曲线图 + OR 森林图或系数条形图；遵守 §1 契约）。

**测试**：`backend/tests/test_stats_logistic.py`（0/1 数值标签、中文/字符串二分类标签、完美分离退化、非二分类退化，与独立 `statsmodels.Logit` + `sklearn.metrics` 对拍）。

**Prompt**

```text
【任务 V6：二分类逻辑回归】仓库 E:\knowledge_database\files\dirty-data-savior，基于最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M6、§1（严禁修改共享文件）和 §4 V6。

1. 新建分支 feat/V6-logistic-regression。
2. 新建 backend/app/schemas/stats_logistic.py 和 backend/app/services/stats_logistic.py，实现 run_logistic。
3. 编写 backend/tests/test_stats_logistic.py，与 statsmodels.api.Logit 和 sklearn.metrics 独立对拍，覆盖完美分离与非二分类退化，覆盖率 ≥ 85%。
4. 新建 frontend/src/components/stats/LogisticPanel.vue（调用 POST /api/stats/logistic，遵守 §1 契约）。
   不要修改 routes.py、stats_engine.py、AnalysisPanel.vue、client.js。
5. 运行 pytest 与 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M6）。
```

---

### V7 全链路集成、报告摘要联动与个人提效导出

**目标**：把 V1–V6 全部接通为顺手的完整产品闭环，并补齐个人使用最顺手的复制与打包导出功能。

**修改范围**
1. **后端路由与打包导出**：
   - `backend/app/api/routes.py`：挂载 5 个新接口 `POST /api/stats/{ttest,contingency,twoway,distribution,logistic}`，统一复用 `validate_file_id`（若请求体含 `file_id`）。
   - 新建 `backend/app/services/exporter.py` + `POST /api/export/bundle`：接收 `file_id`、`filename`、可选 `report_markdown`、可选 `stats_summary`，使用 Python 标准库 `zipfile` 在内存中打包 ZIP 返回（包含：`cleaned.csv` 或 `parsed.csv`、`diagnostic_report.md`、`stats_summary.json`、`cleaning_audit.txt`），文件名安全转义。
2. **报告联动（`reporter.py` + `buildStatsSummary.js`）**：
   - `buildStatsSummary.js` 扩展支持 `ttest`、`contingency`、`twoway`、`distribution`、`logistic` 5 类精简摘要（不塞原始明细行）。
   - `reporter.py` 的 `_build_deep_stats_digest` 与 `_build_fallback_markdown` 支持呈现这 5 类新统计的关键结论（例如 T 检验 $t/p/d$、卡方/Fisher $\chi^2/p/V$、双因素主效应与交互 $F/p/\eta_p^2$、分布偏峰度与正态性、逻辑回归 AUC 与显著 OR 特征），**所有用户字符串继续走 `_escape_md_inline`**。
3. **前端总装与个人提效**：
   - `frontend/src/api/client.js`：导出 `runTTestAnalysis`、`runContingencyAnalysis`、`runTwoWayAnovaAnalysis`、`runDistributionAnalysis`、`runLogisticAnalysis`、`exportAnalysisBundle`；更新 V2–V6 面板改用 `client.js` 封装（统一错误提示）。
   - `frontend/src/components/stats/AnalysisPanel.vue` + `App.vue`：
     - 将 9 个统计模块组织为清晰的 3 组导航（例如：**基础探索与检验**：分布诊断 / T 检验 / 列联表卡方；**多组与多维**：组间差异与效应量 / 双因素 ANOVA / PCA；**相关与建模**：深度相关性 / 回归与 $R^2$ / 逻辑回归）。
     - `datasetKey` 切换（切 Sheet / 重上传 / 换示例）时，9 个面板的结果、徽章、报告摘要全部清空（更新 `datasetReset.spec.js`）。
   - `frontend/src/components/stats/StatsTable.vue`：在现有导出 CSV 按钮旁增加**“复制 TSV（粘贴到 Excel）”**与**“复制 Markdown 三线表”**按钮（纯格式化函数抽到 `statsFormat.js` 并加 Vitest）。
   - `frontend/src/components/ReportPanel.vue`：增加**“一键打包导出 ZIP”**按钮，调用 `POST /api/export/bundle` 下载完整分析包。

**测试**：
- `backend/tests/test_api_e2e.py`：扩展覆盖 5 个新接口 + 报告包含新统计摘要 + `POST /api/export/bundle` 解压校验。
- `backend/tests/test_reporter.py`：新增 5 类新摘要的规则报告输出与恶意列名 XSS 转义测试。
- 前端：`buildStatsSummary.spec.js`、`statsFormat.spec.js`（TSV/Markdown 复制格式化）、`datasetReset.spec.js`（9 面板重置）。

**Prompt**

```text
【任务 V7：全链路集成、报告联动与个人提效导出】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 V1–V6 的最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M7、§1 和 §4 V7。

1. 新建分支 feat/V7-integration-and-export。
2. 后端：在 routes.py 挂载 5 个新 /api/stats/* 接口与 POST /api/export/bundle（新建 app/services/exporter.py，仅用标准库 zipfile）；
   扩展 reporter.py 支持 5 类新统计摘要并保持零幻觉与 _escape_md_inline 转义。
3. 前端：在 client.js 统一封装新接口并更新 V2–V6 面板；在 AnalysisPanel.vue 分组挂载 9 个统计面板并接入 datasetKey 全量重置；
   扩展 buildStatsSummary.js；在 StatsTable.vue 增加复制 TSV / Markdown 按钮；在 ReportPanel.vue 增加一键导出 ZIP 按钮。
4. 补齐前后端集成与单测（test_api_e2e.py、test_reporter.py、buildStatsSummary.spec.js、statsFormat.spec.js、datasetReset.spec.js）。
5. 运行后端全量 pytest（总覆盖 ≥ 85%）与 cd frontend; npm run verify，提交后按 §1.4 输出回执（门禁 M7）。
```

---

### V8 文档同步与审计闭环

**修改范围**
- `docs/CURRENT_STATE_AUDIT.md` §11：回填 V1 关闭的 4 个 P2（PCA 零方差列、`n=1` SD、数值分组列 `'1.0'`、折叠态导出 + ResizeObserver），填写真实提交 SHA 与回归测试名。
- `CHANGELOG.md`：新增 `[0.6.0]`，清晰列出 Added（T 检验、列联表卡方/Fisher、Welch ANOVA/Dunn、双因素 ANOVA、分布与 Q-Q、逻辑回归、三线表复制、ZIP 打包导出）与 Fixed（4 个科研精度 P2 + `n=1` warning 文案）。
- `frontend/package.json` 与 `package-lock.json`：version 升至 `0.6.0`。
- `README.md`：更新目录树、架构图、API 一览（19 个接口与 `routes.py` 100% 对齐）、统计方法能力矩阵；运行 `scripts/check_doc_links.py` 确认零坏链。

**Prompt**

```text
【任务 V8：文档同步与审计闭环】仓库 E:\knowledge_database\files\dirty-data-savior，基于已合并 V7 的最新本地 main。
先阅读 docs/ROADMAP_V0.6.md 的 §0.2 M8 和 §4 V8。

1. 新建分支 docs/V8-release-docs。
2. 更新 CURRENT_STATE_AUDIT.md §11（用 git log 核实真实 SHA 与测试名）、CHANGELOG.md（0.6.0）、
   frontend/package.json（0.6.0）与 README.md（19 个 API 完整对照）。
3. 运行 python scripts/check_doc_links.py 并核对 README API 表 ↔ backend/app/api/routes.py 一一对应。
4. 提交后按 §1.4 输出回执（门禁 M8）。
```

---

### V9 独立验收 + 真实脏数据抽测

由**未参与 V1–V8 开发的新 Agent** 执行，不修改任何业务代码和测试代码。

**验收清单**

| # | 门禁 | 验证内容与方法 |
|---|---|---|
| X1 | M0-a | 干净 venv（`requirements.lock.txt` + `requirements-dev.txt`）跑 `pytest -rxs --cov=app --cov-report=term`：全过、xfail=0、总覆盖 ≥ 85%、各 `stats*.py` ≥ 85% |
| X2 | M0-b | `npm ci && npm run verify` 退出码 0 |
| X3 | M0-c、M0-d | `git diff v0.5.1..main -- backend/app/schemas/ backend/requirements.txt`：无破坏性契约变更、无新增 Python 运行时依赖 |
| X4 | M1 | 独立脚本验证 Welch ANOVA、Dunn tie 校正+BH-FDR、PCA 零方差、n=1 SD 为 null、数值分组 `"1"` 匹配 |
| X5 | M2 | 独立脚本用 `scipy.stats` 对拍独立/配对/单样本 T 检验及 Mann-Whitney/Wilcoxon 与 Cohen's $d$/Hedges' $g$/95% CI |
| X6 | M3 | 独立脚本对拍 2×2 大样本卡方、2×2 小样本自动 Fisher 与 Cramér's $V$ |
| X7 | M4 | 独立脚本构造**含中文括号列名**的数据，对拍双因素 ANOVA Type II SS 与 $\eta_p^2$ |
| X8 | M5 | 独立脚本对拍偏度、峰度、分位数、Q-Q 理论分位数 |
| X9 | M6 | 独立脚本对拍 `statsmodels.Logit` 的 OR/95% CI/Wald $p$、ROC/AUC，并验证完美分离不报 500 |
| X10 | M7 | API 验证新摘要进入无 Key 报告（含恶意列名 XSS 检查）；`POST /api/export/bundle` 下载 ZIP 并用 `zipfile` 校验内容 |
| X11 | 真实脏数据抽测 | 现场构造一份**模拟真实科研脏表**（5000 行、GBK 编码、含前言行、中文括号列名、混合单位如 `12.5mg`、缺失占位符 `未检出`、零方差列、二分类结局列、双分类因子），从上传 → 清洗 → 跑遍 9 个统计面板 → 生成报告 → 导出 ZIP，全程无 500、无控制台报错 |
| X12 | UI 验货 | 浏览器实测新面板（T 检验、卡方、双因素 ANOVA、分布 Q-Q、逻辑回归）、折叠态导出 PNG、三线表复制按钮、切 Sheet 全量重置，截图保存到 `docs/images/acceptance-v0.6.0/` |
| X13 | M8 | 文档链接检查 100% 通过、19 个 API 一一对应、审计 §11 抽查 4 条 SHA 与测试名有效 |
| X14 | M9 | 推送 `release/v0.6.0` 后，`gh run view` 确认 4 个远程 CI job 全绿（附 run URL） |

**产出**：`docs/ACCEPTANCE_REPORT_v0.6.0.md`，判定 PASS / CONDITIONAL PASS / FAIL。

**Prompt**

```text
【任务 V9：v0.6.0 独立验收】仓库 E:\knowledge_database\files\dirty-data-savior，V1–V8 已全部合并进本地 main，并已推送至 origin/release/v0.6.0。
你是独立验收工程师，未参与开发。请以怀疑的态度逐项实测，不信任回执结论。

1. 阅读 docs/ROADMAP_V0.6.md 全文，重点是 §0.2 门禁和 §4 V9 的 X1–X14。
2. 新建分支 qa/V9-acceptance，逐项执行 X1–X14。X4–X9 与 X11 的脚本必须由你独立编写，不得复用 backend/tests。
   UI 截图保存到 docs/images/acceptance-v0.6.0/。
3. 不修改任何业务代码和测试代码。发现问题只记录（严重度、复现步骤、定位线索）。
4. 生成 docs/ACCEPTANCE_REPORT_v0.6.0.md，给出结论，提交后按 §1.4 输出回执。不要推送，交由协调者处理。
```

---

## 5. 风险与应对

| 风险 | 应对 |
|---|---|
| `statsmodels` 公式遇到中文/特殊字符列名报错 | V4 强制使用内部安全别名 `y/fa/fb`，测试锁定中文带括号列名 |
| 逻辑回归完全分离导致 `PerfectSeparationError` 或极大系数/Inf | V6 捕获异常优雅返回 `error_detail` 或 warning，经过 `sanitize_json` 保证合法 JSON |
| 9 个面板导致 Tab2 导航拥挤、打包体积继续增大 | V7 将 9 个面板分为 3 个语义分组，仅激活态渲染当前面板（`v-if` / 惰性挂载），避免一次初始化全部图表 |
| Wave 1 的 6 个并行任务修改共享文件导致冲突 | §1 铁律隔离：V2–V6 各自新建独立 `.py` 与 `.vue`，共享文件统一留到 V7 集成 |
| Dunn 检验缺少现成 scipy 函数，实现容易漏掉结（tie）校正 | V1 明确要求按标准 tie 校正公式实现并在测试中与独立手算公式对拍 |

---

## 6. 进度跟踪（由协调者维护）

| ID | 门禁 | 状态 | 分支 | 合并提交 | 备注 |
|---|---|---|---|---|---|
| V1 | M1 | ✅ 已合并 | `feat/V1-precision-and-multigroup` | `2a12c99` | 135 passed；总覆盖 92%；`stats_engine.py` 88%；M1 ①–⑥通过 |
| V2 | M2 | ✅ 已合并 | `feat/V2-ttest-workbench` | `d2309ac` | 138 passed；总覆盖 92%；`stats_ttest.py` 88%；前端 verify 通过 |
| V3 | M3 | ✅ 已合并 | `feat/V3-contingency-chi2` | `a6ae667` | 135 passed；总覆盖 92%；`stats_contingency.py` 92%；前端 verify 通过 |
| V4 | M4 | ✅ 已合并 | `feat/V4-twoway-anova` | `a34069c` | 137 passed；总覆盖 92%；`stats_twoway.py` 88%；Type II/III 与中文列名通过 |
| V5 | M5 | ✅ 已合并 | `feat/V5-distribution-diagnostics` | `d409806` | 135 passed；总覆盖 92%；`stats_distribution.py` 93%；Q-Q/降采样通过 |
| V6 | M6 | ✅ 已合并 | `feat/V6-logistic-regression` | `0f91572` | 140 passed；总覆盖 92%；`stats_logistic.py` 93%；OR/ROC/退化通过 |
| V7 | M7 | ✅ 已合并 | `feat/V7-integration-and-export` | `780c61a` | 177 passed；总覆盖 92%；44 前端测试；19 API；ZIP 与 9 面板重置通过 |
| V8 | M8 | ✅ 已合并 | `docs/V8-release-docs` | `7e1be4d` | 文档链接 4/4；API 19/19；版本 0.6.0；前端 verify 通过 |
| V9 | M0–M9 | ✅ 已合并 | `qa/V9-acceptance` | `dc8ad0a` | PASS；X1–X14 全通过；177 后端、44 前端；多 Sheet UI 实机补验 |
| 推送 | M9 | ✅ 已完成 | `release/v0.6.0` | `cd6456e` | run `47122919082`；Backend 3.11 / 3.12、Frontend、Docker 四 job 全绿 |

状态图例：⬜ 待开始 · 🔄 进行中 · 🔍 待复核 · ✅ 已合并 · ❌ 阻塞
