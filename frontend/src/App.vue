<template>
  <div class="min-h-screen bg-slate-50 text-slate-800 flex flex-col">
    <!-- 顶部固定导航栏 + 三步 Tab 切换器 -->
    <header class="bg-white border-b border-slate-200 sticky top-0 z-30 shadow-2xs">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <!-- 第一层：品牌标题 + 居中三步 Tab 导航 + 后端状态 -->
        <div class="min-h-16 py-2 flex flex-wrap items-center justify-between gap-4">
          <!-- 左侧品牌 Logo -->
          <div class="flex items-center space-x-3">
            <div class="w-9 h-9 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold text-lg shadow-sm">
              D
            </div>
            <div>
              <h1 class="text-base sm:text-lg font-bold text-slate-900 tracking-tight flex items-center gap-2">
                <span>脏数据一键救星</span>
                <span class="text-xs font-medium px-2 py-0.5 rounded-full bg-blue-50 text-blue-600 border border-blue-200">
                  v1.2 Tab Workbench
                </span>
              </h1>
              <p class="text-[11px] text-slate-500 hidden sm:block">
                Dirty Data Savior · 数据接入清洗 → 专业统计分析工作台 → AI 诊断报告
              </p>
            </div>
          </div>

          <!-- 中间：三步 Tab 工作台导航条 -->
          <nav class="flex items-center bg-slate-100/90 p-1 rounded-xl border border-slate-200">
            <!-- Tab 1 -->
            <button
              type="button"
              @click="switchTab('ingest')"
              class="flex items-center space-x-2 px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold transition cursor-pointer"
              :class="
                activeTab === 'ingest'
                  ? 'bg-white text-blue-600 shadow-xs border border-slate-200/80'
                  : 'text-slate-600 hover:text-slate-900'
              "
            >
              <span
                class="w-5 h-5 rounded-full text-xs flex items-center justify-center font-bold"
                :class="
                  activeTab === 'ingest'
                    ? 'bg-blue-600 text-white'
                    : uploadData
                      ? 'bg-emerald-500 text-white'
                      : 'bg-slate-300 text-slate-700'
                "
              >
                {{ uploadData && activeTab !== 'ingest' ? '✓' : '1' }}
              </span>
              <span>数据接入与清洗</span>
            </button>

            <span class="text-slate-300 px-1 select-none">→</span>

            <!-- Tab 2 -->
            <button
              type="button"
              :disabled="!fileId"
              @click="switchTab('analyze')"
              :title="!fileId ? '请先在第一步上传或加载示例数据' : '进入专业统计分析工作台'"
              class="flex items-center space-x-2 px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold transition"
              :class="[
                !fileId
                  ? 'text-slate-400 cursor-not-allowed opacity-60'
                  : activeTab === 'analyze'
                    ? 'bg-white text-indigo-600 shadow-xs border border-slate-200/80 cursor-pointer'
                    : 'text-slate-600 hover:text-slate-900 cursor-pointer'
              ]"
            >
              <span
                class="w-5 h-5 rounded-full text-xs flex items-center justify-center font-bold"
                :class="
                  !fileId
                    ? 'bg-slate-200 text-slate-400'
                    : activeTab === 'analyze'
                      ? 'bg-indigo-600 text-white'
                      : statsResults
                        ? 'bg-emerald-500 text-white'
                        : 'bg-slate-300 text-slate-700'
                "
              >
                {{ statsResults && activeTab !== 'analyze' ? '✓' : '2' }}
              </span>
              <span>专业统计分析工作台</span>
            </button>

            <span class="text-slate-300 px-1 select-none">→</span>

            <!-- Tab 3 -->
            <button
              type="button"
              :disabled="!fileId"
              @click="switchTab('report')"
              :title="!fileId ? '请先在第一步上传或加载示例数据' : '进入 AI 流式诊断报告'"
              class="flex items-center space-x-2 px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold transition"
              :class="[
                !fileId
                  ? 'text-slate-400 cursor-not-allowed opacity-60'
                  : activeTab === 'report'
                    ? 'bg-white text-violet-600 shadow-xs border border-slate-200/80 cursor-pointer'
                    : 'text-slate-600 hover:text-slate-900 cursor-pointer'
              ]"
            >
              <span
                class="w-5 h-5 rounded-full text-xs flex items-center justify-center font-bold"
                :class="
                  !fileId
                    ? 'bg-slate-200 text-slate-400'
                    : activeTab === 'report'
                      ? 'bg-violet-600 text-white'
                      : 'bg-slate-300 text-slate-700'
                "
              >
                3
              </span>
              <span>AI 诊断报告</span>
            </button>
          </nav>

          <!-- 右侧：当前激活文件状态 + 后端在线指示器 -->
          <div class="flex items-center space-x-3 text-xs">
            <div
              v-if="uploadData"
              class="hidden xl:flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 border border-slate-200"
            >
              <span class="font-semibold truncate max-w-36" :title="uploadData.filename">
                {{ uploadData.filename }}
              </span>
              <span class="text-slate-400">·</span>
              <span class="text-slate-500">{{ uploadData.rows }}行</span>
            </div>

            <div class="flex items-center space-x-1.5">
              <span
                class="w-2.5 h-2.5 rounded-full"
                :class="backendOnline ? 'bg-emerald-500' : 'bg-amber-500 animate-pulse'"
              ></span>
              <span class="text-slate-600 font-medium">
                {{ backendOnline ? '后端在线' : '连接后端...' }}
              </span>
            </div>
          </div>
        </div>
      </div>
    </header>

    <!-- 主体内容区：三大步骤 Tab 容器（使用 v-show 保持所有子组件状态与已渲染图表持久化） -->
    <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <!-- ==================== TAB 1：数据接入与清洗 ==================== -->
      <div v-show="activeTab === 'ingest'" class="space-y-8">
        <!-- 1. 文件拖拽上传区 + 内置示例数据一键加载 -->
        <section class="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 sm:p-8">
          <div
            class="relative border-2 border-dashed rounded-xl p-8 sm:p-10 text-center transition-all duration-200 cursor-pointer"
            :class="[
              isDragging
                ? 'border-blue-500 bg-blue-50/60'
                : 'border-slate-300 hover:border-blue-400 hover:bg-slate-50/70',
              loading ? 'pointer-events-none opacity-60' : ''
            ]"
            @click="triggerFileSelect"
            @dragover.prevent="onDragOver"
            @dragleave.prevent="onDragLeave"
            @drop.prevent="onDrop"
          >
            <input
              ref="fileInputRef"
              type="file"
              accept=".csv,.xlsx"
              class="hidden"
              @change="onFileChange"
            />

            <div class="mx-auto w-14 h-14 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mb-4">
              <svg v-if="!loading" xmlns="http://www.w3.org/2000/svg" class="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8">
                <path stroke-linecap="round" stroke-linejoin="round" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
              <svg v-else class="animate-spin h-7 w-7 text-blue-600" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
              </svg>
            </div>

            <h2 class="text-base sm:text-lg font-semibold text-slate-800">
              {{ loading ? '正在解析表结构并执行数据全身体检...' : '点击选择文件，或将文件拖拽至此处上传' }}
            </h2>
            <p class="mt-1.5 text-xs sm:text-sm text-slate-500">
              支持 <span class="font-medium text-slate-700">.csv</span>（自动兼容 UTF-8 / UTF-8-BOM / GBK）与
              <span class="font-medium text-slate-700">.xlsx</span>（自动展开合并单元格、剔除空白分隔行/列、识别无表头分组列）
            </p>

            <!-- 上传进度条 -->
            <div v-if="loading" class="max-w-md mx-auto mt-5">
              <div class="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                <div
                  class="h-full bg-blue-600 transition-all duration-200"
                  :style="{ width: `${uploadProgress}%` }"
                ></div>
              </div>
              <p class="text-xs text-blue-600 mt-1.5 font-medium">已完成 {{ uploadProgress }}%</p>
            </div>
          </div>

          <!-- 一键体验内置脏数据快捷区 -->
          <div class="mt-5 pt-5 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div class="flex items-center space-x-2 text-xs text-slate-500">
              <span class="inline-flex items-center justify-center w-5 h-5 rounded-full bg-amber-50 text-amber-600 font-bold">
                ★
              </span>
              <span>手头没有测试文件？点击右侧按钮一键加载内置真实脏数据：</span>
            </div>

            <div class="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                :disabled="loading"
                @click="handleLoadSample('sensor_logs_dirty.csv')"
                class="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white border border-blue-200 text-xs font-semibold transition cursor-pointer disabled:opacity-50 shadow-2xs"
              >
                <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
                </svg>
                <span>加载示例 1：传感器时序脏数据（GBK / 含离群值）</span>
              </button>

              <button
                type="button"
                :disabled="loading"
                @click="handleLoadSample('experiment_groups_dirty.csv')"
                class="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-indigo-50 text-indigo-700 hover:bg-indigo-600 hover:text-white border border-indigo-200 text-xs font-semibold transition cursor-pointer disabled:opacity-50 shadow-2xs"
              >
                <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M19.428 15.428a2 2 0 00-1.022-.547l-2.387-.477a6 6 0 00-3.86.517l-.318.158a6 6 0 01-3.86.517L6.05 15.21a2 2 0 00-1.806.547M8 4h8l-1 1v5.172a2 2 0 00.586 1.414l5 5c1.26 1.26.367 3.414-1.415 3.414H4.828c-1.782 0-2.674-2.154-1.414-3.414l5-5A2 2 0 009 10.172V5L8 4z" />
                </svg>
                <span>加载示例 2：分组对照实验表（含缺失值 / 显著差异）</span>
              </button>
            </div>
          </div>

          <!-- 错误提示横幅 -->
          <div
            v-if="errorMsg"
            class="mt-4 p-4 rounded-xl bg-red-50 border border-red-200 flex items-start justify-between text-red-700 text-sm"
          >
            <div class="flex items-center space-x-2.5">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-red-500 shrink-0" viewBox="0 0 20 20" fill="currentColor">
                <path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clip-rule="evenodd" />
              </svg>
              <span>{{ errorMsg }}</span>
            </div>
            <button @click="errorMsg = ''" class="text-red-400 hover:text-red-600 text-xs font-medium ml-4">
              关闭
            </button>
          </div>
        </section>

        <!-- 2. 体检看板与清洗面板 -->
        <template v-if="uploadData">
          <!-- 文件元信息条 + 多 Sheet 切换下拉框 + 醒目的“下一步：进入统计与绘图 →”按钮 -->
          <div class="bg-white rounded-xl border border-slate-200 px-5 py-4 flex flex-wrap items-center justify-between gap-4 shadow-sm">
            <div class="flex items-center space-x-3">
              <span class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-blue-50 text-blue-600 font-semibold text-sm">
                表
              </span>
              <div>
                <div class="text-sm font-semibold text-slate-900 flex flex-wrap items-center gap-2">
                  <span>{{ uploadData.filename }}</span>
                  <span class="text-xs font-normal px-2 py-0.5 rounded bg-slate-100 text-slate-600">
                    编码/引擎: {{ uploadData.encoding || 'N/A' }}
                  </span>
                  <span
                    v-if="isReportClean"
                    class="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200"
                  >
                    ✓ 0 缺失 · 0 重复（可免清洗直达分析）
                  </span>
                </div>
                <div class="text-xs text-slate-400 font-mono mt-0.5">
                  file_id: {{ uploadData.file_id }}
                </div>
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-3">
              <!-- 多 Sheet 切换器 -->
              <div
                v-if="uploadData.sheet_names && uploadData.sheet_names.length > 1"
                class="flex items-center space-x-2 bg-slate-50 px-3 py-1.5 rounded-lg border border-slate-200"
              >
                <span class="text-xs font-semibold text-slate-600">工作表 (Sheet):</span>
                <select
                  :value="uploadData.active_sheet"
                  :disabled="switchingSheet"
                  @change="onSheetChange($event.target.value)"
                  class="text-xs font-semibold text-blue-700 bg-white border border-slate-300 rounded px-2 py-1 focus:outline-none focus:ring-2 focus:ring-blue-500"
                >
                  <option v-for="sName in uploadData.sheet_names" :key="sName" :value="sName">
                    {{ sName }}
                  </option>
                </select>
                <span v-if="switchingSheet" class="text-xs text-blue-600 animate-pulse">切换中...</span>
              </div>

              <button
                type="button"
                @click="triggerFileSelect"
                class="px-3.5 py-2 text-xs font-medium rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 transition cursor-pointer"
              >
                更换文件
              </button>

              <!-- 醒目的下一步引导按钮 -->
              <button
                type="button"
                @click="switchTab('analyze')"
                class="inline-flex items-center space-x-1.5 px-4 py-2 text-xs sm:text-sm font-semibold rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white hover:from-indigo-700 hover:to-blue-700 transition shadow-sm cursor-pointer"
              >
                <span>下一步：进入统计与绘图 →</span>
              </button>
            </div>
          </div>

          <!-- 核心指标统计卡片 -->
          <section class="grid grid-cols-1 sm:grid-cols-3 gap-5">
            <!-- 总行数 -->
            <div class="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex items-center justify-between">
              <div>
                <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">有效总行数 (Rows)</p>
                <p class="mt-2 text-3xl font-bold text-slate-900">{{ uploadData.rows.toLocaleString() }}</p>
                <p class="mt-1 text-xs text-slate-400">已自动展开合并单元格并剔除空分隔行</p>
              </div>
              <div class="w-12 h-12 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 10h16M4 14h16M4 18h16" />
                </svg>
              </div>
            </div>

            <!-- 总列数 -->
            <div class="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex items-center justify-between">
              <div>
                <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">有效总列数 (Columns)</p>
                <p class="mt-2 text-3xl font-bold text-slate-900">{{ uploadData.cols.toLocaleString() }}</p>
                <p class="mt-1 text-xs text-slate-400">
                  存在缺失的列: {{ missingColsCount }} 列 · 识别分组列: {{ Object.keys(uploadData.group_candidates || {}).length }} 列
                </p>
              </div>
              <div class="w-12 h-12 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
                <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M9 17V7m0 10a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2h2a2 2 0 012 2m0 10a2 2 0 002 2h2a2 2 0 002-2M9 7a2 2 0 012-2h2a2 2 0 012 2m0 10V7" />
                </svg>
              </div>
            </div>

            <!-- 重复行数 -->
            <div class="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm flex items-center justify-between">
              <div>
                <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">原始重复行数 (Duplicates)</p>
                <p
                  class="mt-2 text-3xl font-bold"
                  :class="uploadData.duplicate_rows > 0 ? 'text-amber-600' : 'text-emerald-600'"
                >
                  {{ uploadData.duplicate_rows.toLocaleString() }}
                </p>
                <p class="mt-1 text-xs text-slate-400">
                  {{ uploadData.duplicate_rows > 0 ? `占比 ${((uploadData.duplicate_rows / Math.max(uploadData.rows, 1)) * 100).toFixed(2)}%` : '未发现完全重复行' }}
                </p>
              </div>
              <div
                class="w-12 h-12 rounded-xl flex items-center justify-center"
                :class="uploadData.duplicate_rows > 0 ? 'bg-amber-50 text-amber-600' : 'bg-emerald-50 text-emerald-600'"
              >
                <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
                </svg>
              </div>
            </div>
          </section>

          <!-- 各列字段缺失情况与角色推断体检表 -->
          <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 class="text-base font-bold text-slate-900">字段体检详情（角色推断、缺失率与数据类型）</h3>
                <p class="text-xs text-slate-500 mt-0.5">无表头列已自动命名为 <code class="font-mono text-blue-600">未命名列_N</code>，并智能标注分组列、重复编号列与数值指标列</p>
              </div>
              <span class="text-xs font-medium px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
                共 {{ uploadData.columns_info.length }} 个有效字段
              </span>
            </div>

            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-sm">
                <thead>
                  <tr class="bg-slate-50/80 text-slate-500 text-xs uppercase border-b border-slate-200">
                    <th class="py-3 px-5 font-semibold">#</th>
                    <th class="py-3 px-5 font-semibold">列名称 (Column)</th>
                    <th class="py-3 px-5 font-semibold">智能推断角色 (Role)</th>
                    <th class="py-3 px-5 font-semibold">物理类型 (Dtype)</th>
                    <th class="py-3 px-5 font-semibold">缺失值数量</th>
                    <th class="py-3 px-5 font-semibold w-56">缺失率 (Missing Rate)</th>
                    <th class="py-3 px-5 font-semibold">健康状态</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr
                    v-for="(col, idx) in uploadData.columns_info"
                    :key="col.name"
                    class="hover:bg-slate-50/80 transition"
                  >
                    <td class="py-3.5 px-5 text-slate-400 font-mono text-xs">{{ idx + 1 }}</td>
                    <td class="py-3.5 px-5 font-semibold text-slate-800">{{ col.name }}</td>
                    <td class="py-3.5 px-5">
                      <span
                        v-if="col.suggested_role === 'group'"
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200"
                      >
                        分组列 ({{ (uploadData.group_candidates?.[col.name] || []).length }} 组)
                      </span>
                      <span
                        v-else-if="col.suggested_role === 'replicate_id'"
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600 border border-slate-300"
                      >
                        重复编号 / ID列 (自动忽略)
                      </span>
                      <span
                        v-else-if="col.suggested_role === 'numeric'"
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200"
                      >
                        数值指标列
                      </span>
                      <span
                        v-else-if="col.suggested_role === 'datetime'"
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200"
                      >
                        时间序列列
                      </span>
                      <span
                        v-else
                        class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600"
                      >
                        文本列
                      </span>
                    </td>
                    <td class="py-3.5 px-5">
                      <span class="px-2 py-0.5 text-xs font-mono rounded bg-slate-100 text-slate-700 border border-slate-200">
                        {{ col.dtype }}
                      </span>
                    </td>
                    <td class="py-3.5 px-5 font-mono" :class="col.missing_count > 0 ? 'text-amber-600 font-semibold' : 'text-slate-600'">
                      {{ col.missing_count.toLocaleString() }}
                    </td>
                    <td class="py-3.5 px-5">
                      <div class="flex items-center space-x-3">
                        <div class="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            class="h-full rounded-full transition-all"
                            :class="getMissingBarColor(col.missing_rate)"
                            :style="{ width: `${Math.min(col.missing_rate * 100, 100)}%` }"
                          ></div>
                        </div>
                        <span class="text-xs font-mono w-14 text-right" :class="col.missing_rate > 0 ? 'text-slate-800 font-semibold' : 'text-slate-400'">
                          {{ formatPercent(col.missing_rate) }}
                        </span>
                      </div>
                    </td>
                    <td class="py-3.5 px-5">
                      <span
                        v-if="col.missing_count === 0"
                        class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200"
                      >
                        完整
                      </span>
                      <span
                        v-else-if="col.missing_rate < 0.2"
                        class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200"
                      >
                        轻度缺失
                      </span>
                      <span
                        v-else
                        class="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-red-50 text-red-700 border border-red-200"
                      >
                        严重缺失
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <!-- 预处理后数据前 10 行预览表 -->
          <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 class="text-base font-bold text-slate-900">结构预处理后数据预览 (前 10 行)</h3>
                <p class="text-xs text-slate-500 mt-0.5">合并单元格已自动向下填充展开，空值（NaN / Null）高亮标记为 <code class="text-amber-600 font-mono">NULL</code></p>
              </div>
              <span class="text-xs font-medium px-2.5 py-1 rounded-full bg-blue-50 text-blue-600">
                展示前 {{ uploadData.preview.length }} 行
              </span>
            </div>

            <div class="overflow-x-auto">
              <table class="w-full text-left border-collapse text-sm whitespace-nowrap">
                <thead>
                  <tr class="bg-slate-50/80 text-slate-600 text-xs border-b border-slate-200">
                    <th class="py-3 px-4 font-semibold text-slate-400 w-12 text-center">#</th>
                    <th
                      v-for="col in uploadData.columns_info"
                      :key="col.name"
                      class="py-3 px-4 font-semibold"
                    >
                      {{ col.name }}
                    </th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr
                    v-for="(row, rIdx) in uploadData.preview"
                    :key="rIdx"
                    class="hover:bg-slate-50/80 transition"
                  >
                    <td class="py-2.5 px-4 text-xs font-mono text-slate-400 text-center bg-slate-50/40">
                      {{ rIdx + 1 }}
                    </td>
                    <td
                      v-for="col in uploadData.columns_info"
                      :key="col.name"
                      class="py-2.5 px-4 max-w-xs truncate"
                    >
                      <span
                        v-if="row[col.name] === null || row[col.name] === undefined"
                        class="inline-block px-1.5 py-0.5 text-[11px] font-mono rounded bg-amber-50 text-amber-600 border border-amber-200"
                      >
                        NULL
                      </span>
                      <span v-else class="text-slate-700">
                        {{ row[col.name] }}
                      </span>
                    </td>
                  </tr>
                  <tr v-if="uploadData.preview.length === 0">
                    <td :colspan="uploadData.columns_info.length + 1" class="py-8 text-center text-slate-400">
                      该数据表暂无数据行
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <!-- 数据清洗配置与前后对比组件 -->
          <CleanPanel
            :file-id="uploadData.file_id"
            :columns="uploadData.columns_info"
            :duplicate-rows="uploadData.duplicate_rows"
            @cleaned="onDataCleaned"
            @skip-to-analysis="switchTab('analyze')"
          />
        </template>
      </div>

      <!-- ==================== TAB 2：专业统计分析工作台 ==================== -->
      <div v-show="activeTab === 'analyze'" class="space-y-6">
        <template v-if="uploadData">
          <!-- Tab 2 顶部快捷返回与状态栏 -->
          <div class="bg-white rounded-xl border border-slate-200 px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 shadow-2xs">
            <div class="flex items-center space-x-3 text-xs">
              <button
                type="button"
                @click="switchTab('ingest')"
                class="inline-flex items-center space-x-1 text-slate-600 hover:text-blue-600 font-semibold cursor-pointer"
              >
                <span>← 返回数据接入与清洗</span>
              </button>
              <span class="text-slate-300">|</span>
              <span class="text-slate-600">
                当前数据集: <strong class="text-slate-900">{{ uploadData.filename }}</strong>
                <template v-if="uploadData.active_sheet">
                  (Sheet: <strong class="text-blue-700">{{ uploadData.active_sheet }}</strong>)
                </template>
              </span>
            </div>

            <button
              type="button"
              @click="switchTab('report')"
              class="inline-flex items-center space-x-1.5 px-3.5 py-1.5 rounded-lg bg-violet-50 text-violet-700 hover:bg-violet-600 hover:text-white border border-violet-200 text-xs font-semibold transition cursor-pointer"
            >
              <span>前往第三步：AI 诊断报告 →</span>
            </button>
          </div>

          <AnalysisPanel
            ref="analysisPanelRef"
            :file-id="uploadData.file_id"
            :columns-info="uploadData.columns_info"
            :group-candidates="uploadData.group_candidates"
            :clean-version="cleanVersion"
            :dataset-key="datasetKey"
            :is-active="activeTab === 'analyze'"
            :default-analysis="analysisResult"
            :default-analysis-loading="analysisLoading"
            :default-analysis-error="analysisError"
            @stats-updated="onStatsUpdated"
            @go-report="switchTab('report')"
          />
        </template>
      </div>

      <!-- ==================== TAB 3：AI 诊断报告 ==================== -->
      <div v-show="activeTab === 'report'" class="space-y-6">
        <template v-if="uploadData">
          <!-- Tab 3 顶部快捷返回栏 -->
          <div class="bg-white rounded-xl border border-slate-200 px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 shadow-2xs">
            <div class="flex items-center space-x-3 text-xs">
              <button
                type="button"
                @click="switchTab('analyze')"
                class="inline-flex items-center space-x-1 text-slate-600 hover:text-indigo-600 font-semibold cursor-pointer"
              >
                <span>← 返回专业统计分析工作台</span>
              </button>
              <span class="text-slate-300">|</span>
              <span class="text-slate-600">
                报告对象: <strong class="text-slate-900">{{ uploadData.filename }}</strong>
              </span>
            </div>

            <span
              class="text-xs px-2.5 py-0.5 rounded-full"
              :class="
                cleanData
                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  : 'bg-slate-100 text-slate-600'
              "
            >
              {{ cleanData ? '已包含清洗审计日志' : '基于未清洗基准统计' }}
            </span>
          </div>

          <ReportPanel
            v-if="statsResults || analysisResult"
            :file-id="uploadData.file_id"
            :dataset-key="datasetKey"
            :filename="uploadData.filename"
            :clean-result="cleanData"
            :analysis-result="analysisResult"
            :stats-summary="deepStatsSummary"
          />

          <!-- 若用户直接点进 Tab 3 但尚未运行过统计分析，提供一键触发按钮 -->
          <div
            v-else
            class="bg-white rounded-2xl border border-slate-200 p-12 text-center space-y-4 shadow-sm"
          >
            <div class="mx-auto w-12 h-12 rounded-full bg-violet-50 text-violet-600 flex items-center justify-center">
              <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            </div>
            <h3 class="text-base font-bold text-slate-900">生成 AI 诊断报告前需先完成默认分析或深度统计</h3>
            <p class="text-xs text-slate-500 max-w-md mx-auto">
              系统会自动执行字段分类、描述统计和默认分组检验；也可以继续运行回归、组间差异、相关性和 PCA 等深度分析。
            </p>
            <p v-if="analysisError" class="text-xs text-rose-600">{{ analysisError }}</p>
            <button
              type="button"
              @click="refreshDefaultAnalysis"
              class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition cursor-pointer shadow-sm"
            >
              <span>{{ analysisLoading ? '默认分析执行中…' : '重新执行默认分析' }}</span>
            </button>
          </div>
        </template>
      </div>
    </main>

    <!-- 页脚 -->
    <footer class="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-400">
      Dirty Data Savior · 3-Step Tab Workbench · FastAPI + OpenPyXL + SciPy + Vue 3 + ECharts
    </footer>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, watch } from 'vue'
import { checkHealth, uploadDataFile, loadSampleDataset, switchExcelSheet } from './api/client.js'
import CleanPanel from './components/CleanPanel.vue'
import AnalysisPanel from './components/stats/AnalysisPanel.vue'
import { buildDeepStatsSummary } from './components/stats/shared/buildStatsSummary.js'
import ReportPanel from './components/ReportPanel.vue'
import { useDefaultAnalysis } from './composables/useDefaultAnalysis.js'

const fileInputRef = ref(null)
const analysisPanelRef = ref(null)

// 三步 Tab 状态：'ingest' | 'analyze' | 'report'
const activeTab = ref('ingest')

// 全局持久化核心状态
const fileId = ref('')
const uploadData = ref(null)
const cleanData = ref(null)
const statsResults = ref(null)
const cleanVersion = ref(0)

// 数据身份变化时，所有分析状态都必须失效；file_id 在 Excel 切换 Sheet 时会复用。
const datasetKey = computed(
  () => `${fileId.value}#${uploadData.value?.active_sheet ?? ''}#${cleanVersion.value}`
)

const {
  analysisResult,
  analysisLoading,
  analysisError,
  refreshDefaultAnalysis,
  ensureCurrentAnalysis,
  resetDefaultAnalysis,
} = useDefaultAnalysis({
  getFileId: () => fileId.value,
  getDatasetKey: () => datasetKey.value,
})

// 上传与交互状态
const isDragging = ref(false)
const loading = ref(false)
const switchingSheet = ref(false)
const uploadProgress = ref(0)
const errorMsg = ref('')
const backendOnline = ref(false)

async function switchTab(targetTab) {
  if ((targetTab === 'analyze' || targetTab === 'report') && !fileId.value) {
    return
  }
  if (targetTab === 'report') {
    await ensureCurrentAnalysis()
  }
  activeTab.value = targetTab
  window.scrollTo({ top: 0, behavior: 'smooth' })

  if (targetTab === 'analyze') {
    await nextTick()
    requestAnimationFrame(() => {
      analysisPanelRef.value?.resizeCharts?.()
    })
  }
}

function onDataCleaned(cleanRes) {
  cleanData.value = cleanRes
  cleanVersion.value += 1
}

// Tab2 九个统计模式的最近一次结果。
function onStatsUpdated(payload) {
  statsResults.value = payload || null
}

// 精简后的深度统计摘要：随 /api/report 一起提交给后端
const deepStatsSummary = computed(() => buildDeepStatsSummary(statsResults.value))

const missingColsCount = computed(() => {
  if (!uploadData.value?.columns_info) return 0
  return uploadData.value.columns_info.filter((c) => c.missing_count > 0).length
})

const isReportClean = computed(() => {
  if (!uploadData.value) return false
  return missingColsCount.value === 0 && (uploadData.value.duplicate_rows || 0) === 0
})

onMounted(async () => {
  try {
    const res = await checkHealth()
    if (res?.status === 'ok') {
      backendOnline.value = true
    }
  } catch {
    backendOnline.value = false
  }
})

watch(
  datasetKey,
  async () => {
    statsResults.value = null
    if (!fileId.value) {
      resetDefaultAnalysis()
      return
    }
    await refreshDefaultAnalysis()
  },
  { immediate: true }
)

function triggerFileSelect() {
  if (loading.value) return
  fileInputRef.value?.click()
}

function onDragOver() {
  isDragging.value = true
}

function onDragLeave() {
  isDragging.value = false
}

function onDrop(e) {
  isDragging.value = false
  const files = e.dataTransfer?.files
  if (files && files.length > 0) {
    handleFileUpload(files[0])
  }
}

function onFileChange(e) {
  const files = e.target?.files
  if (files && files.length > 0) {
    handleFileUpload(files[0])
  }
  e.target.value = ''
}

function applyNewUploadData(data) {
  uploadData.value = data
  fileId.value = data.file_id
  cleanData.value = null
  resetDefaultAnalysis()
  statsResults.value = null
  cleanVersion.value = 0
  activeTab.value = 'ingest'
  backendOnline.value = true
}

async function handleFileUpload(file) {
  errorMsg.value = ''
  const lowerName = file.name.toLowerCase()
  if (!lowerName.endsWith('.csv') && !lowerName.endsWith('.xlsx')) {
    errorMsg.value = '文件格式不支持，请上传 .csv 或 .xlsx 文件'
    return
  }

  loading.value = true
  uploadProgress.value = 0

  try {
    const data = await uploadDataFile(file, (progressEvent) => {
      if (progressEvent.total) {
        uploadProgress.value = Math.round((progressEvent.loaded * 100) / progressEvent.total)
      }
    })
    applyNewUploadData(data)
  } catch (err) {
    errorMsg.value = err.message || '上传或体检失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function onSheetChange(newSheetName) {
  if (!uploadData.value?.file_id || !newSheetName || newSheetName === uploadData.value.active_sheet) return
  switchingSheet.value = true
  errorMsg.value = ''

  try {
    const data = await switchExcelSheet(uploadData.value.file_id, newSheetName)
    applyNewUploadData(data)
  } catch (err) {
    errorMsg.value = err.message || '切换 Sheet 失败，请稍后重试'
  } finally {
    switchingSheet.value = false
  }
}

async function handleLoadSample(sampleName) {
  errorMsg.value = ''
  loading.value = true
  uploadProgress.value = 100

  try {
    const data = await loadSampleDataset(sampleName)
    applyNewUploadData(data)
  } catch (err) {
    errorMsg.value = err.message || '加载内置示例数据失败，请确认后端服务已启动'
  } finally {
    loading.value = false
  }
}

function formatPercent(rate) {
  return `${(rate * 100).toFixed(1)}%`
}

function getMissingBarColor(rate) {
  if (rate === 0) return 'bg-emerald-500'
  if (rate < 0.2) return 'bg-amber-500'
  return 'bg-red-500'
}
</script>
