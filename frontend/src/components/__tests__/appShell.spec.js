import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

const appSource = readFileSync(new URL('../../App.vue', import.meta.url), 'utf8')

describe('v0.7 App shell', () => {
  it('uses one 56px topbar and removes repeated page-level navigation rows', () => {
    expect(appSource).toContain('sticky top-0 z-40 h-14')
    expect(appSource).toContain('data-testid="brand-home"')
    expect(appSource).toContain('max-w-[1600px]')
    expect(appSource).not.toContain('← 返回数据接入与清洗')
    expect(appSource).not.toContain('前往第三步：AI 诊断报告')
    expect(appSource).not.toContain('← 返回专业统计分析工作台')
  })
})
