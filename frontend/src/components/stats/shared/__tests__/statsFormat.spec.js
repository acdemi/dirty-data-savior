import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  buildMarkdownTable,
  buildTableTsv,
  downloadCsv,
  exportTableCsv,
  fmtCi,
  fmtInt,
  fmtNum,
  fmtP,
  fmtPercent,
  isFiniteNumber,
  pValueClass,
  safeFileName,
  saveDataUrl,
  sigClass,
  sigText,
  significanceText,
} from '../statsFormat.js'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('statsFormat 数值格式化', () => {
  it('识别有效数值并兼容数值字符串', () => {
    expect(isFiniteNumber(0)).toBe(true)
    expect(isFiniteNumber('1.25')).toBe(true)
    expect(isFiniteNumber(null)).toBe(false)
    expect(isFiniteNumber(undefined)).toBe(false)
    expect(isFiniteNumber('')).toBe(false)
    expect(isFiniteNumber(Number.NaN)).toBe(false)
    expect(isFiniteNumber(Number.POSITIVE_INFINITY)).toBe(false)
  })

  it('格式化普通数值、小数位和科学计数法', () => {
    expect(fmtNum(null)).toBe('—')
    expect(fmtNum(0)).toBe('0.000')
    expect(fmtNum('1.23456', 2)).toBe('1.23')
    expect(fmtNum(0.00042)).toBe('4.20e-4')
    expect(fmtInt('12.6')).toBe('13')
    expect(fmtInt(Number.NaN)).toBe('—')
  })

  it('仅对有限 CI 显示区间，非有限端点统一显示破折号', () => {
    expect(fmtCi(-1.23456, 2.5, 2)).toBe('[-1.23, 2.50]')
    expect(fmtCi(Number.NEGATIVE_INFINITY, Number.POSITIVE_INFINITY)).toBe('—')
    expect(fmtCi(null, 1)).toBe('—')
    expect(fmtCi(1, undefined)).toBe('—')
    expect(fmtCi(Number.NaN, 2)).toBe('—')
  })

  it('按边界格式化 P 值和百分比', () => {
    expect(fmtP(undefined)).toBe('—')
    expect(fmtP(0.000999)).toBe('< 0.001')
    expect(fmtP(0.001)).toBe('0.0010')
    expect(fmtP(0.05)).toBe('0.0500')
    expect(fmtP(0.9991)).toBe('> 0.999')
    expect(fmtPercent(0.684)).toBe('68.4%')
    expect(fmtPercent('0.12345', 2)).toBe('12.35%')
    expect(fmtPercent(Number.NaN)).toBe('—')
  })

  it('统一显著性文本、配色和结论', () => {
    expect(sigText(null)).toBe('')
    expect(sigText('-')).toBe('—')
    expect(sigText('***')).toBe('***')
    expect(sigClass('')).toBe('text-slate-400')
    expect(sigClass('-')).toBe('text-slate-400')
    expect(sigClass('ns')).toBe('text-slate-400')
    expect(sigClass('**')).toContain('font-bold')
    expect(pValueClass(null)).toBe('text-slate-400')
    expect(pValueClass(0.049)).toContain('text-emerald-600')
    expect(pValueClass(0.05)).toBe('text-slate-600')
    expect(significanceText(Number.NaN)).toBe('无法判断')
    expect(significanceText(0.01)).toContain('差异显著')
    expect(significanceText(0.05)).toContain('差异不显著')
  })
})

describe('statsFormat 文件导出', () => {
  function stubBrowser() {
    const click = vi.fn()
    const appendChild = vi.fn()
    const removeChild = vi.fn()
    const createElement = vi.fn(() => ({ click }))
    vi.stubGlobal('document', {
      createElement,
      body: { appendChild, removeChild },
    })
    vi.stubGlobal('URL', {
      createObjectURL: vi.fn(() => 'blob:test'),
      revokeObjectURL: vi.fn(),
    })
    return { click, appendChild, removeChild, createElement }
  }

  it('生成带 BOM 的 CSV 并正确转义逗号、引号和换行', () => {
    const browser = stubBrowser()
    downloadCsv('result', ['名称', '备注'], [
      ['A,B', '他说"好"'],
      [null, '第一行\n第二行'],
    ])

    const blob = URL.createObjectURL.mock.calls[0][0]
    expect(blob.type).toBe('text/csv;charset=utf-8')
    expect(browser.createElement).toHaveBeenCalledWith('a')
    expect(browser.appendChild).toHaveBeenCalledOnce()
    expect(browser.click).toHaveBeenCalledOnce()
    expect(browser.removeChild).toHaveBeenCalledOnce()
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:test')
  })

  it('按列定义导出，并支持自定义 CSV 值和空值', () => {
    const browser = stubBrowser()
    exportTableCsv(
      'stats.csv',
      [
        { label: '组别', key: 'group' },
        { label: 'P', key: 'p', csv: (row) => row.p.toFixed(3) },
        { label: '缺失', key: 'missing' },
      ],
      [{ group: 'A', p: 0.03125 }]
    )
    expect(browser.click).toHaveBeenCalledOnce()
  })

  it('安全化文件名并正确补全或保留扩展名', () => {
    expect(safeFileName('a/b:c*?.xlsx')).toBe('a_b_c')
    expect(safeFileName('   ')).toBe('stats')
    expect(safeFileName(undefined, 'fallback')).toBe('fallback')

    const browser = stubBrowser()
    saveDataUrl('', 'chart')
    expect(browser.click).not.toHaveBeenCalled()
    saveDataUrl('data:image/png;base64,abc', 'chart.png')
    expect(browser.click).toHaveBeenCalledOnce()
    expect(browser.createElement.mock.results[0].value.download).toBe('chart.png')
  })

  it('生成可粘贴到 Excel 的 TSV 与 Markdown 三线表', () => {
    const headers = ['组别', '均值', '备注']
    const rows = [
      ['A', '1.25', '第一行\n第二行'],
      ['B', '2.50', '含 | 竖线'],
    ]

    expect(buildTableTsv(headers, rows)).toBe(
      '组别\t均值\t备注\r\nA\t1.25\t第一行 第二行\r\nB\t2.50\t含 | 竖线'
    )
    expect(buildMarkdownTable(headers, rows)).toContain('| 组别 | 均值 | 备注 |')
    expect(buildMarkdownTable(headers, rows)).toContain('| A | 1.25 | 第一行<br>第二行 |')
    expect(buildMarkdownTable(headers, rows)).toContain('含 \\| 竖线')
  })
})
