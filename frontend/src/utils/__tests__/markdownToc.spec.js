// @vitest-environment jsdom

import { describe, expect, it } from 'vitest'
import {
  addSafeHeadingIds,
  extractMarkdownToc,
  flattenMarkdownToc,
} from '../markdownToc.js'

describe('markdownToc', () => {
  it('提取二级/三级标题树并忽略代码块中的伪标题', () => {
    const tree = extractMarkdownToc(
      [
        '# 总标题',
        '## 一、执行摘要',
        '### 数据概况',
        '',
        '```markdown',
        '## 这不是标题',
        '```',
        '## 二、统计发现',
        '### **显著结果**',
      ].join('\n'),
    )

    expect(tree).toHaveLength(2)
    expect(tree[0]).toMatchObject({ level: 2, text: '一、执行摘要' })
    expect(tree[0].children[0]).toMatchObject({ level: 3, text: '数据概况' })
    expect(tree[1]).toMatchObject({ level: 2, text: '二、统计发现' })
    expect(tree[1].children[0].text).toBe('显著结果')
    expect(flattenMarkdownToc(tree)).toHaveLength(4)
  })

  it('为重复标题生成唯一且稳定的 ASCII anchor', () => {
    const markdown = '## Results\n## Results\n### 中文标题'
    const first = flattenMarkdownToc(extractMarkdownToc(markdown))
    const second = flattenMarkdownToc(extractMarkdownToc(markdown))

    expect(first.map((item) => item.id)).toEqual(second.map((item) => item.id))
    expect(new Set(first.map((item) => item.id)).size).toBe(3)
    expect(first.every((item) => /^h-[a-z0-9-]+$/.test(item.id))).toBe(true)
  })

  it('仅向净化后的 h2/h3 注入白名单 ID，不保留恶意原始 ID', () => {
    const headings = flattenMarkdownToc(
      extractMarkdownToc('## 第一段\n### 第二段'),
    )
    const html = addSafeHeadingIds(
      '<h2 id="javascript:alert(1)">第一段</h2><h3>第二段</h3>',
      headings,
    )
    const document = new DOMParser().parseFromString(html, 'text/html')

    expect(document.querySelector('h2')?.id).toBe(headings[0].id)
    expect(document.querySelector('h3')?.id).toBe(headings[1].id)
    expect(document.body.innerHTML).not.toContain('javascript:')
  })
})
