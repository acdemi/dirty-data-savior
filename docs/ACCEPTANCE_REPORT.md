# Dirty Data Savior 独立验收报告

> 验收日期：2026-12-03
> 验收分支：`qa/T8-acceptance`
> 基线提交：`917672b`（`docs: 标记 T6 已通过验收`）
> 验收角色：未参与 T0–T7 开发的独立验收 Agent
> 原则：只读验证业务代码与测试代码；实际执行命令并保存 UI 证据

## 1. 总体结论

**PASS（v0.5.0）**

A1–A13 全部通过。A11 已于 2026-12-03 通过
`release/v0.5.1` 的远程 GitHub Actions 补验，Backend (Python 3.11)、
Backend (Python 3.12)、Frontend、Docker images 四个 job 均为 success：
https://github.com/acdemi/dirty-data-savior/actions/runs/47069236441

验收同时确认了两个应在下一轮优先处理的 P1 风险：

1. AI 报告中的“字段语义结构”仍输出数值列、时间列、分组列均为 0，
   与同一页面已有的字段体检结果不一致。
2. Markdown 报告通过 `v-html` 直接渲染 `marked.parse` 结果，当前依赖中
   没有 HTML sanitizer。

这两个问题未导致本次 A1–A13 的检查命令失败，但会影响报告可信度和安全边界，
不应被条件通过状态掩盖。

## 2. 验收环境

| 项目 | 实测值 |
|---|---|
| 操作系统 | Windows 11，PowerShell 7 |
| Python | 3.12.7 |
| Node.js / npm | 26.8.2 / 11.19.1 |
| Docker Engine | 29.9.3 |
| 后端隔离解释器 | `backend/.venv/Scripts/python.exe` |
| 前端依赖 | 按 `package-lock.json` 重新安装 |
| 网络备注 | 配置的清华 PyPI 镜像不含 `openai==3.63.0`，干净安装改为 PyPI 官方索引；项目文件未修改 |

## 3. A1–A13 检查结果

| ID | 状态 | 结论摘要 |
|---|---|---|
| A1 | PASS | 删除式重建等价：全新 venv + `npm ci`；56 个 Python 包、170 个前端包安装成功，`pip check` 无冲突 |
| A2 | PASS | `122 passed`；总覆盖率 91%；`stats_engine.py` 87% |
| A3 | PASS | `pytest -rxs -q` 为 `122 passed`，无 xfail，无 skip |
| A4 | PASS | ANOVA F、p、η² 与 scipy 一致；3 组 Tukey meandiff / p-adj 与 statsmodels 一致 |
| A5 | PASS | 两份示例完整 API 流程全部 200；规则报告均包含“演示模式” |
| A6 | PASS | 4 个统计模式实际运行；CSV、PNG、Markdown 均成功导出并验证可打开；浏览器 error 日志为空 |
| A7 | PASS | 10/10 SFC、16/16 Vitest、生产构建与产物检查通过 |
| A8 | PASS | 51 MiB 上传 413；非法 ID 400；CORS 白名单生效；TTL=0 启动清理生效 |
| A9 | PASS | 清洗前后原始文件与 `_parsed.csv` SHA256 完全一致 |
| A10 | PASS | Git 历史无可疑密钥值；`.env`、`backend/tmp` 未被跟踪 |
| A11 | PASS | [run 47069236441](https://github.com/acdemi/dirty-data-savior/actions/runs/47069236441) 四个 job 全部 success（2026-12-03 补验） |
| A12 | PASS | README 链接 4/4；API 13/13；环境变量 8/8 |
| A13 | PASS | Compose 重建并启动成功；8080 返回 200，8000/docs 返回 200，健康检查正常 |

## 4. 逐项证据

### A1 干净环境安装

验收工作树在开始时不包含 `backend/.venv` 和 `frontend/node_modules`，因此等价于
计划要求的删除后重建。

后端执行：

```powershell
python -m venv backend\.venv
uv pip install --python backend\.venv\Scripts\python.exe `
  --index-url https://pypi.org/simple `
  -r backend\requirements.lock.txt -r backend\requirements-dev.txt
backend\.venv\Scripts\python.exe -m pip check
```

结果：

```text
Installed 56 packages in 5.32s
No broken requirements found.
```

前端执行：

```powershell
cd frontend
npm ci
```

结果：

```text
added 170 packages in 5s
```

说明：配置的清华镜像在解析 `openai==3.63.0` 时不可用，故后端干净安装改用
PyPI 官方索引。使用的是同一份锁定文件，没有降低或绕过安装门禁。

### A2 后端测试与覆盖率

命令：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term
```

关键结果：

```text
122 passed in 12.63s
TOTAL 91%
app/services/stats_engine.py  746  95  87%
```

总覆盖率 `91% ≥ 80%`，`stats_engine.py` 覆盖率 `87% ≥ 85%`。

### A3 xfail / skip

命令：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -rxs -q
```

结果：

```text
122 passed in 13.07s
TOTAL 91%
```

没有 xfailed/skipped 摘要项，结论为 xfail=0、skip=0。

### A4 独立统计抽查

独立验收过程没有复用 `backend/tests` 中的预期值或辅助函数。流程为：

1. 通过真实 HTTP API 创建示例 2、清洗、读取清洗后 CSV；
2. 用 pandas 重新分组；
3. 用 `scipy.stats.f_oneway` 独立重算 ANOVA；
4. 用 `statsmodels.stats.multicomp.pairwise_tukeyhsd` 独立重算 Tukey；
5. 与 `/api/stats/difference` 返回逐项比较，相对误差阈值 `1e-6`。

关键结果：

```text
MATCH ANOVA F: 333.0464
MATCH ANOVA p: 0.0
MATCH ANOVA eta_squared: 0.913591
MATCH Tukey meandiff (A_对照组, B_标准组): 41.0385
MATCH Tukey p_adj (A_对照组, B_标准组): 0.0
MATCH Tukey meandiff (A_对照组, C_强化组): 73.1176
MATCH Tukey p_adj (A_对照组, C_强化组): 0.0
MATCH Tukey meandiff (B_标准组, C_强化组): 32.0791
MATCH Tukey p_adj (B_标准组, C_强化组): 0.0
```

### A5 API 端到端

启动隔离的 uvicorn：

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app `
  --host 127.0.0.1 --port 8020
```

对 `experiment_groups_dirty.csv` 与 `sensor_logs_dirty.csv` 分别调用：

```text
POST /api/samples/{name}
POST /api/clean
GET  /api/download/{file_id}
GET  /api/analyze/{file_id}
POST /api/analyze/custom
POST /api/stats/regression
POST /api/stats/difference
POST /api/stats/correlation
POST /api/stats/pca
POST /api/report
```

结果：

```text
experiment_groups_dirty.csv: 10/10 HTTP 检查为 200
report chars=2496, demo_marker=True

sensor_logs_dirty.csv: 10/10 HTTP 检查为 200
report chars=1980, demo_marker=True
```

两次下载均为 `text/csv; charset=utf-8-sig`，CSV 首字节包含 UTF-8 BOM。

### A6 UI 端到端与导出

使用实际浏览器走完：

1. 加载示例 2；
2. 执行推荐清洗：71 → 66 行，12 → 0 缺失值，5 → 0 重复行；
3. 回归：R²=0.9206，调整后 R²=0.9181；
4. 差异：ANOVA F=333.046，η²=0.9136，Tukey 字母 `C:a / B:b / A:c`；
5. 相关：3 个强相关对，Pearson r 为 0.9469 / 0.9400 / 0.9344；
6. PCA：PC1=96.03%，前两主成分累计 98.25%；
7. 生成规则演示报告。

导出验证：

| 类型 | 文件 | 大小 | 验证 |
|---|---|---:|---|
| CSV | `E:\download\OLS系数表.csv` | 192 B | UTF-8 中文表头、系数可读取 |
| PNG | `E:\download\相关性热力图_3xHD.png` | 170,948 B | 图像实际打开，3×3 热力图内容完整 |
| Markdown | `E:\download\experiment_groups_dirty_分析报告.md` | 5,964 B | 包含“演示模式”、标题、表格与统计结论 |

浏览器控制台 error 日志：`[]`。

验收截图已保存：

- [清洗与数据体检](images/acceptance/01-profile-clean.png)
- [相关性分析](images/acceptance/02-correlation.png)
- [PCA 分析](images/acceptance/03-pca.png)
- [AI 诊断报告](images/acceptance/04-report.png)

### A7 前端质量

命令：

```powershell
cd frontend
$env:TEMP="$PWD\.tmp"
$env:TMP=$env:TEMP
npm run verify
```

结果：

```text
10 个 SFC 全部通过
Test Files 3 passed
Tests 16 passed
639 modules transformed
dist CSS 42.73 kB
关键 Tailwind 工具类 5/5
未引用 Tailwind CDN
```

### A8 工程加固

| 检查 | 实测 |
|---|---|
| 51 MiB 上传 | `413`，提示超过 50 MB |
| `GET /api/analyze/abc` | `400` |
| `CORS_ORIGINS=http://a.com` 时来自 5173 的预检 | `400` |
| 同一配置下来自 `http://a.com` 的预检 | `200`，`access-control-allow-origin: http://a.com` |
| `TMP_TTL_HOURS=0` | 启动后旧临时文件不存在；按设计，TTL=0 会清理全部已有临时文件 |

### A9 非破坏性

对同一示例在清洗前后计算 SHA256：

```text
原始文件 unchanged=True
SHA256 995e9c5746ba04cb084913aec2599696ed24a349c205a8a4c1fe5fcac7bc8eaa

_parsed.csv unchanged=True
SHA256 995e9c5746ba04cb084913aec2599696ed24a349c205a8a4c1fe5fcac7bc8eaa

清洗后 CSV 可下载，UTF-8-SIG，2033 B
```

### A10 安全

执行：

```powershell
git log -p --all |
  Select-String -Pattern 'LLM_API_KEY=(...)|sk-(?!xxx)[A-Za-z0-9_-]{20,}'
git ls-files backend/tmp .env backend/.env
```

结果：

```text
PASS: no concrete secret-like values found in git history
PASS: no backend/tmp or .env files are tracked
```

占位说明 `LLM_API_KEY=sk-xxx` 与空变量模板不计为泄露。

### A11 CI

本地检查：

```text
workflow YAML parsed
jobs = backend / frontend / docker
backend 包含 --cov-fail-under=80
frontend 包含 npm run verify
docker 包含 docker compose build
docker.needs = backend, frontend
```

远程检查：

```text
gh run view 47069236441
run: success
Backend (Python 3.11): success
Backend (Python 3.12): success
Frontend: success
Docker images: success
```

2026-12-03 补验：`main` 已推送到唯一授权的
`release/v0.5.1`，上述四个 job 全部通过。

### A12 文档一致性

```text
PASS: checked=4, missing=0
A12 routes=13, documented=13, missing=[], extra=[]
A12 config_env=8, documented_env=8, missing=[], extra=[]
```

README 中的相对图片链接均存在；13 个路由与 8 个环境变量和代码一致。

### A13 Docker

命令：

```powershell
$env:COMPOSE_PROJECT_NAME='dirty-data-savior'
docker compose up -d --build
```

两个镜像均成功构建并重建容器：

```text
dirty-data-savior-backend   Up   0.0.0.0:8000->8000/tcp
dirty-data-savior-frontend  Up   0.0.0.0:8080->80/tcp
```

可访问性：

```text
http://127.0.0.1:8080/        -> 200
http://127.0.0.1:8000/docs    -> 200
GET /api/health               -> {"status":"ok","service":"dirty-data-savior-backend"}
```

构建日志还有两项非阻断提示：

- 主 JS chunk 为 1,331.74 kB，触发 Rollup 大 chunk 警告；
- `npm audit` 声称镜像内共 7 个开发/运行时依赖漏洞，详见问题清单。

## 5. 发现的问题

### P1：报告字段语义计数错误

生成的 Markdown 报告显示：

```text
共识别出数值分析列 0 个、时间序列列 0 个、分组类别列 0 个
```

但同一页面字段体检明确识别出 3 个数值列和 1 个分组列。复现步骤：
加载示例 2 → 清洗 → 分别运行四类统计 → 生成并导出报告。

定位线索：

- `frontend/src/App.vue:700` 定义 `analysisResult`；
- `frontend/src/App.vue:732` 定义 `onDataAnalyzed`，但模板没有将其绑定到默认分析流程；
- 因此报告拿不到 `/api/analyze/{file_id}` 的字段分类结果。

影响：核心统计数字仍正确，但报告的数据结构描述不可信。

### P1：Markdown 报告未经消毒直接渲染

定位线索：

- `frontend/src/components/ReportPanel.vue:131` 使用 `v-html="renderedHtml"`；
- `frontend/src/components/ReportPanel.vue:183` 直接调用 `marked.parse`；
- 当前 `package.json` 未包含 DOMPurify 或其他 sanitizer。

清洗日志和部分字段名可进入报告 Markdown。恶意列名或上游模型输出可能形成
XSS。建议在渲染边界统一消毒，并增加威胁载荷回归测试。

### P2：ECharts 生产依赖安全公告

`npm audit --omit=dev --registry=https://registry.npmjs.org`：

```text
echarts <6.1.0
Severity: moderate
GHSA-fgmj-fm8m-jvvx
```

完整开发依赖审计还报告 Vite/Vitest/Tinypool 的漏洞，修复需要主版本升级，
不属于本次“不改技术栈大版本”的验收范围。建议另立依赖升级与回归任务。

### P3：构建体积提示

生产 JS 主 chunk 为 1.33 MB，未阻断 A7/A13，但会影响首次加载。建议后续做
ECharts 动态导入或 manualChunks。

## 6. 下一轮建议

1. 修复报告 `analysis_result` 接线，并断言字段语义计数与体检结果一致。
2. 在 Markdown 渲染边界接入 HTML sanitizer，补 XSS 回归测试。
3. 推送验收分支并确认 GitHub Actions backend 3.11/3.12、frontend、docker
   三个 job 全绿，关闭 A11 条件项。
4. 单独规划 ECharts / Vite / Vitest 主版本升级，避免混入验收收口提交。
5. 对 PDF/Word 报告、图表 PNG 尺寸和长报告流式渲染性能建立后续验收。

## 7. 变更边界

本次验收只新增：

- `docs/ACCEPTANCE_REPORT.md`
- `docs/images/acceptance/*.png`
- `docs/plan/RECEIPTS.md` 的 T8 回执

未修改任何业务代码或测试代码。
