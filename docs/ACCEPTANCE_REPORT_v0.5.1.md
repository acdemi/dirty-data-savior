# Dirty Data Savior v0.5.1 独立验收报告

> 验收日期：2026-12-03  
> 验收分支：`qa/R6-acceptance`  
> 验收提交：`8ff4f2e`（`docs: 标记 R5 已通过验收`）  
> v0.5.0 对比基线：`c50bce5`  
> 远程分支：`origin/release/v0.5.1`，与验收提交指向同一 SHA  
> 验收角色：未参与 R0–R5 开发的独立验收 Agent  
> 原则：只读验证业务代码与测试代码；独立编写 API 对照脚本；实际执行测试、构建和浏览器流程

## 1. 总体结论

**PASS（v0.5.1）**

V1–V13 全部通过。Q0–Q8 的硬性门禁均满足：

- 干净依赖安装、后端全量测试、覆盖率阈值与前端生产构建通过。
- 两份内置示例的完整 API 链路通过，报告字段语义计数、分析行数和显著组间差异均与真实分析响应一致。
- 未执行比较、无法估计相关系数、报告 XSS、切换 Sheet 状态串台等 v0.5.1 修复均通过独立复现。
- `origin/release/v0.5.1` 最新提交的 Python 3.11、Python 3.12、Frontend、Docker 四个远程 job 全部 success。
- 审计闭环、版本和 README 文档同步通过；Git 历史未发现具体密钥，生产依赖无 high/critical 漏洞。

本轮发现一个不阻断验收的文案细化项：对照组中 `n=1` 的比较已正确返回
`null`/`"-"`，但不执行 warning 只说明了组名和“检验未执行”，没有明确写出
`n=1` 或 `n<2`。这不影响 V5 对数值口径、比较次数和 FDR 的判据，建议后续
补充更具体的原因。

## 2. 验收环境

| 项目 | 实测值 |
|---|---|
| 操作系统 | Windows 11，PowerShell 7 |
| Python | 3.12.7 |
| Node.js / npm | 26.8.2 / 11.19.1 |
| 后端隔离解释器 | `backend/.venv/Scripts/python.exe` |
| 浏览器自动化 | Playwright 1.62.1 + Google Chrome，headless |
| 后端验收端口 | `127.0.0.1:8037` |
| 前端验收端口 | `127.0.0.1:5179` |
| 浏览器网络观察 | 最终复测未出现 4xx/5xx 资源请求或 console error |

初始验收工作树不包含 `backend/.venv` 和 `frontend/node_modules`，因此 V1/V2
没有借助旧依赖环境。

## 3. V1–V13 结果

| ID | 门禁 | 状态 | 结论摘要 |
|---|---|---|---|
| V1 | Q0-a | PASS | 56 个后端包干净安装；129 passed；总覆盖率 92%；`stats_engine.py` 88%；xfail=0、skip=0 |
| V2 | Q0-b | PASS | 236 个前端包干净安装；10 SFC、33 测试、生产构建和产物门禁全部通过 |
| V3 | Q0-c、Q3 | PASS | 两份示例完整 API 流程全部 200；字段语义计数、分析行数和示例 2 显著项一致 |
| V4 | Q0-d | PASS | 对比 `c50bce5`，成功响应模型无字段删除/改名；只新增 `AnalyzeResponse.warnings` |
| V5 | Q1 | PASS | `n=1` 比较返回 `null`/`"-"`；执行次数为 2；FDR-BH 与 statsmodels 一致 |
| V6 | Q2 | PASS | 常数列和有效配对不足均返回 `null`，对角线为 `1.0`，warnings 明确 |
| V7 | Q4 | PASS | 后端统一转义；浏览器无弹窗、无可执行节点；8 类载荷测试通过 |
| V8 | Q5 | PASS | 切换 Sheet 后结果、徽章、分组选择清空；新表重新分析 200，无旧列 400 |
| V9 | Q3（UI） | PASS | 两份示例不运行深度统计直接生成报告，字段计数均非 0 |
| V10 | Q6 | PASS | run `47078405946` 四个 job 全部 success |
| V11 | Q7 | PASS | 24 条审计记录齐全；18 个提交引用、21 个测试引用全部可解析 |
| V12 | Q8 | PASS | 0.5.1 版本、CHANGELOG、README 链接、13/13 API、8/8 环境变量通过 |
| V13 | 安全 | PASS | 无具体密钥、`.env`/`backend/tmp` 未跟踪；仅 ECharts 已知 moderate，无 high/critical |

## 4. 逐项证据

### V1：干净后端环境与测试

安装命令：

```powershell
D:\Anaconda\python.exe -m venv backend\.venv
uv pip install --python backend\.venv\Scripts\python.exe `
  --index-url https://pypi.org/simple `
  -r backend\requirements.lock.txt -r backend\requirements-dev.txt
backend\.venv\Scripts\python.exe -m pip check
```

结果：

```text
Using Python 3.12.7 environment
Installed 56 packages
No broken requirements found.
```

全量测试：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -rxs --cov=app --cov-report=term-missing
```

关键结果：

```text
129 passed in 21.18s
TOTAL 92%
app/services/stats_engine.py 88%
```

命令使用 `-rxs`，没有出现 xfailed 或 skipped 摘要项。

### V2：干净前端环境与生产门禁

命令：

```powershell
cd frontend
npm ci
$env:TEMP="$PWD\.tmp"
$env:TMP=$env:TEMP
npm run verify
```

结果：

```text
added 236 packages
10 个 SFC 全部通过
Test Files 6 passed
Tests 33 passed
642 modules transformed
dist CSS 43.11 kB
主 JS 1,370.44 kB（gzip 457.74 kB）
关键 Tailwind 工具类 5/5
未引用 Tailwind CDN
```

构建继续出现主 JS chunk 大于 500 kB 的非阻断警告，符合已登记的 P3 技术债。

### V3：完整 API 流程与报告数据契约

独立脚本通过真实 HTTP 依次调用：

```text
POST /api/samples/{name}
POST /api/clean
GET  /api/download/{file_id}
GET  /api/analyze/{file_id}
POST /api/report
```

实测：

| 示例 | 清洗行数 | 下载 | 分析 | `numeric/datetime/categorical` | 报告计数 | 显著项 |
|---|---:|---|---:|---|---|---|
| `sensor_logs_dirty.csv` | 70 → 65 | 200，UTF-8 BOM，3,888 B | 65，`cleaned` | 3 / 1 / 1 | 3 / 1 / 1 | 无 |
| `experiment_groups_dirty.csv` | 71 → 66 | 200，UTF-8 BOM，2,143 B | 66，`cleaned` | 3 / 0 / 1 | 3 / 0 / 1 | 3 项 `p=0` |

示例 2 的显著项为 `yield_g`、`growth_rate`、`water_ml`，均满足
`p < 0.05`。两份报告均为规则演示模式，字段计数与 `/api/analyze` 的
`column_types` 完全一致，分析行数等于 `after_stats.rows`。

### V4：成功响应契约兼容性

独立 AST 比较 `c50bce5` 与验收提交的 `backend/app/schemas/data.py`、
`backend/app/schemas/stats.py`：

```text
removed_fields_or_classes=[]
added_fields_or_classes=[
  ('backend/app/schemas/data.py', 'AnalyzeResponse', 'warnings')
]
```

`sig_label` 和相关性矩阵默认值口径发生变化，但字段没有删除或改名，符合
“只新增可选字段/不破坏成功响应字段名”的要求。

### V5：对照组单观测与 FDR-BH

独立构造：

```text
A: 10.0, 10.5, 11.0, 11.5（对照）
B: 50.0（n=1）
C: 20.1, 20.5, 20.9, 21.3
D: 30.0, 30.7, 31.2, 31.8
```

真实调用 `/api/stats/difference` 后：

```text
executed comparisons = 2
skipped B = {
  p_value: null,
  p_adj: null,
  sig_label: "-"
}
BH expected = [1e-06, 0.0]
BH actual   = [1e-06, 0.0]
note 共执行次数 = 2
```

未执行的 B 未进入 FDR 校正集合，比较次数只统计非空 p 值，结果与
`statsmodels.stats.multitest.multipletests(method="fdr_bh")` 一致。

### V6：无法估计的相关性

常数列数据：

```text
metrics = ['x', 'y', 'const']
matrix = [[1.0, 1.0, null],
          [1.0, 1.0, null],
          [null, null, 1.0]]
```

有效配对不足数据：

```text
x,y 只有 2 个完整配对
matrix = [[1.0, null], [null, 1.0]]
```

两条路径均返回非空 `warnings`，写明零方差或有效配对不足，未再将无法估计值
伪装成 `0.0`。

### V7：报告 XSS 双层防护

后端独立脚本上传含恶意列名的 CSV，并额外用恶意文件名、脚本标签和
`javascript:` 清洗日志生成规则报告。报告输出：

```text
raw <img / <script / <svg / onerror= / onload= / javascript: = 0
escaped &lt;img / &lt;script = present
```

浏览器实际操作：

1. 上传含 `<img src=x onerror=...>` 与 `<svg onload=...>` 列名的 CSV；
2. 执行推荐清洗；
3. 生成并显示 Markdown 报告。

结果：

```text
dialogs = []
img[onerror] = 0
svg[onload] = 0
on* attributes = 0
iframe = 0
javascript: links = 0
```

前端测试共覆盖 script、img onerror、SVG onload、javascript 链接、iframe、
`on*` 属性、style、form 八类载荷，同时验证表格、代码块和标题仍正常渲染。

截图：[V7 报告 XSS 验证](images/acceptance-v0.5.1/V7-report-xss.png)

### V8：切换 Sheet 状态重置

使用现场生成的两 Sheet XLSX：

- `Field trial`：`site` / `yield`
- `Lab confirmation`：`treatment` / `yield`

实测：

```text
Field trial 差异分析 HTTP 200；徽章“已运行”= true
POST /api/switch-sheet = 200
切换后当前 Sheet = Lab confirmation
旧“已运行”徽章 = false
分组维度 = 未选择
分组选择 = 0/0
旧分组列错误 “指定的分组列不存在” = false
重新选择 treatment 后差异分析 HTTP 200
```

截图：

- [Field trial 分析结果](images/acceptance-v0.5.1/V8-sheet1-analysis.png)
- [切换到 Lab confirmation 后重置](images/acceptance-v0.5.1/V8-sheet2-reset.png)
- [Lab confirmation 重新分析](images/acceptance-v0.5.1/V8-sheet2-analysis.png)

### V9：两份示例直接生成报告

不运行任何深度统计：

- 示例 1 直接生成报告；
- 示例 2 仅执行推荐清洗，然后直接生成报告。

报告原文：

```text
示例 1：数值分析列 3 个（temperature, humidity, light_lux）、
时间序列列 1 个（timestamp）、分组类别列 1 个（sensor_zone）

示例 2：数值分析列 3 个（yield_g, growth_rate, water_ml）、
时间序列列 0 个（无）、分组类别列 1 个（group）
```

两份均包含非 0 字段语义计数；示例 2 同时包含显著组间差异。

截图：

- [示例 1 默认分析报告](images/acceptance-v0.5.1/V9-sample1-default-report.png)
- [示例 2 默认分析报告](images/acceptance-v0.5.1/V9-sample2-default-report.png)

### V10：远程 CI

命令：

```powershell
gh run list --branch release/v0.5.1 --limit 10
gh run view 47078405946 --json status,conclusion,url,jobs,headSha
```

结果：

```text
headSha = 8ff4f2e10a15db08dc525ef11f3942d578fe1e01
overall = success
Backend (Python 3.11) = success
Backend (Python 3.12) = success
Frontend = success
Docker images = success
```

运行 URL：
https://github.com/acdemi/dirty-data-savior/actions/runs/47078405946

### V11：审计闭环引用核验

独立解析 `docs/CURRENT_STATE_AUDIT.md` §11：

```text
rows = 24
fixed = 14
deferred = 10
unfixed = 0
commit refs = 18（12 个唯一 SHA）
test refs = 21
missing commits/tests = []
```

所有 SHA 均可由 `git cat-file -e <sha>^{commit}` 解析；所有测试文件存在，
`file::case` 引用中的用例名也存在于对应文件。

### V12：版本与文档一致性

```text
CHANGELOG [0.5.1] = present
frontend/package.json version = 0.5.1
package-lock top-level/root version = 0.5.1
README API routes = 13/13
README environment variables = 8/8
documentation links = PASS, missing=0
```

README 已说明 `/api/analyze` 默认分析结果接入报告、`warnings` 字段以及
Markdown 渲染消毒。

### V13：安全与依赖

Git 历史：

```text
concrete LLM key values = 0
sk-* secret-like values = 0
tracked .env / backend/.env / backend/tmp = []
```

生产依赖审计：

```json
{"info":0,"low":0,"moderate":1,"high":0,"critical":0,"total":1}
{"package":"echarts","severity":"moderate","via":"https://github.com/advisories/GHSA-fgmj-fm8m-jvvx"}
```

该 ECharts moderate 公告已在 v0.5.1 路线图中登记为后续主版本升级项；
没有新增 high 或 critical。

## 5. 非阻断遗留项

1. **P3 文案**：`n=1` 对照组比较的 warning 已返回组名与“检验未执行”，
   但没有显式写出样本量原因。数值和显著性口径均正确，建议下一轮补充
   `n=1` / `n<2` 的具体说明。
2. **P2 依赖**：ECharts 仍命中 `GHSA-fgmj-fm8m-jvvx`，修复涉及主版本升级，
   已列入 v0.6 候选。
3. **P3 构建体积**：生产主 JS chunk 为 1,370.44 kB，触发 Rollup 警告，
   不影响本版验收。

浏览器自动化第一次尝试通过浏览器扩展上传文件时，扩展未开放本地文件 URL
权限；随后改用本机 Chrome + Playwright 直接执行真实页面流程。该限制属于
验收工具环境，不是产品缺陷；最终页面流程、截图和网络/console 检查均完成。

## 6. 变更边界

本次验收只新增：

- `docs/ACCEPTANCE_REPORT_v0.5.1.md`
- `docs/images/acceptance-v0.5.1/*.png`
- `docs/plan/RECEIPTS.md` 的 R6 回执

未修改任何业务代码或测试代码。
