<template>
  <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
    <!-- 顶部栏：标题、生成状态与操作按钮 -->
    <div class="px-6 py-5 bg-gradient-to-r from-violet-50/80 via-indigo-50/40 to-white border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-violet-600 text-white flex items-center justify-center shadow-sm">
          <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
          </svg>
        </div>
        <div>
          <div class="flex items-center gap-2">
            <h3 class="text-base font-bold text-slate-900">AI 数据诊断与异常排查报告</h3>
            <span
              v-if="streaming"
              class="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-0.5 rounded-full bg-violet-100 text-violet-700 border border-violet-200 animate-pulse"
            >
              <span class="w-1.5 h-1.5 rounded-full bg-violet-600"></span>
              正在流式生成中...
            </span>
            <span
              v-else-if="markdownText"
              class="text-xs font-medium px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200"
            >
              诊断报告已就绪
            </span>
          </div>
          <p class="text-xs text-slate-500 mt-0.5">
            基于清洗审计日志、描述统计、深度统计结果（R² / VIF / η² / Tukey 字母 / 相关性 / PCA 载荷）与假设检验 JSON 摘要流式撰写（零明细防幻觉）
          </p>
          <div v-if="statsModeLabels.length" class="mt-1.5 flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] text-slate-500">已纳入深度统计：</span>
            <span
              v-for="label in statsModeLabels"
              :key="label"
              class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200"
            >
              {{ label }}
            </span>
          </div>
        </div>
      </div>

      <!-- 右侧操作按钮组 -->
      <div class="flex flex-wrap items-center gap-2.5">
        <!-- 复制 Markdown 按钮（生成完毕后显示） -->
        <button
          v-if="markdownText && !streaming"
          type="button"
          @click="copyMarkdown"
          class="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl border text-xs font-semibold transition cursor-pointer"
          :class="
            copied
              ? 'bg-emerald-50 text-emerald-700 border-emerald-300'
              : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
          "
        >
          <svg v-if="!copied" xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 text-slate-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
          </svg>
          <svg v-else xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 text-emerald-600" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" />
          </svg>
          <span>{{ copied ? '已复制 Markdown' : '一键复制 Markdown' }}</span>
        </button>

        <!-- 导出 .md 报告按钮（生成完毕后显示） -->
        <button
          v-if="markdownText && !streaming"
          type="button"
          @click="exportMarkdownFile"
          class="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 transition cursor-pointer shadow-2xs"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
          </svg>
          <span>导出 .md 报告</span>
        </button>

        <button
          v-if="markdownText && !streaming"
          type="button"
          :disabled="exportingBundle"
          @click="exportBundle"
          class="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-sky-600 text-white text-xs font-semibold hover:bg-sky-700 transition cursor-pointer disabled:opacity-50 shadow-2xs"
        >
          <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m0-10L4 7m8 4v10M4 7v10l8 4" />
          </svg>
          <span>{{ exportingBundle ? '正在打包…' : '一键打包 ZIP' }}</span>
        </button>

        <!-- 生成 / 重新生成按钮 -->
        <button
          type="button"
          :disabled="streaming"
          @click="generateReport"
          class="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 text-white text-sm font-semibold shadow-sm hover:from-violet-700 hover:to-indigo-700 transition disabled:opacity-50 cursor-pointer"
        >
          <svg
            v-if="streaming"
            class="animate-spin h-4 w-4 text-white"
            xmlns="http://www.w3.org/2000/svg"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          <svg
            v-else
            xmlns="http://www.w3.org/2000/svg"
            class="h-4 w-4"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            stroke-width="2"
          >
            <path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z" />
          </svg>
          <span>{{ streaming ? 'AI 正在撰写报告...' : markdownText ? '重新生成 AI 诊断报告' : '生成 AI 数据诊断报告' }}</span>
        </button>
      </div>
    </div>

    <!-- 错误提示横幅 -->
    <div
      v-if="errorMsg"
      class="mx-6 my-4 p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-center justify-between"
    >
      <div class="flex items-center space-x-2">
        <svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-red-500 shrink-0" viewBox="0 0 20 20" fill="currentColor">
          <path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7 4a1 1 0 11-2 0 1 1 0 012 0zm-1-9a1 1 0 00-1 1v4a1 1 0 102 0V6a1 1 0 00-1-1z" clip-rule="evenodd" />
        </svg>
        <span>{{ errorMsg }}</span>
      </div>
      <button @click="errorMsg = ''" class="text-xs text-red-500 hover:text-red-700 font-medium ml-4">关闭</button>
    </div>

    <!-- Markdown 渲染展示区 -->
    <div v-if="markdownText || streaming" class="p-6 sm:p-8 bg-white">
      <div
        class="markdown-body max-w-none text-slate-700 leading-relaxed"
        v-html="renderedHtml"
      ></div>
      <!-- 打字机闪烁光标 -->
      <div v-if="streaming" class="mt-2 flex items-center space-x-2 text-xs text-violet-600 font-medium">
        <span class="inline-block w-2 h-4 bg-violet-600 animate-pulse"></span>
        <span>正在实时接收分析流...</span>
      </div>
    </div>
  </section>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'
import { renderMarkdown } from '../utils/renderMarkdown.js'
import { exportAnalysisBundle } from '../api/client.js'

const props = defineProps({
  fileId: {
    type: String,
    default: '',
  },
  datasetKey: {
    type: String,
    default: '',
  },
  filename: {
    type: String,
    required: true,
  },
  cleanResult: {
    type: Object,
    default: null,
  },
  analysisResult: {
    type: Object,
    default: null,
  },
  // Tab2 深度统计结果精简摘要：{ included_modes, regression, difference, correlation, pca }
  statsSummary: {
    type: Object,
    default: null,
  },
})

const statsModeLabels = computed(() => props.statsSummary?.included_modes || [])

const streaming = ref(false)
const markdownText = ref('')
const errorMsg = ref('')
const copied = ref(false)
const exportingBundle = ref(false)

let abortController = null

const renderedHtml = computed(() => {
  if (!markdownText.value) return ''
  return renderMarkdown(markdownText.value)
})

// 切换数据集时中断旧流并清空报告
watch(
  () => [props.filename, props.datasetKey],
  () => {
    cancelStream()
    markdownText.value = ''
    errorMsg.value = ''
  }
)

function cancelStream() {
  if (abortController) {
    abortController.abort()
    abortController = null
  }
  streaming.value = false
}

async function generateReport() {
  if (!props.analysisResult && !props.statsSummary) {
    errorMsg.value = '尚未获得深度统计结果，请先在第二步运行任意一个统计分析模块'
    return
  }

  cancelStream()
  streaming.value = true
  errorMsg.value = ''
  markdownText.value = ''
  copied.value = false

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
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
      signal: abortController.signal,
    })

    if (!response.ok) {
      let errDetail = `请求失败 (HTTP ${response.status})`
      try {
        const errJson = await response.json()
        if (errJson?.detail) errDetail = errJson.detail
      } catch {
        // ignore JSON parse error
      }
      throw new Error(errDetail)
    }

    if (!response.body) {
      throw new Error('当前浏览器环境不支持 ReadableStream 流式读取')
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const chunkText = decoder.decode(value, { stream: true })
      markdownText.value += chunkText
    }
    // 冲刷剩余字节
    markdownText.value += decoder.decode()
  } catch (err) {
    if (err.name === 'AbortError') {
      return
    }
    errorMsg.value = err.message || '生成 AI 诊断报告时发生网络或服务异常，请稍后重试'
  } finally {
    streaming.value = false
    abortController = null
  }
}

async function copyMarkdown() {
  if (!markdownText.value) return
  try {
    await navigator.clipboard.writeText(markdownText.value)
    copied.value = true
    setTimeout(() => {
      copied.value = false
    }, 2500)
  } catch {
    errorMsg.value = '复制失败，您的浏览器可能禁用了剪贴板权限，请手动选择复制'
  }
}

function exportMarkdownFile() {
  if (!markdownText.value) return
  // 去除原文件扩展名，拼装 {原文件名}_分析报告.md
  const baseName = (props.filename || 'dataset').replace(/\.[^/.]+$/, '')
  const downloadName = `${baseName}_分析报告.md`

  const blob = new Blob([markdownText.value], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = downloadName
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
/* 显式定义 Markdown 渲染排版样式，避免被 Tailwind Preflight 重置吞掉 */
.markdown-body :deep(h1) {
  font-size: 1.35rem;
  font-weight: 800;
  color: #0f172a;
  margin-top: 0.5rem;
  margin-bottom: 1rem;
  padding-bottom: 0.6rem;
  border-bottom: 1px solid #e2e8f0;
}

.markdown-body :deep(h2) {
  font-size: 1.125rem;
  font-weight: 700;
  color: #1e293b;
  margin-top: 1.6rem;
  margin-bottom: 0.75rem;
  padding-left: 0.65rem;
  border-left: 4px solid #4f46e5;
  line-height: 1.4;
}

.markdown-body :deep(h3) {
  font-size: 0.975rem;
  font-weight: 700;
  color: #334155;
  margin-top: 1.1rem;
  margin-bottom: 0.5rem;
}

.markdown-body :deep(p) {
  margin-top: 0.5rem;
  margin-bottom: 0.75rem;
  font-size: 0.925rem;
  line-height: 1.75;
  color: #334155;
}

.markdown-body :deep(ul) {
  list-style-type: disc;
  padding-left: 1.5rem;
  margin-top: 0.4rem;
  margin-bottom: 0.85rem;
}

.markdown-body :deep(ol) {
  list-style-type: decimal;
  padding-left: 1.5rem;
  margin-top: 0.4rem;
  margin-bottom: 0.85rem;
}

.markdown-body :deep(li) {
  margin-top: 0.3rem;
  margin-bottom: 0.3rem;
  font-size: 0.925rem;
  line-height: 1.7;
  color: #334155;
}

.markdown-body :deep(li > ul),
.markdown-body :deep(li > ol) {
  margin-top: 0.25rem;
  margin-bottom: 0.25rem;
}

.markdown-body :deep(strong) {
  font-weight: 700;
  color: #0f172a;
  background-color: #f1f5f9;
  padding: 0.05rem 0.3rem;
  border-radius: 0.25rem;
}

.markdown-body :deep(code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.84rem;
  background-color: #eef2ff;
  color: #4338ca;
  padding: 0.12rem 0.38rem;
  border-radius: 0.3rem;
}

.markdown-body :deep(pre) {
  background-color: #0f172a;
  color: #f8fafc;
  padding: 1rem;
  border-radius: 0.75rem;
  overflow-x: auto;
  margin: 0.85rem 0;
}

.markdown-body :deep(pre code) {
  background-color: transparent;
  color: inherit;
  padding: 0;
}

.markdown-body :deep(blockquote) {
  margin: 0.75rem 0 1.1rem 0;
  padding: 0.75rem 1rem;
  background-color: #f5f3ff;
  border-left: 4px solid #7c3aed;
  border-radius: 0.5rem;
  color: #4c1d95;
  font-size: 0.875rem;
}

.markdown-body :deep(blockquote p) {
  margin: 0.2rem 0;
  color: #4c1d95;
}

.markdown-body :deep(hr) {
  border: 0;
  border-top: 1px solid #e2e8f0;
  margin: 1.25rem 0;
}
</style>
