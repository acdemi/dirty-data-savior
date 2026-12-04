<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">二分类逻辑回归 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            Logit 系数 / OR 95% CI / McFadden 伪 R² / 混淆矩阵 / ROC-AUC
          </p>
        </div>
        <button
          type="button"
          :disabled="loading"
          class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer"
          @click="runAnalysis"
        >
          <svg
            v-if="loading"
            class="animate-spin h-4 w-4 text-white"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
          </svg>
          <span>{{ loading ? '正在拟合 Logit 模型…' : '运行逻辑回归' }}</span>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-4 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">
            二分类因变量 Y
          </label>
          <select
            v-model="targetY"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">-- 请选择二分类列 --</option>
            <option v-for="col in targetCandidates" :key="col" :value="col">{{ col }}</option>
          </select>

          <label class="mt-4 block text-xs font-semibold uppercase tracking-wider text-slate-500">
            正类标签（可选）
          </label>
          <select
            v-model="positiveLabel"
            class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">自动识别（1 / true / yes / 第二类）</option>
            <option v-for="label in positiveOptions" :key="label" :value="label">{{ label }}</option>
          </select>
          <p class="mt-1.5 text-xs text-slate-500">
            首次运行后可从返回的两个类别中选择正类。
          </p>
        </div>

        <div class="lg:col-span-8 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs font-semibold uppercase tracking-wider text-slate-500">
              数值自变量 X（至少 1 个）
            </span>
            <div class="flex items-center gap-2">
              <span class="text-xs text-slate-500">已选 {{ selectedXs.length }} / {{ featureCandidates.length }}</span>
              <button
                type="button"
                class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer"
                @click="selectAllFeatures"
              >
                全选
              </button>
              <button
                type="button"
                class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer"
                @click="clearFeatures"
              >
                清空
              </button>
            </div>
          </div>
          <div class="max-h-44 overflow-y-auto pr-1 grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-2">
            <label
              v-for="col in featureCandidates"
              :key="col"
              class="flex items-center space-x-2 px-2.5 py-1.5 rounded-lg border text-xs cursor-pointer transition select-none"
              :class="
                selectedXs.includes(col)
                  ? 'bg-indigo-50/80 border-indigo-300 text-indigo-900 font-semibold'
                  : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
              "
            >
              <input
                type="checkbox"
                :checked="selectedXs.includes(col)"
                class="w-3.5 h-3.5 accent-indigo-600 rounded cursor-pointer shrink-0"
                @change="toggleFeature(col)"
              />
              <span class="truncate" :title="col">{{ col }}</span>
            </label>
          </div>
        </div>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
        {{ errorMsg }}
      </div>
    </section>

    <div
      v-if="result?.error_detail"
      class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700"
    >
      <div class="font-bold">逻辑回归未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
      <p v-if="result.unique_labels?.length" class="mt-2 text-xs text-rose-600">
        检测到的 Y 类别：{{ result.unique_labels.join(' / ') }}
      </p>
    </div>

    <div
      v-if="result?.warnings?.length"
      class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4"
    >
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(warning, index) in result.warnings" :key="index">{{ warning }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">McFadden 伪 R²</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(model.pseudo_r2, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">LLR p = {{ fmtP(model.llr_p) }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">ROC AUC</div>
          <div class="mt-1 text-xl font-bold text-indigo-700">{{ fmtNum(metrics.auc, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">判别能力综合指标</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">准确率</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtPercent(metrics.accuracy, 1) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">阈值 0.5 · n = {{ model.n }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">F1</div>
          <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(metrics.f1, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">
            精确率 {{ fmtPercent(metrics.precision, 1) }} · 召回率 {{ fmtPercent(metrics.recall, 1) }}
          </div>
        </div>
      </div>

      <div class="rounded-xl border border-slate-200 bg-white px-5 py-3 text-xs text-slate-600">
        正类：<strong class="text-indigo-700">{{ result.positive_label }}</strong>
        <span class="mx-2 text-slate-300">|</span>
        负类：<strong class="text-slate-800">{{ result.negative_label }}</strong>
        <span class="mx-2 text-slate-300">|</span>
        正类样本 {{ model.positive_count }}，负类样本 {{ model.negative_count }}
        <span class="mx-2 text-slate-300">|</span>
        AIC {{ fmtNum(model.aic, 2) }}，BIC {{ fmtNum(model.bic, 2) }}
      </div>

      <StatsTable
        title="Logit 系数、比值比与 95% CI"
        subtitle="OR = exp(β)；显著性来自 Wald z 检验；const 为截距项"
        :badge="`${model.n} 个样本`"
        :columns="coefficientColumns"
        :rows="result.coefficients"
        csv-name="逻辑回归系数表"
      >
        <template #cell="{ row, col, value }">
          <span :class="cellClass(row, col)">{{ value }}</span>
        </template>
      </StatsTable>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsChartCard
          title="ROC 曲线"
          :subtitle="`AUC = ${fmtNum(metrics.auc, 4)} · 虚线为随机猜测对角线`"
          :option="rocOption"
          png-name="逻辑回归ROC曲线"
          :active="active"
          :height="380"
        />
        <StatsChartCard
          title="系数条形图（log-odds β）"
          subtitle="正值提高阳性发生优势，负值降低阳性发生优势"
          :option="coefficientOption"
          png-name="逻辑回归系数图"
          :active="active"
          :height="380"
        />
      </div>

      <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 class="text-sm font-bold text-slate-900">混淆矩阵</h4>
            <p class="mt-0.5 text-xs text-slate-500">预测概率阈值 0.5</p>
          </div>
          <span class="text-xs text-slate-500">
            TN + FP + FN + TP = {{ matrixTotal }}
          </span>
        </div>
        <div class="mt-4 grid grid-cols-2 gap-2 max-w-lg">
          <div class="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-center">
            <div class="text-xs text-emerald-700">真阴性 TN</div>
            <div class="text-lg font-bold text-emerald-800">{{ confusion.tn }}</div>
          </div>
          <div class="rounded-xl bg-rose-50 border border-rose-200 p-3 text-center">
            <div class="text-xs text-rose-700">假阳性 FP</div>
            <div class="text-lg font-bold text-rose-800">{{ confusion.fp }}</div>
          </div>
          <div class="rounded-xl bg-rose-50 border border-rose-200 p-3 text-center">
            <div class="text-xs text-rose-700">假阴性 FN</div>
            <div class="text-lg font-bold text-rose-800">{{ confusion.fn }}</div>
          </div>
          <div class="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-center">
            <div class="text-xs text-emerald-700">真阳性 TP</div>
            <div class="text-lg font-bold text-emerald-800">{{ confusion.tp }}</div>
          </div>
        </div>
      </section>
    </template>

    <div
      v-else-if="!result"
      class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400"
    >
      选择二分类 Y 与至少 1 个数值 X，运行后可获得 OR、混淆矩阵、ROC-AUC 和系数图。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runLogisticAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtCi, fmtNum, fmtP, fmtPercent, pValueClass } from './shared/statsFormat.js'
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
const targetY = ref('')
const positiveLabel = ref('')
const selectedXs = ref([])
const result = ref(null)

const targetCandidates = computed(() =>
  (props.columnsInfo || [])
    .filter((col) => !['datetime', 'replicate_id'].includes(col.suggested_role))
    .map((col) => col.name)
)

const featureCandidates = computed(() =>
  (props.columnsInfo || [])
    .filter((col) => col.suggested_role === 'numeric' && col.name !== targetY.value)
    .map((col) => col.name)
)

const positiveOptions = computed(() => result.value?.unique_labels || [])
const model = computed(() => result.value?.model || {})
const metrics = computed(() => result.value?.metrics || {})
const confusion = computed(() => result.value?.confusion_matrix || { tn: 0, fp: 0, fn: 0, tp: 0 })
const matrixTotal = computed(
  () =>
    Number(confusion.value.tn || 0) +
    Number(confusion.value.fp || 0) +
    Number(confusion.value.fn || 0) +
    Number(confusion.value.tp || 0)
)

const coefficientColumns = [
  { key: 'variable', label: '变量', align: 'left' },
  { key: 'coef', label: 'β 系数', format: (row) => fmtNum(row.coef, 4) },
  { key: 'std_err', label: '标准误', format: (row) => fmtNum(row.std_err, 4) },
  { key: 'z_stat', label: 'Wald z', format: (row) => fmtNum(row.z_stat, 3) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  {
    key: 'odds_ratio',
    label: 'OR（95% CI）',
    format: (row) =>
      `${fmtNum(row.odds_ratio, 3)} ${fmtCi(row.or_ci_low, row.or_ci_high, 3)}`,
  },
  { key: 'sig_label', label: '显著性', align: 'center', format: (row) => row.sig_label || '—' },
]

const rocOption = computed(() => {
  const points = result.value?.roc?.points || []
  if (!points.length) return null
  return {
    tooltip: {
      trigger: 'axis',
      formatter: (items) => {
        const first = items?.[0]
        if (!first) return ''
        return `FPR: ${fmtNum(first.value?.[0], 4)}<br/>TPR: ${fmtNum(first.value?.[1], 4)}`
      },
    },
    grid: { left: 58, right: 24, top: 24, bottom: 48 },
    xAxis: {
      type: 'value',
      min: 0,
      max: 1,
      name: '假阳性率 FPR',
      nameLocation: 'middle',
      nameGap: 30,
      axisLabel: { fontSize: 10 },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 1,
      name: '真阳性率 TPR',
      nameLocation: 'middle',
      nameGap: 42,
      axisLabel: { fontSize: 10 },
    },
    series: [
      {
        name: 'ROC',
        type: 'line',
        showSymbol: false,
        smooth: false,
        lineStyle: { width: 2.5, color: '#4f46e5' },
        areaStyle: { color: 'rgba(79, 70, 229, 0.10)' },
        data: points,
      },
      {
        name: '随机猜测',
        type: 'line',
        showSymbol: false,
        silent: true,
        lineStyle: { width: 1.2, type: 'dashed', color: '#94a3b8' },
        data: [[0, 0], [1, 1]],
      },
    ],
  }
})

const coefficientOption = computed(() => {
  const rows = (result.value?.coefficients || []).filter((row) => row.variable !== 'const')
  if (!rows.length) return null
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (items) => {
        const row = rows[items?.[0]?.dataIndex]
        if (!row) return ''
        return [
          `<strong>${row.variable}</strong>`,
          `β: ${fmtNum(row.coef, 4)}`,
          `OR: ${fmtNum(row.odds_ratio, 4)}`,
          `OR 95% CI: ${fmtNum(row.or_ci_low, 3)}–${fmtNum(row.or_ci_high, 3)}`,
          `p: ${fmtP(row.p_value)}`,
        ].join('<br/>')
      },
    },
    grid: { left: 92, right: 28, top: 24, bottom: 42 },
    xAxis: {
      type: 'value',
      name: 'β（log-odds）',
      nameLocation: 'middle',
      nameGap: 28,
      axisLabel: { fontSize: 10 },
    },
    yAxis: {
      type: 'category',
      data: rows.map((row) => row.variable),
      axisLabel: { fontSize: 10 },
    },
    series: [
      {
        name: 'β',
        type: 'bar',
        barMaxWidth: 28,
        data: rows.map((row) => row.coef),
        itemStyle: {
          color: (params) => (Number(params.value) >= 0 ? '#2563eb' : '#e11d48'),
          borderRadius: [3, 3, 3, 3],
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: '#94a3b8', type: 'dashed' },
          data: [{ xAxis: 0 }],
        },
      },
    ],
  }
})

function cellClass(row, col) {
  if (col.key === 'p_value') return pValueClass(row.p_value)
  if (col.key === 'variable') return 'font-semibold text-slate-900'
  if (col.key === 'odds_ratio') return 'font-mono'
  if (col.key === 'sig_label') return row.sig_label && row.sig_label !== 'ns' ? 'text-emerald-600 font-bold' : 'text-slate-400'
  return ''
}

function toggleFeature(name) {
  if (selectedXs.value.includes(name)) {
    selectedXs.value = selectedXs.value.filter((item) => item !== name)
  } else {
    selectedXs.value = [...selectedXs.value, name]
  }
}

function selectAllFeatures() {
  selectedXs.value = [...featureCandidates.value]
}

function clearFeatures() {
  selectedXs.value = []
}

function resetSelections() {
  targetY.value = ''
  positiveLabel.value = ''
  selectedXs.value = []
  result.value = null
  errorMsg.value = ''
  loading.value = false
  emit('result', null)
}

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据'
    return
  }
  if (!targetY.value) {
    errorMsg.value = '请选择二分类因变量 Y'
    return
  }
  if (!selectedXs.value.length) {
    errorMsg.value = '请至少选择 1 个数值自变量 X'
    return
  }

  loading.value = true
  const requestDatasetKey = props.datasetKey
  try {
    const response = await runLogisticAnalysis({
      file_id: props.fileId,
      target_y: targetY.value,
      feature_xs: [...selectedXs.value],
      positive_label: positiveLabel.value || null,
      group_col: props.groupCol || null,
      selected_groups: [...props.groups],
    })
    if (requestDatasetKey !== props.datasetKey) return
    result.value = response
    emit('result', response)
    if (response.positive_label && !positiveOptions.value.includes(response.positive_label)) {
      positiveLabel.value = ''
    }
  } catch (error) {
    if (requestDatasetKey !== props.datasetKey) return
    errorMsg.value = error.message || '逻辑回归失败，请稍后重试'
  } finally {
    if (requestDatasetKey === props.datasetKey) loading.value = false
  }
}

watch(
  () => props.fileId,
  () => resetSelections()
)

watch(
  () => props.datasetKey,
  () => resetSelections()
)

watch(
  () => [props.groupCol, props.groups],
  () => {
    result.value = null
    errorMsg.value = ''
    emit('result', null)
  },
  { deep: true }
)

watch(targetY, () => {
  selectedXs.value = selectedXs.value.filter((name) => featureCandidates.value.includes(name))
  positiveLabel.value = ''
  result.value = null
  errorMsg.value = ''
  emit('result', null)
})

watch(
  () => props.columnsInfo,
  () => {
    if (targetY.value && !targetCandidates.value.includes(targetY.value)) {
      resetSelections()
      return
    }
    selectedXs.value = selectedXs.value.filter((name) => featureCandidates.value.includes(name))
    const preset = suggestPanelPreset('logistic', props.columnsInfo, props.groupCol, props.groups)
    targetY.value = firstEmptyValue(targetY.value, preset.targetY)
    selectedXs.value = firstEmptyValue(selectedXs.value, preset.features, true)
  },
  { deep: true, immediate: true }
)
</script>
