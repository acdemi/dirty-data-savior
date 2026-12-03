<template>
  <div class="app-canvas min-h-screen text-slate-800 flex flex-col">
    <!-- 单行科研工作台 Topbar：始终固定为 56px，不在页面内重复步骤导航。 -->
    <header class="sticky top-0 z-40 h-14 border-b border-slate-200/90 bg-white/95 shadow-[0_1px_2px_rgba(15,23,42,0.04)] backdrop-blur">
      <div class="mx-auto flex h-14 max-w-[1600px] items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          data-testid="brand-home"
          @click="switchTab('ingest')"
          class="flex shrink-0 items-center gap-2.5 rounded-lg text-left"
          aria-label="返回数据接入与清洗"
        >
          <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-700 text-sm font-bold text-white shadow-sm">D</span>
          <span class="hidden sm:block">
            <span class="block text-sm font-bold tracking-tight text-slate-900">Dirty Data Savior</span>
            <span class="block text-[10px] font-medium tracking-[0.12em] text-slate-400">RESEARCH WORKBENCH</span>
          </span>
        </button>

        <nav class="mx-auto flex min-w-0 items-center rounded-lg border border-slate-200 bg-slate-50/90 p-0.5" aria-label="工作台步骤">
          <button
            type="button"
            @click="switchTab('ingest')"
            class="flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-semibold transition sm:px-3 sm:text-xs"
            :class="activeTab === 'ingest' ? 'bg-white text-indigo-700 shadow-sm ring-1 ring-slate-200' : 'text-slate-500 hover:text-slate-900'"
          >
            <span class="flex h-5 w-5 items-center justify-center rounded-full text-[10px]" :class="activeTab === 'ingest' ? 'bg-indigo-700 text-white' : uploadData ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-600'">
              {{ uploadData && activeTab !== 'ingest' ? '✓' : '1' }}
            </span>
            <span>数据接入与清洗</span>
          </button>
          <span class="px-0.5 text-[10px] text-slate-300" aria-hidden="true">/</span>
          <button
            type="button"
            :disabled="!fileId"
            @click="switchTab('analyze')"
            class="flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-semibold transition sm:px-3 sm:text-xs"
            :class="activeTab === 'analyze' ? 'bg-white text-indigo-700 shadow-sm ring-1 ring-slate-200' : fileId ? 'text-slate-500 hover:text-slate-900' : 'cursor-not-allowed text-slate-300'"
          >
            <span class="flex h-5 w-5 items-center justify-center rounded-full text-[10px]" :class="activeTab === 'analyze' ? 'bg-indigo-700 text-white' : statsResults ? 'bg-emerald-600 text-white' : 'bg-slate-200 text-slate-600'">
              {{ statsResults && activeTab !== 'analyze' ? '✓' : '2' }}
            </span>
            <span>专业统计分析工作台</span>
          </button>
          <span class="px-0.5 text-[10px] text-slate-300" aria-hidden="true">/</span>
          <button
            type="button"
            :disabled="!fileId"
            @click="switchTab('report')"
            class="flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-semibold transition sm:px-3 sm:text-xs"
            :class="activeTab === 'report' ? 'bg-white text-violet-700 shadow-sm ring-1 ring-slate-200' : fileId ? 'text-slate-500 hover:text-slate-900' : 'cursor-not-allowed text-slate-300'"
          >
            <span class="flex h-5 w-5 items-center justify-center rounded-full bg-slate-200 text-[10px] text-slate-600" :class="activeTab === 'report' ? 'bg-violet-700 text-white' : ''">3</span>
            <span>AI 诊断报告</span>
          </button>
        </nav>

        <div class="ml-auto flex shrink-0 items-center gap-2 text-[11px]">
          <div v-if="uploadData" class="hidden min-w-0 items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 lg:flex">
            <span class="max-w-36 truncate font-semibold text-slate-700" :title="uploadData.filename">{{ uploadData.filename }}</span>
            <select
              v-if="uploadData.sheet_names && uploadData.sheet_names.length > 1"
              :value="uploadData.active_sheet"
              :disabled="switchingSheet"
              @change="onSheetChange($event.target.value)"
              class="max-w-24 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700"
              aria-label="切换当前工作表"
            >
              <option v-for="sheetName in uploadData.sheet_names" :key="sheetName" :value="sheetName">{{ sheetName }}</option>
            </select>
            <span class="tabular-nums text-slate-400">{{ uploadData.rows }}行</span>
          </div>
          <span class="flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-500">
            <span class="h-2 w-2 rounded-full" :class="backendOnline ? 'bg-emerald-500' : 'bg-amber-500 animate-pulse'"></span>
            <span class="hidden md:inline">{{ backendOnline ? '在线' : '连接中' }}</span>
          </span>
        </div>
      </div>
    </header>

    <!-- 主体内容区：三大步骤 Tab 容器（使用 v-show 保持所有子组件状态与已渲染图表持久化） -->
    <main class="flex-1 w-full">
      <!-- ==================== TAB 1：数据接入与清洗 ==================== -->
      <div v-show="activeTab === 'ingest'" class="mx-auto w-full max-w-[1440px] space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <!-- 1. 未上传时的科研工作台欢迎区；上传后由紧凑文件栏替代，避免长期占用首屏。 -->
        <section v-if="!uploadData" class="surface-card overflow-hidden">
          <div class="grid min-h-[440px] lg:grid-cols-[minmax(0,1fr)_420px]">
            <div class="flex flex-col justify-center border-b border-slate-100 px-7 py-10 lg:border-b-0 lg:border-r lg:px-10">
              <span class="mb-4 w-fit rounded-full border border-indigo-100 bg-indigo-50 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.18em] text-indigo-700">Research-grade analysis</span>
              <h2 class="max-w-xl text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">从原始脏表到可发表结果，一条清晰工作流。</h2>
              <p class="mt-3 max-w-xl text-sm leading-6 text-slate-500">自动识别编码、缺失值与字段角色；在统一科研画布中完成检验、图表和论文级诊断报告。</p>
              <div class="mt-7 grid gap-3 sm:grid-cols-2">
                <button type="button" :disabled="loading" @click="handleLoadSample('sensor_logs_dirty.csv')" class="group rounded-xl border border-slate-200 bg-white p-4 text-left transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg disabled:opacity-50">
                  <span class="mb-2 inline-flex rounded-md bg-sky-50 px-2 py-0.5 text-[10px] font-bold text-sky-700">时序脏数据 · GBK</span>
                  <span class="block text-sm font-semibold text-slate-800">传感器日志</span>
                  <span class="mt-1 block text-xs leading-5 text-slate-500">含离群值、混合编码与缺失，适合验证完整清洗链路。</span>
                </button>
                <button type="button" :disabled="loading" @click="handleLoadSample('experiment_groups_dirty.csv')" class="group rounded-xl border border-slate-200 bg-white p-4 text-left transition hover:-translate-y-0.5 hover:border-indigo-300 hover:shadow-lg disabled:opacity-50">
                  <span class="mb-2 inline-flex rounded-md bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700">分组对照 · 显著差异</span>
                  <span class="block text-sm font-semibold text-slate-800">处理组实验</span>
                  <span class="mt-1 block text-xs leading-5 text-slate-500">含重复样本、缺失值与异常值，可直接体验 9 个统计面板。</span>
                </button>
              </div>
            </div>
            <div class="flex items-center p-6 sm:p-8">
              <div
                class="group relative flex min-h-72 w-full cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 text-center transition"
                :class="isDragging ? 'border-indigo-500 bg-indigo-50/70' : 'border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-indigo-50/40'"
                @click="triggerFileSelect"
                @dragover.prevent="onDragOver"
                @dragleave.prevent="onDragLeave"
                @drop.prevent="onDrop"
              >
                <input ref="fileInputRef" type="file" accept=".csv,.xlsx" class="hidden" @change="onFileChange" />
                <span class="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-indigo-700 shadow-sm ring-1 ring-slate-200">
                  <svg v-if="!loading" class="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.7"><path stroke-linecap="round" stroke-linejoin="round" d="M12 16V4m0 0L8 8m4-4 4 4M5 14v4a2 2 0 002 2h10a2 2 0 002-2v-4" /></svg>
                  <span v-else class="h-6 w-6 animate-spin rounded-full border-2 border-indigo-200 border-t-indigo-700"></span>
                </span>
                <h3 class="text-sm font-bold text-slate-800">{{ loading ? '正在解析并体检…' : '拖入数据，或点击选择文件' }}</h3>
                <p class="mt-2 text-xs leading-5 text-slate-500">CSV 自动兼容 UTF-8 / UTF-8-BOM / GBK<br />XLSX 支持多 Sheet、合并单元格与无表头分组</p>
                <div v-if="loading" class="mt-5 w-56">
                  <div class="h-1.5 overflow-hidden rounded-full bg-slate-200"><div class="h-full bg-indigo-600 transition-all" :style="{ width: `${uploadProgress}%` }"></div></div>
                  <p class="mt-1.5 text-[10px] font-semibold text-indigo-700">{{ uploadProgress }}%</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <div v-if="errorMsg" class="flex items-start justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <span>{{ errorMsg }}</span>
          <button @click="errorMsg = ''" class="ml-4 text-xs font-semibold text-rose-500 hover:text-rose-700">关闭</button>
        </div>

        <!-- 2. 体检看板与清洗面板 -->
        <template v-if="uploadData">
          <div class="surface-card flex flex-wrap items-center gap-3 px-4 py-3">
            <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-xs font-bold text-indigo-700">表</span>
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="truncate text-sm font-bold text-slate-900">{{ uploadData.filename }}</span>
                <span class="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">{{ uploadData.encoding || 'N/A' }}</span>
                <span v-if="isReportClean" class="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">完整性已通过</span>
              </div>
              <div class="mt-0.5 truncate font-mono text-[10px] text-slate-400">ID {{ uploadData.file_id }}</div>
            </div>
            <div v-if="uploadData.sheet_names && uploadData.sheet_names.length > 1" class="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5">
              <span class="text-[10px] font-semibold text-slate-500">Sheet</span>
              <select :value="uploadData.active_sheet" :disabled="switchingSheet" @change="onSheetChange($event.target.value)" class="bg-transparent text-xs font-semibold text-indigo-700 outline-none">
                <option v-for="sheetName in uploadData.sheet_names" :key="sheetName" :value="sheetName">{{ sheetName }}</option>
              </select>
            </div>
            <button type="button" @click="triggerFileSelect" class="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-indigo-300 hover:text-indigo-700">更换文件</button>
          </div>

          <section class="surface-card overflow-hidden" aria-label="体检 KPI">
            <div class="grid grid-cols-2 divide-x divide-y divide-slate-100 sm:grid-cols-5 sm:divide-y-0">
              <div class="px-4 py-3">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">有效行数</p>
                <p class="tabular-nums mt-1 text-xl font-bold text-slate-900">{{ uploadData.rows.toLocaleString() }}</p>
              </div>
              <div class="px-4 py-3">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">有效列数</p>
                <p class="tabular-nums mt-1 text-xl font-bold text-slate-900">{{ uploadData.cols.toLocaleString() }}</p>
              </div>
              <div class="px-4 py-3">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">缺失字段</p>
                <p class="tabular-nums mt-1 text-xl font-bold" :class="missingColsCount ? 'text-amber-600' : 'text-emerald-600'">{{ missingColsCount.toLocaleString() }}</p>
              </div>
              <div class="px-4 py-3">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">重复行</p>
                <p class="tabular-nums mt-1 text-xl font-bold" :class="uploadData.duplicate_rows ? 'text-amber-600' : 'text-emerald-600'">{{ uploadData.duplicate_rows.toLocaleString() }}</p>
              </div>
              <div class="col-span-2 px-4 py-3 sm:col-span-1">
                <p class="text-[10px] font-semibold uppercase tracking-wider text-slate-400">编码 / 引擎</p>
                <p class="mt-1 truncate text-xs font-semibold text-slate-700">{{ uploadData.encoding || '自动识别' }}</p>
              </div>
            </div>
          </section>

          <!-- 各列字段缺失情况与角色推断体检表 -->
          <section class="surface-card overflow-hidden">
            <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 class="text-base font-bold text-slate-900">字段体检详情（角色推断、缺失率与数据类型）</h3>
                <p class="text-xs text-slate-500 mt-0.5">无表头列已自动命名为 <code class="font-mono text-blue-600">未命名列_N</code>，并智能标注分组列、重复编号列与数值指标列</p>
              </div>
              <span class="text-xs font-medium px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
                共 {{ uploadData.columns_info.length }} 个有效字段
              </span>
            </div>

            <div class="table-scroll-shell">
              <table class="academic-table text-sm">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>列名称 (Column)</th>
                    <th>智能推断角色 (Role)</th>
                    <th>物理类型 (Dtype)</th>
                    <th>缺失值数量</th>
                    <th class="w-56">缺失率 (Missing Rate)</th>
                    <th>健康状态</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-slate-100">
                  <tr
                    v-for="(col, idx) in uploadData.columns_info"
                    :key="col.name"
                    class="hover:bg-slate-50/80 transition"
                  >
                    <td class="tabular-nums font-mono text-xs text-slate-400">{{ idx + 1 }}</td>
                    <td class="font-semibold text-slate-800">{{ col.name }}</td>
                    <td>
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
                    <td>
                      <span class="px-2 py-0.5 text-xs font-mono rounded bg-slate-100 text-slate-700 border border-slate-200">
                        {{ col.dtype }}
                      </span>
                    </td>
                    <td class="tabular-nums font-mono" :class="col.missing_count > 0 ? 'text-amber-600 font-semibold' : 'text-slate-600'">
                      {{ col.missing_count.toLocaleString() }}
                    </td>
                    <td>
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
                    <td>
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
          <section class="surface-card overflow-hidden">
            <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 class="text-base font-bold text-slate-900">结构预处理后数据预览 (前 10 行)</h3>
                <p class="text-xs text-slate-500 mt-0.5">合并单元格已自动向下填充展开，空值（NaN / Null）高亮标记为 <code class="text-amber-600 font-mono">NULL</code></p>
              </div>
              <span class="text-xs font-medium px-2.5 py-1 rounded-full bg-blue-50 text-blue-600">
                展示前 {{ uploadData.preview.length }} 行
              </span>
            </div>

            <div class="table-scroll-shell">
              <table class="academic-table text-sm">
                <thead>
                  <tr>
                    <th class="academic-sticky w-12 text-center">#</th>
                    <th
                      v-for="col in uploadData.columns_info"
                      :key="col.name"
                      class="font-semibold"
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
                    <td class="academic-sticky tabular-nums text-center font-mono text-xs text-slate-400">
                      {{ rIdx + 1 }}
                    </td>
                    <td
                      v-for="col in uploadData.columns_info"
                      :key="col.name"
                      class="max-w-xs truncate"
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
      <div v-show="activeTab === 'analyze'" class="mx-auto w-full max-w-[1600px] px-4 py-5 sm:px-6 lg:px-8">
        <template v-if="uploadData">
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
      <div v-show="activeTab === 'report'" class="mx-auto w-full max-w-[1500px] px-4 py-5 sm:px-6 lg:px-8">
        <template v-if="uploadData">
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
