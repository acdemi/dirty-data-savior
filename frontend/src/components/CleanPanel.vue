<template>
  <div class="space-y-8">
    <!-- 1. 清洗策略配置面板 -->
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <!-- 顶部栏 + 免清洗提示徽章 + 一键推荐清洗按钮 -->
      <div class="px-6 py-5 bg-gradient-to-r from-blue-50/80 via-indigo-50/40 to-white border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center space-x-3">
          <div class="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center shadow-sm">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="text-base font-bold text-slate-900">智能数据清洗引擎</h3>
              <span
                v-if="isCleanAlready"
                class="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
              >
                <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5 text-emerald-600" viewBox="0 0 20 20" fill="currentColor">
                  <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd" />
                </svg>
                数据较规范，可直接跳过清洗进入下方分析
              </span>
            </div>
            <p class="text-xs text-slate-500 mt-0.5">
              原始文件与预处理表已安全隔离保护，支持按组内独立清洗（防止高产/特殊处理组被误判为全局离群值）
            </p>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            @click="$emit('skip-to-analysis')"
            class="inline-flex items-center space-x-1.5 px-3.5 py-2.5 rounded-xl bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-200 text-xs font-semibold transition cursor-pointer"
          >
            <span>{{ isCleanAlready ? '跳过清洗，直达统计与绘图 →' : '直接进入统计与绘图 →' }}</span>
          </button>

          <button
            type="button"
            :disabled="cleaning"
            @click="handleRecommendedClean"
            class="inline-flex items-center space-x-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-semibold shadow-sm hover:from-blue-700 hover:to-indigo-700 transition disabled:opacity-50 cursor-pointer"
          >
            <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" />
            </svg>
            <span>一键推荐清洗 (中位数 + 组内IQR截断)</span>
          </button>
        </div>
      </div>

      <!-- 自定义清洗策略表单 -->
      <div class="p-6 space-y-5">
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          <!-- 策略 1：去重与分组独立清洗开关 -->
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col justify-between space-y-3">
            <div>
              <div class="flex items-center justify-between">
                <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Step 1 · 去重与分组</span>
                <span class="text-xs font-medium px-2 py-0.5 rounded bg-blue-50 text-blue-600">组内保护</span>
              </div>

              <label class="mt-3 flex items-center justify-between cursor-pointer">
                <span class="text-sm font-semibold text-slate-800">去除完全重复行</span>
                <input
                  v-model="form.drop_duplicates"
                  type="checkbox"
                  class="w-4 h-4 accent-blue-600 rounded cursor-pointer"
                />
              </label>

              <label
                v-if="groupColumnOptions.length > 0"
                class="mt-2.5 flex items-center justify-between cursor-pointer pt-2 border-t border-slate-200/70"
              >
                <span class="text-xs font-semibold text-indigo-700">按分组内独立清洗</span>
                <input
                  v-model="form.group_wise_clean"
                  type="checkbox"
                  class="w-4 h-4 accent-indigo-600 rounded cursor-pointer"
                />
              </label>

              <div v-if="form.group_wise_clean && groupColumnOptions.length > 0" class="mt-2">
                <select
                  v-model="form.group_col"
                  class="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option v-for="gCol in groupColumnOptions" :key="gCol" :value="gCol">
                    分组列: {{ gCol }}
                  </option>
                </select>
              </div>
            </div>
            <p class="text-xs text-slate-500">
              开启“按组内独立清洗”可在每个处理组内部各自计算中位数与离群边界。
            </p>
          </div>

          <!-- 策略 2：缺失值处理 -->
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col justify-between">
            <div>
              <div class="flex items-center justify-between">
                <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Step 2 · 缺失值</span>
                <span class="text-xs font-medium px-2 py-0.5 rounded bg-indigo-50 text-indigo-600">填充/剔除</span>
              </div>
              <label class="block mt-2.5 text-xs font-medium text-slate-700">缺失值处理策略</label>
              <select
                v-model="form.missing_strategy"
                class="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="median">中位数填充 (推荐，抗极值干扰)</option>
                <option value="mean">均值填充 (数值列均值+文本众数)</option>
                <option value="ffill">前向填充 (ffill，时序数据适用)</option>
                <option value="drop">直接删除含缺失值的行</option>
                <option value="none">不处理 (保留缺失值)</option>
              </select>
            </div>
            <p class="mt-2 text-xs text-slate-500">
              自动将 ND / - / N/A / 缺测 转为 NaN，并剥离数值中的单位或千分位逗号。
            </p>
          </div>

          <!-- 策略 3：异常值检测方法 -->
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col justify-between">
            <div>
              <div class="flex items-center justify-between">
                <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Step 3 · 异常检测</span>
                <span class="text-xs font-medium px-2 py-0.5 rounded bg-amber-50 text-amber-700">数值列</span>
              </div>
              <label class="block mt-2.5 text-xs font-medium text-slate-700">异常值检测算法</label>
              <select
                v-model="form.outlier_method"
                class="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="iqr">IQR 四分位距法 ([Q1-1.5IQR, Q3+1.5IQR])</option>
                <option value="zscore">Z-Score 标准差法 (均值 ± 3σ)</option>
                <option value="none">不检测异常值</option>
              </select>
            </div>
            <p class="mt-2 text-xs text-slate-500">
              自动跳过重复编号列 ({{ ignoredColsDisplay }})，仅检测数值指标列。
            </p>
          </div>

          <!-- 策略 4：异常值处置方式 -->
          <div
            class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 flex flex-col justify-between transition"
            :class="form.outlier_method === 'none' ? 'opacity-50' : ''"
          >
            <div>
              <div class="flex items-center justify-between">
                <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">Step 4 · 异常处置</span>
                <span class="text-xs font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-700">边界收敛</span>
              </div>
              <label class="block mt-2.5 text-xs font-medium text-slate-700">检出异常值后操作</label>
              <select
                v-model="form.outlier_action"
                :disabled="form.outlier_method === 'none'"
                class="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:bg-slate-100"
              >
                <option value="clip">截断至上下边界 (Clip，保留样本行)</option>
                <option value="drop">直接删除异常值所在行 (Drop)</option>
              </select>
            </div>
            <p class="mt-2 text-xs text-slate-500">
              截断模式可将极端毛刺平滑拉回正常阈值区间而不丢失生物学重复样本。
            </p>
          </div>
        </div>

        <!-- 底部操作栏与错误提示 -->
        <div class="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-100">
          <div class="text-xs text-slate-500">
            执行顺序：<span class="font-medium text-slate-700">① 隐形空格与占位符清理</span> →
            <span class="font-medium text-slate-700">② 去重</span> →
            <span class="font-medium text-slate-700">③ 缺失值插补</span> →
            <span class="font-medium text-slate-700">④ 异常值处理</span>
          </div>

          <button
            type="button"
            :disabled="cleaning"
            @click="executeClean"
            class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 transition disabled:opacity-50 cursor-pointer shadow-sm"
          >
            <svg
              v-if="cleaning"
              class="animate-spin h-4 w-4 text-white"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
              <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
            </svg>
            <span>{{ cleaning ? '正在清洗数据...' : '按上述配置执行清洗' }}</span>
          </button>
        </div>

        <!-- 错误横幅 -->
        <div
          v-if="cleanError"
          class="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-center justify-between"
        >
          <span>{{ cleanError }}</span>
          <button @click="cleanError = ''" class="text-xs text-red-500 hover:text-red-700 font-medium">关闭</button>
        </div>
      </div>
    </section>

    <!-- 2. 清洗前后对比与日志区 -->
    <template v-if="cleanResult">
      <!-- 清洗前后核心指标对比卡片 -->
      <section class="space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h3 class="text-base font-bold text-slate-900 flex items-center gap-2">
            <span>清洗前后指标对比</span>
            <span class="text-xs font-medium px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
              清洗已完成
            </span>
          </h3>

          <button
            type="button"
            @click="$emit('skip-to-analysis')"
            class="inline-flex items-center space-x-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 transition shadow-sm cursor-pointer"
          >
            <span>下一步：进入统计与绘图 (Tab 2) →</span>
          </button>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-5">
          <!-- 总行数变化 -->
          <div class="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">总行数变化 (Rows)</p>
            <div class="mt-2.5 flex items-baseline space-x-2">
              <span class="text-lg font-medium text-slate-400 line-through">
                {{ cleanResult.before_stats.rows.toLocaleString() }}
              </span>
              <span class="text-slate-400">→</span>
              <span class="text-3xl font-bold text-slate-900">
                {{ cleanResult.after_stats.rows.toLocaleString() }}
              </span>
              <span
                class="text-xs font-semibold px-2 py-0.5 rounded-full"
                :class="rowDelta < 0 ? 'bg-blue-50 text-blue-600' : 'bg-slate-100 text-slate-600'"
              >
                {{ formatDelta(rowDelta) }}
              </span>
            </div>
            <p class="mt-1.5 text-xs text-slate-400">总列数保持 {{ cleanResult.after_stats.cols }} 列不变</p>
          </div>

          <!-- 总缺失值变化 -->
          <div class="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">全表总缺失值 (Total Missing)</p>
            <div class="mt-2.5 flex items-baseline space-x-2">
              <span class="text-lg font-medium text-slate-400 line-through">
                {{ cleanResult.before_stats.total_missing.toLocaleString() }}
              </span>
              <span class="text-slate-400">→</span>
              <span
                class="text-3xl font-bold"
                :class="cleanResult.after_stats.total_missing === 0 ? 'text-emerald-600' : 'text-amber-600'"
              >
                {{ cleanResult.after_stats.total_missing.toLocaleString() }}
              </span>
              <span
                class="text-xs font-semibold px-2 py-0.5 rounded-full"
                :class="missingDelta < 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'"
              >
                {{ formatDelta(missingDelta) }}
              </span>
            </div>
            <p class="mt-1.5 text-xs text-slate-400">
              {{ cleanResult.after_stats.total_missing === 0 ? '所有可用列缺失值已清零' : '剩余少量全空列或未处理缺失值' }}
            </p>
          </div>

          <!-- 重复行数变化 -->
          <div class="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
            <p class="text-xs font-medium text-slate-500 uppercase tracking-wider">重复行数 (Duplicates)</p>
            <div class="mt-2.5 flex items-baseline space-x-2">
              <span class="text-lg font-medium text-slate-400 line-through">
                {{ cleanResult.before_stats.duplicate_rows.toLocaleString() }}
              </span>
              <span class="text-slate-400">→</span>
              <span
                class="text-3xl font-bold"
                :class="cleanResult.after_stats.duplicate_rows === 0 ? 'text-emerald-600' : 'text-amber-600'"
              >
                {{ cleanResult.after_stats.duplicate_rows.toLocaleString() }}
              </span>
              <span
                class="text-xs font-semibold px-2 py-0.5 rounded-full"
                :class="dupDelta < 0 ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'"
              >
                {{ formatDelta(dupDelta) }}
              </span>
            </div>
            <p class="mt-1.5 text-xs text-slate-400">
              {{ cleanResult.after_stats.duplicate_rows === 0 ? '当前数据集已无重复记录' : '当前仍存在完全重复行' }}
            </p>
          </div>
        </div>
      </section>

      <!-- 清洗执行日志列表 -->
      <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 class="text-base font-bold text-slate-900">自动化清洗审计日志 (Cleaning Logs)</h3>
            <p class="text-xs text-slate-500 mt-0.5">详细记录隐形空格清理、去重、缺失值插补与组内异常值处理每一环节的改动</p>
          </div>
          <span class="text-xs font-medium px-2.5 py-1 rounded-full bg-slate-100 text-slate-600">
            共 {{ cleanResult.logs.length }} 条操作记录
          </span>
        </div>

        <ul class="divide-y divide-slate-100 text-sm">
          <li
            v-for="(logItem, idx) in cleanResult.logs"
            :key="idx"
            class="px-6 py-3.5 flex items-start space-x-3 hover:bg-slate-50/80 transition"
          >
            <span class="mt-0.5 w-5 h-5 rounded-full bg-blue-50 text-blue-600 text-xs font-mono flex items-center justify-center shrink-0">
              {{ idx + 1 }}
            </span>
            <span class="text-slate-700 leading-relaxed">{{ logItem }}</span>
          </li>
        </ul>
      </section>

      <!-- 清洗后前 10 行结果预览与 CSV 下载 -->
      <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h3 class="text-base font-bold text-slate-900">清洗后数据预览 (前 10 行)</h3>
            <p class="text-xs text-slate-500 mt-0.5">
              导出的 CSV 默认采用 <code class="font-mono text-blue-600">UTF-8-SIG</code> 编码，使用 Excel 直接双击打开不会出现中文乱码
            </p>
          </div>

          <a
            :href="downloadHref"
            download
            class="inline-flex items-center space-x-2 px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 transition shadow-sm"
          >
            <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            <span>下载清洗后 CSV</span>
          </a>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm whitespace-nowrap">
            <thead>
              <tr class="bg-slate-50/80 text-slate-600 text-xs border-b border-slate-200">
                <th class="py-3 px-4 font-semibold text-slate-400 w-12 text-center">#</th>
                <th
                  v-for="col in columns"
                  :key="col.name"
                  class="py-3 px-4 font-semibold"
                >
                  {{ col.name }}
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr
                v-for="(row, rIdx) in cleanResult.preview"
                :key="rIdx"
                class="hover:bg-slate-50/80 transition"
              >
                <td class="py-2.5 px-4 text-xs font-mono text-slate-400 text-center bg-slate-50/40">
                  {{ rIdx + 1 }}
                </td>
                <td
                  v-for="col in columns"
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
              <tr v-if="cleanResult.preview.length === 0">
                <td :colspan="columns.length + 1" class="py-8 text-center text-slate-400">
                  清洗后数据表为空（所有行均被过滤）
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { cleanDataFile, getDownloadUrl } from '../api/client.js'

const props = defineProps({
  fileId: {
    type: String,
    required: true,
  },
  columns: {
    type: Array,
    default: () => [],
  },
  duplicateRows: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits(['cleaned', 'skip-to-analysis'])

const cleaning = ref(false)
const cleanError = ref('')
const cleanResult = ref(null)

// 自动识别推荐的分组列和重复编号忽略列
const groupColumnOptions = computed(() => {
  return (props.columns || [])
    .filter((c) => c.suggested_role === 'group' || c.suggested_role === 'text')
    .map((c) => c.name)
})

const autoIgnoredCols = computed(() => {
  return (props.columns || [])
    .filter((c) => c.suggested_role === 'replicate_id')
    .map((c) => c.name)
})

const ignoredColsDisplay = computed(() => {
  return autoIgnoredCols.value.length > 0 ? autoIgnoredCols.value.join(', ') : '无'
})

// 判断上传数据是否缺失值与重复行均为 0
const isCleanAlready = computed(() => {
  const totalMissing = (props.columns || []).reduce((acc, c) => acc + (c.missing_count || 0), 0)
  return totalMissing === 0 && (props.duplicateRows || 0) === 0
})

const form = reactive({
  drop_duplicates: true,
  missing_strategy: 'median',
  outlier_method: 'iqr',
  outlier_action: 'clip',
  group_col: '',
  group_wise_clean: true,
})

function syncFormDefaults() {
  const recGroup = (props.columns || []).find((c) => c.suggested_role === 'group')
  if (recGroup) {
    form.group_col = recGroup.name
    form.group_wise_clean = true
    // 若包含分组列与 replicate_id 列，默认不盲目全局去重以免误删刚好数值相同的平行样
    form.drop_duplicates = props.duplicateRows > 0
  } else {
    form.group_col = groupColumnOptions.value[0] || ''
    form.group_wise_clean = false
    form.drop_duplicates = true
  }
}

watch(
  () => [props.fileId, props.columns],
  () => {
    cleanResult.value = null
    cleanError.value = ''
    syncFormDefaults()
  },
  { immediate: true }
)

const rowDelta = computed(() => {
  if (!cleanResult.value) return 0
  return cleanResult.value.after_stats.rows - cleanResult.value.before_stats.rows
})

const missingDelta = computed(() => {
  if (!cleanResult.value) return 0
  return cleanResult.value.after_stats.total_missing - cleanResult.value.before_stats.total_missing
})

const dupDelta = computed(() => {
  if (!cleanResult.value) return 0
  return cleanResult.value.after_stats.duplicate_rows - cleanResult.value.before_stats.duplicate_rows
})

const downloadHref = computed(() => getDownloadUrl(props.fileId))

function formatDelta(delta) {
  if (delta > 0) return `+${delta}`
  if (delta < 0) return `${delta}`
  return '无变化'
}

async function handleRecommendedClean() {
  syncFormDefaults()
  form.missing_strategy = 'median'
  form.outlier_method = 'iqr'
  form.outlier_action = 'clip'
  await executeClean()
}

async function executeClean() {
  if (!props.fileId) return
  cleaning.value = true
  cleanError.value = ''

  try {
    const res = await cleanDataFile({
      file_id: props.fileId,
      drop_duplicates: form.drop_duplicates,
      missing_strategy: form.missing_strategy,
      outlier_method: form.outlier_method,
      outlier_action: form.outlier_action,
      group_col: form.group_wise_clean && form.group_col ? form.group_col : null,
      group_wise_clean: Boolean(form.group_wise_clean && form.group_col),
      ignore_cols: autoIgnoredCols.value,
    })
    cleanResult.value = res
    emit('cleaned', res)
  } catch (err) {
    cleanError.value = err.message || '执行数据清洗失败，请重试'
  } finally {
    cleaning.value = false
  }
}
</script>
