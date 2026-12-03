<template>
  <section class="stat-card overflow-hidden">
    <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3">
      <div class="min-w-0">
        <h4 class="truncate text-sm font-bold tracking-tight text-slate-900">{{ title }}</h4>
        <p v-if="subtitle" class="mt-0.5 truncate text-xs text-slate-500">{{ subtitle }}</p>
      </div>
      <div class="flex shrink-0 items-center gap-1.5">
        <button
          type="button"
          :disabled="!hasData"
          class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50/40 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
          @click="exportPng"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
          </svg>
          <span>导出高清 PNG</span>
        </button>
        <button
          type="button"
          :disabled="!hasData"
          class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50/40 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
          aria-label="全屏放大查看图表"
          @click="openFullscreen"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M8 3H3v5M16 3h5v5M8 21H3v-5M21 16v5h-5" />
          </svg>
          <span>全屏查看</span>
        </button>
        <button
          v-if="collapsible"
          type="button"
          class="inline-flex cursor-pointer items-center rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:bg-slate-50"
          @click="toggleCollapsed"
        >
          <span>{{ collapsed ? '展开图表 ▼' : '收起图表 ▲' }}</span>
        </button>
      </div>
    </div>

    <div v-show="!collapsed" class="relative px-2 pb-3 pt-2">
      <div ref="domRef" :style="{ width: '100%', height: height + 'px' }"></div>
      <div
        v-if="!hasData"
        class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center bg-white/85 text-xs text-slate-400"
      >
        <span>{{ emptyText }}</span>
      </div>
    </div>

    <Teleport to="body">
      <div
        v-if="fullscreenOpen"
        class="fixed inset-0 z-[1200] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm sm:p-6"
        role="presentation"
        @click.self="closeFullscreen"
      >
        <section
          class="flex h-[min(92vh,1000px)] w-[min(96vw,1600px)] flex-col overflow-hidden rounded-2xl border border-white/20 bg-white shadow-2xl"
          role="dialog"
          aria-modal="true"
          :aria-label="`${title}全屏查看`"
        >
          <header class="flex items-center justify-between gap-4 border-b border-slate-200 px-5 py-3">
            <div class="min-w-0">
              <h3 class="truncate text-base font-bold text-slate-900">{{ title }}</h3>
              <p v-if="subtitle" class="mt-0.5 truncate text-xs text-slate-500">{{ subtitle }}</p>
            </div>
            <div class="flex shrink-0 items-center gap-2">
              <button
                type="button"
                class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                @click="exportFullscreenPng"
              >
                导出高清 PNG
              </button>
              <button
                type="button"
                class="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-semibold text-slate-500 hover:bg-slate-50 hover:text-slate-900"
                aria-label="关闭全屏图表"
                @click="closeFullscreen"
              >
                ✕
              </button>
            </div>
          </header>
          <div ref="fullscreenDomRef" class="min-h-0 flex-1 px-3 py-3"></div>
        </section>
      </div>
    </Teleport>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { init } from '../../utils/echarts.js'
import { withSciChartDefaults } from '../../utils/chartTheme.js'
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
const fullscreenDomRef = ref(null)
const collapsed = ref(!props.defaultOpen)
const fullscreenOpen = ref(false)
const hasData = computed(() => Boolean(props.option))

let chart = null
let fullscreenChart = null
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
    ...withSciChartDefaults(base),
    backgroundColor: '#ffffff',
    toolbox: {
      ...BASE_TOOLBOX,
      ...toolbox,
      feature: { ...BASE_TOOLBOX.feature, ...(toolbox.feature || {}) },
    },
  }
}

function ensureChart() {
  if (!domRef.value) return null
  if (!chart) chart = init(domRef.value)
  return chart
}

function ensureFullscreenChart() {
  if (!fullscreenDomRef.value) return null
  if (!fullscreenChart) fullscreenChart = init(fullscreenDomRef.value)
  return fullscreenChart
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

function renderFullscreenChart() {
  if (!fullscreenOpen.value || !props.option) return
  const instance = ensureFullscreenChart()
  if (!instance) return
  instance.setOption(buildOption(), true)
  requestAnimationFrame(() => instance.resize())
}

function resize() {
  if (!chart) {
    renderChart()
  } else if (!collapsed.value) {
    chart.resize()
  }
  if (fullscreenChart && fullscreenOpen.value) fullscreenChart.resize()
}

function nextFrame() {
  return new Promise((resolve) => requestAnimationFrame(() => resolve()))
}

async function exportChart(instance) {
  if (!instance) return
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

async function exportPng() {
  if (!props.option) return
  if (collapsed.value) collapsed.value = false
  await nextTick()
  renderChart()
  await nextFrame()
  await exportChart(chart || ensureChart())
}

async function exportFullscreenPng() {
  renderFullscreenChart()
  await nextTick()
  await exportChart(fullscreenChart || ensureFullscreenChart())
}

async function openFullscreen() {
  if (!props.option) return
  fullscreenOpen.value = true
  await nextTick()
  renderFullscreenChart()
}

function closeFullscreen() {
  fullscreenOpen.value = false
  if (fullscreenChart) {
    fullscreenChart.dispose()
    fullscreenChart = null
  }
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

function handleKeydown(event) {
  if (event.key === 'Escape' && fullscreenOpen.value) closeFullscreen()
}

watch(
  () => props.option,
  async () => {
    await nextTick()
    renderChart()
    renderFullscreenChart()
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

watch(fullscreenOpen, (isOpen) => {
  if (typeof document === 'undefined') return
  document.body.style.overflow = isOpen ? 'hidden' : ''
})

onMounted(() => {
  window.addEventListener('resize', resize)
  window.addEventListener('keydown', handleKeydown)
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
  window.removeEventListener('keydown', handleKeydown)
  if (typeof document !== 'undefined') document.body.style.overflow = ''
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (chart) {
    chart.dispose()
    chart = null
  }
  if (fullscreenChart) {
    fullscreenChart.dispose()
    fullscreenChart = null
  }
})

defineExpose({
  resize,
  exportPng,
  openFullscreen,
  closeFullscreen,
  getInstance: () => chart,
  getFullscreenInstance: () => fullscreenChart,
})
</script>
