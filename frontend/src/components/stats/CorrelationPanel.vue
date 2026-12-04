<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">深度相关性分析 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">逐对计算 r / p / r² · 显著性星号矩阵热力图 · Top 强相关指标对</p>
        </div>
        <button type="button" :disabled="loading || selectedMetrics.length < 2" class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer" @click="runAnalysis">
          <svg v-if="loading" class="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在计算相关系数矩阵...' : '运行相关性分析' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-9 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">参与分析的指标（至少 2 个）</span>
            <div class="flex flex-wrap items-center gap-2">
              <input v-model="metricSearch" type="text" placeholder="搜索指标..." class="w-36 rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
              <button type="button" class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer" @click="selectAllMetrics">全选</button>
              <button type="button" class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer" @click="clearMetrics">清空</button>
              <span class="text-xs" :class="selectedMetrics.length < 2 ? 'text-rose-600 font-semibold' : 'text-slate-500'">已选 {{ selectedMetrics.length }} 项</span>
            </div>
          </div>
          <div class="max-h-40 overflow-y-auto pr-1 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-2">
            <label v-for="col in filteredMetrics" :key="col" class="flex items-center space-x-2 px-2.5 py-1.5 rounded-lg border text-xs cursor-pointer transition select-none" :class="selectedMetrics.includes(col) ? 'bg-indigo-50/80 border-indigo-300 text-indigo-900 font-semibold' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'">
              <input type="checkbox" :checked="selectedMetrics.includes(col)" class="w-3.5 h-3.5 accent-indigo-600 rounded cursor-pointer shrink-0" @change="toggleMetric(col)" />
              <span class="truncate" :title="col">{{ col }}</span>
            </label>
          </div>
          <p v-if="selectedMetrics.length < 2" class="text-[11px] text-rose-600">请至少选择 2 个指标才能计算相关系数矩阵。</p>
        </div>

        <div class="lg:col-span-3 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">相关系数类型</span>
          <div class="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 w-full">
            <button type="button" class="flex-1 px-2 py-1.5 rounded-md text-[11px] font-semibold transition cursor-pointer" :class="method === 'pearson' ? 'bg-indigo-600 text-white shadow-2xs' : 'text-slate-600 hover:bg-slate-100'" @click="method = 'pearson'">Pearson</button>
            <button type="button" class="flex-1 px-2 py-1.5 rounded-md text-[11px] font-semibold transition cursor-pointer" :class="method === 'spearman' ? 'bg-indigo-600 text-white shadow-2xs' : 'text-slate-600 hover:bg-slate-100'" @click="method = 'spearman'">Spearman</button>
          </div>
          <p class="mt-1.5 text-[11px] text-slate-500">Pearson 度量线性相关；Spearman 度量单调秩相关</p>
        </div>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{{ errorMsg }}</div>
    </section>

    <div v-if="result && result.error_detail" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
      <div class="font-bold">相关性计算未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>
    <div v-if="result && result.warnings && result.warnings.length" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4">
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(w, i) in result.warnings" :key="i">{{ w }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <section class="rounded-2xl border border-slate-200 bg-white shadow-sm px-5 py-3.5 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-600">
        <span>数据源：<strong class="text-slate-900">{{ sourceText }}</strong></span>
        <span>方法：<strong class="text-slate-900">{{ methodText }}</strong></span>
        <span>指标数：<strong class="text-slate-900">{{ result.metrics.length }}</strong></span>
        <span>样本行数：<strong class="text-slate-900">{{ result.rows }}</strong></span>
        <span>强相关对（|r| ≥ 0.8）：<strong class="text-rose-600">{{ strongPairCount }}</strong></span>
      </section>

      <StatsTable title="Top 强相关指标对" subtitle="按 |r| 降序排列，最多展示前 10 对；p 值为逐对精确检验结果" :badge="`${result.top_pairs.length} 对`" :columns="pairColumns" :rows="result.top_pairs" csv-name="Top强相关指标对">
        <template #cell="{ row, col, value }">
          <span :class="cellClass(row, col)">{{ value }}</span>
        </template>
      </StatsTable>

      <StatsChartCard title="相关性 + 显著性热力图" :subtitle="heatmapSubtitle" :option="heatmapOption" png-name="相关性热力图" :active="props.isActive" :height="520" />
    </template>

    <div v-else-if="!result" class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400">
      选择至少 2 个指标后点击「运行相关性分析」，即可获得 r / p / r² 矩阵与 Top 强相关对。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runCorrelationAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtNum, fmtP } from './shared/statsFormat.js'
import { firstEmptyValue, suggestPanelPreset } from './shared/autoPreset.js'

const props = defineProps({
  fileId: { type: String, required: true },
  groupCol: { type: String, default: '' },
  groups: { type: Array, default: () => [] },
  metricColumns: { type: Array, default: () => [] },
  datasetKey: { type: String, default: '' },
  isActive: { type: Boolean, default: false },
})

const emit = defineEmits(['result'])

const loading = ref(false)
const errorMsg = ref('')
const selectedMetrics = ref([])
const metricSearch = ref('')
const method = ref('pearson')
const result = ref(null)

const filteredMetrics = computed(() => {
  const keyword = metricSearch.value.trim().toLowerCase()
  if (!keyword) return props.metricColumns
  return props.metricColumns.filter((c) => String(c).toLowerCase().includes(keyword))
})

const sourceText = computed(() => {
  const map = { cleaned: '已清洗数据 (_cleaned.csv)', parsed: '预处理基准表 (_parsed.csv)', raw: '原始上传数据' }
  return map[result.value?.source] || result.value?.source || '未知'
})

const methodText = computed(() => (result.value?.method === 'spearman' ? 'Spearman 秩相关' : 'Pearson 线性相关'))

const strongPairCount = computed(() => (result.value?.top_pairs || []).filter((p) => p.r !== null && p.r !== undefined && Math.abs(Number(p.r)) >= 0.8).length)

const pairColumns = [
  { key: 'var1', label: '变量 1', align: 'left' },
  { key: 'var2', label: '变量 2', align: 'left' },
  { key: 'r', label: '相关系数 r', format: (row) => fmtNum(row.r, 4) },
  { key: 'r2', label: '决定系数 r²', format: (row) => fmtNum(row.r2, 4) },
  { key: 'n', label: 'n', format: (row) => (row.n === null || row.n === undefined ? '—' : String(row.n)) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  { key: 'sig_label', label: '显著性', align: 'center', format: (row) => row.sig_label || '—' },
]

function cellClass(row, col) {
  if (col.key === 'r' || col.key === 'r2') {
    const value = Number(row[col.key])
    if (!Number.isFinite(value)) return 'text-slate-400'
    if (value < 0) return 'text-rose-600 font-semibold'
    return 'text-emerald-600 font-semibold'
  }
  if (col.key === 'sig_label') return row.sig_label ? 'text-emerald-600 font-bold' : 'text-slate-400'
  if (col.key === 'var1' || col.key === 'var2') return 'font-semibold text-slate-900'
  return ''
}

const heatmapSubtitle = computed(() => {
  const metrics = result.value?.metrics || []
  return `${methodText.value} · ${metrics.length} × ${metrics.length} 矩阵，单元格显示 r 与显著性星号，悬停查看精确 p 值与 r²`
})

function cellLabel(rValue, sigLabel) {
  if (rValue === null || rValue === undefined) return '—'
  return `${Number(rValue).toFixed(2)}${sigLabel || ''}`
}

const heatmapOption = computed(() => {
  const data = result.value
  if (!data || !data.metrics?.length) return null
  const metrics = data.metrics
  const rMatrix = data.r_matrix || []
  const pMatrix = data.p_matrix || []
  const r2Matrix = data.r2_matrix || []
  const sigMatrix = data.sig_matrix || []
  const heatData = []
  for (let i = 0; i < metrics.length; i += 1) {
    for (let j = 0; j < metrics.length; j += 1) {
      const rValue = rMatrix[i]?.[j]
      const value = rValue === null || rValue === undefined ? null : Number(rValue)
      heatData.push({
        value: [j, i, value],
        label: {
          show: true,
          formatter: i === j ? '1.00' : cellLabel(rValue, sigMatrix[i]?.[j]),
          fontSize: metrics.length > 8 ? 9 : 11,
          color: value !== null && Math.abs(value) > 0.55 ? '#ffffff' : '#0f172a',
          fontWeight: 'bold',
        },
      })
    }
  }
  return {
    tooltip: {
      formatter: (params) => {
        const [j, i] = params.value
        const rValue = rMatrix[i]?.[j]
        const pValue = pMatrix[i]?.[j]
        const r2Value = r2Matrix[i]?.[j]
        if (rValue === null || rValue === undefined) {
          return `${metrics[i]} × ${metrics[j]}<br/>样本不足或零方差，无法计算`
        }
        return `${metrics[i]} × ${metrics[j]}<br/>r = ${fmtNum(rValue, 4)}<br/>p = ${fmtP(pValue)}<br/>r² = ${fmtNum(r2Value, 4)}`
      },
    },
    grid: { left: 110, right: 90, top: 30, bottom: 110 },
    xAxis: {
      type: 'category',
      data: metrics,
      splitArea: { show: true },
      axisLabel: { fontSize: 10, interval: 0, rotate: metrics.length > 6 ? 40 : 0 },
    },
    yAxis: {
      type: 'category',
      data: metrics,
      splitArea: { show: true },
      axisLabel: { fontSize: 10, interval: 0 },
    },
    visualMap: {
      min: -1,
      max: 1,
      calculable: true,
      orient: 'vertical',
      right: 10,
      top: 'middle',
      text: ['+1', '-1'],
      textStyle: { fontSize: 10 },
      inRange: { color: ['#2563eb', '#93c5fd', '#f8fafc', '#fca5a5', '#dc2626'] },
    },
    series: [
      {
        name: '相关系数 r',
        type: 'heatmap',
        data: heatData,
        label: { show: true },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: 'rgba(15, 23, 42, 0.35)' } },
      },
    ],
  }
})

function toggleMetric(name) {
  if (selectedMetrics.value.includes(name)) {
    selectedMetrics.value = selectedMetrics.value.filter((item) => item !== name)
  } else {
    selectedMetrics.value = [...selectedMetrics.value, name]
  }
}

function selectAllMetrics() {
  selectedMetrics.value = [...props.metricColumns]
}

function clearMetrics() {
  selectedMetrics.value = []
}

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据'
    return
  }
  if (selectedMetrics.value.length < 2) {
    errorMsg.value = '请至少选择 2 个指标参与相关性分析'
    return
  }
  loading.value = true
  const requestDatasetKey = props.datasetKey
  try {
    const res = await runCorrelationAnalysis({
      file_id: props.fileId,
      group_col: props.groupCol || null,
      selected_groups: props.groups,
      metrics: [...selectedMetrics.value],
      method: method.value,
    })
    if (requestDatasetKey !== props.datasetKey) return
    result.value = res
    emit('result', res)
  } catch (err) {
    if (requestDatasetKey !== props.datasetKey) return
    errorMsg.value = err.message || '相关性分析失败，请稍后重试'
  } finally {
    if (requestDatasetKey === props.datasetKey) loading.value = false
  }
}

watch(
  () => [props.fileId, props.groupCol, props.groups],
  () => {
    result.value = null
    errorMsg.value = ''
  },
  { deep: true }
)

watch(
  () => props.datasetKey,
  () => {
    selectedMetrics.value = []
    metricSearch.value = ''
    method.value = 'pearson'
    result.value = null
    errorMsg.value = ''
    loading.value = false
    emit('result', null)
  }
)

watch(() => props.metricColumns, (cols) => {
  selectedMetrics.value = selectedMetrics.value.filter((item) => cols.includes(item))
  if (!selectedMetrics.value.length) {
    const preset = suggestPanelPreset(
      'correlation',
      props.columnsInfo || cols.map((name) => ({ name, suggested_role: 'numeric' })),
    )
    selectedMetrics.value = firstEmptyValue(selectedMetrics.value, preset.metrics, true)
  }
})

defineExpose({})
</script>
