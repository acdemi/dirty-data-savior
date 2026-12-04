<template>
  <section class="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
    <header
      class="report-action-bar sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-5 py-3 backdrop-blur"
    >
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-700 text-white shadow-sm">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5l2 2h3a2 2 0 012 2v14a2 2 0 01-2 2z" />
            </svg>
          </span>
          <div>
            <h2 class="text-sm font-bold text-slate-900">诊断报告阅读器</h2>
            <p class="text-[11px] text-slate-500">零明细防幻觉摘要 · 论文级排版 · 安全渲染</p>
          </div>
          <span
            v-if="streaming"
            class="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700"
          >
            <span class="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-600"></span>
            正在生成
          </span>
          <span
            v-else-if="markdownText"
            class="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700"
          >
            <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
            </svg>
            已就绪
          </span>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div v-if="reportReady" class="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 p-1">
          <button
            type="button"
            class="report-tool-button"
            :class="copied ? '!border-emerald-300 !bg-emerald-50 !text-emerald-700' : ''"
            @click="copyMarkdown"
          >
            <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
            </svg>
            {{ copied ? '已复制' : '复制 MD' }}
          </button>
          <button type="button" class="report-tool-button" @click="exportMarkdownFile">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
            </svg>
            导出 MD
          </button>
          <button
            type="button"
            class="report-tool-button"
            :disabled="exportingBundle"
            @click="exportBundle"
          >
            <svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <path stroke-linecap="round" stroke-linejoin="round" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
            </svg>
            {{ exportingBundle ? '打包中…' : '导出 ZIP' }}
          </button>
        </div>
        <button
          type="button"
          :disabled="streaming"
          class="inline-flex items-center gap-1.5 rounded-lg bg-indigo-700 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-800 disabled:cursor-not-allowed disabled:opacity-50"
          @click="generateReport"
        >
          <svg v-if="streaming" class="h-4 w-4 animate-spin" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <svg v-else xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
          {{ streaming ? '生成中…' : markdownText ? '重新生成' : '生成报告' }}
        </button>
      </div>
    </header>

    <div
      v-if="errorMsg"
      class="mx-5 mt-4 flex items-start justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
      role="alert"
    >
      <span>{{ errorMsg }}</span>
      <button type="button" class="font-semibold text-rose-600 hover:text-rose-800" @click="errorMsg = ''">关闭</button>
    </div>

    <div
      v-if="markdownText || streaming"
      class="grid min-h-[560px] grid-cols-1 lg:grid-cols-[220px_minmax(0,1fr)]"
    >
      <aside
        v-if="tocItems.length"
        class="hidden border-r border-slate-200 bg-slate-50/70 px-3 py-5 lg:block"
      >
        <div class="sticky top-20 max-h-[calc(100vh-7rem)] overflow-y-auto">
          <p class="mb-3 px-2 text-[11px] font-bold uppercase tracking-widest text-slate-500">报告目录</p>
          <nav aria-label="报告目录">
            <ol class="space-y-1">
              <li v-for="item in tocTree" :key="item.id">
                <button
                  type="button"
                  class="toc-link"
                  :class="activeTocId === item.id ? 'toc-link-active' : ''"
                  @click="jumpToHeading(item.id)"
                >
                  {{ item.text }}
                </button>
                <ol v-if="item.children.length" class="ml-3 mt-1 space-y-1 border-l border-slate-200 pl-2">
                  <li v-for="child in item.children" :key="child.id">
                    <button
                      type="button"
                      class="toc-link toc-link-child"
                      :class="activeTocId === child.id ? 'toc-link-active' : ''"
                      @click="jumpToHeading(child.id)"
                    >
                      {{ child.text }}
                    </button>
                  </li>
                </ol>
              </li>
            </ol>
          </nav>
        </div>
      </aside>

      <main class="min-w-0 bg-white px-5 py-6 sm:px-8 lg:px-10">
        <div v-if="streaming && !markdownText" class="mx-auto max-w-3xl space-y-3">
          <div class="h-5 w-2/5 animate-pulse rounded bg-slate-100"></div>
          <div class="h-3 w-full animate-pulse rounded bg-slate-100"></div>
          <div class="h-3 w-5/6 animate-pulse rounded bg-slate-100"></div>
          <div class="h-24 w-full animate-pulse rounded-xl bg-slate-50"></div>
        </div>
        <div ref="readerRef" class="mx-auto max-w-3xl">
          <article class="markdown-body report-reader v-html-safe" v-html="renderedHtml"></article>
          <div v-if="streaming" class="mt-4 flex items-center gap-2 text-xs font-medium text-indigo-600">
            <span class="inline-block h-4 w-1.5 animate-pulse rounded-sm bg-indigo-600"></span>
            正在接收分析结果…
          </div>
        </div>
      </main>
    </div>

    <div v-else class="bg-slate-50/60 px-5 py-10 sm:px-8">
      <div class="mx-auto max-w-4xl">
        <div class="mb-6 text-center">
          <span class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-indigo-100 bg-white text-indigo-700 shadow-sm">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.7">
              <path stroke-linecap="round" stroke-linejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5l2 2h3a2 2 0 012 2v14a2 2 0 01-2 2z" />
            </svg>
          </span>
          <h2 class="mt-3 text-lg font-bold text-slate-900">准备生成一份可追溯的诊断报告</h2>
          <p class="mt-1 text-sm text-slate-500">报告只使用结构化摘要，不复制原始明细行。</p>
        </div>

        <div class="grid gap-3 sm:grid-cols-3">
          <div class="source-card">
            <span class="source-card-label">清洗审计</span>
            <strong class="source-card-value">{{ cleaningLogCount }}</strong>
            <span class="source-card-note">条可追溯步骤</span>
          </div>
          <div class="source-card">
            <span class="source-card-label">默认分析</span>
            <strong class="source-card-value">{{ analysisRowsLabel }}</strong>
            <span class="source-card-note">{{ analysisResult ? '字段语义已就绪' : '等待默认分析' }}</span>
          </div>
          <div class="source-card">
            <span class="source-card-label">深度统计</span>
            <strong class="source-card-value">{{ statsModeLabels.length }}</strong>
            <span class="source-card-note">个分析模块</span>
          </div>
        </div>

        <div v-if="statsModeLabels.length" class="mt-4 flex flex-wrap justify-center gap-1.5">
          <span v-for="label in statsModeLabels" :key="label" class="rounded-full border border-indigo-100 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700">
            {{ label }}
          </span>
        </div>
        <p class="mt-6 text-center text-xs text-slate-400">报告将包含数据限制、字段语义、假设检验、深度统计与异常排查建议。</p>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { renderMarkdown } from '../utils/renderMarkdown.js'
import { exportAnalysisBundle } from '../api/client.js'
import { extractMarkdownToc, flattenMarkdownToc } from '../utils/markdownToc.js'

const STREAM_FLUSH_MS = 100

const props = defineProps({
  fileId: { type: String, default: '' },
  datasetKey: { type: String, default: '' },
  filename: { type: String, required: true },
  cleanResult: { type: Object, default: null },
  analysisResult: { type: Object, default: null },
  statsSummary: { type: Object, default: null },
})

const statsModeLabels = computed(() => props.statsSummary?.included_modes || [])
const cleaningLogCount = computed(() => props.cleanResult?.logs?.length || 0)
const analysisRowsLabel = computed(() => {
  const rows = props.analysisResult?.rows ?? props.analysisResult?.filtered_rows
  return Number.isFinite(Number(rows)) ? `${Number(rows)} 行` : '—'
})

const streaming = ref(false)
const markdownText = ref('')
const errorMsg = ref('')
const copied = ref(false)
const exportingBundle = ref(false)
const activeTocId = ref('')
const readerRef = ref(null)

const reportReady = computed(() => Boolean(markdownText.value) && !streaming.value)
const renderedHtml = computed(() => renderMarkdown(markdownText.value))
const tocTree = computed(() => extractMarkdownToc(markdownText.value))
const tocItems = computed(() => flattenMarkdownToc(tocTree.value))

let abortController = null
let pendingMarkdown = ''
let flushTimer = null
let requestSerial = 0

watch(
  tocItems,
  (items) => {
    if (!items.some((item) => item.id === activeTocId.value)) {
      activeTocId.value = items[0]?.id || ''
    }
  },
  { immediate: true },
)

// 切换数据集时中断旧流、清除待渲染文本和报告内容。
watch(
  () => [props.filename, props.datasetKey],
  () => {
    cancelStream()
    pendingMarkdown = ''
    markdownText.value = ''
    errorMsg.value = ''
    activeTocId.value = ''
  },
)

function clearFlushTimer() {
  if (flushTimer !== null) {
    clearTimeout(flushTimer)
    flushTimer = null
  }
}

function flushMarkdown() {
  clearFlushTimer()
  markdownText.value = pendingMarkdown
}

function scheduleMarkdownFlush() {
  if (flushTimer !== null) return
  flushTimer = setTimeout(() => {
    flushTimer = null
    markdownText.value = pendingMarkdown
  }, STREAM_FLUSH_MS)
}

function cancelStream() {
  requestSerial += 1
  clearFlushTimer()
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  streaming.value = false
}

async function generateReport() {
  if (!props.analysisResult && !props.statsSummary) {
    errorMsg.value = '尚未获得分析摘要，请先完成默认分析或运行任意一个统计模块'
    return
  }

  cancelStream()
  const currentRequest = ++requestSerial
  pendingMarkdown = ''
  markdownText.value = ''
  streaming.value = true
  errorMsg.value = ''
  copied.value = false
  activeTocId.value = ''
  abortController = new AbortController()

  const payload = {
    filename: props.filename || 'dataset.csv',
    clean_logs: props.cleanResult?.logs || [],
    before_stats: props.cleanResult?.before_stats || null,
    after_stats: props.cleanResult?.after_stats || null,
    analysis_result: props.analysisResult,
    stats_summary: props.statsSummary,
  }

  try {
    const response = await fetch('/api/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: abortController.signal,
    })

    if (!response.ok) {
      let detail = `请求失败 (HTTP ${response.status})`
      try {
        const errorJson = await response.json()
        if (errorJson?.detail) detail = errorJson.detail
      } catch {
        // 响应体不是 JSON 时保留 HTTP 状态提示
      }
      throw new Error(detail)
    }
    if (!response.body) throw new Error('当前浏览器环境不支持 ReadableStream 流式读取')

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    while (true) {
      const { done, value } = await reader.read()
      if (currentRequest !== requestSerial) return
      if (done) break
      pendingMarkdown += decoder.decode(value, { stream: true })
      scheduleMarkdownFlush()
    }
    pendingMarkdown += decoder.decode()
    flushMarkdown()
  } catch (error) {
    if (error.name === 'AbortError' || currentRequest !== requestSerial) return
    errorMsg.value = error.message || '生成诊断报告时发生网络或服务异常，请稍后重试'
  } finally {
    if (currentRequest === requestSerial) {
      flushMarkdown()
      streaming.value = false
      abortController = null
    }
  }
}

function jumpToHeading(id) {
  activeTocId.value = id
  const headings = readerRef.value?.querySelectorAll('h2, h3') || []
  const target = Array.from(headings).find((heading) => heading.id === id)
  if (target && typeof target.scrollIntoView === 'function') {
    target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

async function copyMarkdown() {
  if (!markdownText.value) return
  try {
    await navigator.clipboard.writeText(markdownText.value)
    copied.value = true
    setTimeout(() => {
      copied.value = false
    }, 2200)
  } catch {
    errorMsg.value = '复制失败，浏览器可能禁用了剪贴板权限，请手动选择复制'
  }
}

function exportMarkdownFile() {
  if (!markdownText.value) return
  const baseName = (props.filename || 'dataset').replace(/\.[^/.]+$/, '')
  const blob = new Blob([markdownText.value], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${baseName}_分析报告.md`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

async function exportBundle() {
  if (!props.fileId || exportingBundle.value) return
  exportingBundle.value = true
  errorMsg.value = ''
  try {
    const response = await exportAnalysisBundle({
      file_id: props.fileId,
      filename: props.filename || 'dataset.csv',
      report_markdown: markdownText.value || null,
      stats_summary: props.statsSummary,
      cleaning_logs: props.cleanResult?.logs || [],
    })
    const blob = response instanceof Blob
      ? response
      : new Blob([response], { type: 'application/zip' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const baseName = (props.filename || 'dataset').replace(/\.[^/.]+$/, '')
    link.href = url
    link.download = `${baseName}_分析包.zip`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  } catch (error) {
    errorMsg.value = error.message || '分析包导出失败，请稍后重试'
  } finally {
    exportingBundle.value = false
  }
}

onUnmounted(() => {
  cancelStream()
})
</script>

<style scoped>
.report-action-bar {
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.03);
}

.report-tool-button {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  border: 1px solid transparent;
  border-radius: 0.45rem;
  padding: 0.38rem 0.55rem;
  color: #475569;
  font-size: 0.72rem;
  font-weight: 650;
  transition: 150ms ease;
}

.report-tool-button:hover:not(:disabled) {
  border-color: #e2e8f0;
  background: white;
  color: #3730a3;
}

.report-tool-button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.toc-link {
  display: block;
  width: 100%;
  border-radius: 0.45rem;
  padding: 0.42rem 0.55rem;
  text-align: left;
  color: #64748b;
  font-size: 0.75rem;
  line-height: 1.4;
  transition: 150ms ease;
}

.toc-link:hover {
  background: white;
  color: #3730a3;
}

.toc-link-child {
  font-size: 0.7rem;
}

.toc-link-active {
  background: white;
  color: #3730a3;
  font-weight: 700;
  box-shadow: inset 2px 0 0 #4f46e5;
}

.source-card {
  display: flex;
  min-height: 8rem;
  flex-direction: column;
  justify-content: center;
  border: 1px solid #e2e8f0;
  border-radius: 0.9rem;
  background: white;
  padding: 1rem;
  text-align: center;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}

.source-card-label {
  color: #64748b;
  font-size: 0.7rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.source-card-value {
  margin-top: 0.35rem;
  color: #1e293b;
  font-size: 1.35rem;
  font-variant-numeric: tabular-nums;
}

.source-card-note {
  margin-top: 0.15rem;
  color: #94a3b8;
  font-size: 0.68rem;
}

.report-reader {
  color: #334155;
  font-size: 0.94rem;
  line-height: 1.8;
}

.report-reader :deep(h1) {
  margin: 0.25rem 0 1.1rem;
  border-bottom: 1px solid #e2e8f0;
  padding-bottom: 0.75rem;
  color: #0f172a;
  font-size: 1.65rem;
  font-weight: 800;
  letter-spacing: -0.025em;
}

.report-reader :deep(h2) {
  scroll-margin-top: 5rem;
  margin: 2rem 0 0.8rem;
  border-left: 3px solid #4f46e5;
  padding-left: 0.7rem;
  color: #1e293b;
  font-size: 1.2rem;
  font-weight: 750;
  line-height: 1.45;
}

.report-reader :deep(h3) {
  scroll-margin-top: 5rem;
  margin: 1.4rem 0 0.5rem;
  color: #334155;
  font-size: 1rem;
  font-weight: 700;
}

.report-reader :deep(p) {
  margin: 0.55rem 0 0.9rem;
}

.report-reader :deep(ul),
.report-reader :deep(ol) {
  margin: 0.55rem 0 1rem;
  padding-left: 1.45rem;
}

.report-reader :deep(ul) {
  list-style: disc;
}

.report-reader :deep(ol) {
  list-style: decimal;
}

.report-reader :deep(li) {
  margin: 0.3rem 0;
  padding-left: 0.15rem;
}

.report-reader :deep(strong) {
  color: #0f172a;
  font-weight: 700;
}

.report-reader :deep(code) {
  border-radius: 0.3rem;
  background: #eef2ff;
  padding: 0.12rem 0.38rem;
  color: #4338ca;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.82rem;
}

.report-reader :deep(pre) {
  overflow-x: auto;
  border-radius: 0.75rem;
  background: #0f172a;
  padding: 1rem;
  color: #f8fafc;
}

.report-reader :deep(pre code) {
  background: transparent;
  padding: 0;
  color: inherit;
}

.report-reader :deep(blockquote) {
  margin: 1rem 0;
  border-left: 3px solid #7c3aed;
  border-radius: 0 0.55rem 0.55rem 0;
  background: #f5f3ff;
  padding: 0.75rem 1rem;
  color: #4c1d95;
}

.report-reader :deep(blockquote p) {
  margin: 0.15rem 0;
}

.report-reader :deep(table) {
  display: block;
  width: 100%;
  overflow-x: auto;
  border-collapse: collapse;
  margin: 1rem 0;
  font-size: 0.84rem;
  font-variant-numeric: tabular-nums;
}

.report-reader :deep(th) {
  border-bottom: 1px solid #334155;
  padding: 0.55rem 0.7rem;
  color: #0f172a;
  font-weight: 700;
  text-align: left;
  white-space: nowrap;
}

.report-reader :deep(td) {
  border-bottom: 1px solid #e2e8f0;
  padding: 0.5rem 0.7rem;
  vertical-align: top;
}

.report-reader :deep(hr) {
  margin: 1.5rem 0;
  border: 0;
  border-top: 1px solid #e2e8f0;
}
</style>
