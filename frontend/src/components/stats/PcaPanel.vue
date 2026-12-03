<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">PCA 主成分降维与载荷分析 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">StandardScaler 标准化 · 方差解释率与累计贡献 · PC1/PC2 分组散点 · 载荷主导指标</p>
        </div>
        <button type="button" :disabled="loading || selectedMetrics.length < 2" class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer" @click="runAnalysis">
          <svg v-if="loading" class="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在计算主成分...' : '运行 PCA 分析' }}</span>
        </button>
      </div>

      <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">参与降维的指标（至少 2 个）</span>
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
        <p v-if="selectedMetrics.length < 2" class="text-[11px] text-rose-600">请至少选择 2 个指标才能执行 PCA 降维。</p>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{{ errorMsg }}</div>
    </section>

    <div v-if="result && result.error_detail" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
      <div class="font-bold">PCA 计算未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>
    <div v-if="result && result.warnings && result.warnings.length" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4">
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(w, i) in result.warnings" :key="i">{{ w }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">有效样本量</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ result.n_samples }}</div>
          <div class="mt-1 text-[11px] text-slate-400">剔除含空值行后的样本数</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">参与指标数</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ result.n_features }}</div>
          <div class="mt-1 text-[11px] text-slate-400">经 StandardScaler 标准化</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">PC1 方差解释率</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtPercent(pc1Ratio, 1) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">第一主成分承载的信息量</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">前 2 主成分累计解释率</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtPercent(pc2Cumulative, 1) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">二维散点可保留的整体信息</div>
        </div>
      </div>

      <section class="rounded-2xl border border-slate-200 bg-white shadow-sm px-5 py-3.5 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-slate-600">
        <span>数据源：<strong class="text-slate-900">{{ sourceText }}</strong></span>
        <span>分组列：<strong class="text-slate-900">{{ result.group_col || '全样本' }}</strong></span>
        <span>参与指标：<strong class="text-slate-900">{{ result.metrics.length }}</strong></span>
      </section>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsTable title="主成分方差解释率" :subtitle="`共提取 ${result.components_summary.length} 个主成分`" :columns="componentColumns" :rows="result.components_summary" csv-name="主成分方差解释率">
          <template #cell="{ row, col, value }">
            <span :class="col.key === 'component' ? 'font-semibold text-slate-900' : ''">{{ value }}</span>
          </template>
        </StatsTable>

        <StatsTable title="指标载荷矩阵（PC1 / PC2 / PC3）" subtitle="高亮单元格为各主成分的主导指标（|载荷| 最大）" :columns="loadingColumns" :rows="result.loadings" csv-name="PCA载荷矩阵">
          <template #cell="{ row, col, value }">
            <span :class="loadingCellClass(row, col)">{{ value }}</span>
          </template>
        </StatsTable>
      </div>

      <StatsChartCard title="PCA 降维散点图（PC1 × PC2）" :subtitle="scatterSubtitle" :option="scatterOption" png-name="PCA降维散点图" :active="props.isActive" :height="480" />
    </template>

    <div v-else-if="!result" class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400">
      选择至少 2 个指标后点击「运行 PCA 分析」，即可获得主成分方差解释率、载荷矩阵与分组得分散点。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runPcaAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtNum, fmtPercent } from './shared/statsFormat.js'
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

const components = computed(() => result.value?.components_summary || [])

const pc1Ratio = computed(() => components.value[0]?.explained_variance_ratio ?? null)

const pc2Ratio = computed(() => components.value[1]?.explained_variance_ratio ?? null)

const pc2Cumulative = computed(() => {
  if (components.value[1]) return components.value[1].cumulative_ratio
  return components.value[0]?.cumulative_ratio ?? null
})

const componentColumns = [
  { key: 'component', label: '主成分', align: 'left' },
  { key: 'eigenvalue', label: '特征值', format: (row) => fmtNum(row.eigenvalue, 4) },
  { key: 'explained_variance_ratio', label: '方差解释率', format: (row) => fmtPercent(row.explained_variance_ratio, 2) },
  { key: 'cumulative_ratio', label: '累计解释率', format: (row) => fmtPercent(row.cumulative_ratio, 2) },
]

const loadingColumns = computed(() => {
  const keys = ['pc1', 'pc2', 'pc3']
  const labels = { pc1: 'PC1', pc2: 'PC2', pc3: 'PC3' }
  return [
    { key: 'variable', label: '指标', align: 'left' },
    ...keys.map((key) => ({
      key,
      label: labels[key],
      format: (row) => (row[key] === null || row[key] === undefined ? '—' : fmtNum(row[key], 4)),
    })),
  ]
})

const dominantMap = computed(() => {
  const loadings = result.value?.loadings || []
  const target = {}
  for (const key of ['pc1', 'pc2', 'pc3']) {
    let bestVariable = ''
    let bestAbs = -1
    for (const item of loadings) {
      const value = item[key]
      if (value === null || value === undefined) continue
      const abs = Math.abs(Number(value))
      if (abs > bestAbs) {
        bestAbs = abs
        bestVariable = item.variable
      }
    }
    target[key] = bestVariable
  }
  return target
})

function loadingCellClass(row, col) {
  if (col.key === 'variable') return 'font-semibold text-slate-900'
  if (dominantMap.value[col.key] && dominantMap.value[col.key] === row.variable) {
    return 'bg-amber-50 text-amber-900 font-bold'
  }
  return ''
}

const scatterSubtitle = computed(() => {
  const x = `PC1 (${fmtPercent(pc1Ratio.value, 1)})`
  const y = `PC2 (${fmtPercent(pc2Ratio.value, 1)})`
  return `横轴 ${x}，纵轴 ${y}；按分组着色（${(result.value?.scores || []).length} 个分组）`
})

const SCATTER_COLORS = ['#4f46e5', '#0ea5e9', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899', '#84cc16', '#6366f1']

const scatterOption = computed(() => {
  const data = result.value
  if (!data || !data.scores?.length) return null
  const series = data.scores.map((item, index) => ({
    name: item.group,
    type: 'scatter',
    symbolSize: 8,
    itemStyle: { color: SCATTER_COLORS[index % SCATTER_COLORS.length], opacity: 0.8 },
    data: (item.points || []).map((p) => [Number(p[0]), Number(p[1])]),
  }))
  return {
    tooltip: {
      trigger: 'item',
      formatter: (params) => `${params.seriesName}<br/>PC1 = ${fmtNum(params.value[0], 4)}<br/>PC2 = ${fmtNum(params.value[1], 4)}`,
    },
    legend: { type: 'scroll', top: 0, textStyle: { fontSize: 11 } },
    grid: { left: 70, right: 30, top: 44, bottom: 70 },
    xAxis: {
      type: 'value',
      name: `PC1 (${fmtPercent(pc1Ratio.value, 1)})`,
      nameLocation: 'middle',
      nameGap: 32,
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLabel: { fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      name: `PC2 (${fmtPercent(pc2Ratio.value, 1)})`,
      nameLocation: 'middle',
      nameGap: 48,
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLabel: { fontSize: 10 },
    },
    series,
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
    errorMsg.value = '请至少选择 2 个指标参与 PCA 分析'
    return
  }
  loading.value = true
  const requestDatasetKey = props.datasetKey
  try {
    const res = await runPcaAnalysis({
      file_id: props.fileId,
      group_col: props.groupCol || null,
      selected_groups: props.groups,
      metrics: [...selectedMetrics.value],
    })
    if (requestDatasetKey !== props.datasetKey) return
    result.value = res
    emit('result', res)
  } catch (err) {
    if (requestDatasetKey !== props.datasetKey) return
    errorMsg.value = err.message || 'PCA 分析失败，请稍后重试'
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
      'pca',
      props.columnsInfo || cols.map((name) => ({ name, suggested_role: 'numeric' })),
    )
    selectedMetrics.value = firstEmptyValue(selectedMetrics.value, preset.metrics, true)
  }
})

defineExpose({})
</script>
