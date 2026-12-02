// Vue SFC 静态编译校验：node scripts/check-sfc.mjs <file.vue> [...]
import { readFileSync } from 'node:fs'
import { parse, compileScript, compileTemplate, compileStyle } from '@vue/compiler-sfc'

const files = process.argv.slice(2)
if (files.length === 0) {
  console.error('Usage: node scripts/check-sfc.mjs <file.vue> [...]')
  process.exit(2)
}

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
