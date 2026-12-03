<template>
  <div class="space-y-6">
    <!-- 工作台头部：模式切换 + 全局数据子集 -->
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div
        class="px-6 py-4 bg-gradient-to-r from-indigo-50/80 via-blue-50/40 to-white border-b border-slate-200 flex flex-wrap items-center justify-between gap-4"
      >
        <div class="flex items-center space-x-3">
          <div class="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3 3v18h18M7 15l4-6 4 3 5-8" />
            </svg>
          </div>
          <div>
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="text-base font-bold text-slate-900">专业统计分析工作台</h3>
              <span
                v-if="selectedGroupCol"
                class="text-xs font-medium px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200"
              >
                子集：{{ selectedGroupCol }} · {{ appliedGroupsText }}
              </span>
              <span v-else class="text-xs font-medium px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                全样本（未附加分组筛选）
              </span>
            </div>
            <p class="text-xs text-slate-500 mt-0.5">
              基础检验 · 多组与多维 · 相关与建模：9 个统计工作台共享同一数据子集
            </p>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button
            v-if="hasGroupCandidates"
            type="button"
            class="inline-flex items-center px-3.5 py-2 rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 text-xs font-semibold transition cursor-pointer"
            @click="groupPanelCollapsed = !groupPanelCollapsed"
          >
            <span>{{ groupPanelCollapsed ? '展开分组筛选 ▼' : '收起分组筛选 ▲' }}</span>
          </button>
          <button
            type="button"
            class="inline-flex items-center px-4 py-2 rounded-xl bg-violet-600 text-white text-xs font-semibold hover:bg-violet-700 transition shadow-sm cursor-pointer"
            @click="emit('go-report')"
          >
            <span>下一步：AI 诊断报告 →</span>
          </button>
        </div>
      </div>

      <!-- 九个分析模式：按基础检验、多组多维、相关建模三组导航 -->
      <div class="px-4 sm:px-6 py-4 space-y-4">
        <div v-for="group in analysisGroups" :key="group.key" class="space-y-2">
          <div class="flex items-center gap-2">
            <span class="text-[11px] font-bold uppercase tracking-wider text-slate-500">{{ group.label }}</span>
            <span class="h-px flex-1 bg-slate-200"></span>
          </div>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <button
              v-for="mode in group.modes"
              :key="mode.key"
              type="button"
              class="text-left rounded-xl border px-4 py-3 transition cursor-pointer"
              :class="
                activeMode === mode.key
                  ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-400 shadow-sm'
                  : 'border-slate-200 bg-white hover:border-indigo-200 hover:bg-slate-50'
              "
              @click="switchMode(mode.key)"
            >
              <div class="flex items-center justify-between">
                <span class="text-sm font-bold" :class="activeMode === mode.key ? 'text-indigo-700' : 'text-slate-800'">
                  {{ mode.label }}
                </span>
                <span
                  v-if="results[mode.key]"
                  class="text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-emerald-100 text-emerald-700"
                >
                  已运行
                </span>
              </div>
              <p class="mt-1 text-[11px] leading-snug" :class="activeMode === mode.key ? 'text-indigo-600' : 'text-slate-500'">
                {{ mode.desc }}
              </p>
            </button>
          </div>
        </div>
      </div>

      <div class="mx-4 sm:mx-6 mb-4 rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-2 text-xs">
            <span class="font-bold text-slate-700">默认分析概览</span>
            <span v-if="defaultAnalysisLoading" class="text-indigo-600">正在执行字段分类与默认检验…</span>
            <span v-else-if="defaultAnalysisError" class="text-rose-600">{{ defaultAnalysisError }}</span>
            <template v-else-if="defaultAnalysis">
              <span class="px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-700">
                分析行数：{{ defaultAnalysis.rows ?? '—' }}
              </span>
              <span class="px-2 py-0.5 rounded-full bg-blue-50 border border-blue-200 text-blue-700">
                数值列：{{ defaultAnalysis.column_types?.numeric?.length ?? 0 }}
              </span>
              <span class="px-2 py-0.5 rounded-full bg-cyan-50 border border-cyan-200 text-cyan-700">
                时间列：{{ defaultAnalysis.column_types?.datetime?.length ?? 0 }}
              </span>
              <span class="px-2 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-700">
                分组列：{{ defaultAnalysis.column_types?.categorical?.length ?? 0 }}
              </span>
            </template>
            <span v-else class="text-slate-500">等待数据集就绪</span>
          </div>
          <span class="text-[11px] text-slate-500">该结果会自动带入 AI 诊断报告</span>
        </div>
        <ul
          v-if="defaultAnalysis?.warnings?.length"
          class="mt-2 space-y-1 text-[11px] leading-relaxed text-amber-700"
        >
          <li v-for="warning in defaultAnalysis.warnings" :key="warning">• {{ warning }}</li>
        </ul>
      </div>
    </section>

    <!-- 共享的分组子集过滤器（可折叠） -->
    <section v-if="hasGroupCandidates" class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div
        class="px-6 py-3.5 bg-slate-50/70 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3 cursor-pointer"
        @click="groupPanelCollapsed = !groupPanelCollapsed"
      >
        <div class="flex flex-wrap items-center space-x-2">
          <span class="text-xs font-bold uppercase tracking-wider text-slate-700">全局数据子集（分组筛选）</span>
          <span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-800">
            {{ selectedGroupCol || '未选择分组列' }} · 已选 {{ selectedGroups.length }} / {{ currentAllGroups.length }} 组
          </span>
          <span class="text-[11px] text-slate-500">九个分析模式共用该子集，改动后需重新运行当前分析</span>
        </div>
        <span class="text-xs font-semibold text-slate-500">{{ groupPanelCollapsed ? '展开 ▼' : '收起 ▲' }}</span>
      </div>

      <div v-show="!groupPanelCollapsed" class="p-5 space-y-4">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50">
            <label class="block text-xs font-semibold uppercase tracking-wider text-slate-500">分组维度列</label>
            <select
              v-model="selectedGroupCol"
              class="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              @change="onGroupColChange"
            >
              <option value="">-- 不使用分组筛选（全样本） --</option>
              <option v-for="gCol in availableGroupCols" :key="gCol" :value="gCol">
                {{ gCol }} (共 {{ (groupCandidates[gCol] || []).length }} 个组)
              </option>
            </select>
            <p class="mt-1.5 text-xs text-slate-500">选择后可将分析限定在指定处理组子集内</p>
          </div>

          <div class="md:col-span-2 p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="text-xs font-bold uppercase tracking-wider text-slate-700">参与分析的组别</span>
              <div class="flex flex-wrap items-center gap-2">
                <div class="relative">
                  <input
                    v-model="groupSearchQuery"
                    type="text"
                    placeholder="搜索处理组名称..."
                    class="w-40 sm:w-52 rounded-lg border border-slate-300 bg-white pl-3 pr-7 py-1 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <button
                    v-if="groupSearchQuery"
                    type="button"
                    class="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 text-xs"
                    @click="groupSearchQuery = ''"
                  >
                    ×
                  </button>
                </div>
                <button
                  type="button"
                  class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer"
                  @click="selectAllGroups"
                >
                  全选 ({{ currentAllGroups.length }})
                </button>
                <button
                  type="button"
                  class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-xs font-medium text-slate-700 cursor-pointer"
                  @click="invertGroupSelection"
                >
                  反选
                </button>
                <button
                  type="button"
                  class="px-2.5 py-1 rounded-lg bg-white border border-slate-300 hover:bg-rose-50 hover:text-rose-600 hover:border-rose-200 text-xs font-medium text-slate-700 cursor-pointer"
                  @click="clearGroupSelection"
                >
                  清空
                </button>
              </div>
            </div>

            <div v-if="prefixShortcuts.length > 0" class="flex flex-wrap items-center gap-2">
              <span class="text-xs text-slate-500 font-medium">快捷前缀筛选：</span>
              <button
                v-for="item in prefixShortcuts"
                :key="item.prefix"
                type="button"
                class="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-xs font-semibold border transition cursor-pointer"
                :class="
                  isPrefixActive(item.prefix)
                    ? 'bg-indigo-600 text-white border-indigo-600 shadow-2xs'
                    : 'bg-white text-indigo-700 border-indigo-200 hover:bg-indigo-50'
                "
                @click="selectByPrefix(item.prefix)"
              >
                <span>仅选 {{ item.prefix }} ({{ item.count }})</span>
              </button>
            </div>

            <div class="max-h-44 overflow-y-auto pr-1 grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 gap-2">
              <label
                v-for="grp in filteredGroupsForDisplay"
                :key="grp"
                class="flex items-center space-x-2 px-2.5 py-1.5 rounded-lg border text-xs cursor-pointer transition select-none"
                :class="
                  selectedGroupsSet.has(grp)
                    ? 'bg-indigo-50/80 border-indigo-300 text-indigo-900 font-semibold'
                    : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'
                "
              >
                <input
                  type="checkbox"
                  :checked="selectedGroupsSet.has(grp)"
                  class="w-3.5 h-3.5 accent-indigo-600 rounded cursor-pointer shrink-0"
                  @change="toggleGroup(grp)"
                />
                <span class="truncate" :title="grp">{{ grp }}</span>
              </label>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 四个分析模式面板：v-show 保留各自结果与状态 -->
    <RegressionPanel
      v-show="activeMode === 'regression'"
      :file-id="fileId"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :metric-columns="metricColumns"
      :dataset-key="datasetKey"
      :is-active="isActive && activeMode === 'regression'"
      @result="(res) => onPanelResult('regression', res)"
    />

    <DifferencePanel
      v-show="activeMode === 'difference'"
      :file-id="fileId"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :metric-columns="metricColumns"
      :dataset-key="datasetKey"
      :is-active="isActive && activeMode === 'difference'"
      @result="(res) => onPanelResult('difference', res)"
    />

    <CorrelationPanel
      v-show="activeMode === 'correlation'"
      :file-id="fileId"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :metric-columns="metricColumns"
      :dataset-key="datasetKey"
      :is-active="isActive && activeMode === 'correlation'"
      @result="(res) => onPanelResult('correlation', res)"
    />

    <PcaPanel
      v-show="activeMode === 'pca'"
      :file-id="fileId"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :metric-columns="metricColumns"
      :dataset-key="datasetKey"
      :is-active="isActive && activeMode === 'pca'"
      @result="(res) => onPanelResult('pca', res)"
    />

    <DistributionPanel
      v-show="activeMode === 'distribution'"
      :file-id="fileId"
      :columns-info="columnsInfo"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :dataset-key="datasetKey"
      :active="isActive && activeMode === 'distribution'"
      @result="(res) => onPanelResult('distribution', res)"
    />

    <TTestPanel
      v-show="activeMode === 'ttest'"
      :file-id="fileId"
      :columns-info="columnsInfo"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :dataset-key="datasetKey"
      :active="isActive && activeMode === 'ttest'"
      @result="(res) => onPanelResult('ttest', res)"
    />

    <ContingencyPanel
      v-show="activeMode === 'contingency'"
      :file-id="fileId"
      :columns-info="columnsInfo"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :dataset-key="datasetKey"
      :active="isActive && activeMode === 'contingency'"
      @result="(res) => onPanelResult('contingency', res)"
    />

    <TwoWayAnovaPanel
      v-show="activeMode === 'twoway'"
      :file-id="fileId"
      :columns-info="columnsInfo"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :dataset-key="datasetKey"
      :active="isActive && activeMode === 'twoway'"
      @result="(res) => onPanelResult('twoway', res)"
    />

    <LogisticPanel
      v-show="activeMode === 'logistic'"
      :file-id="fileId"
      :columns-info="columnsInfo"
      :group-col="effectiveGroupCol"
      :groups="effectiveGroups"
      :dataset-key="datasetKey"
      :active="isActive && activeMode === 'logistic'"
      @result="(res) => onPanelResult('logistic', res)"
    />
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
  {
    key: 'basic',
    label: '基础探索与检验',
    modes: [
      { key: 'distribution', label: '分布与正态诊断', desc: '直方图 · Q-Q · 偏峰度 · Shapiro-Wilk' },
      { key: 'ttest', label: 'T 检验工作台', desc: '独立/配对/单样本 · 非参数对照 · 效应量' },
      { key: 'contingency', label: '列联表与卡方', desc: 'Pearson χ² · Yates · Fisher · Cramér V' },
    ],
  },
  {
    key: 'multigroup',
    label: '多组与多维',
    modes: [
      { key: 'difference', label: '组间差异与效应量', desc: 'ANOVA · Welch · Dunn · Tukey CLD' },
      { key: 'twoway', label: '双因素 ANOVA', desc: 'Type II/III 主效应 · 交互作用 · 边际均值' },
      { key: 'pca', label: 'PCA 降维与载荷', desc: '方差解释率 · PC1/PC2 分组散点' },
    ],
  },
  {
    key: 'modeling',
    label: '相关与建模',
    modes: [
      { key: 'correlation', label: '深度相关性分析', desc: 'r / r² / p 显著性矩阵 · Top 强相关对' },
      { key: 'regression', label: '回归与 R² 分析', desc: 'OLS 系数 · VIF 共线性 · 一元/二次拟合' },
      { key: 'logistic', label: '二分类逻辑回归', desc: 'OR 95% CI · 混淆矩阵 · ROC/AUC' },
    ],
  },
]
const analysisModes = analysisGroups.flatMap((group) => group.modes)

const activeMode = ref('regression')
const groupPanelCollapsed = ref(false)
const selectedGroupCol = ref('')
const selectedGroups = ref([])
const groupSearchQuery = ref('')

const results = reactive({
  regression: null,
  difference: null,
  correlation: null,
  pca: null,
  distribution: null,
  ttest: null,
  contingency: null,
  twoway: null,
  logistic: null,
})

const availableGroupCols = computed(() => Object.keys(props.groupCandidates || {}))
const availableGroupColsKey = computed(() => availableGroupCols.value.join('\u0000'))
const hasGroupCandidates = computed(() => availableGroupCols.value.length > 0)

const metricColumns = computed(() =>
  (props.columnsInfo || [])
    .filter((c) => c.suggested_role === 'numeric')
    .map((c) => c.name)
)

const currentAllGroups = computed(() => {
  if (!selectedGroupCol.value) return []
  return props.groupCandidates?.[selectedGroupCol.value] || []
})

const selectedGroupsSet = computed(() => new Set(selectedGroups.value))

const filteredGroupsForDisplay = computed(() => {
  const keyword = groupSearchQuery.value.trim().toLowerCase()
  if (!keyword) return currentAllGroups.value
  return currentAllGroups.value.filter((g) => String(g).toLowerCase().includes(keyword))
})

const effectiveGroupCol = computed(() => (selectedGroupCol.value ? selectedGroupCol.value : ''))

const effectiveGroups = computed(() => (selectedGroupCol.value ? selectedGroups.value : []))

const appliedGroupsText = computed(() => {
  if (!selectedGroupCol.value) return '全样本'
  if (!selectedGroups.value.length) return '全部分组'
  return `已选 ${selectedGroups.value.length} 组`
})

const prefixShortcuts = computed(() => {
  const names = currentAllGroups.value
  if (!Array.isArray(names) || names.length < 2) return []
  const counts = new Map()
  for (const name of names) {
    const match = String(name).match(/^[A-Za-z\u4e00-\u9fa5]{2,6}/)
    if (!match) continue
    const prefix = match[0]
    counts.set(prefix, (counts.get(prefix) || 0) + 1)
  }
  return Array.from(counts.entries())
    .filter(([, count]) => count >= 2)
    .map(([prefix, count]) => ({ prefix, count }))
    .sort((a, b) => b.count - a.count || a.prefix.localeCompare(b.prefix))
    .slice(0, 6)
})

function onGroupColChange() {
  selectedGroups.value = [...currentAllGroups.value]
  groupSearchQuery.value = ''
}

function matchesPrefix(grp, prefix) {
  return String(grp).toLowerCase().startsWith(String(prefix).toLowerCase())
}

function isPrefixActive(prefix) {
  const matched = currentAllGroups.value.filter((g) => matchesPrefix(g, prefix))
  return matched.length > 0 && matched.length === selectedGroups.value.length && matched.every((g) => selectedGroupsSet.value.has(g))
}

function selectByPrefix(prefix) {
  selectedGroups.value = currentAllGroups.value.filter((g) => matchesPrefix(g, prefix))
}

function selectAllGroups() {
  selectedGroups.value = [...currentAllGroups.value]
}

function clearGroupSelection() {
  selectedGroups.value = []
}

function invertGroupSelection() {
  selectedGroups.value = currentAllGroups.value.filter((g) => !selectedGroupsSet.value.has(g))
}

function toggleGroup(grp) {
  if (selectedGroupsSet.value.has(grp)) {
    selectedGroups.value = selectedGroups.value.filter((g) => g !== grp)
  } else {
    selectedGroups.value = [...selectedGroups.value, grp]
  }
}

function onPanelResult(kind, payload) {
  results[kind] = payload
  emit('stats-updated', snapshotResults())
}

function snapshotResults() {
  return Object.fromEntries(analysisModes.map((mode) => [mode.key, results[mode.key]]))
}

function resetAllResults() {
  for (const mode of analysisModes) results[mode.key] = null
  emit('stats-updated', snapshotResults())
}

function resetDatasetState() {
  selectedGroupCol.value = ''
  selectedGroups.value = []
  groupSearchQuery.value = ''
  resetAllResults()
}

function switchMode(mode) {
  activeMode.value = mode
  nextTick(() => {
    window.dispatchEvent(new Event('resize'))
  })
}

function resizeCharts() {
  window.dispatchEvent(new Event('resize'))
}

watch(
  () => props.fileId,
  () => {
    selectedGroupCol.value = ''
    selectedGroups.value = []
    resetAllResults()
  }
)

watch(
  () => props.datasetKey,
  () => {
    resetDatasetState()
  }
)

watch(
  () => props.isActive,
  async (value) => {
    if (!value) return
    await nextTick()
    window.dispatchEvent(new Event('resize'))
  }
)

watch(
  () => availableGroupColsKey.value,
  (key, previousKey) => {
    if (!key) {
      selectedGroupCol.value = ''
      selectedGroups.value = []
      return
    }
    if (previousKey === undefined) {
      selectedGroupCol.value = availableGroupCols.value[0]
      selectedGroups.value = [...currentAllGroups.value]
      return
    }
    if (selectedGroupCol.value && !availableGroupCols.value.includes(selectedGroupCol.value)) {
      selectedGroupCol.value = ''
      selectedGroups.value = []
    }
  },
  { immediate: true }
)

defineExpose({ resizeCharts })
</script>

