<template>
  <div class="space-y-5">
    <!-- 配置区 -->
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">回归与 R² 解释度分析 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            一元线性/二次多项式拟合对比 · 多元 OLS 系数与 VIF 共线性诊断 · 随机森林特征重要性
          </p>
        </div>
        <button type="button" :disabled="loading" class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer" @click="runAnalysis">
          <svg v-if="loading" class="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在计算回归模型...' : '运行回归分析' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <!-- 因变量 Y -->
        <div class="lg:col-span-4 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">因变量 Y（被解释变量）</label>
          <select v-model="targetY" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
            <option value="">-- 请选择因变量 --</option>
            <option v-for="col in metricColumns" :key="col" :value="col">{{ col }}</option>
          </select>
          <p class="mt-1.5 text-xs text-slate-500">当前共 {{ metricColumns.length }} 个可用数值列</p>
        </div>

        <!-- 自变量 X -->
        <div class="lg:col-span-8 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">自变量 X（1 个即触发一元/二次对比，多个即多元 OLS）</span>
            <div class="flex flex-wrap items-center gap-2">
              <input v-model="xSearch" type="text" placeholder="搜索自变量..." class="w-36 rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
              <button type="button" class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer" @click="selectAllXs">全选</button>
              <button type="button" class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer" @click="clearXs">清空</button>
              <span class="text-xs text-slate-500">已选 {{ selectedXs.length }} 项</span>
            </div>
          </div>
          <div class="max-h-40 overflow-y-auto pr-1 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-2">
            <label v-for="col in filteredXs" :key="col" class="flex items-center space-x-2 px-2.5 py-1.5 rounded-lg border text-xs cursor-pointer transition select-none" :class="selectedXs.includes(col) ? 'bg-indigo-50/80 border-indigo-300 text-indigo-900 font-semibold' : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'">
              <input type="checkbox" :checked="selectedXs.includes(col)" class="w-3.5 h-3.5 accent-indigo-600 rounded cursor-pointer shrink-0" @change="toggleX(col)" />
              <span class="truncate" :title="col">{{ col }}</span>
            </label>
          </div>
        </div>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
        {{ errorMsg }}
      </div>
    </section>

    <!-- 软失败与提示 -->
    <div v-if="result && result.error_detail" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
      <div class="font-bold">回归计算未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>
    <div v-if="result && result.warnings && result.warnings.length" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4">
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(w, i) in result.warnings" :key="i">{{ w }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <!-- KPI -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">决定系数 R²</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(model.r2, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">模型解释了 {{ fmtPercent(model.r2, 2) }} 的因变量变异</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">调整后 R²</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(model.adj_r2, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">已按自变量个数惩罚</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">整体 F 检验 p 值</div>
          <div class="mt-1 text-xl font-bold" :class="pValueClass(model.f_pvalue)">{{ fmtP(model.f_pvalue) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">{{ significanceText(model.f_pvalue) }} · F = {{ fmtNum(model.f_stat, 3) }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">RMSE 均方根误差</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(model.rmse, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">n = {{ result.n_obs }} · AIC = {{ fmtNum(model.aic, 2) }}</div>
        </div>
      </div>

      <!-- 一元 vs 二次 对比 -->
      <StatsTable v-if="univariateRows.length" title="一次线性 vs 二次多项式拟合对比" :subtitle="univariateSubtitle" badge="单自变量" :columns="univariateColumns" :rows="univariateRows" csv-name="拟合对比表">
        <template #cell="{ row, col, value }">
          <span :class="[cellClass(row, col), row.isBest ? 'font-bold text-emerald-700' : '']">{{ value }}</span>
        </template>
      </StatsTable>
      <div v-if="univariateError" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3 text-xs text-amber-700">
        一元拟合提示：{{ univariateError }}
      </div>

      <!-- 共线性警告 -->
      <div v-if="result.multiple && result.multiple.collinearity_warning" class="rounded-2xl border border-rose-300 bg-rose-50 px-5 py-3 text-xs font-semibold text-rose-700">
        ⚠ 存在多重共线性（VIF &gt; 10）：建议剔除或合并高度相关的自变量后重新拟合。
      </div>

      <!-- 系数表 -->
      <StatsTable :title="coefTitle" :subtitle="coefSubtitle" :badge="`${model.n_obs ?? '—'} 个样本`" :columns="coefColumns" :rows="coefRows" csv-name="OLS系数表">
        <template #cell="{ row, col, value }">
          <span :class="cellClass(row, col)">{{ value }}</span>
        </template>
      </StatsTable>

      <!-- 特征重要性 -->
      <section v-if="importanceRows.length" class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h4 class="text-sm font-bold text-slate-900">随机森林特征重要性（贡献度）</h4>
          <span class="text-[11px] text-slate-500">RandomForestRegressor(n_estimators=50, random_state=42)</span>
        </div>
        <div class="space-y-2.5">
          <div v-for="item in importanceRows" :key="item.variable" class="space-y-1">
            <div class="flex items-center justify-between text-xs text-slate-700">
              <span class="font-semibold">{{ item.variable }}</span>
              <span class="font-mono">{{ fmtNum(item.importance, 2) }}%</span>
            </div>
            <div class="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
              <div class="h-full rounded-full bg-gradient-to-r from-indigo-500 to-blue-500" :style="{ width: `${Math.max(0, Math.min(100, item.importance || 0))}%` }"></div>
            </div>
          </div>
        </div>
      </section>

      <!-- 诊断图 -->
      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsChartCard :title="fitChartTitle" :subtitle="fitChartSubtitle" :option="fitChartOption" :png-name="fitChartTitle" :active="props.isActive" :height="360" />
        <StatsChartCard title="残差分布诊断图" subtitle="预测值 Ŷ vs 残差 e，虚线为 e = 0 基准" :option="residualChartOption" png-name="残差分布图" :active="props.isActive" :height="360" />
      </div>
    </template>

    <div v-else-if="!result" class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400">
      选择因变量 Y 与至少 1 个自变量 X 后点击「运行回归分析」，即可获得拟合优度、系数表、VIF 与诊断图。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runRegressionAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtNum, fmtP, fmtPercent, pValueClass, significanceText } from './shared/statsFormat.js'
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
const targetY = ref('')
const selectedXs = ref([])
const xSearch = ref('')
const result = ref(null)

const filteredXs = computed(() => {
  const keyword = xSearch.value.trim().toLowerCase()
  if (!keyword) return props.metricColumns
  return props.metricColumns.filter((c) => String(c).toLowerCase().includes(keyword))
})

const metricColumns = computed(() => props.metricColumns || [])

const model = computed(() => result.value?.multiple?.model || {})

const univariate = computed(() => result.value?.univariate || null)

const univariateError = computed(() => univariate.value?.error_detail || '')

const univariateSubtitle = computed(() => {
  if (!univariate.value) return ''
  return `自变量 X = ${univariate.value.x} · 因变量 Y = ${result.value?.target_y}`
})

const univariateRows = computed(() => {
  const uni = univariate.value
  if (!uni) return []
  const linear = uni.linear || null
  const quadratic = uni.quadratic || null
  const linearR2 = linear && linear.r2 !== null && linear.r2 !== undefined ? Number(linear.r2) : null
  const quadraticR2 = quadratic && quadratic.r2 !== null && quadratic.r2 !== undefined ? Number(quadratic.r2) : null
  const quadraticBetter = linearR2 !== null && quadraticR2 !== null && quadraticR2 > linearR2 + 1e-6
  const linearBetter = linearR2 !== null && quadraticR2 !== null && linearR2 > quadraticR2 + 1e-6
  const build = (label, fit, isBest) => ({
    model: label,
    r2: fit ? fit.r2 : null,
    adj_r2: fit ? fit.adj_r2 : null,
    rmse: fit ? fit.rmse : null,
    p_value: fit ? fit.p_value : null,
    formula: fit ? fit.formula : '—',
    isBest,
  })
  return [build('一次线性回归', linear, linearBetter), build('二次多项式回归', quadratic, quadraticBetter)]
})

const univariateColumns = [
  { key: 'model', label: '拟合模型', align: 'left' },
  { key: 'r2', label: 'R²', format: (row) => fmtNum(row.r2, 4) },
  { key: 'adj_r2', label: '调整后 R²', format: (row) => fmtNum(row.adj_r2, 4) },
  { key: 'rmse', label: 'RMSE', format: (row) => fmtNum(row.rmse, 4) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  { key: 'formula', label: '拟合公式', align: 'left', format: (row) => row.formula || '—' },
  { key: 'isBest', label: '结论', align: 'center', format: (row) => (row.isBest ? '更优拟合' : '—'), csv: (row) => (row.isBest ? '更优拟合' : '') },
]

const coefTitle = computed(() => `多元线性回归系数表（Y = ${result.value?.target_y || ''}）`)

const coefSubtitle = computed(() => {
  const xs = (result.value?.feature_xs || []).join(', ')
  return `自变量：${xs || '—'} · β 为未标准化回归系数 · VIF > 10 判为存在多重共线性`
})

const coefRows = computed(() => result.value?.multiple?.coefficients || [])

const coefColumns = [
  { key: 'variable', label: '变量', align: 'left' },
  { key: 'coef', label: 'β 系数', format: (row) => fmtNum(row.coef, 4) },
  { key: 'std_err', label: '标准误', format: (row) => fmtNum(row.std_err, 4) },
  { key: 't_stat', label: 't 值', format: (row) => fmtNum(row.t_stat, 3) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  { key: 'vif', label: 'VIF', format: (row) => (row.vif === null || row.vif === undefined ? '—' : `${fmtNum(row.vif, 2)}${row.vif > 10 ? ' ⚠' : ''}`) },
]

const importanceRows = computed(() => result.value?.feature_importances || [])

const fitChartTitle = computed(() => (univariate.value ? '拟合曲线对比（一次线性 vs 二次多项式）' : '真实值 vs 预测值'))

const fitChartSubtitle = computed(() =>
  univariate.value
    ? `横轴 ${univariate.value.x}，纵轴 ${result.value?.target_y}`
    : '散点贴近 y = x 参考线说明模型预测能力良好'
)

function toPoints(rawPoints) {
  if (!Array.isArray(rawPoints)) return []
  return rawPoints
    .filter((p) => Array.isArray(p) && p.length >= 2 && Number.isFinite(Number(p[0])) && Number.isFinite(Number(p[1])))
    .map((p) => [Number(p[0]), Number(p[1])])
}

const fitChartOption = computed(() => {
  const uni = univariate.value
  if (uni) {
    const linearPoints = toPoints(uni.linear?.points)
    const quadraticPoints = toPoints(uni.quadratic?.points)
    if (!linearPoints.length && !quadraticPoints.length) return null
    return {
      tooltip: { trigger: 'item', valueFormatter: (v) => fmtNum(v, 4) },
      legend: { top: 0, textStyle: { fontSize: 11 } },
      grid: { left: 56, right: 24, top: 40, bottom: 46 },
      xAxis: { type: 'value', name: uni.x, nameLocation: 'middle', nameGap: 28, axisLabel: { fontSize: 10 } },
      yAxis: { type: 'value', name: result.value?.target_y || 'Y', nameLocation: 'middle', nameGap: 42, axisLabel: { fontSize: 10 } },
      series: [
        {
          name: '一次线性拟合',
          type: 'line',
          showSymbol: false,
          smooth: false,
          lineStyle: { width: 2, color: '#4f46e5' },
          itemStyle: { color: '#4f46e5' },
          data: linearPoints,
        },
        {
          name: '二次多项式拟合',
          type: 'line',
          showSymbol: false,
          smooth: true,
          lineStyle: { width: 2, color: '#e11d48', type: 'dashed' },
          itemStyle: { color: '#e11d48' },
          data: quadraticPoints,
        },
      ],
    }
  }

  const pairs = toPoints(result.value?.multiple?.actual_vs_predicted)
  if (!pairs.length) return null
  const values = pairs.flat()
  const minV = Math.min(...values)
  const maxV = Math.max(...values)
  return {
    tooltip: {
      trigger: 'item',
      formatter: (p) => `真实值: ${fmtNum(p.value[0], 4)}<br/>预测值: ${fmtNum(p.value[1], 4)}`,
    },
    grid: { left: 56, right: 24, top: 30, bottom: 46 },
    xAxis: { type: 'value', name: '真实值 Y', nameLocation: 'middle', nameGap: 28, axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', name: '预测值 Ŷ', nameLocation: 'middle', nameGap: 42, axisLabel: { fontSize: 10 } },
    series: [
      {
        name: '样本点',
        type: 'scatter',
        symbolSize: 6,
        itemStyle: { color: 'rgba(79, 70, 229, 0.55)' },
        data: pairs,
      },
      {
        name: 'y = x 参考线',
        type: 'line',
        showSymbol: false,
        silent: true,
        lineStyle: { width: 1.5, color: '#94a3b8', type: 'dashed' },
        data: [[minV, minV], [maxV, maxV]],
      },
    ],
  }
})

const residualChartOption = computed(() => {
  const pairs = toPoints(result.value?.multiple?.residuals)
  if (!pairs.length) return null
  return {
    tooltip: {
      trigger: 'item',
      formatter: (p) => `预测值: ${fmtNum(p.value[0], 4)}<br/>残差: ${fmtNum(p.value[1], 4)}`,
    },
    grid: { left: 56, right: 24, top: 30, bottom: 46 },
    xAxis: { type: 'value', name: '预测值 Ŷ', nameLocation: 'middle', nameGap: 28, axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', name: '残差 e', nameLocation: 'middle', nameGap: 42, axisLabel: { fontSize: 10 } },
    series: [
      {
        name: '残差',
        type: 'scatter',
        symbolSize: 6,
        itemStyle: { color: 'rgba(14, 165, 233, 0.6)' },
        data: pairs,
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: '#94a3b8', type: 'dashed' },
          label: { formatter: 'e = 0', fontSize: 10 },
          data: [{ yAxis: 0 }],
        },
      },
    ],
  }
})

function cellClass(row, col) {
  if (col.key === 'p_value') return pValueClass(row.p_value)
  if (col.key === 'vif') return row.vif !== null && row.vif !== undefined && Number(row.vif) > 10 ? 'text-rose-600 font-bold' : ''
  if (col.key === 'variable') return 'font-semibold text-slate-900'
  if (col.key === 'coef') return 'font-mono'
  return ''
}

function toggleX(name) {
  if (selectedXs.value.includes(name)) {
    selectedXs.value = selectedXs.value.filter((item) => item !== name)
  } else {
    selectedXs.value = [...selectedXs.value, name]
  }
}

function selectAllXs() {
  selectedXs.value = [...props.metricColumns]
}

function clearXs() {
  selectedXs.value = []
}

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据'
    return
  }
  if (!targetY.value) {
    errorMsg.value = '请选择因变量 Y'
    return
  }
  if (selectedXs.value.length === 0) {
    errorMsg.value = '请至少选择 1 个自变量 X'
    return
  }
  if (selectedXs.value.includes(targetY.value)) {
    errorMsg.value = '因变量 Y 不能同时作为自变量 X，请取消勾选'
    return
  }
  loading.value = true
  const requestDatasetKey = props.datasetKey
  try {
    const res = await runRegressionAnalysis({
      file_id: props.fileId,
      group_col: props.groupCol || null,
      selected_groups: props.groups,
      target_y: targetY.value,
      feature_xs: [...selectedXs.value],
    })
    if (requestDatasetKey !== props.datasetKey) return
    result.value = res
    emit('result', res)
  } catch (err) {
    if (requestDatasetKey !== props.datasetKey) return
    errorMsg.value = err.message || '回归分析失败，请稍后重试'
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
    targetY.value = ''
    selectedXs.value = []
    xSearch.value = ''
    result.value = null
    errorMsg.value = ''
    loading.value = false
    emit('result', null)
  }
)

watch(() => props.metricColumns, (cols) => {
  if (targetY.value && !cols.includes(targetY.value)) targetY.value = ''
  selectedXs.value = selectedXs.value.filter((x) => cols.includes(x))
  const preset = suggestPanelPreset(
    'regression',
    props.columnsInfo || cols.map((name) => ({ name, suggested_role: 'numeric' })),
  )
  targetY.value = firstEmptyValue(targetY.value, preset.targetY)
  selectedXs.value = firstEmptyValue(selectedXs.value, preset.features, true)
})

defineExpose({})
</script>
