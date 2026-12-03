<template>
  <div class="space-y-5">
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">T 检验工作台 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            独立样本 Student / Welch t + Mann-Whitney U · 配对 t + Wilcoxon · 单样本 t + Wilcoxon
          </p>
        </div>
        <button
          type="button"
          :disabled="loading"
          class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer"
          @click="runAnalysis"
        >
          <svg v-if="loading" class="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在计算 T 检验...' : '运行 T 检验' }}</span>
        </button>
      </div>

      <div class="inline-flex w-full max-w-2xl rounded-xl border border-slate-300 bg-slate-50 p-1">
        <button
          v-for="item in modeOptions"
          :key="item.value"
          type="button"
          class="flex-1 px-3 py-2 rounded-lg text-xs font-semibold transition cursor-pointer"
          :class="mode === item.value ? 'bg-white text-indigo-700 shadow-sm ring-1 ring-indigo-200' : 'text-slate-600 hover:bg-white/70'"
          @click="switchMode(item.value)"
        >
          {{ item.label }}
        </button>
      </div>

      <div v-if="mode === 'independent'" class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-5 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">待比较数值指标</label>
          <select v-model="metric" class="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
            <option value="">-- 请选择数值指标 --</option>
            <option v-for="col in metricColumns" :key="col" :value="col">{{ col }}</option>
          </select>
          <p class="text-[11px]" :class="groupCol ? 'text-slate-500' : 'text-amber-700'">
            {{ groupCol ? `分组列：${groupCol}` : '请先在上方全局数据子集选择分组列' }}
          </p>
        </div>
        <div class="lg:col-span-7 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500">选择恰好两个比较组</span>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label class="text-xs text-slate-600">
              第 1 组
              <select v-model="groupA" class="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
                <option value="">-- 选择组 1 --</option>
                <option v-for="group in groups" :key="`a-${group}`" :value="group">{{ group }}</option>
              </select>
            </label>
            <label class="text-xs text-slate-600">
              第 2 组
              <select v-model="groupB" class="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
                <option value="">-- 选择组 2 --</option>
                <option v-for="group in groups" :key="`b-${group}`" :value="group">{{ group }}</option>
              </select>
            </label>
          </div>
          <p class="text-[11px] text-slate-500">当前分组列共有 {{ groups.length }} 个可选组；差值方向为第 1 组 − 第 2 组。</p>
        </div>
      </div>

      <div v-else-if="mode === 'paired'" class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 text-xs text-slate-600">
          配对列 A
          <select v-model="metricA" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
            <option value="">-- 请选择换算前指标 --</option>
            <option v-for="col in metricColumns" :key="`a-${col}`" :value="col">{{ col }}</option>
          </select>
        </label>
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 text-xs text-slate-600">
          配对列 B
          <select v-model="metricB" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
            <option value="">-- 请选择换算后指标 --</option>
            <option v-for="col in metricColumns" :key="`b-${col}`" :value="col">{{ col }}</option>
          </select>
        </label>
      </div>

      <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 text-xs text-slate-600">
          单样本数值列
          <select v-model="metric" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
            <option value="">-- 请选择数值指标 --</option>
            <option v-for="col in metricColumns" :key="`one-${col}`" :value="col">{{ col }}</option>
          </select>
        </label>
        <label class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 text-xs text-slate-600">
          目标基准值 μ0
          <input v-model.number="testValue" type="number" step="any" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800" />
        </label>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="p-4 rounded-xl border border-slate-200 bg-white">
          <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">备择假设</span>
          <div class="inline-flex w-full rounded-lg border border-slate-300 bg-slate-50 p-0.5">
            <button
              v-for="item in alternativeOptions"
              :key="item.value"
              type="button"
              class="flex-1 px-2 py-1.5 rounded-md text-[11px] font-semibold transition cursor-pointer"
              :class="alternative === item.value ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-600 hover:bg-white'"
              @click="alternative = item.value"
            >
              {{ item.label }}
            </button>
          </div>
        </div>
        <label class="p-4 rounded-xl border border-slate-200 bg-white text-xs text-slate-600">
          显著性水平 α
          <select v-model.number="alpha" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800">
            <option :value="0.05">0.05（95% CI）</option>
            <option :value="0.01">0.01（99% CI）</option>
            <option :value="0.1">0.10（90% CI）</option>
          </select>
        </label>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{{ errorMsg }}</div>
    </section>

    <div v-if="result?.error_detail" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
      <div class="font-bold">T 检验未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>
    <div v-if="result?.warnings?.length" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4">
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(warning, index) in result.warnings" :key="index">{{ warning }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">推荐参数检验</div>
          <div class="mt-1 text-lg font-bold text-slate-900">{{ parametric.method }}</div>
          <div class="mt-1 text-[11px] text-slate-400">{{ statisticText(parametric) }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">精确 p 值</div>
          <div class="mt-1 text-lg font-bold" :class="pValueClass(parametric.p_value)">{{ fmtP(parametric.p_value) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">{{ significanceText(parametric.p_value) }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">均值差</div>
          <div class="mt-1 text-lg font-bold text-slate-900">{{ fmtNum(parametric.mean_difference, 4) }}</div>
          <div class="mt-1 text-[11px] text-slate-400">95% CI：{{ ciText(parametric) }}</div>
        </div>
        <div class="rounded-xl border border-slate-200 bg-white p-4">
          <div class="text-xs font-semibold text-slate-500">效应量</div>
          <div class="mt-1 text-lg font-bold text-slate-900">{{ primaryEffectText }}</div>
          <div class="mt-1 text-[11px] text-slate-400">非参数：{{ nonparametric.method || '—' }}</div>
        </div>
      </div>

      <StatsTable
        title="参数与非参数检验结果"
        :subtitle="`${modeLabel} · ${alternativeLabel} · α = ${alpha}`"
        :columns="methodColumns"
        :rows="methodRows"
        csv-name="T检验结果"
      >
        <template #cell="{ row, col, value }">
          <span :class="col.key === 'p_value' ? pValueClass(row.p_value) : ''">{{ value }}</span>
        </template>
      </StatsTable>

      <StatsTable
        title="描述统计"
        subtitle="SD 与 SE 使用样本标准差（ddof=1）；配对模式同时展示 A−B 差值"
        :columns="summaryColumns"
        :rows="summaryRows"
        csv-name="T检验描述统计"
      />

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsTable
          title="效应量"
          subtitle="Cohen's d / Hedges' g / 配对 d_z；Mann-Whitney U 附带秩二列相关 r"
          :columns="effectColumns"
          :rows="effectRows"
          csv-name="T检验效应量"
        />
        <StatsTable
          title="正态性与方差齐性"
          :columns="assumptionColumns"
          :rows="assumptionRows"
          csv-name="T检验前提体检"
        />
      </div>

      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsChartCard
          :title="primaryChartTitle"
          :subtitle="primaryChartSubtitle"
          :option="primaryChartOption"
          :active="props.active"
          png-name="T检验主图"
          :height="380"
        />
        <StatsChartCard
          :title="secondaryChartTitle"
          :subtitle="secondaryChartSubtitle"
          :option="secondaryChartOption"
          :active="props.active"
          png-name="T检验分布图"
          :height="380"
        />
      </div>
    </template>

    <div v-else-if="!result" class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400">
      选择检验模式、指标与分组后运行，即可查看参数/非参数结果、95% CI、效应量和配套图。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runTTestAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtCi, fmtInt, fmtNum, fmtP, pValueClass, significanceText } from './shared/statsFormat.js'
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

const modeOptions = [
  { value: 'independent', label: '独立样本' },
  { value: 'paired', label: '配对样本' },
  { value: 'one_sample', label: '单样本' },
]
const alternativeOptions = [
  { value: 'two-sided', label: '双侧' },
  { value: 'greater', label: 'A > B' },
  { value: 'less', label: 'A < B' },
]

const mode = ref('independent')
const alternative = ref('two-sided')
const alpha = ref(0.05)
const metric = ref('')
const metricA = ref('')
const metricB = ref('')
const groupA = ref('')
const groupB = ref('')
const testValue = ref(0)
const loading = ref(false)
const errorMsg = ref('')
const result = ref(null)
let requestSerial = 0

const metricColumns = computed(() =>
  (props.columnsInfo || [])
    .filter((item) => typeof item === 'string' || item?.suggested_role === 'numeric')
    .map((item) => (typeof item === 'string' ? item : item.name))
    .filter(Boolean)
)
const parametric = computed(() => result.value?.parametric || {})
const nonparametric = computed(() => result.value?.nonparametric || {})
const modeLabel = computed(() => modeOptions.find((item) => item.value === result.value?.mode)?.label || mode.value)
const alternativeLabel = computed(
  () => alternativeOptions.find((item) => item.value === result.value?.alternative)?.label || result.value?.alternative || '双侧'
)
const primaryEffectText = computed(() => {
  const effects = result.value?.effect_sizes || {}
  if (result.value?.mode === 'paired') return `d_z = ${fmtNum(effects.cohen_dz, 4)}`
  return `d = ${fmtNum(effects.cohen_d, 4)}`
})

function statisticText(item) {
  if (!item?.statistic_name) return '—'
  const degrees = item.df === null || item.df === undefined ? '' : `，df = ${fmtNum(item.df, 3)}`
  return `${item.statistic_name} = ${fmtNum(item.statistic, 4)}${degrees}`
}

function ciText(item) {
  return fmtCi(item?.ci_low, item?.ci_high, 4)
}

const methodColumns = [
  { key: 'method', label: '检验方法', align: 'left' },
  { key: 'statistic', label: '统计量', format: (row) => `${row.statistic_name} = ${fmtNum(row.statistic, 4)}` },
  { key: 'df', label: 'df/备注', format: (row) => (row.df === null || row.df === undefined ? row.note || '—' : fmtNum(row.df, 3)) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  { key: 'mean_difference', label: '均值差', format: (row) => fmtNum(row.mean_difference, 4) },
  { key: 'ci', label: `${Math.round((1 - alpha.value) * 100)}% CI`, format: (row) => ciText(row) },
]

const methodRows = computed(() => {
  const values = [...(result.value?.parametric_tests || [])]
  if (result.value?.nonparametric) values.push(result.value.nonparametric)
  return values
})

const summaryColumns = [
  { key: 'name', label: '分组/差值', align: 'left' },
  { key: 'n', label: 'n', format: (row) => fmtInt(row.n) },
  { key: 'mean', label: 'Mean', format: (row) => fmtNum(row.mean, 4) },
  { key: 'sd', label: 'SD', format: (row) => fmtNum(row.sd, 4) },
  { key: 'median', label: 'Median', format: (row) => fmtNum(row.median, 4) },
  { key: 'se', label: 'SE', format: (row) => fmtNum(row.se, 4) },
]
const summaryRows = computed(() => {
  const values = [...(result.value?.groups || [])]
  if (result.value?.paired_difference) values.push(result.value.paired_difference)
  return values
})

const effectColumns = [
  { key: 'name', label: '效应量', align: 'left' },
  { key: 'value', label: '值', format: (row) => fmtNum(row.value, 4) },
]
const effectRows = computed(() => {
  const effects = result.value?.effect_sizes || {}
  return [
    { name: "Cohen's d", value: effects.cohen_d },
    { name: "Hedges' g", value: effects.hedges_g },
    { name: "配对 Cohen's d_z", value: effects.cohen_dz },
    { name: '秩二列相关 r', value: effects.rank_biserial_r },
  ]
})

const assumptionColumns = [
  { key: 'name', label: '对象', align: 'left' },
  { key: 'statistic', label: '统计量', format: (row) => fmtNum(row.statistic, 4) },
  { key: 'p_value', label: 'p 值', format: (row) => fmtP(row.p_value) },
  { key: 'conclusion', label: '结论', align: 'left', format: (row) => row.conclusion || row.note || '—' },
]
const assumptionRows = computed(() => {
  const rows = (result.value?.normality || []).map((item) => ({
    ...item,
    conclusion:
      item.is_normal === true
        ? '满足正态性'
        : item.is_normal === false
          ? '偏离正态，建议参考非参数检验'
          : item.note,
  }))
  if (result.value?.levene) {
    rows.push({
      name: 'Levene 方差齐性',
      statistic: result.value.levene.statistic,
      p_value: result.value.levene.p_value,
      conclusion:
        result.value.levene.is_homogeneous === true
          ? '方差齐，推荐 Student t'
          : result.value.levene.is_homogeneous === false
            ? '方差不齐，推荐 Welch t'
            : result.value.levene.note,
    })
  }
  return rows
})

const primaryChartTitle = computed(() =>
  result.value?.mode === 'paired'
    ? '配对样本前后散点'
    : result.value?.mode === 'one_sample'
      ? '样本分布与目标基准线'
      : '两组均值 ± SD 与样本散点'
)
const primaryChartSubtitle = computed(() =>
  result.value?.mode === 'paired' ? '最多等距展示 200 对；统计计算使用全量' : '点越偏离组均值，组内离散越大'
)
const secondaryChartTitle = computed(() =>
  result.value?.mode === 'independent' ? '两组箱线五数概括' : '差值分布直方图'
)
const secondaryChartSubtitle = computed(() =>
  result.value?.mode === 'independent' ? '使用全量有效样本计算 min / Q1 / median / Q3 / max' : '差值为 A−B；单样本为 x−μ0'
)

const primaryChartOption = computed(() => {
  const data = result.value?.plot || {}
  if (data.type === 'independent') {
    const groupsData = data.independent_groups || []
    return {
      tooltip: { trigger: 'axis' },
      grid: { left: 56, right: 24, top: 32, bottom: 46 },
      xAxis: { type: 'category', data: groupsData.map((item) => item.name) },
      yAxis: { type: 'value', scale: true },
      series: [
        {
          name: 'Mean',
          type: 'bar',
          barMaxWidth: 54,
          itemStyle: { color: 'rgba(79,70,229,0.72)' },
          data: groupsData.map((item) => item.mean),
        },
        {
          name: 'Mean ± SD',
          type: 'custom',
          renderItem(params, api) {
            const groupIndex = api.value(0)
            const lowPoint = api.coord([groupIndex, api.value(1)])
            const highPoint = api.coord([groupIndex, api.value(2)])
            return {
              type: 'group',
              children: [
                {
                  type: 'line',
                  shape: { x1: lowPoint[0], y1: lowPoint[1], x2: highPoint[0], y2: highPoint[1] },
                  style: { stroke: '#1e293b', lineWidth: 1.5 },
                },
                {
                  type: 'line',
                  shape: {
                    x1: lowPoint[0] - 7,
                    y1: lowPoint[1],
                    x2: lowPoint[0] + 7,
                    y2: lowPoint[1],
                  },
                  style: { stroke: '#1e293b', lineWidth: 1.5 },
                },
                {
                  type: 'line',
                  shape: {
                    x1: highPoint[0] - 7,
                    y1: highPoint[1],
                    x2: highPoint[0] + 7,
                    y2: highPoint[1],
                  },
                  style: { stroke: '#1e293b', lineWidth: 1.5 },
                },
              ],
            }
          },
          data: groupsData.map((item, index) => [
            index,
            Number(item.mean || 0) - Number(item.sd || 0),
            Number(item.mean || 0) + Number(item.sd || 0),
          ]),
        },
        {
          name: '样本',
          type: 'scatter',
          symbolSize: 5,
          itemStyle: { color: 'rgba(14,165,233,0.52)' },
          data: groupsData.flatMap((item, groupIndex) =>
            (item.values || []).map((value) => [groupIndex, value])
          ),
        },
      ],
    }
  }
  if (data.type === 'paired') {
    const points = data.paired_points || []
    return {
      tooltip: { trigger: 'item' },
      grid: { left: 56, right: 24, top: 32, bottom: 46 },
      xAxis: { type: 'value', name: 'A', scale: true },
      yAxis: { type: 'value', name: 'B', scale: true },
      series: [
        { name: '配对样本', type: 'scatter', symbolSize: 6, data: points },
        {
          name: 'y = x',
          type: 'line',
          showSymbol: false,
          lineStyle: { type: 'dashed', color: '#94a3b8' },
          data: points.length
            ? [
                [Math.min(...points.flat()), Math.min(...points.flat())],
                [Math.max(...points.flat()), Math.max(...points.flat())],
              ]
            : [],
        },
      ],
    }
  }
  const values = data.values || []
  return {
    tooltip: { trigger: 'item' },
    grid: { left: 56, right: 24, top: 32, bottom: 46 },
    xAxis: { type: 'category', name: '样本序号', data: values.map((_, index) => index + 1) },
    yAxis: { type: 'value', scale: true },
    series: [
      {
        name: '样本',
        type: 'scatter',
        symbolSize: 6,
        data: values,
        markLine: {
          symbol: 'none',
          label: { formatter: `μ0 = ${fmtNum(data.test_value, 3)}` },
          lineStyle: { color: '#e11d48', type: 'dashed' },
          data: [{ yAxis: data.test_value }],
        },
      },
    ],
  }
})

const secondaryChartOption = computed(() => {
  const data = result.value?.plot || {}
  if (data.type === 'independent') {
    const groupsData = data.independent_groups || []
    return {
      tooltip: { trigger: 'item' },
      grid: { left: 64, right: 24, top: 32, bottom: 46 },
      xAxis: { type: 'category', data: groupsData.map((item) => item.name) },
      yAxis: { type: 'value', scale: true },
      series: [
        {
          name: '五数概括',
          type: 'boxplot',
          data: groupsData.map((item) => [
            item.box?.min,
            item.box?.q1,
            item.box?.median,
            item.box?.q3,
            item.box?.max,
          ]),
        },
      ],
    }
  }
  const histogram = data.difference_histogram || {}
  const edges = histogram.edges || []
  const counts = histogram.counts || []
  const labels = counts.map((_, index) => {
    const low = edges[index]
    const high = edges[index + 1]
    return Number.isFinite(low) && Number.isFinite(high) ? `${fmtNum(low, 2)}~${fmtNum(high, 2)}` : String(index + 1)
  })
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 56, right: 24, top: 32, bottom: 58 },
    xAxis: { type: 'category', data: labels, axisLabel: { rotate: 35, fontSize: 9 } },
    yAxis: { type: 'value', name: '频数' },
    series: [{ name: '频数', type: 'bar', barMaxWidth: 30, data: counts }],
  }
})

function clearResult() {
  result.value = null
  errorMsg.value = ''
  emit('result', null)
}

function switchMode(nextMode) {
  if (mode.value === nextMode) return
  mode.value = nextMode
  clearResult()
}

function normalizeGroupSelection() {
  const available = props.groups || []
  if (!available.includes(groupA.value)) groupA.value = available[0] || ''
  if (!available.includes(groupB.value) || groupB.value === groupA.value) {
    groupB.value = available.find((item) => item !== groupA.value) || ''
  }
}

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据'
    return
  }
  const payload = {
    file_id: props.fileId,
    mode: mode.value,
    alternative: alternative.value,
    alpha: alpha.value,
  }
  if (mode.value === 'independent') {
    if (!props.groupCol) {
      errorMsg.value = '独立样本 T 检验需要先选择分组列'
      return
    }
    if (!metric.value) {
      errorMsg.value = '请选择数值指标'
      return
    }
    if (!groupA.value || !groupB.value || groupA.value === groupB.value) {
      errorMsg.value = '请选择两个不同的比较组'
      return
    }
    Object.assign(payload, {
      group_col: props.groupCol,
      selected_groups: [groupA.value, groupB.value],
      metric: metric.value,
    })
  } else if (mode.value === 'paired') {
    if (!metricA.value || !metricB.value) {
      errorMsg.value = '请选择两个配对数值列'
      return
    }
    if (metricA.value === metricB.value) {
      errorMsg.value = '配对列 A 与 B 必须不同'
      return
    }
    Object.assign(payload, { metric_a: metricA.value, metric_b: metricB.value })
  } else {
    if (!metric.value) {
      errorMsg.value = '请选择单样本数值指标'
      return
    }
    if (!Number.isFinite(Number(testValue.value))) {
      errorMsg.value = '请输入有效的目标基准值 μ0'
      return
    }
    Object.assign(payload, { metric: metric.value, test_value: Number(testValue.value) })
  }

  loading.value = true
  const serial = ++requestSerial
  const requestDatasetKey = props.datasetKey
  try {
    const response = await runTTestAnalysis(payload)
    if (serial !== requestSerial || requestDatasetKey !== props.datasetKey) return
    result.value = response
    emit('result', response)
  } catch (error) {
    if (serial !== requestSerial || requestDatasetKey !== props.datasetKey) return
    result.value = null
    emit('result', null)
    errorMsg.value = error.message || 'T 检验请求失败'
  } finally {
    if (serial === requestSerial) loading.value = false
  }
}

watch(
  () => props.groups,
  normalizeGroupSelection,
  { deep: true, immediate: true }
)

watch(
  () => [props.fileId, props.groupCol, ...(props.groups || [])],
  () => clearResult()
)

watch(
  () => props.datasetKey,
  () => {
    requestSerial += 1
    mode.value = 'independent'
    alternative.value = 'two-sided'
    alpha.value = 0.05
    metric.value = ''
    metricA.value = ''
    metricB.value = ''
    groupA.value = ''
    groupB.value = ''
    testValue.value = 0
    loading.value = false
    clearResult()
    normalizeGroupSelection()
  }
)

watch(metricColumns, (columns) => {
  const valid = new Set(columns)
  if (metric.value && !valid.has(metric.value)) metric.value = ''
  if (metricA.value && !valid.has(metricA.value)) metricA.value = ''
  if (metricB.value && !valid.has(metricB.value)) metricB.value = ''
})

watch(
  () => [props.datasetKey, props.columnsInfo, props.groupCol, (props.groups || []).join('\u0000')],
  () => {
    const preset = suggestPanelPreset('ttest', props.columnsInfo, props.groupCol, props.groups)
    metric.value = firstEmptyValue(metric.value, preset.metric)
    metricA.value = firstEmptyValue(metricA.value, preset.metricA)
    metricB.value = firstEmptyValue(metricB.value, preset.metricB)
    groupA.value = firstEmptyValue(groupA.value, preset.groupA)
    groupB.value = firstEmptyValue(groupB.value, preset.groupB)
  },
  { immediate: true }
)

defineExpose({ runAnalysis })
</script>
