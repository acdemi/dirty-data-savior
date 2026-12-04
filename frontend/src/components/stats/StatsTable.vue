<template>
  <section class="stat-card overflow-hidden">
    <div class="flex flex-wrap items-start justify-between gap-3 px-5 pb-3 pt-4">
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-2">
          <h4 class="text-sm font-bold tracking-tight text-slate-900">{{ title }}</h4>
          <span
            v-if="badge"
            class="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-semibold text-slate-600 tabular-nums"
          >
            {{ badge }}
          </span>
        </div>
        <p v-if="subtitle" class="mt-1 text-xs leading-relaxed text-slate-500">{{ subtitle }}</p>
      </div>
      <div v-if="rows.length" class="flex shrink-0 items-center rounded-lg border border-slate-200 bg-slate-50/80 p-0.5">
        <button
          type="button"
          class="inline-flex cursor-pointer items-center rounded-md px-2 py-1 text-[11px] font-semibold text-slate-600 transition hover:bg-white hover:text-indigo-700"
          @click="copyTable('tsv')"
        >
          {{ copiedType === 'tsv' ? '已复制 TSV' : '复制 TSV' }}
        </button>
        <button
          type="button"
          class="inline-flex cursor-pointer items-center rounded-md px-2 py-1 text-[11px] font-semibold text-slate-600 transition hover:bg-white hover:text-indigo-700"
          @click="copyTable('markdown')"
        >
          {{ copiedType === 'markdown' ? '已复制 Markdown' : '复制 Markdown' }}
        </button>
        <button
          type="button"
          class="inline-flex cursor-pointer items-center rounded-md px-2 py-1 text-[11px] font-semibold text-slate-600 transition hover:bg-white hover:text-indigo-700"
          @click="handleExport"
        >
          导出 CSV
        </button>
      </div>
    </div>

    <div v-if="!rows.length" class="px-5 py-8 text-center text-xs text-slate-400">
      {{ emptyText }}
    </div>
    <div v-else class="px-5 pb-4">
      <div
        class="table-scroll-shell rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300"
        tabindex="0"
        :aria-label="`${title}，可横向滚动查看完整表格`"
      >
        <table class="academic-table">
          <thead>
            <tr>
              <th
                v-for="(col, colIndex) in columns"
                :key="col.key"
                :class="[alignClass(col), { 'academic-sticky': colIndex === 0 }]"
                :style="col.width ? { width: col.width } : undefined"
              >
                {{ col.label }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, rowIndex) in rows" :key="rowIndex">
              <td
                v-for="(col, colIndex) in columns"
                :key="col.key"
                :class="[alignClass(col), { 'academic-sticky': colIndex === 0 }]"
              >
                <slot name="cell" :row="row" :col="col" :value="cellText(row, col)" :row-index="rowIndex">
                  {{ cellText(row, col) }}
                </slot>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="columns.length > 7" class="mt-2 text-right text-[10px] text-slate-400">
        横向滚动可查看完整列
      </p>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import {
  buildMarkdownTable,
  buildTableTsv,
  exportTableCsv,
  fmtCi,
  fmtInt,
  fmtNum,
  fmtP,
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

function ciValue(row, col) {
  const pair = col.key ? row[col.key] : null
  if (Array.isArray(pair) && pair.length >= 2) return fmtCi(pair[0], pair[1], col.digits ?? 4)
  const lowKey = col.lowKey || (col.key ? `${col.key}_low` : 'ci_low')
  const highKey = col.highKey || (col.key ? `${col.key}_high` : 'ci_high')
  return fmtCi(row[lowKey], row[highKey], col.digits ?? 4)
}

function cellText(row, col) {
  if (typeof col.format === 'function') {
    const formatted = col.format(row)
    return formatted === null || formatted === undefined || formatted === '' ? '—' : String(formatted)
  }
  if (col.format === 'ci') return ciValue(row, col)
  const value = col.key ? row[col.key] : ''
  if (value === null || value === undefined || value === '') return '—'
  if (col.format === 'int') return fmtInt(value)
  if (col.format === 'num') return fmtNum(value, col.digits ?? 4)
  if (col.format === 'p') return fmtP(value)
  if (typeof value === 'number') return fmtNum(value, col.digits ?? 4)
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
