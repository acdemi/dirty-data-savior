# T0 环境与测试基线

> 记录日期：2026-12-03  
> 基线提交：`fdcdc98`（`feat: 新增深度统计分析引擎与四模式统计工作台`）  
> 执行分支：`test/T0-baseline`

## 1. 运行时

| 组件 | 版本 |
| --- | --- |
| 操作系统 | Windows 11，PowerShell 7 |
| Python | 3.12.7 |
| Node.js | 26.8.2 |
| npm | 11.19.1 |

后端环境位于 `backend/.venv`，由项目解释器创建；后续命令统一通过
`backend/.venv/Scripts/python.exe` 调用，没有使用全局 Python 安装项目依赖。

## 2. 后端依赖摘要

执行 `pip install -r requirements.txt -r requirements-dev.txt` 后，关键包版本如下：

| 包 | 版本 |
| --- | --- |
| fastapi | 0.165.0 |
| uvicorn | 0.55.0 |
| pandas | 3.1.2 |
| numpy | 2.5.5 |
| scipy | 1.18.1 |
| statsmodels | 0.15.0 |
| scikit-learn | 1.9.1 |
| pydantic | 2.14.4 |
| openai | 3.63.0 |
| pytest | 8.4.2 |
| pytest-cov | 6.3.0 |
| httpx | 0.29.0 |
| pytest-asyncio | 1.5.0 |

`python -m pip check` 输出 `No broken requirements found.`。

## 3. 测试基线

命令：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

结果：

```text
2 passed in 0.44s
TOTAL 21%
```

当前覆盖率只来自 T0 的两个冒烟用例，不代表最终覆盖率；后续任务将补充业务测试。

测试前后的真实 `backend/tmp` 文件数均为 **89**，确认 `isolated_tmp` 已覆盖
`profiler`、`cleaner`、`stats_engine`、`analyzer` 四个模块中的模块级 `TMP_DIR`。

## 4. 前端构建基线

首次直接执行 `npm run build` 时，esbuild 清理系统临时文件返回
`Access is denied`。按照计划 §1.1，将 `TEMP` 与 `TMP` 指向
`frontend/.tmp` 后重试：

```powershell
cd frontend
$env:TEMP = "$PWD\.tmp"
$env:TMP = $env:TEMP
npm run build
```

结果：构建成功，638 个模块完成转换，耗时 4.73 秒。产物位于
`frontend/dist/`；Rollup 仅提示主 JS chunk 大于 500 kB，不影响退出码。
