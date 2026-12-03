<template>
  <div class="space-y-5">
    <!-- 配置区 -->
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-slate-900">组间差异与效应量分析 · 配置</h4>
          <p class="mt-0.5 text-xs text-slate-500">
            前提假设体检（Shapiro-Wilk / Levene）· ANOVA + η² · Kruskal-Wallis · FDR 校正两两比较 · Tukey HSD 字母标记
          </p>
        </div>
        <button type="button" :disabled="loading || !groupCol" class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-blue-600 text-white text-sm font-semibold shadow-sm hover:from-indigo-700 hover:to-blue-700 transition disabled:opacity-50 cursor-pointer" @click="runAnalysis">
          <svg v-if="loading" class="animate-spin h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <span>{{ loading ? '正在计算组间差异...' : '运行差异分析' }}</span>
        </button>
      </div>

      <div v-if="!groupCol" class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
        请先在上方「全局数据子集」中选择一个分组列，否则无法执行组间差异分析。
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-4 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">待比较数值指标</label>
          <select v-model="metric" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
            <option value="">-- 请选择数值指标 --</option>
            <option v-for="col in metricColumns" :key="col" :value="col">{{ col }}</option>
          </select>
          <p class="mt-1.5 text-xs text-slate-500">分组列：{{ groupCol || '未选择' }}</p>
        </div>

        <div class="lg:col-span-3 p-4 rounded-xl border border-slate-200 bg-slate-50/50">
          <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">对照组（可选）</label>
          <select v-model="controlGroup" class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
            <option value="">-- 不指定对照组 --</option>
            <option v-for="g in groups" :key="g" :value="g">{{ g }}</option>
          </select>
          <p class="mt-1.5 text-xs text-slate-500">指定后与其余各组做 FDR-BH 校正比较</p>
        </div>

        <div class="lg:col-span-5 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <div>
            <span class="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">检验模式</span>
            <div class="inline-flex rounded-lg border border-slate-300 bg-white p-0.5 w-full">
              <button v-for="opt in testModeOptions" :key="opt.value" type="button" class="flex-1 px-2 py-1.5 rounded-md text-[11px] font-semibold transition cursor-pointer" :class="testMode === opt.value ? 'bg-indigo-600 text-white shadow-2xs' : 'text-slate-600 hover:bg-slate-100'" @click="testMode = opt.value">
                {{ opt.label }}
              </button>
            </div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <span class="block text-[11px] text-slate-500 mb-1">柱状图标注</span>
              <select v-model="labelMode" class="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
                <option value="star">对照组星号 *</option>
                <option value="letter">Tukey 字母 a,b,c</option>
              </select>
            </div>
            <div>
              <span class="block text-[11px] text-slate-500 mb-1">排序方式</span>
              <select v-model="sortMode" class="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500">
                <option value="original">原始顺序</option>
                <option value="mean_desc">均值降序</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">{{ errorMsg }}</div>
    </section>

    <div v-if="result && result.error_detail" class="rounded-2xl border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
      <div class="font-bold">组间差异计算未完成</div>
      <p class="mt-1 text-xs leading-relaxed">{{ result.error_detail }}</p>
    </div>
    <div v-if="result && result.warnings && result.warnings.length" class="rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4">
      <div class="text-xs font-bold text-amber-800">数据体检提示</div>
      <ul class="mt-1.5 space-y-1 text-xs text-amber-700 list-disc list-inside">
        <li v-for="(w, i) in result.warnings" :key="i">{{ w }}</li>
      </ul>
    </div>

    <template v-if="result && !result.error_detail">
      <!-- 前提体检横幅 -->
      <section class="rounded-2xl border border-slate-200 bg-white shadow-sm p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h4 class="text-sm font-bold text-slate-900">前提假设体检</h4>
          <span class="text-[11px] px-2 py-0.5 rounded-full border" :class="result.test_mode_used === 'nonparametric' ? 'bg-violet-50 text-violet-700 border-violet-200' : 'bg-indigo-50 text-indigo-700 border-indigo-200'">
            实际采用：{{ result.test_mode_used === 'nonparametric' ? '非参数检验' : '参数检验' }}
          </span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div class="rounded-xl border px-4 py-3" :class="normalityClass">
            <div class="text-xs font-bold">Shapiro-Wilk 正态性检验</div>
            <p class="mt-1 text-xs leading-relaxed">{{ normalityConclusion }}</p>
            <p v-if="skippedGroups.length" class="mt-1 text-[11px] opacity-80">样本量不足跳过：{{ skippedGroups.join('、') }}</p>
          </div>
          <div class="rounded-xl border px-4 py-3" :class="leveneClass">
            <div class="text-xs font-bold">Levene 方差齐性检验</div>
            <p class="mt-1 text-xs leading-relaxed">
              F = {{ fmtNum(levene.stat, 3) }}，p = {{ fmtP(levene.p_value) }} → {{ levene.is_homogeneous ? '方差齐（p ≥ 0.05）' : '方差不齐（p &lt; 0.05）' }}
            </p>
            <p v-if="levene.note" class="mt-1 text-[11px] opacity-80">{{ levene.note }}</p>
          </div>
        </div>
        <div v-if="recommendation" class="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-800">
          <span class="font-bold">方法建议：</span>{{ recommendation }}
        </div>
      </section>

      <!-- 整体检验摘要条 -->
      <section class="rounded-2xl border border-slate-200 bg-white shadow-sm p-5">
        <h4 class="text-sm font-bold text-slate-900 mb-3">整体差异与效应量</h4>
        <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs font-semibold text-slate-500">ANOVA F 值</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(anova.f_stat, 3) }}</div>
            <div class="mt-1 text-[11px] text-slate-400">df = ({{ anova.df_between ?? '—' }}, {{ anova.df_within ?? '—' }})</div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs font-semibold text-slate-500">ANOVA p 值</div>
            <div class="mt-1 text-xl font-bold" :class="pValueClass(anova.p_value)">{{ fmtP(anova.p_value) }}</div>
            <div class="mt-1 text-[11px] text-slate-400">{{ significanceText(anova.p_value) }}</div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs font-semibold text-slate-500">效应量 η²</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(anova.eta_squared, 4) }}</div>
            <div class="mt-1 text-[11px] text-slate-500">分组解释了 {{ fmtPercent(anova.eta_squared, 1) }} 的变异（{{ effectSizeText }}）</div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
            <div class="text-xs font-semibold text-slate-500">Kruskal-Wallis H</div>
            <div class="mt-1 text-xl font-bold text-slate-900">{{ fmtNum(kruskal.h_stat, 3) }}</div>
            <div class="mt-1 text-[11px]" :class="pValueClass(kruskal.p_value)">p = {{ fmtP(kruskal.p_value) }} · {{ significanceText(kruskal.p_value) }}</div>
          </div>
        </div>
        <div
          v-if="welchAnova"
          class="mt-3 rounded-xl border px-4 py-3"
          :class="levene.is_homogeneous === false ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-slate-200 bg-slate-50 text-slate-700'"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="text-xs font-bold">
              Welch ANOVA{{ levene.is_homogeneous === false ? '（方差不齐时推荐参考）' : ' 对照结果' }}
            </div>
            <div class="text-xs font-semibold">
              F = {{ fmtNum(welchAnova.f_stat, 3) }} · p = {{ fmtP(welchAnova.p_value) }}
            </div>
          </div>
          <p class="mt-1 text-[11px] leading-relaxed">
            df = ({{ fmtNum(welchAnova.df_num, 3) }}, {{ fmtNum(welchAnova.df_denom, 3) }}) · {{ significanceText(welchAnova.p_value) }}
          </p>
          <p v-if="welchAnova.note" class="mt-1 text-[11px] leading-relaxed opacity-80">{{ welchAnova.note }}</p>
        </div>
      </section>

      <!-- 组间对比三线表 -->
      <StatsTable title="组间对比与显著性标记" :subtitle="tableSubtitle" :badge="`${rows.length} 组`" :columns="tableColumns" :rows="rows" csv-name="组间差异对比表">
        <template #cell="{ row, col, value }">
          <span :class="cellClass(row, col)">{{ value }}</span>
        </template>
      </StatsTable>

      <section v-if="dunnCld && dunnCld.available && result.test_mode_used === 'nonparametric'" class="rounded-2xl border border-slate-200 bg-white shadow-sm p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h4 class="text-sm font-bold text-slate-900">Dunn 非参数事后比较</h4>
            <p class="mt-0.5 text-xs text-slate-500">{{ dunnCld.note }}</p>
          </div>
          <span class="text-[11px] px-2 py-0.5 rounded-full border border-violet-200 bg-violet-50 text-violet-700">Tie 校正 + BH-FDR</span>
        </div>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="item in dunnCld.groups"
            :key="item.group"
            class="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700"
          >
            {{ item.group }}：{{ item.letters }}
          </span>
        </div>
        <StatsTable
          title="Dunn 两两比较明细"
          subtitle="p 值已做 Benjamini-Hochberg FDR 校正"
          :badge="`${dunnRows.length} 对`"
          :columns="dunnColumns"
          :rows="dunnRows"
          csv-name="Dunn非参数事后比较"
        />
      </section>

      <!-- 配套图 -->
      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <StatsChartCard title="组间均值柱状图（含 SD 误差棒）" :subtitle="barSubtitle" :option="barOption" png-name="组间均值柱状图" :active="props.isActive" :height="400" />
        <StatsChartCard title="箱线图 + 均值散点" subtitle="箱体基于 min / Q1 / 中位数 / Q3 / max 描述统计，散点为各组均值" :option="boxOption" png-name="组间箱线图" :active="props.isActive" :height="400" />
      </div>
    </template>

    <div v-else-if="!result" class="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center text-xs text-slate-400">
      选择分组列与待比较指标后点击「运行差异分析」，即可获得前提体检、效应量与事后两两比较结果。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { runDifferenceAnalysis } from '../../api/client.js'
import StatsTable from './StatsTable.vue'
import StatsChartCard from './StatsChartCard.vue'
import { fmtNum, fmtP, fmtPercent, pValueClass, significanceText, sigClass, sigText } from './shared/statsFormat.js'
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
const metric = ref('')
const controlGroup = ref('')
const testMode = ref('auto')
const labelMode = ref('star')
const sortMode = ref('original')
const result = ref(null)

const testModeOptions = [
  { value: 'auto', label: '自动推荐' },
  { value: 'parametric', label: '参数检验' },
  { value: 'nonparametric', label: '非参数检验' },
]

const metricColumns = computed(() => props.metricColumns || [])

const assumptions = computed(() => result.value?.assumptions || {})

const normality = computed(() => assumptions.value.normality || {})

const levene = computed(() => assumptions.value.levene || {})

const recommendation = computed(() => assumptions.value.recommendation || '')

const skippedGroups = computed(() => normality.value.skipped_groups || [])

const normalityPassedCount = computed(() => (normality.value.tests || []).filter((t) => t.is_normal === true).length)

const normalityTestedCount = computed(() => (normality.value.tests || []).filter((t) => t.is_normal !== null && t.is_normal !== undefined).length)

const normalityConclusion = computed(() => {
  if (!normalityTestedCount.value) return normality.value.note || '无有效分组可执行正态性检验（样本量不足）'
  const passedText = `${normalityTestedCount.value} 组中有 ${normalityPassedCount.value} 组通过正态性检验`
  return normality.value.all_normal === true ? `${passedText}（整体满足正态假设）` : `${passedText}（存在偏离正态的分组，建议参考非参数检验）`
})

const normalityClass = computed(() => {
  if (normality.value.all_normal === true) return 'border-emerald-200 bg-emerald-50 text-emerald-800'
  if (normality.value.all_normal === false) return 'border-amber-200 bg-amber-50 text-amber-800'
  return 'border-slate-200 bg-slate-50 text-slate-700'
})

const leveneClass = computed(() => {
  if (levene.value.is_homogeneous === true) return 'border-emerald-200 bg-emerald-50 text-emerald-800'
  if (levene.value.is_homogeneous === false) return 'border-amber-200 bg-amber-50 text-amber-800'
  return 'border-slate-200 bg-slate-50 text-slate-700'
})

const anova = computed(() => result.value?.anova || {})

const kruskal = computed(() => result.value?.kruskal || {})

const welchAnova = computed(() => result.value?.welch_anova || null)

const dunnCld = computed(() => result.value?.dunn_cld || null)

const effectSizeText = computed(() => {
  const eta = anova.value.eta_squared
  if (eta === null || eta === undefined) return '无法计算'
  const value = Number(eta)
  if (value >= 0.14) return '大效应'
  if (value >= 0.06) return '中等效应'
  if (value >= 0.01) return '小效应'
  return '效应微弱'
})

const rows = computed(() => {
  const data = result.value
  if (!data) return []
  const posthocMap = new Map((data.posthoc?.comparisons || []).map((c) => [c.group, c]))
  const activeCld = data.test_mode_used === 'nonparametric' && data.dunn_cld?.available
    ? data.dunn_cld
    : data.cld
  const cldMap = new Map((activeCld?.groups || []).map((g) => [g.group, g]))
  const list = (data.descriptives || []).map((d) => {
    const posthocItem = posthocMap.get(d.group) || {}
    const cldItem = cldMap.get(d.group) || {}
    return {
      group: d.group,
      n: d.n,
      mean: d.mean,
      sd: d.sd,
      median: d.median,
      min: d.min,
      q1: d.q1,
      q3: d.q3,
      max: d.max,
      p_value: posthocItem.p_value ?? null,
      p_adj: posthocItem.p_adj ?? null,
      sig_label: posthocItem.sig_label ?? '',
      letters: cldItem.letters || '',
      is_control: data.control_group === d.group,
    }
  })
  if (sortMode.value === 'mean_desc') {
    list.sort((a, b) => {
      const left = a.mean === null || a.mean === undefined ? -Infinity : Number(a.mean)
      const right = b.mean === null || b.mean === undefined ? -Infinity : Number(b.mean)
      return right - left
    })
  }
  return list
})

const tableSubtitle = computed(() => {
  const data = result.value
  if (!data) return ''
  const parts = []
  parts.push(`指标 ${data.metric} · 分组列 ${data.group_col}`)
  if (data.control_group) parts.push(`对照组 ${data.control_group} · ${data.posthoc?.method || '两两比较'} · FDR-BH 校正`)
  else parts.push('未指定对照组，未执行两两比较')
  if (data.test_mode_used === 'nonparametric' && data.dunn_cld?.available) parts.push('Dunn 事后比较（Tie 校正 + BH-FDR）')
  else if (data.cld?.available === false && data.cld?.note) parts.push(`Tukey 字母：${data.cld.note}`)
  if (data.posthoc?.note) parts.push(data.posthoc.note)
  return parts.join(' · ')
})

const tableColumns = computed(() => [
  { key: 'group', label: '分组', align: 'left' },
  { key: 'n', label: 'n', format: (row) => (row.n === null || row.n === undefined ? '—' : String(row.n)) },
  { key: 'mean_sd', label: 'Mean ± SD', format: (row) => `${fmtNum(row.mean, 3)} ± ${fmtNum(row.sd, 3)}`, csv: (row) => `${row.mean ?? ''}±${row.sd ?? ''}` },
  { key: 'median', label: 'Median', format: (row) => fmtNum(row.median, 3) },
  { key: 'p_value', label: 'p 值（vs 对照）', format: (row) => (row.p_value === null || row.p_value === undefined ? '—' : fmtP(row.p_value)) },
  { key: 'p_adj', label: 'p_adj（FDR）', format: (row) => (row.p_adj === null || row.p_adj === undefined ? '—' : fmtP(row.p_adj)) },
  { key: 'sig_label', label: '显著性', align: 'center', format: (row) => sigText(row.sig_label) || '—' },
  {
    key: 'letters',
    label: result.value?.test_mode_used === 'nonparametric' && result.value?.dunn_cld?.available ? 'Dunn 字母' : 'Tukey 字母',
    align: 'center',
    format: (row) => row.letters || '—',
  },
])

const dunnRows = computed(() => dunnCld.value?.pairwise || [])

const dunnColumns = [
  { key: 'group1', label: '分组 1', align: 'left' },
  { key: 'group2', label: '分组 2', align: 'left' },
  { key: 'meandiff', label: '均值差（2 − 1）', format: (row) => fmtNum(row.meandiff, 4) },
  { key: 'p_adj', label: 'p_adj（BH-FDR）', format: (row) => fmtP(row.p_adj) },
  { key: 'sig_label', label: '显著性', align: 'center', format: (row) => sigText(row.sig_label) || '—' },
]

function cellClass(row, col) {
  if (col.key === 'p_value' || col.key === 'p_adj') return pValueClass(row[col.key])
  if (col.key === 'sig_label') return sigClass(row.sig_label)
  if (col.key === 'group') return row.is_control ? 'font-bold text-amber-700' : 'font-semibold text-slate-900'
  if (col.key === 'letters') return 'font-bold text-indigo-700'
  return ''
}

const chartGroups = computed(() => rows.value.map((r) => (r.is_control ? `${r.group}（对照）` : r.group)))

const barSubtitle = computed(() => {
  const mode = labelMode.value === 'star'
    ? '对照组显著性星号'
    : result.value?.test_mode_used === 'nonparametric'
      ? 'Dunn BH-FDR 字母标记'
      : 'Tukey HSD 字母标记'
  return `指标 ${result.value?.metric || ''} · 标注：${mode}`
})

function labelForRow(row) {
  if (labelMode.value === 'letter') return row.letters || ''
  if (!result.value?.control_group) return ''
  const label = sigText(row.sig_label)
  return label === 'ns' ? 'ns' : label
}

const barOption = computed(() => {
  const list = rows.value
  if (!list.length) return null
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (items) => {
        const idx = items[0].dataIndex
        const row = list[idx]
        const significance = sigText(row.sig_label)
        return `${row.group}<br/>n = ${row.n ?? '—'}<br/>Mean = ${fmtNum(row.mean, 4)}<br/>SD = ${fmtNum(row.sd, 4)}<br/>Median = ${fmtNum(row.median, 4)}${significance ? `<br/>显著性: ${significance}` : ''}${row.letters ? `<br/>字母: ${row.letters}` : ''}`
      },
    },
    grid: { left: 64, right: 32, top: 40, bottom: 72 },
    xAxis: {
      type: 'category',
      data: chartGroups.value,
      axisLabel: { fontSize: 10, interval: 0, rotate: chartGroups.value.length > 8 ? 40 : 0 },
    },
    yAxis: { type: 'value', name: result.value?.metric || '数值', nameTextStyle: { fontSize: 10 } },
    series: [
      {
        name: '均值',
        type: 'bar',
        barMaxWidth: 42,
        itemStyle: { color: 'rgba(79, 70, 229, 0.72)', borderRadius: [4, 4, 0, 0] },
        data: list.map((row) => ({
          value: row.mean,
          label: {
            show: Boolean(labelForRow(row)),
            position: 'top',
            fontSize: 11,
            fontWeight: 'bold',
            color: '#334155',
            formatter: labelForRow(row),
          },
        })),
      },
      {
        name: 'SD 误差棒',
        type: 'custom',
        z: 20,
        tooltip: { show: false },
        renderItem: (params, api) => {
          const index = api.value(0)
          const low = api.coord([index, api.value(1)])
          const high = api.coord([index, api.value(2)])
          const width = 7
          const style = { stroke: '#475569', lineWidth: 1.2 }
          return {
            type: 'group',
            children: [
              { type: 'line', shape: { x1: low[0], y1: low[1], x2: high[0], y2: high[1] }, style },
              { type: 'line', shape: { x1: low[0] - width, y1: low[1], x2: low[0] + width, y2: low[1] }, style },
              { type: 'line', shape: { x1: high[0] - width, y1: high[1], x2: high[0] + width, y2: high[1] }, style },
            ],
          }
        },
        data: list.map((row, index) => {
          const mean = Number.isFinite(Number(row.mean)) ? Number(row.mean) : 0
          const sd = Number.isFinite(Number(row.sd)) ? Number(row.sd) : 0
          return [index, mean - sd, mean + sd]
        }),
      },
    ],
  }
})

const boxOption = computed(() => {
  const list = rows.value
  if (!list.length) return null
  const boxData = list.map((row) => {
    const values = [row.min, row.q1, row.median, row.q3, row.max]
    return values.map((v) => (v === null || v === undefined ? null : Number(v)))
  })
  return {
    tooltip: { trigger: 'item' },
    grid: { left: 64, right: 32, top: 40, bottom: 72 },
    xAxis: {
      type: 'category',
      data: chartGroups.value,
      axisLabel: { fontSize: 10, interval: 0, rotate: chartGroups.value.length > 8 ? 40 : 0 },
    },
    yAxis: { type: 'value', name: result.value?.metric || '数值', nameTextStyle: { fontSize: 10 } },
    series: [
      {
        name: '箱线（min/Q1/中位/Q3/max）',
        type: 'boxplot',
        boxWidth: [8, 26],
        itemStyle: { color: 'rgba(99, 102, 241, 0.18)', borderColor: '#4f46e5', borderWidth: 1.2 },
        data: boxData,
      },
      {
        name: '组均值',
        type: 'scatter',
        symbolSize: 8,
        itemStyle: { color: '#e11d48' },
        data: list.map((row, index) => [index, row.mean]),
      },
    ],
  }
})

async function runAnalysis() {
  errorMsg.value = ''
  if (!props.fileId) {
    errorMsg.value = '缺少文件 ID，请重新上传数据'
    return
  }
  if (!props.groupCol) {
    errorMsg.value = '请先在「全局数据子集」中选择分组列'
    return
  }
  if (!metric.value) {
    errorMsg.value = '请选择待比较的数值指标'
    return
  }
  loading.value = true
  const requestDatasetKey = props.datasetKey
  try {
    const res = await runDifferenceAnalysis({
      file_id: props.fileId,
      group_col: props.groupCol,
      selected_groups: props.groups,
      metric: metric.value,
      control_group: controlGroup.value || null,
      test_mode: testMode.value,
    })
    if (requestDatasetKey !== props.datasetKey) return
    result.value = res
    emit('result', res)
  } catch (err) {
    if (requestDatasetKey !== props.datasetKey) return
    errorMsg.value = err.message || '组间差异分析失败，请稍后重试'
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
    metric.value = ''
    controlGroup.value = ''
    testMode.value = 'auto'
    labelMode.value = 'star'
    sortMode.value = 'original'
    result.value = null
    errorMsg.value = ''
    loading.value = false
    emit('result', null)
  }
)

watch(() => props.groups, (list) => {
  if (controlGroup.value && !list.includes(controlGroup.value)) controlGroup.value = ''
  const preset = suggestPanelPreset('difference', props.columnsInfo, props.groupCol, list)
  controlGroup.value = firstEmptyValue(controlGroup.value, preset.controlGroup)
})

watch(() => props.metricColumns, (cols) => {
  if (metric.value && !cols.includes(metric.value)) metric.value = ''
  const preset = suggestPanelPreset(
    'difference',
    props.columnsInfo || cols.map((name) => ({ name, suggested_role: 'numeric' })),
    props.groupCol,
    props.groups,
  )
  metric.value = firstEmptyValue(metric.value, preset.metric)
})

defineExpose({})
</script>
