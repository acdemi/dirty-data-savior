<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">双因素方差分析 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            两个分类因子 + 数值指标 · Type II / III 平方和 · 主效应、交互作用、边际均值与交互折线
          </p>
        </div>
        <button
          type="button"
          :disabled="loading || !canRun"
          class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer"
          @click="runAnalysis"
        >
          <span>{{ loading ? '正在估计模型...' : '运行双因素 ANOVA' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">因子 A</span>
          <select
            v-model="factorA"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 选择分类因子 --</option>
            <option v-for="column in categoricalColumns" :key="column" :value="column">{{ column }}</option>
          </select>
        </label>

        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">因子 B</span>
          <select
            v-model="factorB"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 选择另一个分类因子 --</option>
            <option
              v-for="column in categoricalColumns.filter((item) => item !== factorA)"
              :key="column"
              :value="column"
            >
              {{ column }}
            </option>
          </select>
        </label>

        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">数值指标</span>
          <select
            v-model="metric"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 选择数值指标 --</option>
            <option v-for="column in numericColumns" :key="column" :value="column">{{ column }}</option>
          </select>
        </label>

        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">平方和类型</span>
          <select
            v-model.number="ssType"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option :value="2">Type II（默认，适合非平衡设计）</option>
            <option :value="3">Type III</option>
          </select>
        </label>
      </div>

      <p v-if="!canRun" class="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-xl px-4 py-3">
        至少需要两个不同分类因子和一个数值指标。若上方启用了全局数据子集，将只分析所选分组。
      </p>
      <p v-if="errorMsg" class="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-4 py-3">
        {{ errorMsg }}
      </p>
    </section>

    <div
      v-if="result?.error_detail"
      class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700"
    >
      <div class="font-bold">双因素 ANOVA 未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>

    <div
      v-if="result?.warnings?.length"
      class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4"
    >
      <div class="text-xs font-bold text-amber-800">分析提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(warning, index) in result.warnings" :key="index">{{ warning }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <section class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div
          v-for="card in effectCards"
          :key="card.term"
          class="rounded-2xl border border-slate-200 bg-white shadow-sm p-4"
        >
          <div class="text-xs font-semibold text-slate-500">{{ card.label }}</div>
          <div class="mt-1 text-xl font-bold" :class="pValueClass(card.pValue)">
            F = {{ fmtNum(card.fValue, 3) }}
          </div>
          <div class="mt-1 text-xs text-slate-500">
            p = {{ fmtP(card.pValue) }} · ηp² = {{ fmtNum(card.etaSquared, 4) }}
          </div>
          <div class="mt-1 text-[11px]" :class="sigClass(card.sigLabel)">
            {{ sigText(card.sigLabel) || '无显著性标记' }}
          </div>
        </div>
      </section>

      <StatsTable
        title="ANOVA 主效应与交互作用"
        :subtitle="`Type ${result.ss_type} 平方和 · ${result.rows} 个有效观测`"
        :badge="`${result.anova.length} 项`"
        :columns="anovaColumns"
        :rows="result.anova"
        csv-name="双因素ANOVA表"
      />

      <StatsTable
        title="因子单元描述统计与边际均值"
        subtitle="每个因子组合的样本量、均值与标准差；n=1 时 SD/SE 显示为 —"
        :badge="`${result.cell_stats.length} 个单元`"
        :columns="cellColumns"
        :rows="result.cell_stats"
        csv-name="双因素单元均值"
      />

      <StatsChartCard
        title="交互作用折线图"
        subtitle="横轴为因子 A，每条折线代表一个因子 B 水平；悬停可查看 Mean ± SD"
        :option="interactionOption"
        png-name="双因素交互作用图"
        :active="active"
        :height="410"
      />
    </template>

    <div
      v-else-if="!result"
      class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400"
    >
      选择两个分类因子和一个数值指标后运行分析。模型会同时给出主效应、交互作用与单元均值。
    </div>
  </div>
</template>

<script setup>
import axios from 'axios'
import { computed, ref, watch } from 'vue'
import StatsChartCard from './StatsChartCard.vue'
import StatsTable from './StatsTable.vue'
import {
  fmtInt,
  fmtNum,
  fmtP,
  pValueClass,
  sigClass,
  sigText,
} from './shared/statsFormat.js'

const props = defineProps({
  fileId: { type: String, required: true },
  datasetKey: { type: String, default: '' },
  columnsInfo: { type: Array, default: () => [] },
  groupCol: { type: String, default: '' },
  groups: { type: Array, default: () => [] },
  active: { type: Boolean, default: false },
})

const emit = defineEmits(['result'])

const loading = ref(false)
const errorMsg = ref('')
const result = ref(null)
const factorA = ref('')
const factorB = ref('')
const metric = ref('')
const ssType = ref(2)

const numericColumns = computed(() =>
  (props.columnsInfo || [])
    .filter((column) => column.suggested_role === 'numeric')
    .map((column) => column.name)
    .filter(Boolean),
)

const categoricalColumns = computed(() => {
  const seen = new Set()
  const columns = []
  for (const column of props.columnsInfo || []) {
    if (column.suggested_role !== 'categorical' || !column.name) continue
    if (seen.has(column.name)) continue
    seen.add(column.name)
    columns.push(column.name)
  }
  if (props.groupCol && !seen.has(props.groupCol)) columns.unshift(props.groupCol)
  return columns
})

const canRun = computed(
  () =>
    Boolean(props.fileId) &&
    Boolean(factorA.value) &&
    Boolean(factorB.value) &&
    Boolean(metric.value) &&
    factorA.value !== factorB.value,
)

const effectCards = computed(() => {
  const terms = new Map((result.value?.anova || []).map((item) => [item.term, item]))
  return ['factor_a', 'factor_b', 'interaction'].map((term) => {
    const item = terms.get(term) || {}
    return {
      term,
      label:
        term === 'factor_a'
          ? `因子 A：${result.value.factor_a}`
          : term === 'factor_b'
            ? `因子 B：${result.value.factor_b}`
            : '交互作用 A × B',
      fValue: item.f_stat,
      pValue: item.p_value,
      etaSquared: item.partial_eta_sq,
      sigLabel: item.sig_label,
    }
  })
})

const anovaColumns = [
  { key: 'label', label: '效应项', align: 'left' },
  { key: 'sum_sq', label: 'SS', format: (row) => fmtNum(row.sum_sq, 4) },
  { key: 'df', label: 'df', format: (row) => fmtInt(row.df) },
  { key: 'mean_sq', label: 'MS', format: (row) => fmtNum(row.mean_sq, 4) },
  { key: 'f_stat', label: 'F', format: (row) => fmtNum(row.f_stat, 4) },
  { key: 'p_value', label: 'p', format: (row) => fmtP(row.p_value) },
  { key: 'partial_eta_sq', label: 'ηp²', format: (row) => fmtNum(row.partial_eta_sq, 4) },
  { key: 'sig_label', label: '显著性', format: (row) => sigText(row.sig_label) },
]

const cellColumns = [
  { key: 'factor_a', label: '因子 A 水平', align: 'left' },
  { key: 'factor_b', label: '因子 B 水平', align: 'left' },
  { key: 'n', label: 'n', format: (row) => fmtInt(row.n) },
  { key: 'mean', label: 'Mean', format: (row) => fmtNum(row.mean, 4) },
  { key: 'sd', label: 'SD', format: (row) => fmtNum(row.sd, 4) },
  { key: 'se', label: 'SE', format: (row) => fmtNum(row.se, 4) },
]

const interactionOption = computed(() => {
  if (!result.value?.interaction_chart) return null
  const labels = result.value.interaction_chart.factor_a_levels || []
  return {
    animation: false,
    color: ['#2563eb', '#f97316', '#10b981', '#8b5cf6', '#ef4444'],
    tooltip: {
      trigger: 'axis',
      formatter(params) {
        const rows = params.map((item) => {
          const point = item.data
          return `${escapeHtml(item.seriesName)}: ${fmtNum(point.mean, 3)} ± ${fmtNum(point.sd, 3)} (n=${point.n})`
        })
        return `${escapeHtml(params[0]?.axisValue || '')}<br>${rows.join('<br>')}`
      },
    },
    legend: { top: 0, type: 'scroll' },
    grid: { left: 56, right: 30, top: 52, bottom: 62 },
    xAxis: {
      type: 'category',
      data: labels,
      name: result.value.factor_a,
      nameLocation: 'middle',
      nameGap: 36,
      axisLabel: { interval: 0, rotate: labels.length > 6 ? 25 : 0 },
    },
    yAxis: {
      type: 'value',
      name: result.value.metric,
      scale: true,
    },
    series: (result.value.interaction_chart.series || []).map((series) => ({
      name: series.factor_b,
      type: 'line',
      smooth: false,
      symbolSize: 8,
      connectNulls: false,
      data: series.points.map((point) => ({ ...point, value: point.mean })),
      label: { show: true, formatter: (params) => fmtNum(params.data.mean, 2) },
    })),
  }
})

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

function reset() {
  result.value = null
  errorMsg.value = ''
  factorA.value = ''
  factorB.value = ''
  metric.value = ''
  emit('result', null)
}

async function runAnalysis() {
  if (!canRun.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    const response = await axios.post('/api/stats/twoway', {
      file_id: props.fileId,
      factor_a: factorA.value,
      factor_b: factorB.value,
      metric: metric.value,
      ss_type: ssType.value,
      group_col: props.groupCol || null,
      selected_groups: props.groups || [],
    })
    result.value = response.data
    emit('result', response.data)
  } catch (error) {
    result.value = null
    emit('result', null)
    errorMsg.value =
      error?.response?.data?.detail ||
      error?.message ||
      '双因素 ANOVA 请求失败，请确认后端服务已启动'
  } finally {
    loading.value = false
  }
}

watch(
  () => props.datasetKey,
  () => reset(),
)

watch(
  () => props.fileId,
  () => reset(),
)

watch(numericColumns, (columns) => {
  if (!columns.includes(metric.value)) metric.value = columns[0] || ''
})

watch(categoricalColumns, (columns) => {
  if (!columns.includes(factorA.value)) factorA.value = columns[0] || ''
  if (!columns.includes(factorB.value) || factorB.value === factorA.value) {
    factorB.value = columns.find((column) => column !== factorA.value) || ''
  }
})
</script>
