/**
 * 从 Markdown 的二级/三级标题生成稳定目录。
 * 只识别 ATX 标题，并跳过 fenced code block 中的伪标题。
 */

function hashText(text) {
  let hash = 2166136261
  for (const char of text) {
    hash ^= char.codePointAt(0)
    hash = Math.imul(hash, 16777619)
  }
  return (hash >>> 0).toString(36)
}

function plainHeadingText(raw) {
  return raw
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, '')
    .replace(/[`*_~]/g, '')
    .replace(/\\([\\`*_[\]{}()#+\-.!])/g, '$1')
    .replace(/\s+/g, ' ')
    .trim()
}

function headingSlug(text) {
  const ascii = text
    .normalize('NFKD')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48)
  return ascii || `section-${hashText(text)}`
}

/**
 * 提取 { id, level, text, children } 形式的目录树。
 * 同一文本的重复标题使用递增后缀，保证 DOM anchor 唯一且稳定。
 */
export function extractMarkdownToc(markdown) {
  if (typeof markdown !== 'string' || !markdown) return []

  const roots = []
  const usedIds = new Map()
  let fence = null

  for (const line of markdown.replace(/\r\n?/g, '\n').split('\n')) {
    const fenceMatch = line.match(/^\s*(`{3,}|~{3,})/)
    if (fenceMatch) {
      const marker = fenceMatch[1][0]
      if (!fence) {
        fence = marker
      } else if (fence === marker) {
        fence = null
      }
      continue
    }
    if (fence) continue

    const match = line.match(/^\s*(#{2,3})\s+(.+?)\s*#*\s*$/)
    if (!match) continue

    const level = match[1].length
    const text = plainHeadingText(match[2])
    if (!text) continue

    const baseId = `h-${headingSlug(text)}`
    const occurrence = (usedIds.get(baseId) || 0) + 1
    usedIds.set(baseId, occurrence)
    const id = occurrence === 1 ? baseId : `${baseId}-${occurrence}`
    const item = { id, level, text, children: [] }

    if (level === 2 || roots.length === 0) {
      roots.push(item)
    } else {
      roots[roots.length - 1].children.push(item)
    }
  }

  return roots
}

/** 将目录树展开成渲染所需的有序标题列表。 */
export function flattenMarkdownToc(tree) {
  const items = []
  for (const item of tree || []) {
    items.push(item)
    if (item.children?.length) items.push(...flattenMarkdownToc(item.children))
  }
  return items
}

/**
 * 只对已经过 DOMPurify 的 HTML 注入程序生成的 ASCII heading id。
 * 不接受来自原文的 id，避免绕过 XSS 白名单。
 */
export function addSafeHeadingIds(sanitizedHtml, headings) {
  if (!sanitizedHtml || typeof document === 'undefined') return sanitizedHtml || ''

  const template = document.createElement('template')
  template.innerHTML = sanitizedHtml
  const nodes = template.content.querySelectorAll('h2, h3')
  nodes.forEach((node, index) => {
    const generatedId = headings?.[index]?.id
    if (generatedId && /^h-[a-z0-9-]+$/.test(generatedId)) {
      node.id = generatedId
    }
  })
  return template.innerHTML
}
