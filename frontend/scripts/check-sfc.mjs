// Vue SFC 静态编译校验：node scripts/check-sfc.mjs [file.vue ...]
// 未传文件时递归扫描 src/，避免依赖各 Shell 对 glob 的不同展开行为。
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, extname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parse, compileScript, compileTemplate, compileStyle } from '@vue/compiler-sfc'

function collectVueFiles(dir, files = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const fullPath = join(dir, entry.name)
    if (entry.isDirectory()) {
      collectVueFiles(fullPath, files)
    } else if (extname(entry.name) === '.vue') {
      files.push(fullPath)
    }
  }
  return files
}

const scriptDir = dirname(fileURLToPath(import.meta.url))
const files = process.argv.length > 2
  ? process.argv.slice(2)
  : collectVueFiles(resolve(scriptDir, '..', 'src')).sort()

let failed = 0
for (const file of files) {
  try {
    const source = readFileSync(file, 'utf8')
    const id = file.replace(/[^a-z0-9]/gi, '').slice(0, 10)
    const { descriptor, errors } = parse(source, { filename: file })
    if (errors.length > 0) throw new Error(errors.map((e) => e.message).join('\n'))
    if (descriptor.script || descriptor.scriptSetup) {
      compileScript(descriptor, { id })
    }
    if (descriptor.template) {
      const result = compileTemplate({
        source: descriptor.template.content,
        filename: file,
        id,
        scoped: descriptor.styles.some((s) => s.scoped),
      })
      if (result.errors.length > 0) {
        throw new Error(result.errors.map((e) => (typeof e === 'string' ? e : e.message)).join('\n'))
      }
    }
    for (const style of descriptor.styles) {
      const result = compileStyle({ source: style.content, filename: file, id, scoped: style.scoped })
      if (result.errors.length > 0) throw new Error(result.errors.map((e) => e.message).join('\n'))
    }
    console.log(`OK   ${file}`)
  } catch (err) {
    failed += 1
    console.log(`FAIL ${file}\n  ${err.message}`)
  }
}
process.exit(failed > 0 ? 1 : 0)
