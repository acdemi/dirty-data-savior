// 构建产物门禁：确保 Tailwind 工具类已本地编译，且未回退到 CDN。
import { readFileSync, readdirSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const distDir = resolve(scriptDir, '..', 'dist')
const assetsDir = join(distDir, 'assets')
const html = readFileSync(join(distDir, 'index.html'), 'utf8')
const cssFiles = readdirSync(assetsDir).filter((name) => name.endsWith('.css'))

if (!cssFiles.length) {
  throw new Error('构建产物缺少 CSS 文件')
}
if (html.includes('cdn.tailwindcss.com')) {
  throw new Error('构建产物仍依赖 Tailwind CDN')
}

const css = cssFiles
  .map((name) => readFileSync(join(assetsDir, name), 'utf8'))
  .join('\n')
const requiredUtilities = [
  '.flex{',
  '.grid{',
  '.bg-slate-50{',
  '.shadow-2xs{',
  '.shadow-xs{',
]
const missing = requiredUtilities.filter((utility) => !css.includes(utility))
if (missing.length) {
  throw new Error(`构建产物缺少 Tailwind 工具类: ${missing.join(', ')}`)
}

console.log(`OK   本地 CSS ${cssFiles.length} 个，关键工具类 ${requiredUtilities.length}/${requiredUtilities.length}`)
console.log('OK   未引用 Tailwind CDN')
