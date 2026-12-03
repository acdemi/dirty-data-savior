<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">分布探索与正态诊断 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            直方图 + 正态拟合 · Q-Q 图 · 偏度/峰度 · P5–P95 分位数 · Shapiro-Wilk
          </p>
        </div>
        <button
          type="button"
          :disabled="loading || !selectedMetrics.length"
          class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-cyan-700 hover:to-blue-700 transition disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          @click="runAnalysis"
        >
          <svg
            v-if="loading"
            class="animate-spin h-4 w-4 text-white"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在诊断分布...' : '运行分布诊断' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-9 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">
              数值指标（1–10 个）
            </span>
            <span class="text-[11px] text-slate-500">已选 {{ selectedMetrics.length }} / {{ numericColumns.length }}</span>
          </div>
          <div v-if="numericColumns.length" class="mt-3 max-h-40 overflow-y-auto grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-2 pr-1">
            <label
              v-for="column in numericColumns"
              :key="column"
              class="flex items-center space-x-2 px-2.5 py-1.5 rounded-lg border text-xs cursor-pointer transition select-none"
              :class="selectedMetrics.includes(column)
                ? 'bg-cyan-50 border-cyan-300 text-cyan-900 font-semibold'
                : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'"
            >
              <input
                type="checkbox"
                :checked="selectedMetrics.includes(column)"
                class="w-3.5 h-3.5 accent-cyan-600 rounded cursor-pointer shrink-0"
                @change="toggleMetric(column)"
              />
              <span class="truncate" :title="column">{{ column }}</span>
            </label>
          </div>
          <p v-else class="mt-3 text-xs text-amber-700">当前数据未识别到数值列。</p>
          <p v-if="selectionError" class="mt-2 text-xs text-rose-600">{{ selectionError }}</p>
        </div>

        <div class="lg:col-span-3 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">
            直方图分箱数
          </label>
          <input
            v-model.number="bins"
            type="number"
            min="5"
            max="60"
            step="1"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-cyan-500"
          />
          <p class="mt-1.5 text-xs text-slate-500">允许 5–60，默认 20。</p>
          <p v-if="groupCol" class="mt-3 text-[11px] leading-relaxed text-slate-500">
            数据子集：{{ groupCol }}<template v-if="groups.length">，已选 {{ groups.length }} 组</template>
          </p>
        </div>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
        {{ errorMsg }}
      </div>
    </section>

    <div
      v-if="result && result.error_detail"
      class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700"
    >
      <div class="font-bold">分布诊断未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>

    <div
      v-if="result && result.warnings && result.warnings.length"
      class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4"
    >
      <div class="text-xs font-bold text-amber-800">数据提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(warning, index) in result.warnings" :key="index">{{ warning }}</li>
      </ul>
    </div>

    <template v-if="result && result.results && result.results.length">
      <section class="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div
          v-for="item in result.results"
          :key="item.metric"
          class="rounded-xl border p-4"
          :class="item.error_detail
            ? 'border-rose-200 bg-rose-50'
            : item.normality.is_normal
              ? 'border-emerald-200 bg-emerald-50'
              : 'border-slate-200 bg-white'"
        >
          <div class="text-xs font-bold text-slate-800 truncate" :title="item.metric">{{ item.metric }}</div>
          <div class="mt-2 text-lg font-bold text-slate-900">
            {{ item.error_detail ? '不可诊断' : (item.normality.is_normal ? '近似正态' : '偏离正态') }}
          </div>
          <div class="mt-1 text-[11px] text-slate-500">
            n = {{ item.n }} · W = {{ fmtNum(item.normality.statistic, 3) }} · p = {{ fmtP(item.normality.p_value) }}
          </div>
        </div>
      </section>

      <StatsTable
        title="分位数与正态性总表"
        subtitle="偏度为偏态系数；峰度为超额峰度；Shapiro-Wilk p ≥ 0.05 视为未拒绝正态性。"
        :badge="`${successfulResults.length} 个有效指标`"
        :columns="summaryColumns"
        :rows="summaryRows"
        csv-name="分布与正态诊断总表"
      >
        <template #cell="{ row, col, value }">
          <span :class="col.key === 'normal_p' ? pValueClass(row.normal_p) : ''">{{ value }}</span>
        </template>
      </StatsTable>

      <section v-if="successfulResults.length" class="rounded-2xl border border-slate-200 bg-white shadow-sm px-5 py-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div class="text-sm font-bold text-slate-900">图表指标</div>
            <div class="mt-0.5 text-xs text-slate-500">切换指标查看直方图、正态拟合曲线与 Q-Q 图。</div>
          </div>
          <select
            v-model="chartMetric"
            class="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-cyan-500"
          >
            <option v-for="item in successfulResults" :key="item.metric" :value="item.metric">
              {{ item.metric }}
            </option>
          </select>
        </div>
      </section>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsChartCard
          title="直方图 + 正态拟合曲线"
          :subtitle="selectedResult ? `${selectedResult.metric} · ${selectedResult.n} 个有效值 · ${bins} 箱` : ''"
          :option="histogramOption"
          png-name="分布直方图与正态拟合"
          :active="props.active"
          :height="400"
        />
        <StatsChartCard
          title="Q-Q 图（理论分位数 vs 样本分位数）"
          :subtitle="selectedResult?.qq?.sampled ? selectedResult.qq.note : '点越贴近参考线，越接近正态分布'"
          :option="qqOption"
          png-name="Q-Q正态诊断图"
          :active="props.active"
          :height="400"
        />
      </div>
    </template>

    <div
      v-else-if="!result"
      class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400"
    >
      选择 1–10 个数值指标后运行，即可查看分布形态、分位数、Shapiro-Wilk 与 Q-Q 图。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runDistributionAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtInt, fmtNum, fmtP, pValueClass } from './shared/statsFormat.js'
import { firstEmptyValue, suggestPanelPreset } from './shared/autoPreset.js'

const props = defineProps({
  fileId: { type: String, required: true },
  datasetKey: { type: String, default: '' },
  columnsInfo: { type: Array, default: () => [] },
  groupCol: { type: String, default: '' },
  groups: { type: Array, default: () => [] },
  active: { type: Boolean, default: false },
})

const emit = defineEmits(['result'])

const selectedMetrics = ref([])
const bins = ref(20)
const chartMetric = ref('')
const loading = ref(false)
const errorMsg = ref('')
const selectionError = ref('')
const result = ref(null)

const numericColumns = computed(() =>
  (props.columnsInfo || [])
    .filter((column) => column?.suggested_role === 'numeric')
    .map((column) => column.name)
    .filter(Boolean),
)

const successfulResults = computed(() =>
  (result.value?.results || []).filter((item) => !item.error_detail),
)

const selectedResult = computed(() =>
  successfulResults.value.find((item) => item.metric === chartMetric.value)
  || successfulResults.value[0]
  || null,
)

const summaryColumns = [
  { key: 'metric', label: '指标', align: 'left' },
  { key: 'n', label: 'n', align: 'right', format: (row) => fmtInt(row.n) },
  { key: 'missing', label: '缺失', align: 'right', format: (row) => fmtInt(row.missing) },
  { key: 'mean', label: 'Mean', align: 'right', format: (row) => fmtNum(row.mean, 4) },
  { key: 'sd', label: 'SD', align: 'right', format: (row) => fmtNum(row.sd, 4) },
  { key: 'skewness', label: '偏度', align: 'right', format: (row) => fmtNum(row.skewness, 3) },
  { key: 'kurtosis', label: '峰度', align: 'right', format: (row) => fmtNum(row.kurtosis, 3) },
  { key: 'min', label: 'Min', align: 'right', format: (row) => fmtNum(row.min, 4) },
  { key: 'p5', label: 'P5', align: 'right', format: (row) => fmtNum(row.p5, 4) },
  { key: 'p25', label: 'P25', align: 'right', format: (row) => fmtNum(row.p25, 4) },
  { key: 'p50', label: 'P50', align: 'right', format: (row) => fmtNum(row.p50, 4) },
  { key: 'p75', label: 'P75', align: 'right', format: (row) => fmtNum(row.p75, 4) },
  { key: 'p95', label: 'P95', align: 'right', format: (row) => fmtNum(row.p95, 4) },
  { key: 'max', label: 'Max', align: 'right', format: (row) => fmtNum(row.max, 4) },
  { key: 'iqr', label: 'IQR', align: 'right', format: (row) => fmtNum(row.iqr, 4) },
  { key: 'normal_w', label: 'Shapiro W', align: 'right', format: (row) => fmtNum(row.normal_w, 4) },
  { key: 'normal_p', label: 'Shapiro p', align: 'right', format: (row) => fmtP(row.normal_p) },
  { key: 'normal_text', label: '正态判断', align: 'center' },
]

const summaryRows = computed(() =>
  (result.value?.results || []).map((item) => ({
    ...item,
    normal_w: item.normality?.statistic,
    normal_p: item.normality?.p_value,
    normal_text: item.error_detail
      ? '无法诊断'
      : item.normality?.is_normal
        ? '未拒绝正态'
        : '偏离正态',
  })),
)

function toggleMetric(column) {
  selectionError.value = ''
  if (selectedMetrics.value.includes(column)) {
    selectedMetrics.value = selectedMetrics.value.filter((item) => item !== column)
    return
  }
  if (selectedMetrics.value.length >= 10) {
    selectionError.value = '最多同时选择 10 个数值指标。'
    return
  }
  selectedMetrics.value = [...selectedMetrics.value, column]
}

function resetPanel() {
  result.value = null
  chartMetric.value = ''
  errorMsg.value = ''
  selectionError.value = ''
  selectedMetrics.value = []
  emit('result', null)
}

async function runAnalysis() {
  const safeBins = Math.min(60, Math.max(5, Math.round(Number(bins.value) || 20)))
  bins.value = safeBins
  if (!selectedMetrics.value.length) {
    selectionError.value = '请至少选择一个数值指标。'
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    const data = await runDistributionAnalysis({
      file_id: props.fileId,
      metrics: selectedMetrics.value,
      bins: safeBins,
      group_col: props.groupCol || null,
      selected_groups: props.groupCol ? props.groups : [],
    })
    result.value = data
    chartMetric.value =
      data.results?.find((item) => !item.error_detail)?.metric || ''
    emit('result', data)
  } catch (error) {
    result.value = null
    emit('result', null)
    errorMsg.value =
      error?.message
      || '分布诊断请求失败。'
  } finally {
    loading.value = false
  }
}

const histogramOption = computed(() => {
  const item = selectedResult.value
  if (!item || !item.histogram?.counts?.length) return null
  const counts = item.histogram.counts
  const edges = item.histogram.bin_edges
  const midpoints = counts.map((_, index) =>
    Number(((edges[index] + edges[index + 1]) / 2).toFixed(6)),
  )
  const curve = item.normal_curve || []
  return {
    animation: false,
    tooltip: { trigger: 'axis' },
    legend: { top: 6, data: ['频数', '正态 PDF'] },
    grid: { left: 62, right: 72, top: 58, bottom: 64, containLabel: true },
    xAxis: {
      type: 'category',
      data: midpoints,
      name: '取值',
      nameLocation: 'middle',
      nameGap: 36,
      axisLabel: { formatter: (value) => Number(value).toFixed(2) },
    },
    yAxis: [
      { type: 'value', name: '频数', nameLocation: 'middle', nameGap: 46, minInterval: 1 },
      { type: 'value', name: '概率密度', nameLocation: 'middle', nameGap: 52, splitLine: { show: false } },
    ],
    series: [
      {
        name: '频数',
        type: 'bar',
        data: counts,
        itemStyle: { color: '#06b6d4', opacity: 0.72 },
        barCategoryGap: '8%',
      },
      {
        name: '正态 PDF',
        type: 'line',
        yAxisIndex: 1,
        data: curve.map((point) => point[1]),
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#e11d48', width: 2 },
      },
    ],
  }
})

const qqOption = computed(() => {
  const item = selectedResult.value
  if (!item || !item.qq?.points?.length) return null
  return {
    animation: false,
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        const point = params.value || []
        return `${params.seriesName}<br/>理论分位数：${fmtNum(point[0], 4)}<br/>样本分位数：${fmtNum(point[1], 4)}`
      },
    },
    legend: { top: 6, left: 'center', data: ['样本 Q-Q 点', '正态参考线'] },
    grid: { left: 72, right: 36, top: 58, bottom: 64, containLabel: true },
    xAxis: {
      type: 'value',
      name: '理论分位数',
      nameLocation: 'middle',
      nameGap: 38,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: '样本分位数',
      nameLocation: 'middle',
      nameGap: 52,
      nameTextStyle: { color: '#64748b', fontSize: 11 },
    },
    series: [
      {
        name: '样本 Q-Q 点',
        type: 'scatter',
        symbolSize: 5,
        data: item.qq.points,
        itemStyle: { color: '#2563eb', opacity: 0.64 },
      },
      {
        name: '正态参考线',
        type: 'line',
        data: item.qq.fit_line,
        symbol: 'none',
        lineStyle: { color: '#e11d48', width: 2 },
      },
    ],
  }
})

watch(chartMetric, (next) => {
  if (!next && successfulResults.value.length) {
    chartMetric.value = successfulResults.value[0].metric
  }
})

watch(
  () => [props.datasetKey, props.groupCol, (props.groups || []).join('\u0000')],
  resetPanel,
)

watch(
  () => [props.datasetKey, props.columnsInfo],
  () => {
    const preset = suggestPanelPreset('distribution', props.columnsInfo, props.groupCol, props.groups)
    selectedMetrics.value = firstEmptyValue(selectedMetrics.value, preset.metrics, true)
    if (!chartMetric.value && selectedMetrics.value.length) chartMetric.value = selectedMetrics.value[0]
  },
  { immediate: true },
)
</script>
