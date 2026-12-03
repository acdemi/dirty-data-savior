<template>
  <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
    <div class="px-5 pt-4 pb-3 flex flex-wrap items-start justify-between gap-3">
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <h4 class="text-sm font-bold text-slate-900">{{ title }}</h4>
          <span
            v-if="badge"
            class="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200"
          >
            {{ badge }}
          </span>
        </div>
        <p v-if="subtitle" class="mt-1 text-xs text-slate-500 leading-relaxed">{{ subtitle }}</p>
      </div>
      <div v-if="rows.length" class="flex flex-wrap items-center gap-1.5 shrink-0">
        <button
          type="button"
          class="inline-flex items-center px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-[11px] font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          @click="copyTable('tsv')"
        >
          {{ copiedType === 'tsv' ? '已复制 TSV' : '复制 TSV' }}
        </button>
        <button
          type="button"
          class="inline-flex items-center px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-[11px] font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          @click="copyTable('markdown')"
        >
          {{ copiedType === 'markdown' ? '已复制 Markdown' : '复制 Markdown' }}
        </button>
        <button
          type="button"
          class="inline-flex items-center px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-[11px] font-semibold text-slate-700 hover:bg-slate-50 transition cursor-pointer"
          @click="handleExport"
        >
          导出 CSV
        </button>
      </div>
    </div>

    <div v-if="!rows.length" class="px-5 py-8 text-center text-xs text-slate-400">
      {{ emptyText }}
    </div>
    <div v-else class="overflow-x-auto px-5 pb-4">
      <table class="stats-three-line">
        <thead>
          <tr>
            <th
              v-for="col in columns"
              :key="col.key"
              :class="alignClass(col)"
              :style="col.width ? { width: col.width } : undefined"
            >
              {{ col.label }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, rowIndex) in rows" :key="rowIndex">
            <td v-for="col in columns" :key="col.key" :class="alignClass(col)">
              <slot name="cell" :row="row" :col="col" :value="cellText(row, col)" :row-index="rowIndex">
                {{ cellText(row, col) }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import {
  buildMarkdownTable,
  buildTableTsv,
  exportTableCsv,
  fmtNum,
  safeFileName,
} from './shared/statsFormat.js'

const props = defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  badge: { type: String, default: '' },
  columns: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  csvName: { type: String, default: 'stats_result' },
  emptyText: { type: String, default: '暂无结果，请先运行分析' },
})

const ALIGN_MAP = {
  left: 'text-left',
  center: 'text-center',
  right: 'text-right',
}
const copiedType = ref('')

function alignClass(col) {
  if (col.align === 'left') return 'text-left'
  if (col.align === 'center') return 'text-center'
  return 'text-right'
}

function cellText(row, col) {
  if (typeof col.format === 'function') {
    const formatted = col.format(row)
    return formatted === null || formatted === undefined || formatted === '' ? '—' : String(formatted)
  }
  const value = col.key ? row[col.key] : ''
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'number') return fmtNum(value, 4)
  return String(value)
}

function handleExport() {
  exportTableCsv(safeFileName(props.csvName), props.columns, props.rows)
}

function tableMatrix() {
  return props.rows.map((row) => props.columns.map((col) => cellText(row, col)))
}

async function copyTable(type) {
  const headers = props.columns.map((col) => col.label)
  const rows = tableMatrix()
  const text = type === 'markdown'
    ? buildMarkdownTable(headers, rows)
    : buildTableTsv(headers, rows)
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = text
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
  }
  copiedType.value = type
  window.setTimeout(() => {
    if (copiedType.value === type) copiedType.value = ''
  }, 1800)
}
</script>

<style scoped>
/* 学术三线表：顶部粗黑线 + 表头细线 + 底部粗黑线 */
.stats-three-line {
  width: 100%;
  border-collapse: collapse;
  border-top: 2px solid #0f172a;
  border-bottom: 2px solid #0f172a;
  font-size: 0.8125rem;
  font-variant-numeric: tabular-nums;
}

.stats-three-line thead th {
  padding: 0.55rem 0.75rem;
  font-weight: 700;
  color: #0f172a;
  white-space: nowrap;
  border-bottom: 1px solid #0f172a;
  background: #ffffff;
}

.stats-three-line tbody td {
  padding: 0.5rem 0.75rem;
  color: #1e293b;
  border-bottom: 1px solid #f1f5f9;
  white-space: nowrap;
}

.stats-three-line tbody tr:last-child td {
  border-bottom: none;
}

.stats-three-line tbody tr:hover td {
  background: #f8fafc;
}
</style>
