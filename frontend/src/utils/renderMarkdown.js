import DOMPurify from 'dompurify'
import { marked } from 'marked'
import {
  addSafeHeadingIds,
  extractMarkdownToc,
  flattenMarkdownToc,
} from './markdownToc.js'

marked.setOptions({
  gfm: true,
  breaks: true,
})

/**
 * Markdown 与 HTML 的唯一渲染边界。
 * LLM 输出和规则报告均视为不可信输入，原始 Markdown 仍用于复制和导出。
 */
export function renderMarkdown(markdown) {
  if (!markdown) return ''

  const sanitized = DOMPurify.sanitize(marked.parse(markdown), {
    USE_PROFILES: { html: true },
    FORBID_TAGS: ['style', 'iframe', 'form', 'object', 'embed'],
    FORBID_ATTR: ['style'],
  })
  const headings = flattenMarkdownToc(extractMarkdownToc(markdown))
  return addSafeHeadingIds(sanitized, headings)
}
