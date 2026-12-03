// @vitest-environment jsdom

import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '../renderMarkdown.js'

function parseRendered(markdown) {
  return new DOMParser().parseFromString(renderMarkdown(markdown), 'text/html')
}

function expectNoExecutableContent(document) {
  expect(document.querySelector('script, iframe, form, style, object, embed')).toBeNull()

  for (const element of document.querySelectorAll('*')) {
    for (const attribute of element.attributes) {
      expect(attribute.name.toLowerCase().startsWith('on')).toBe(false)
      expect(attribute.value.trim().toLowerCase().startsWith('javascript:')).toBe(false)
    }
  }
}

describe('renderMarkdown 安全边界', () => {
  it.each([
    ['script 标签', '<script>window.__xss = 1</script>'],
    ['图片事件处理器', '<img src="x" onerror="window.__xss = 2">'],
    ['SVG 事件处理器', '<svg onload="window.__xss = 3"></svg>'],
    ['javascript 链接', '[点击](javascript:window.__xss=4)'],
    ['iframe', '<iframe srcdoc="<script>window.__xss=5</script>"></iframe>'],
    ['内联事件属性', '<div onclick="window.__xss=6" onmouseover="window.__xss=7">x</div>'],
    ['style 标签与属性', '<style>body{display:none}</style><p style="color:red">x</p>'],
    ['form 表单', '<form action="javascript:window.__xss=8"><input></form>'],
  ])('消毒%s载荷', (_label, payload) => {
    const document = parseRendered(payload)

    expectNoExecutableContent(document)
    expect(document.querySelector('[style]')).toBeNull()
  })

  it('保留正常 GFM 标题、表格和代码块', () => {
    const document = parseRendered(
      [
        '# 数据报告',
        '',
        '| 指标 | 数值 |',
        '| --- | ---: |',
        '| 温度 | 21.5 |',
        '',
        '```python',
        'print("ok")',
        '```',
      ].join('\n'),
    )

    expect(document.querySelector('h1')?.textContent).toBe('数据报告')
    expect(document.querySelector('table th')?.textContent).toBe('指标')
    expect(document.querySelector('table td:last-child')?.textContent).toBe('21.5')
    expect(document.querySelector('pre code')?.textContent).toContain('print("ok")')
  })

  it('给净化后的 h2/h3 注入稳定安全 ID，且仍移除攻击载荷', () => {
    const document = parseRendered(
      '## 执行摘要\n### 数据范围\n\n<img src="x" onerror="window.__xss=9">',
    )

    expect(document.querySelector('h2')?.id).toMatch(/^h-[a-z0-9-]+$/)
    expect(document.querySelector('h3')?.id).toMatch(/^h-[a-z0-9-]+$/)
    expectNoExecutableContent(document)
  })
})
