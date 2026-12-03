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
