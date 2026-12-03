<template>
  <div class="flex items-start gap-4">
    <aside
      class="sticky top-[72px] hidden max-h-[calc(100vh-88px)] shrink-0 flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:flex"
      :class="railCollapsed ? 'w-14' : 'w-[240px]'"
      data-testid="method-rail"
    >
      <div class="flex h-12 items-center justify-between border-b border-slate-100 px-3">
        <div v-if="!railCollapsed" class="min-w-0">
          <p class="text-xs font-bold text-slate-900">分析方法</p>
          <p class="truncate text-[10px] text-slate-400">9 个科研工作台</p>
        </div>
        <button
          type="button"
          class="grid h-8 w-8 shrink-0 place-items-center rounded-lg border border-slate-200 text-slate-500 transition hover:border-indigo-200 hover:bg-indigo-50 hover:text-indigo-700"
          :title="railCollapsed ? '展开方法栏' : '折叠方法栏'"
          @click="railCollapsed = !railCollapsed"
        >
          {{ railCollapsed ? '»' : '«' }}
        </button>
      </div>

      <div v-if="!railCollapsed" class="border-b border-slate-100 bg-slate-50/70 px-3 py-3">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">默认分析</span>
          <span class="h-1.5 w-1.5 rounded-full" :class="defaultAnalysisError ? 'bg-rose-500' : defaultAnalysisLoading ? 'bg-amber-500 animate-pulse' : defaultAnalysis ? 'bg-emerald-500' : 'bg-slate-300'"></span>
        </div>
        <p v-if="defaultAnalysisLoading" class="mt-2 text-[11px] text-indigo-700">正在分析字段与分组…</p>
        <p v-else-if="defaultAnalysisError" class="mt-2 line-clamp-2 text-[11px] text-rose-700">{{ defaultAnalysisError }}</p>
        <div v-else-if="defaultAnalysis" class="mt-2 grid grid-cols-2 gap-1.5 text-[10px]">
          <span class="rounded bg-white px-2 py-1 text-slate-600">行 <b class="tabular-nums text-slate-900">{{ fmtInt(defaultAnalysis.rows) }}</b></span>
          <span class="rounded bg-white px-2 py-1 text-slate-600">数值 <b class="tabular-nums text-indigo-700">{{ defaultAnalysis.column_types?.numeric?.length ?? 0 }}</b></span>
          <span class="rounded bg-white px-2 py-1 text-slate-600">时间 <b class="tabular-nums text-cyan-700">{{ defaultAnalysis.column_types?.datetime?.length ?? 0 }}</b></span>
          <span class="rounded bg-white px-2 py-1 text-slate-600">分组 <b class="tabular-nums text-amber-700">{{ defaultAnalysis.column_types?.categorical?.length ?? 0 }}</b></span>
        </div>
        <p v-else class="mt-2 text-[11px] text-slate-400">等待数据集就绪</p>
      </div>

      <nav class="min-h-0 flex-1 space-y-4 overflow-y-auto px-2.5 py-3" aria-label="统计方法">
        <section v-for="group in analysisGroups" :key="group.key">
          <p v-if="!railCollapsed" class="mb-1.5 px-2 text-[10px] font-bold uppercase tracking-[0.14em] text-slate-400">{{ group.label }}</p>
          <div class="space-y-1">
            <button
              v-for="mode in group.modes"
              :key="mode.key"
              type="button"
              class="group flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left transition"
              :class="activeMode === mode.key ? 'bg-indigo-50 text-indigo-800 ring-1 ring-indigo-200' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'"
              :title="railCollapsed ? mode.label : ''"
              @click="switchMode(mode.key)"
            >
              <span class="grid h-6 w-6 shrink-0 place-items-center rounded-md text-[11px] font-black" :class="activeMode === mode.key ? 'bg-indigo-700 text-white' : 'bg-slate-100 text-slate-500'">{{ mode.icon }}</span>
              <span v-if="!railCollapsed" class="min-w-0 flex-1">
                <span class="block truncate text-[11px] font-bold">{{ mode.label }}</span>
                <span class="mt-0.5 block truncate text-[9px] text-slate-400">{{ mode.desc }}</span>
              </span>
              <span v-if="results[mode.key]" class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" title="已运行">
                <span class="sr-only">已运行</span>
              </span>
            </button>
          </div>
        </section>
      </nav>

      <details v-if="!railCollapsed" class="border-t border-slate-100 px-3 py-3 text-[11px]">
        <summary class="cursor-pointer font-bold text-slate-700">选哪个检验？</summary>
        <div class="mt-2 space-y-1.5 text-slate-500">
          <button v-for="item in decisionGuide" :key="item.mode" type="button" class="block w-full rounded px-1.5 py-1 text-left hover:bg-indigo-50 hover:text-indigo-700" @click="switchMode(item.mode)">
            <b class="text-slate-700">{{ item.question }}</b><span class="block text-[10px]">→ {{ modeLabel(item.mode) }}</span>
          </button>
        </div>
      </details>
    </aside>

    <main class="min-w-0 flex-1 space-y-4">
      <section class="surface-card flex flex-wrap items-center gap-2 px-3 py-2.5">
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-2">
            <h3 class="text-sm font-bold text-slate-900">科研统计分析</h3>
            <span class="rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700">{{ activeModeLabel }}</span>
            <span v-if="selectedGroupCol" class="max-w-full rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[10px] font-semibold text-slate-600">
              子集：{{ selectedGroupCol }} · {{ selectedGroupsLabel }}
            </span>
            <span v-else class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-500">全样本（未附加分组筛选）</span>
          </div>
          <p v-if="defaultAnalysis?.warnings?.length" class="mt-1 line-clamp-1 text-[10px] text-amber-700">{{ defaultAnalysis.warnings[0] }}</p>
        </div>

        <details class="relative lg:hidden">
          <summary class="cursor-pointer list-none rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700">{{ activeModeLabel }} ▾</summary>
          <div class="absolute right-0 z-20 mt-1 w-52 rounded-lg border border-slate-200 bg-white p-1 shadow-xl">
            <button v-for="mode in analysisModes" :key="mode.key" type="button" class="block w-full rounded px-2 py-1.5 text-left text-[11px] hover:bg-indigo-50" @click="switchMode(mode.key)">{{ mode.label }}</button>
          </div>
        </details>
        <button v-if="hasGroupCandidates" type="button" class="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 hover:border-indigo-300 hover:text-indigo-700" @click="groupPanelCollapsed = !groupPanelCollapsed">
          {{ groupPanelCollapsed ? '展开子集' : '收起子集' }}
        </button>
        <button type="button" class="rounded-lg bg-indigo-700 px-3 py-1.5 text-[11px] font-bold text-white shadow-sm hover:bg-indigo-800" @click="emit('go-report')">生成报告</button>
      </section>

      <section v-if="hasGroupCandidates" class="surface-card overflow-hidden">
        <button type="button" class="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left" @click="groupPanelCollapsed = !groupPanelCollapsed">
          <span class="flex min-w-0 flex-wrap items-center gap-2">
            <span class="text-[11px] font-bold text-slate-700">分组子集</span>
            <span class="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">{{ selectedGroupCol }} · {{ selectedGroups.length }} / {{ currentAllGroups.length }} 组</span>
          </span>
          <span class="text-[10px] font-bold text-slate-400">{{ groupPanelCollapsed ? '展开' : '收起' }}</span>
        </button>

        <div v-show="!groupPanelCollapsed" class="space-y-3 border-t border-slate-100 p-3">
          <div class="grid gap-2 sm:grid-cols-[220px_minmax(0,1fr)]">
            <select v-model="selectedGroupCol" class="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700" @change="onGroupColChange">
              <option value="">全样本（不使用分组筛选）</option>
              <option v-for="gCol in availableGroupCols" :key="gCol" :value="gCol">{{ gCol }} · {{ (groupCandidates[gCol] || []).length }} 组</option>
            </select>
            <div class="flex min-w-0 flex-wrap items-center gap-1.5">
              <button type="button" class="rounded border border-slate-200 bg-white px-2 py-1 text-[10px] font-semibold text-slate-600" @click="selectAllGroups">全选</button>
              <button type="button" class="rounded border border-slate-200 bg-white px-2 py-1 text-[10px] font-semibold text-slate-600" @click="invertGroupSelection">反选</button>
              <button type="button" class="rounded border border-slate-200 bg-white px-2 py-1 text-[10px] font-semibold text-slate-600" @click="clearGroupSelection">清空</button>
              <input v-model="groupSearchQuery" type="search" placeholder="搜索组名" class="min-w-28 flex-1 rounded border border-slate-200 px-2 py-1 text-[10px]" />
            </div>
          </div>
          <div v-if="prefixShortcuts.length" class="flex flex-wrap gap-1.5">
            <button v-for="item in prefixShortcuts" :key="item.prefix" type="button" class="rounded-full border px-2 py-1 text-[10px] font-semibold" :class="isPrefixActive(item.prefix) ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-indigo-200 bg-white text-indigo-700'" @click="selectByPrefix(item.prefix)">仅选 {{ item.prefix }} · {{ item.count }}</button>
          </div>
          <div class="flex max-h-32 flex-wrap gap-1.5 overflow-y-auto">
            <label v-for="grp in filteredGroupsForDisplay" :key="grp" class="flex min-h-7 max-w-full items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] font-semibold" :class="selectedGroupsSet.has(grp) ? 'border-indigo-300 bg-indigo-50 text-indigo-900' : 'border-slate-200 bg-white text-slate-600'">
              <input type="checkbox" :checked="selectedGroupsSet.has(grp)" class="h-3 w-3 accent-indigo-600" @change="toggleGroup(grp)" />
              <span class="whitespace-normal break-words">{{ grp }}</span>
            </label>
          </div>
        </div>
      </section>

      <StatsVerdictBanner v-if="activeVerdict" v-bind="activeVerdict" />

      <RegressionPanel v-show="activeMode === 'regression'" :file-id="fileId" :group-col="effectiveGroupCol" :groups="effectiveGroups" :metric-columns="metricColumns" :columns-info="columnsInfo" :dataset-key="datasetKey" :is-active="isActive && activeMode === 'regression'" @result="(res) => onPanelResult('regression', res)" />
      <DifferencePanel v-show="activeMode === 'difference'" :file-id="fileId" :group-col="effectiveGroupCol" :groups="effectiveGroups" :metric-columns="metricColumns" :dataset-key="datasetKey" :is-active="isActive && activeMode === 'difference'" @result="(res) => onPanelResult('difference', res)" />
      <CorrelationPanel v-show="activeMode === 'correlation'" :file-id="fileId" :group-col="effectiveGroupCol" :groups="effectiveGroups" :metric-columns="metricColumns" :dataset-key="datasetKey" :is-active="isActive && activeMode === 'correlation'" @result="(res) => onPanelResult('correlation', res)" />
      <PcaPanel v-show="activeMode === 'pca'" :file-id="fileId" :group-col="effectiveGroupCol" :groups="effectiveGroups" :metric-columns="metricColumns" :dataset-key="datasetKey" :is-active="isActive && activeMode === 'pca'" @result="(res) => onPanelResult('pca', res)" />
      <DistributionPanel v-show="activeMode === 'distribution'" :file-id="fileId" :columns-info="columnsInfo" :group-col="effectiveGroupCol" :groups="effectiveGroups" :dataset-key="datasetKey" :active="isActive && activeMode === 'distribution'" @result="(res) => onPanelResult('distribution', res)" />
      <TTestPanel v-show="activeMode === 'ttest'" :file-id="fileId" :columns-info="columnsInfo" :group-col="effectiveGroupCol" :groups="effectiveGroups" :dataset-key="datasetKey" :active="isActive && activeMode === 'ttest'" @result="(res) => onPanelResult('ttest', res)" />
      <ContingencyPanel v-show="activeMode === 'contingency'" :file-id="fileId" :columns-info="columnsInfo" :group-col="effectiveGroupCol" :groups="effectiveGroups" :dataset-key="datasetKey" :active="isActive && activeMode === 'contingency'" @result="(res) => onPanelResult('contingency', res)" />
      <TwoWayAnovaPanel v-show="activeMode === 'twoway'" :file-id="fileId" :columns-info="columnsInfo" :group-col="effectiveGroupCol" :groups="effectiveGroups" :dataset-key="datasetKey" :active="isActive && activeMode === 'twoway'" @result="(res) => onPanelResult('twoway', res)" />
      <LogisticPanel v-show="activeMode === 'logistic'" :file-id="fileId" :columns-info="columnsInfo" :group-col="effectiveGroupCol" :groups="effectiveGroups" :dataset-key="datasetKey" :active="isActive && activeMode === 'logistic'" @result="(res) => onPanelResult('logistic', res)" />
    </main>
  </div>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from 'vue'
import RegressionPanel from './RegressionPanel.vue'
import DifferencePanel from './DifferencePanel.vue'
import CorrelationPanel from './CorrelationPanel.vue'
import PcaPanel from './PcaPanel.vue'
import DistributionPanel from './DistributionPanel.vue'
import TTestPanel from './TTestPanel.vue'
import ContingencyPanel from './ContingencyPanel.vue'
import TwoWayAnovaPanel from './TwoWayAnovaPanel.vue'
import LogisticPanel from './LogisticPanel.vue'
import StatsVerdictBanner from './StatsVerdictBanner.vue'
import { fmtInt, fmtNum, fmtP } from './shared/statsFormat.js'

const props = defineProps({
  fileId: { type: String, required: true },
  columnsInfo: { type: Array, default: () => [] },
  groupCandidates: { type: Object, default: () => ({}) },
  cleanVersion: { type: Number, default: 0 },
  datasetKey: { type: String, default: '' },
  isActive: { type: Boolean, default: false },
  defaultAnalysis: { type: Object, default: null },
  defaultAnalysisLoading: { type: Boolean, default: false },
  defaultAnalysisError: { type: String, default: '' },
})

const emit = defineEmits(['stats-updated', 'go-report'])

const analysisGroups = [
  { key: 'basic', label: '基础探索与检验', modes: [
    { key: 'distribution', icon: 'D', label: '分布与正态诊断', desc: '直方图 · Q-Q · 偏峰度' },
    { key: 'ttest', icon: 'T', label: 'T 检验工作台', desc: '独立 · 配对 · 单样本' },
    { key: 'contingency', icon: 'χ', label: '列联表与卡方', desc: 'χ² · Yates · Fisher' },
  ] },
  { key: 'multigroup', label: '多组与多维', modes: [
    { key: 'difference', icon: 'Δ', label: '组间差异与效应量', desc: 'ANOVA · Welch · Dunn' },
    { key: 'twoway', icon: '×', label: '双因素 ANOVA', desc: '主效应 · 交互作用' },
    { key: 'pca', icon: 'P', label: 'PCA 降维与载荷', desc: '解释率 · 载荷 · 得分' },
  ] },
  { key: 'modeling', label: '相关与建模', modes: [
    { key: 'correlation', icon: 'r', label: '深度相关性分析', desc: 'Pearson · Spearman' },
    { key: 'regression', icon: 'R²', label: '回归与 R² 分析', desc: 'OLS · VIF · 拟合' },
    { key: 'logistic', icon: 'L', label: '二分类逻辑回归', desc: 'OR · ROC · AUC' },
  ] },
]
const analysisModes = analysisGroups.flatMap((group) => group.modes)
const decisionGuide = [
  { question: '2 组均值对比', mode: 'ttest' },
  { question: '≥3 组均值对比', mode: 'difference' },
  { question: '分类 × 分类', mode: 'contingency' },
  { question: '2 个实验因子', mode: 'twoway' },
  { question: '多个数值变量降维', mode: 'pca' },
]

const activeMode = ref('distribution')
const railCollapsed = ref(false)
const groupPanelCollapsed = ref(true)
const selectedGroupCol = ref('')
const selectedGroups = ref([])
const groupSearchQuery = ref('')
const results = reactive({ regression: null, difference: null, correlation: null, pca: null, distribution: null, ttest: null, contingency: null, twoway: null, logistic: null })

const availableGroupCols = computed(() => Object.keys(props.groupCandidates || {}))
const availableGroupColsKey = computed(() => availableGroupCols.value.join('\u0000'))
const hasGroupCandidates = computed(() => availableGroupCols.value.length > 0)
const metricColumns = computed(() => (props.columnsInfo || []).filter((c) => c.suggested_role === 'numeric').map((c) => c.name))
const currentAllGroups = computed(() => (selectedGroupCol.value ? props.groupCandidates?.[selectedGroupCol.value] || [] : []))
const selectedGroupsSet = computed(() => new Set(selectedGroups.value))
const filteredGroupsForDisplay = computed(() => {
  const keyword = groupSearchQuery.value.trim().toLowerCase()
  return keyword ? currentAllGroups.value.filter((g) => String(g).toLowerCase().includes(keyword)) : currentAllGroups.value
})
const effectiveGroupCol = computed(() => selectedGroupCol.value)
const effectiveGroups = computed(() => (selectedGroupCol.value ? selectedGroups.value : []))
const selectedGroupsLabel = computed(() => selectedGroups.value.length ? `已选 ${selectedGroups.value.length} 组` : '全部分组')
const activeModeLabel = computed(() => modeLabel(activeMode.value))
const prefixShortcuts = computed(() => {
  if (currentAllGroups.value.length < 2) return []
  const counts = new Map()
  for (const name of currentAllGroups.value) {
    const match = String(name).match(/^[A-Za-z\u4e00-\u9fa5]{2,6}/)
    if (match) counts.set(match[0], (counts.get(match[0]) || 0) + 1)
  }
  return Array.from(counts, ([prefix, count]) => ({ prefix, count })).filter((item) => item.count >= 2).slice(0, 6)
})

function modeLabel(key) {
  return analysisModes.find((item) => item.key === key)?.label || key
}

function firstFinite(...values) {
  return values.find((value) => Number.isFinite(Number(value)) && value !== null && value !== undefined)
}

const activeVerdict = computed(() => {
  const value = results[activeMode.value]
  if (!value) return null
  if (value.error_detail) return { status: 'warning', title: '当前方法未能完成', detail: value.error_detail, badge: activeModeLabel.value }
  const mode = activeMode.value
  let pValue
  let title
  let detail
  let status = 'info'
  if (mode === 'ttest') {
    pValue = firstFinite(value.parametric?.p_value, value.nonparametric?.p_value)
    title = pValue != null && pValue < 0.05 ? '两组差异具有统计学意义' : '两组差异未达到统计显著'
    detail = `${value.parametric?.method || 'T 检验'} · ${value.parametric?.statistic_name || 't'} = ${fmtNum(value.parametric?.statistic, 3)} · p = ${fmtP(pValue)}`
  } else if (mode === 'difference') {
    const primary = value.welch_anova || value.anova || value.kruskal || {}
    pValue = firstFinite(primary.p_value)
    title = pValue != null && pValue < 0.05 ? '组间整体差异显著' : '组间整体差异未达到显著'
    detail = `整体检验 p = ${fmtP(pValue)} · ${value.assumptions?.recommendation || '已检查检验前提'}`
  } else if (mode === 'contingency') {
    const primary = value.primary_test || {}
    pValue = firstFinite(primary.p_value)
    title = pValue != null && pValue < 0.05 ? '分类变量之间存在关联' : '未发现显著分类关联'
    detail = `${primary.method || '列联表检验'} · χ² = ${fmtNum(primary.statistic, 3)} · p = ${fmtP(pValue)} · V = ${fmtNum(value.cramers_v, 3)}`
  } else if (mode === 'twoway') {
    const terms = Array.isArray(value.anova) ? value.anova : []
    const interaction = terms.find((item) => item.term === 'interaction') || terms[0]
    pValue = firstFinite(interaction?.p_value)
    title = pValue != null && pValue < 0.05 ? '实验因子效应显著' : '实验因子效应未达到显著'
    detail = `交互作用 F = ${fmtNum(interaction?.f_stat, 3)} · p = ${fmtP(pValue)} · ηp² = ${fmtNum(interaction?.partial_eta_sq, 3)}`
  } else if (mode === 'distribution') {
    const first = (value.results || []).find((item) => !item.error_detail) || {}
    pValue = firstFinite(first.normality?.p_value)
    status = pValue != null && pValue < 0.05 ? 'warning' : 'nonsignificant'
    title = pValue != null && pValue < 0.05 ? `${first.metric || '指标'}偏离正态分布` : `${first.metric || '指标'}未拒绝正态性`
    detail = `偏度 ${fmtNum(first.skewness, 3)} · 峰度 ${fmtNum(first.kurtosis, 3)} · Shapiro p = ${fmtP(pValue)}`
  } else if (mode === 'correlation') {
    const pair = value.top_pairs?.[0] || {}
    pValue = firstFinite(pair.p_value)
    title = value.top_pairs?.length ? '发现可解释的相关结构' : '未发现足够强的相关对'
    detail = pair.variable_a ? `${pair.variable_a} ↔ ${pair.variable_b} · r = ${fmtNum(pair.r, 3)} · p = ${fmtP(pValue)}` : '强相关对不足'
  } else if (mode === 'regression') {
    const model = value.multiple?.model || {}
    pValue = firstFinite(model.p_value, model.f_p_value)
    title = Number(model.r_squared || 0) >= 0.5 ? '模型解释了较多变异性' : '模型解释力有限'
    detail = `R² = ${fmtNum(model.r_squared, 3)} · 调整 R² = ${fmtNum(model.adj_r_squared, 3)} · p = ${fmtP(pValue)}`
  } else if (mode === 'pca') {
    const first = value.components_summary?.[0] || {}
    title = '主成分结构已完成提取'
    detail = `PC1 解释 ${fmtNum(Number(first.explained_variance_ratio) * 100, 1)}% · PC2 ${fmtNum(Number(value.components_summary?.[1]?.explained_variance_ratio) * 100, 1)}%`
  } else if (mode === 'logistic') {
    pValue = firstFinite(value.model?.llr_p)
    const auc = firstFinite(value.metrics?.auc, value.auc)
    title = auc != null && auc >= 0.7 ? '模型具有可用判别能力' : '模型判别能力有限'
    detail = `AUC = ${fmtNum(auc, 3)} · 伪 R² = ${fmtNum(value.model?.pseudo_r2, 3)} · LLR p = ${fmtP(pValue)}`
  }
  if (pValue != null) status = pValue < 0.05 ? 'significant' : 'nonsignificant'
  return { status, title: title || '分析已完成', detail: detail || '请查看下方统计表与图表。', badge: activeModeLabel.value }
})

function onGroupColChange() {
  selectedGroups.value = [...currentAllGroups.value]
  groupSearchQuery.value = ''
}
function isPrefixActive(prefix) {
  const matched = currentAllGroups.value.filter((g) => String(g).toLowerCase().startsWith(String(prefix).toLowerCase()))
  return matched.length > 0 && matched.length === selectedGroups.value.length && matched.every((g) => selectedGroupsSet.value.has(g))
}
function selectByPrefix(prefix) { selectedGroups.value = currentAllGroups.value.filter((g) => String(g).toLowerCase().startsWith(String(prefix).toLowerCase())) }
function selectAllGroups() { selectedGroups.value = [...currentAllGroups.value] }
function clearGroupSelection() { selectedGroups.value = [] }
function invertGroupSelection() { selectedGroups.value = currentAllGroups.value.filter((g) => !selectedGroupsSet.value.has(g)) }
function toggleGroup(grp) {
  selectedGroups.value = selectedGroupsSet.value.has(grp) ? selectedGroups.value.filter((g) => g !== grp) : [...selectedGroups.value, grp]
}
function onPanelResult(kind, payload) { results[kind] = payload; emit('stats-updated', snapshotResults()) }
function snapshotResults() { return Object.fromEntries(analysisModes.map((mode) => [mode.key, results[mode.key]])) }
function resetAllResults() { for (const mode of analysisModes) results[mode.key] = null; emit('stats-updated', snapshotResults()) }
function resetDatasetState() { selectedGroupCol.value = ''; selectedGroups.value = []; groupSearchQuery.value = ''; resetAllResults() }
function switchMode(mode) { activeMode.value = mode; nextTick(() => window.dispatchEvent(new Event('resize'))) }
function resizeCharts() { window.dispatchEvent(new Event('resize')) }

watch(() => props.fileId, () => { selectedGroupCol.value = ''; selectedGroups.value = []; resetAllResults() })
watch(() => props.datasetKey, resetDatasetState)
watch(() => props.isActive, async (value) => { if (value) { await nextTick(); window.dispatchEvent(new Event('resize')) } })
watch(availableGroupColsKey, (key, previousKey) => {
  if (!key) { selectedGroupCol.value = ''; selectedGroups.value = []; return }
  if (previousKey === undefined) { selectedGroupCol.value = availableGroupCols.value[0]; selectedGroups.value = [...currentAllGroups.value]; return }
  if (selectedGroupCol.value && !availableGroupCols.value.includes(selectedGroupCol.value)) { selectedGroupCol.value = ''; selectedGroups.value = [] }
}, { immediate: true })

defineExpose({ resizeCharts })
</script>
