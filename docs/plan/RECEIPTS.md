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

暂无。
