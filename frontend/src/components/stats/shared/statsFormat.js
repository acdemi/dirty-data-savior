// 统计结果展示与导出通用工具（统计工作台四个分析面板共用）

/** 判断是否为有效数值 */
export function isFiniteNumber(v) {
  if (v === null || v === undefined || v === '') return false
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n)
}

/** 数值格式化：无效值统一输出破折号，极小值转科学计数法 */
export function fmtNum(v, digits = 3) {
  if (!isFiniteNumber(v)) return '—'
  const n = typeof v === 'number' ? v : Number(v)
  if (n !== 0 && Math.abs(n) < 0.001) return n.toExponential(2)
  return n.toFixed(digits)
}

/** 整数格式化 */
export function fmtInt(v) {
  if (!isFiniteNumber(v)) return '—'
  return String(Math.round(Number(v)))
}

/** 置信区间格式化：任一端无效或非有限时整体显示破折号 */
export function fmtCi(low, high, digits = 4) {
  if (!isFiniteNumber(low) || !isFiniteNumber(high)) return '—'
  return `[${fmtNum(low, digits)}, ${fmtNum(high, digits)}]`
}

/** P 值格式化：小于 0.001 输出 '< 0.001'，否则保留 4 位小数 */
export function fmtP(v) {
  if (!isFiniteNumber(v)) return '—'
  const n = Number(v)
  if (n < 0.001) return '< 0.001'
  if (n > 0.999) return '> 0.999'
  return n.toFixed(4)
}

/** 比例转百分比文本：0.684 -> '68.4%' */
export function fmtPercent(v, digits = 1) {
  if (!isFiniteNumber(v)) return '—'
  return `${(Number(v) * 100).toFixed(digits)}%`
}

/** 显著性标记文本（后端已给出 * / ** / *** / ns / 空字符串） */
export function sigText(label) {
  if (!label) return ''
  if (label === '-') return '—'
  return String(label)
}

/** 显著性标记配色（显著为绿色加粗，ns 为灰色） */
export function sigClass(label) {
  if (!label) return 'text-slate-400'
  if (label === 'ns' || label === '-') return 'text-slate-400'
  return 'text-emerald-600 font-bold'
}

/** P 值高亮：p < 0.05 绿色加粗 */
export function pValueClass(p) {
  if (!isFiniteNumber(p)) return 'text-slate-400'
  return Number(p) < 0.05 ? 'text-emerald-600 font-bold' : 'text-slate-600'
}

/** 显著性通俗结论 */
export function significanceText(p) {
  if (!isFiniteNumber(p)) return '无法判断'
  return Number(p) < 0.05 ? '差异显著 (p < 0.05)' : '差异不显著 (p ≥ 0.05)'
}

/** CSV 单元格转义 */
function escapeCsvCell(value) {
  if (value === null || value === undefined) return ''
  const text = String(value)
  if (/[",\n\r]/.test(text)) return `"${text.replace(/"/g, '""')}"`
  return text
}

/** 通用 CSV 下载：headers 为表头数组，rows 为二维数组 */
export function downloadCsv(filename, headers, rows) {
  const lines = [headers.map(escapeCsvCell).join(',')]
  for (const row of rows || []) {
    lines.push((row || []).map(escapeCsvCell).join(','))
  }
  const csvContent = '\ufeff' + lines.join('\r\n')
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename.endsWith('.csv') ? filename : `${filename}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

/** 按列定义导出表格：列定义 { label, key, csv? }，csv(row) 可自定义导出原值 */
export function exportTableCsv(filename, columns, rows) {
  const headers = (columns || []).map((col) => col.label)
  const body = (rows || []).map((row) =>
    (columns || []).map((col) => {
      if (typeof col.csv === 'function') return col.csv(row)
      const value = col.key ? row[col.key] : ''
      return value === null || value === undefined ? '' : value
    })
  )
  downloadCsv(filename, headers, body)
}

/** 生成可直接粘贴到 Excel 的 TSV。 */
export function buildTableTsv(headers, rows) {
  const normalize = (value) => String(value ?? '').replace(/[\t\r\n]+/g, ' ')
  return [headers || [], ...(rows || [])]
    .map((row) => (row || []).map(normalize).join('\t'))
    .join('\r\n')
}

/** 生成 Markdown 三线表源码。 */
export function buildMarkdownTable(headers, rows) {
  const normalize = (value) =>
    String(value ?? '')
      .replace(/\r?\n/g, '<br>')
      .replace(/\|/g, '\\|')
  const safeHeaders = (headers || []).map(normalize)
  const lines = [
    `| ${safeHeaders.join(' | ')} |`,
    `| ${safeHeaders.map(() => '---').join(' | ')} |`,
  ]
  for (const row of rows || []) {
    lines.push(`| ${(row || []).map(normalize).join(' | ')} |`)
  }
  return lines.join('\n')
}

/** 文件名安全化（用于导出文件名） */
export function safeFileName(name, fallback = 'stats') {
  const base = (name || fallback).replace(/\.[^/.]+$/, '')
  const safe = base
    .replace(/[\\/:*?"<>|\s]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 60)
  return safe || fallback
}

/** 触发 dataURL 图片下载（ECharts 高清 PNG 导出） */
export function saveDataUrl(dataUrl, filename) {
  if (!dataUrl) return
  const link = document.createElement('a')
  link.download = filename.endsWith('.png') ? filename : `${filename}.png`
  link.href = dataUrl
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}
