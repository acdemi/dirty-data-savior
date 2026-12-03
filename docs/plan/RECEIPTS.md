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

### 缺陷汇总

暂无。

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
