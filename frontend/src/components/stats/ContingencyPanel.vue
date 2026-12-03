<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">分类变量列联表检验</h4>
          <p class="mt-1 text-xs text-slate-500">
            Pearson χ² · Yates 校正 · 2×2 小样本自动 Fisher · Cramér's V · 标准化残差
          </p>
        </div>
        <button
          type="button"
          :disabled="loading || !fileId || !rowCol || !colCol"
          class="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          @click="runAnalysis"
        >
          <span v-if="loading" class="inline-block h-4 w-4 rounded-full border-2 border-white/40 border-t-white animate-spin"></span>
          <span>{{ loading ? '正在检验...' : '运行列联表检验' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">行分类变量</span>
          <select
            v-model="rowCol"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 请选择行分类变量 --</option>
            <option v-for="column in categoryColumns" :key="column" :value="column">{{ column }}</option>
          </select>
        </label>
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">列分类变量</span>
          <select
            v-model="colCol"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 请选择列分类变量 --</option>
            <option v-for="column in categoryColumns" :key="column" :value="column">{{ column }}</option>
          </select>
        </label>
      </div>

      <p v-if="groupCol" class="text-[11px] text-slate-500">
        当前全局子集：{{ groupCol }} · {{ groups.length ? `已选 ${groups.length} 组` : '全部分组' }}
      </p>
      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
        {{ errorMsg }}
      </div>
    </section>

    <div
      v-if="result?.error_detail"
      class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700"
    >
      <div class="font-bold">列联表检验未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>

    <div
      v-if="result?.warnings?.length"
      class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4"
    >
      <div class="text-xs font-bold text-amber-800">检验提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <section class="rounded-2xl border border-slate-200 bg-white shadow-sm p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h4 class="text-sm font-bold text-slate-900">独立性检验结论</h4>
            <p class="mt-1 text-xs text-slate-500">
              自动推荐：{{ result.primary_test?.method || '—' }} · n = {{ result.n_obs }}
            </p>
          </div>
          <span
            class="px-3 py-1 rounded-full text-xs font-bold border"
            :class="result.primary_test?.is_significant
              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
              : 'bg-slate-50 text-slate-600 border-slate-200'"
          >
            {{ result.primary_test?.is_significant ? '关联显著' : '关联不显著' }}
          </span>
        </div>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs text-slate-500">检验统计量</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(result.primary_test?.statistic, 4) }}</div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs text-slate-500">P 值</div>
            <div class="mt-1 text-xl font-bold" :class="pValueClass(result.primary_test?.p_value)">
              {{ fmtP(result.primary_test?.p_value) }}
            </div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs text-slate-500">Cramér's V</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(result.cramers_v, 4) }}</div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs text-slate-500">最小期望频数</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(result.min_expected, 3) }}</div>
          </div>
        </div>
      </section>

      <StatsTable
        title="检验方法对照"
        subtitle="保留全部常见方法，主检验按 2×2 期望频数规则自动选择"
        :columns="testColumns"
        :rows="testRows"
        csv-name="列联表检验方法对照"
      />

      <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div class="px-5 py-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h4 class="text-sm font-bold text-slate-900">{{ matrixTitle }}</h4>
            <p class="mt-1 text-xs text-slate-500">行：{{ result.row_col }} · 列：{{ result.col_col }}</p>
          </div>
          <div class="inline-flex flex-wrap rounded-lg border border-slate-300 bg-white p-0.5">
            <button
              v-for="mode in matrixModes"
              :key="mode.value"
              type="button"
              class="px-2.5 py-1.5 rounded-md text-[11px] font-semibold transition cursor-pointer"
              :class="matrixMode === mode.value ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:bg-slate-100'"
              @click="matrixMode = mode.value"
            >
              {{ mode.label }}
            </button>
          </div>
        </div>
        <div class="overflow-x-auto px-5 pb-5">
          <table class="stats-three-line">
            <thead>
              <tr>
                <th class="text-left">{{ result.row_col }} \ {{ result.col_col }}</th>
                <th v-for="level in result.col_levels" :key="level" class="text-right">{{ level }}</th>
                <th class="text-right">行合计</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, rowIndex) in matrixRows" :key="result.row_levels[rowIndex]">
                <td class="text-left font-semibold text-slate-900">{{ result.row_levels[rowIndex] }}</td>
                <td
                  v-for="(value, colIndex) in row"
                  :key="`${rowIndex}-${colIndex}`"
                  class="text-right"
                  :class="matrixCellClass(value)"
                >
                  {{ formatMatrixValue(value) }}
                </td>
                <td class="text-right font-semibold">{{ rowTotal(rowIndex) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <StatsChartCard
        title="100% 堆叠百分比柱状图"
        :subtitle="`按 ${result.row_col} 分组，展示各 ${result.col_col} 分类占比`"
        :option="stackedOption"
        png-name="列联表堆叠百分比柱状图"
        :active="active"
        :height="400"
      />
    </template>

    <div
      v-else-if="!result"
      class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400"
    >
      选择两个分类变量后运行检验，即可获得关联结论、频数矩阵和堆叠百分比图。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runContingencyAnalysis } from '../../api/client.js'
import StatsChartCard from './StatsChartCard.vue'
import StatsTable from './StatsTable.vue'
import { fmtInt, fmtNum, fmtP, pValueClass, sigText } from './shared/statsFormat.js'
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

const loading = ref(false)
const errorMsg = ref('')
const rowCol = ref('')
const colCol = ref('')
const matrixMode = ref('observed')
const result = ref(null)

const matrixModes = [
  { value: 'observed', label: '观测频数' },
  { value: 'expected', label: '期望频数' },
  { value: 'residual', label: '标准化残差' },
  { value: 'row_pct', label: '行百分比' },
  { value: 'col_pct', label: '列百分比' },
]

const categoryColumns = computed(() => {
  const columns = (props.columnsInfo || [])
    .filter((column) => !['numeric', 'datetime'].includes(column.suggested_role))
    .map((column) => column.name)
  return [...new Set(columns)]
})

const matrixTitle = computed(() => {
  return matrixModes.find((mode) => mode.value === matrixMode.value)?.label || '列联表'
})

const matrixRows = computed(() => {
  if (!result.value) return []
  const sources = {
    observed: result.value.observed,
    expected: result.value.expected,
    residual: result.value.standardized_residuals,
    row_pct: result.value.row_percentages,
    col_pct: result.value.col_percentages,
  }
  return sources[matrixMode.value] || []
})

const testRows = computed(() => {
  if (!result.value) return []
  return ['pearson', 'yates', 'fisher']
    .map((key) => result.value[key])
    .filter(Boolean)
    .map((item) => ({
      ...item,
      is_primary: result.value.primary_test?.method === item.method,
    }))
})

const testColumns = [
  {
    key: 'method',
    label: '方法',
    align: 'left',
    format: (row) => `${row.method}${row.is_primary ? '（主检验）' : ''}`,
  },
  { key: 'statistic', label: '统计量 / OR', format: (row) => fmtNum(row.statistic, 6) },
  { key: 'p_value', label: 'P 值', format: (row) => fmtP(row.p_value) },
  { key: 'dof', label: 'df', format: (row) => (row.dof === null || row.dof === undefined ? '—' : fmtInt(row.dof)) },
  { key: 'sig_label', label: '显著性', align: 'center', format: (row) => sigText(row.sig_label) || '—' },
]

const stackedOption = computed(() => {
  const data = result.value
  if (!data?.stacked_percent?.length) return null
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      valueFormatter: (value) => `${Number(value).toFixed(1)}%`,
    },
    legend: {
      type: 'scroll',
      top: 0,
      textStyle: { fontSize: 10, color: '#475569' },
    },
    grid: { left: 56, right: 24, top: 48, bottom: 72 },
    xAxis: {
      type: 'category',
      data: data.stacked_percent.map((item) => item.category),
      axisLabel: { fontSize: 10, interval: 0, rotate: data.row_levels.length > 7 ? 35 : 0 },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      axisLabel: { formatter: '{value}%' },
    },
    series: data.col_levels.map((column) => ({
      name: column,
      type: 'bar',
      stack: 'percentage',
      barMaxWidth: 48,
      emphasis: { focus: 'series' },
      data: data.stacked_percent.map((item) => Number((item.values[column] || 0) * 100).toFixed(3)),
    })),
  }
})

function rowTotal(rowIndex) {
  if (matrixMode.value === 'row_pct') return '100%'
  const source = result.value?.observed?.[rowIndex] || []
  return source.reduce((sum, value) => sum + Number(value || 0), 0)
}

function formatMatrixValue(value) {
  if (value === null || value === undefined) return '—'
  if (matrixMode.value === 'observed') return fmtInt(value)
  if (matrixMode.value === 'row_pct' || matrixMode.value === 'col_pct') {
    return `${(Number(value) * 100).toFixed(1)}%`
  }
  return fmtNum(value, 3)
}

function matrixCellClass(value) {
  if (matrixMode.value !== 'residual' || !Number.isFinite(Number(value))) return ''
  if (Number(value) >= 2) return 'text-rose-600 font-bold'
  if (Number(value) <= -2) return 'text-blue-600 font-bold'
  return 'text-slate-600'
}

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据。'
    return
  }
  if (!rowCol.value || !colCol.value) {
    errorMsg.value = '请选择行分类变量和列分类变量。'
    return
  }
  if (rowCol.value === colCol.value) {
    errorMsg.value = '行分类变量与列分类变量不能相同。'
    return
  }

  loading.value = true
  const requestedDatasetKey = props.datasetKey
  try {
    const response = await runContingencyAnalysis({
      file_id: props.fileId,
      row_col: rowCol.value,
      col_col: colCol.value,
      group_col: props.groupCol || null,
      selected_groups: props.groups || [],
    })
    if (requestedDatasetKey !== props.datasetKey) return
    result.value = response
    emit('result', response)
  } catch (error) {
    if (requestedDatasetKey !== props.datasetKey) return
    result.value = null
    emit('result', null)
    errorMsg.value = error.message || '列联表检验失败，请稍后重试'
  } finally {
    if (requestedDatasetKey === props.datasetKey) loading.value = false
  }
}

function resetState(clearSelections = true) {
  if (clearSelections) {
    rowCol.value = ''
    colCol.value = ''
  }
  matrixMode.value = 'observed'
  result.value = null
  errorMsg.value = ''
  loading.value = false
  emit('result', null)
}

watch(
  () => props.datasetKey,
  () => resetState(true)
)

watch(
  () => props.fileId,
  () => resetState(true)
)

watch(
  () => props.columnsInfo,
  (columns) => {
    const available = new Set(
      (columns || [])
        .filter((column) => !['numeric', 'datetime'].includes(column.suggested_role))
        .map((column) => column.name)
    )
    if (rowCol.value && !available.has(rowCol.value)) rowCol.value = ''
    if (colCol.value && !available.has(colCol.value)) colCol.value = ''
    const preset = suggestPanelPreset('contingency', columns, props.groupCol, props.groups)
    rowCol.value = firstEmptyValue(rowCol.value, preset.rowCol)
    colCol.value = firstEmptyValue(colCol.value, preset.colCol)
  },
  { deep: true, immediate: true }
)

defineExpose({ runAnalysis })
</script>

<style scoped>
.stats-three-line {
  width: 100%;
  border-collapse: collapse;
  border-top: 2px solid #0f172a;
  border-bottom: 2px solid #0f172a;
  font-size: 0.8125rem;
  font-variant-numeric: tabular-nums;
}

.stats-three-line th,
.stats-three-line td {
  padding: 0.55rem 0.75rem;
  border-bottom: 1px solid #e2e8f0;
  white-space: nowrap;
}

.stats-three-line thead th {
  font-weight: 700;
  color: #0f172a;
}

.stats-three-line tbody tr:last-child td {
  border-bottom: none;
}
</style>
