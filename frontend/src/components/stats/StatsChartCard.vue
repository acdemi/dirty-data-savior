<template>
  <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
    <div class="px-5 py-3 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100">
      <div class="min-w-0">
        <h4 class="text-sm font-bold text-slate-900 truncate">{{ title }}</h4>
        <p v-if="subtitle" class="mt-0.5 text-xs text-slate-500 truncate">{{ subtitle }}</p>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          :disabled="!hasData"
          class="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-[11px] font-semibold text-slate-700 hover:bg-slate-50 transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
          @click="exportPng"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
          </svg>
          <span>导出高清 PNG</span>
        </button>
        <button
          v-if="collapsible"
          type="button"
          class="inline-flex items-center px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-[11px] font-semibold text-slate-600 hover:bg-slate-50 transition cursor-pointer"
          @click="toggleCollapsed"
        >
          <span>{{ collapsed ? '展开图表 ▼' : '收起图表 ▲' }}</span>
        </button>
      </div>
    </div>

    <div v-show="!collapsed" class="relative px-2 pt-2 pb-3">
      <div ref="domRef" :style="{ width: '100%', height: height + 'px' }"></div>
      <div
        v-if="!hasData"
        class="absolute inset-0 flex flex-col items-center justify-center bg-white/85 text-xs text-slate-400 pointer-events-none"
      >
        <span>{{ emptyText }}</span>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { safeFileName, saveDataUrl } from './shared/statsFormat.js'

const props = defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  option: { type: Object, default: null },
  height: { type: Number, default: 340 },
  pngName: { type: String, default: 'chart' },
  collapsible: { type: Boolean, default: true },
  defaultOpen: { type: Boolean, default: true },
  active: { type: Boolean, default: true },
  emptyText: { type: String, default: '暂无图表数据，请先运行分析' },
})

const domRef = ref(null)
const collapsed = ref(!props.defaultOpen)
const hasData = computed(() => Boolean(props.option))

let chart = null
let resizeObserver = null

const BASE_TOOLBOX = {
  right: 4,
  top: 0,
  iconStyle: { borderColor: '#94a3b8' },
  feature: {
    saveAsImage: {
      title: '导出高清 PNG',
      pixelRatio: 3,
      backgroundColor: '#ffffff',
      excludeComponents: ['toolbox'],
    },
  },
}

function buildOption() {
  const base = props.option || {}
  const toolbox = base.toolbox || {}
  return {
    backgroundColor: '#ffffff',
    ...base,
    toolbox: {
      ...BASE_TOOLBOX,
      ...toolbox,
      feature: { ...BASE_TOOLBOX.feature, ...(toolbox.feature || {}) },
    },
  }
}

function ensureChart() {
  if (!domRef.value) return null
  if (!chart) chart = echarts.init(domRef.value)
  return chart
}

function renderChart() {
  if (collapsed.value) return
  const instance = ensureChart()
  if (!instance) return
  if (!props.option) {
    instance.clear()
    return
  }
  instance.setOption(buildOption(), true)
}

function resize() {
  if (!chart) {
    renderChart()
    return
  }
  if (collapsed.value) return
  chart.resize()
}

function nextFrame() {
  return new Promise((resolve) => requestAnimationFrame(() => resolve()))
}

async function exportPng() {
  if (!props.option) return
  if (collapsed.value) {
    collapsed.value = false
  }
  await nextTick()
  renderChart()
  const instance = chart || ensureChart()
  if (!instance) return
  await nextFrame()
  instance.resize()
  await nextFrame()
  const dataUrl = instance.getDataURL({
    type: 'png',
    pixelRatio: 3,
    backgroundColor: '#ffffff',
    excludeComponents: ['toolbox'],
  })
  saveDataUrl(dataUrl, `${safeFileName(props.pngName, 'chart')}_3xHD.png`)
}

function toggleCollapsed() {
  collapsed.value = !collapsed.value
  if (!collapsed.value) {
    nextTick(() => {
      renderChart()
      resize()
    })
  }
}

watch(
  () => props.option,
  async () => {
    await nextTick()
    renderChart()
    requestAnimationFrame(() => resize())
  },
  { deep: true }
)

watch(
  () => props.active,
  async (isActive) => {
    if (!isActive) return
    await nextTick()
    renderChart()
    requestAnimationFrame(() => resize())
  }
)

onMounted(() => {
  window.addEventListener('resize', resize)
  if (typeof ResizeObserver !== 'undefined' && domRef.value?.parentElement) {
    resizeObserver = new ResizeObserver(() => resize())
    resizeObserver.observe(domRef.value.parentElement)
  }
  nextTick(() => {
    renderChart()
    requestAnimationFrame(() => resize())
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', resize)
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (chart) {
    chart.dispose()
    chart = null
  }
})

defineExpose({ resize, exportPng, getInstance: () => chart })
</script>

