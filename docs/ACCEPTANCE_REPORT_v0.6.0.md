# Dirty Data Savior v0.6.0 独立验收报告

> 验收日期：2026-12-03
> 验收分支：`qa/V9-acceptance`
> 验收提交：`6ecf02d53c36a846c3b268e1d54985878c7422da`
> 远程分支：`origin/release/v0.6.0`
> 验收角色：未参与 V1–V8 开发的独立验收 Agent

## 1. 结论

**PASS**

后端回归、统计数值、API 全链路、真实脏数据、文档、依赖契约和远程 CI 均通过。
X12 的原生扩展文件选择器受文件 URL 权限限制；第二轮改用独立 CDP 浏览器直接注入
两 Sheet XLSX，完成“上传 → 运行统计 → 切换 Sheet → 全量重置”的实机补验。切换后
指标选择为 0、运行按钮禁用、可见结果表为 0，截图见 §5。X1–X14 已全部通过。

## 2. 验收环境

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows 11，PowerShell 7 |
| Python | 3.12.7 |
| Node.js / npm | 26.8.2 / 11.19.1 |
| 后端验收端口 | `127.0.0.1:8063` |
| 前端验收端口 | `127.0.0.1:5183` |
| 无 Key 模式 | 已清除 `LLM_API_KEY`，报告全部使用规则兜底 |
| 浏览器 | Chrome，Codex Chrome extension |

## 3. X1–X14 门禁结果

| 编号 | 门禁 | 结果 | 证据摘要 |
| --- | --- | --- | --- |
| X1 | M0-a | PASS | 独立干净 venv 按 `requirements.lock.txt + requirements-dev.txt` 安装；`177 passed`，xfail=0，skip=0；总覆盖率 92%，`stats_engine.py` 88%、`stats_ttest.py` 88%、`stats_contingency.py` 92%、`stats_twoway.py` 88%、`stats_distribution.py` 93%、`stats_logistic.py` 93% |
| X2 | M0-b | PASS | `npm run verify`：15 个 SFC、44 个 Vitest、production build、产物 CSS 门禁全部通过 |
| X3 | M0-c/M0-d | PASS | `backend/requirements.txt` 与 `v0.5.1` 完全一致；AST 对比既有 schema 类，删除/改名字段均为空；原 13 个 API 保留并可路由 |
| X4 | M1 | PASS | 数值分组 `["1","2"]`、n=1 SD=null 且 warning 含 `n<2`、PCA 剔除零方差列、Welch ANOVA、Dunn tie 校正+BH-FDR+CLD 全部通过 |
| X5 | M2 | PASS | 独立/配对/单样本 t、Mann-Whitney U、Wilcoxon、均值差 CI、Cohen's d、Hedges' g、d_z 与 SciPy/公式独立对拍通过 |
| X6 | M3 | PASS | 大样本 2×2 Pearson/Yates/Fisher/Cramér's V 与 SciPy 对拍通过；小样本 2×2 自动选择 Fisher 通过 |
| X7 | M4 | PASS | 含 `温度 (℃)`、`处理组-1 (因子 B)`、`生长率 (%)` 等特殊列名；Type II SS、F、p、偏 η² 与 `statsmodels anova_lm(typ=2)` 对拍通过 |
| X8 | M5 | PASS | 偏度、超额峰度、P5/P25/P50/P75/P95 与 SciPy/NumPy 对拍通过；3500 点 Q-Q 降采样至 3000 点且理论分位数匹配 |
| X9 | M6 | PASS | Logit 系数、SE、Wald p、OR/95% CI、McFadden 伪 R²、ROC/AUC 与 statsmodels/sklearn 对拍通过；完美分离返回 `error_detail`，无未捕获异常 |
| X10 | M7 | PASS | 无 Key 报告包含 T 检验、列联表、双因素 ANOVA、分布诊断、逻辑回归摘要；恶意列名被 HTML 转义；ZIP 含 CSV、报告、JSON/CSV 摘要和审计文件 |
| X11 | 真实脏数据 | PASS | 5000 行、364487 B、GBK、前言行、中文括号列名、混合单位、`未检出`/`ND`/`N/A`、零方差列、二分类结局、双分类因子；上传/清洗/9 个统计接口/报告/ZIP 全程无 5xx、统计接口无 `error_detail` |
| X12 | UI 验货 | PASS | T 检验、卡方、双因素 ANOVA、分布 Q-Q、逻辑回归均在真实浏览器运行并截图；折叠态导出自动展开图表，TSV/Markdown 复制显示成功反馈；独立 CDP 浏览器完成两 Sheet XLSX 上传、运行分布诊断并切到“实验二”，9 面板结果、指标选择和分组状态全量重置；应用 console error 为 0 |
| X13 | M8 | PASS | README 链接 `checked=4, missing=0`；实际路由 19、文档 19、缺失 0、多余 0；审计 §11 抽查 4 条 SHA 和测试名均有效 |
| X14 | M9 | PASS | GitHub Actions run `47106131830` 对应 `6ecf02d`：Backend 3.11、Backend 3.12、Frontend、Docker images 四个 job 全部 success |

## 4. 关键命令与输出

### X1 干净环境后端

```powershell
python -m venv C:\Users\lkl\AppData\Local\Temp\dds-v9-clean-1d2df84c39364a9ebf6796b386f5421c
& "...\python.exe" -m pip install --index-url https://pypi.org/simple `
  -r requirements.lock.txt -r requirements-dev.txt
& "...\python.exe" -m pytest -rxs --cov=app --cov-report=term
```

结果：`177 passed, 1 warning`，总覆盖率 **92%**，无 xfail、无 skip。
本机清华镜像尚未同步 `openai==3.63.0`，因此显式使用官方 PyPI；
官方索引存在该版本，远程 Python 3.11/3.12 CI 也已成功安装并通过。

### X2 前端

```powershell
cd frontend
$env:TEMP="$PWD\.tmp"; $env:TMP=$env:TEMP
npm run verify
```

结果：

```text
15 个 SFC 校验通过
9 个测试文件 / 44 个用例通过
648 modules transformed
check:build：本地 CSS 1 个、关键工具类 5/5、未引用 Tailwind CDN
```

### X3 契约与依赖

```powershell
git diff --exit-code v0.5.1..HEAD -- backend/requirements.txt
# runtime_req_diff_exit=0
```

AST 对比 `data.py` 和 `stats.py` 的既有类字段：

```text
backend/app/schemas/data.py removed_fields= {}
backend/app/schemas/stats.py removed_fields= {}
```

### X4–X9 独立数值对拍

验收脚本为独立内联 Python，不导入或复用 `backend/tests`。采用固定随机种子，
直接调用 SciPy、statsmodels、scikit-learn 和手算公式生成参考值；按服务返回的
4/6 位小数口径比较到 1e-9，对未舍入结果再按相对误差 ≤ 1e-6 判断。

关键结果：

```text
X4 numeric-group selected_groups: PASS
X4 n=1 SD null and n<2 warning: PASS
X4 PCA zero-variance exclusion: PASS
X4 Welch ANOVA reference: PASS
X4 Dunn tie correction + BH-FDR + CLD: PASS
X5 independent Student/Welch/Mann-Whitney/effects/CI: PASS
X5 paired t/Wilcoxon/dz/CI: PASS
X5 one-sample t/Wilcoxon/Cohen d/CI: PASS
X6 large 2x2 Pearson/Yates/Fisher/Cramers V: PASS
X6 small 2x2 auto-Fisher: PASS
X7 two-way ANOVA Chinese columns Type II/partial eta2: PASS
X8 skew/kurtosis/percentiles/Q-Q downsample: PASS
X9 Logistic reference + perfect-separation graceful error: PASS
```

### X10 报告与 ZIP

通过 `TestClient` 实际 POST `/api/report` 与 `/api/export/bundle`：

```text
X10 no-key report includes new summaries and escapes hostile HTML: PASS
X10 ZIP bundle structure/content validation: PASS
```

报告包含 `演示模式`、T 检验、列联表、双因素 ANOVA、分布诊断和逻辑回归；
`<img>`、`<script>`、`<svg>` 均未以原始 HTML 出现，转义实体存在。

### X11 真实脏数据

```text
X11 fixture bytes=364487, rows=5000, encoding=GBK
X11 upload/profile 200: 5000 x 10
X11 /stats/regression: 200
X11 /stats/difference: 200
X11 /stats/correlation: 200
X11 /stats/pca: 200
X11 /stats/ttest: 200
X11 /stats/contingency: 200
X11 /stats/twoway: 200
X11 /stats/distribution: 200
X11 /stats/logistic: 200
X11 full API flow + report + ZIP: PASS
```

### X13 文档

```text
PASS: checked=4, missing=0
ACTUAL_ROUTES=19 DOCUMENTED=19 MISSING=[] EXTRA=[]
SHA=2a12c99 ... TEST_NAME_PRESENT=True
SHA=b9dd263 ... TEST_NAME_PRESENT=True
```

### X14 远程 CI

```text
RUN=47106131830 SHA=6ecf02d53c36a846c3b268e1d54985878c7422da
STATUS=completed CONCLUSION=success
JOB=Backend (Python 3.12) success
JOB=Backend (Python 3.11) success
JOB=Frontend success
JOB=Docker images success
```

运行地址：
<https://github.com/acdemi/dirty-data-savior/actions/runs/47106131830>

## 5. X12 UI 细节与结果

实机完成：

- T 检验：独立样本，`growth_rate`，Student/Welch/Mann-Whitney、CI、Cohen's d 与 Hedges' g 正常渲染。
- 列联表：`group × batch`，Pearson 卡方、Cramér's V、观测频数与堆叠百分比图正常渲染。
- 双因素 ANOVA：`growth_rate ~ group × batch`，Type II SS、F、p、偏 η²、6 个单元统计与交互折线正常渲染。
- 分布诊断：直方图、正态拟合、Q-Q、偏峰度、分位数和 Shapiro-Wilk 正常渲染。
- 逻辑回归：`outcome ~ growth_rate + water_ml`，OR/95% CI、Wald p、McFadden、ROC/AUC、混淆矩阵正常渲染。
- 折叠 Q-Q 图点击“导出高清 PNG”后自动展开并恢复图表卡片，符合“自动先展开再导出”门禁。
- 复制 TSV 后按钮显示“已复制 TSV”；复制 Markdown 后按钮显示“已复制 Markdown”。
- 独立 CDP 浏览器注入两 Sheet XLSX：上传后为 `实验一`（6 行），运行分布诊断，
  再切换到 `实验二`（8 行）。返回统计工作台后当前 Sheet 为“实验二”，
  分布诊断指标选择 `0/2`、运行按钮禁用、可见结果表为 0，证明 `datasetKey`
  触发的全量重置已实机生效。
- 应用自身 console error：`[]`。

截图：

- [X12 分布与 Q-Q](images/acceptance-v0.6.0/X12-distribution-qq.png)
- [X12 T 检验](images/acceptance-v0.6.0/X12-ttest.png)
- [X12 列联表](images/acceptance-v0.6.0/X12-contingency.png)
- [X12 双因素 ANOVA](images/acceptance-v0.6.0/X12-twoway-anova.png)
- [X12 逻辑回归](images/acceptance-v0.6.0/X12-logistic.png)
- [X12 多 Sheet 切换后全量重置](images/acceptance-v0.6.0/X12-multisheet-reset.png)

多 Sheet 补验方式：

- 使用独立 headless Chrome 的 CDP 端点启动验收页面，未修改用户 Chrome 扩展权限。
- 通过 `DOM.setFileInputFiles` 将两 Sheet XLSX 注入隐藏文件输入，绕开原生文件选择器。
- 在浏览器中运行分布诊断，然后通过页面 Sheet 选择器切换到“实验二”并返回统计页。
- 断言：Sheet 名称 `实验二`、分析行数 8、指标选择 `0/2`、运行按钮禁用、
  可见结果表 0。截图：`X12-multisheet-reset.png`。
- 前端 `datasetReset.spec.js` 的 10 个 reset 用例在 `npm run verify` 中全部通过。

## 6. 缺陷与遗留风险

本版 V9 未发现新的 P0/P1 产品缺陷。

非阻断风险：

1. 主 JS chunk 约 1.45 MB，生产构建有 Rollup 大 chunk 警告，不影响退出码。
2. 干净环境的一处常数样本触发 SciPy Shapiro `Input data has range zero` 警告，
   测试仍通过，服务已返回退化提示。
3. 本地清华 PyPI 镜像滞后于官方索引；使用镜像的离线/内网部署需同步或改用官方索引。
4. X12 原生扩展文件选择器仍受文件 URL 权限影响；本轮已用独立 CDP 浏览器
   注入文件完成同等实机验证。

## 7. 最终判定

**PASS**：v0.6.0 的核心功能、统计正确性、真实脏数据闭环、UI 操作、文档和远程
CI 均达到验收要求；X1–X14 全部通过。
