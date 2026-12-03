// @vitest-environment jsdom

import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ReportPanel from '../ReportPanel.vue'

vi.mock('../../api/client.js', () => ({
  exportAnalysisBundle: vi.fn(),
}))

function mountPanel() {
  return mount(ReportPanel, {
    props: {
      fileId: 'a'.repeat(32),
      datasetKey: 'sample#1#0',
      filename: 'sample.csv',
      cleanResult: {
        logs: ['去除重复行', '中位数填充'],
        before_stats: { rows: 12 },
        after_stats: { rows: 10 },
      },
      analysisResult: { rows: 10 },
      statsSummary: { included_modes: ['T 检验工作台', '分布与正态诊断'] },
    },
  })
}

describe('ReportPanel reader', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.stubGlobal('fetch', vi.fn())
    vi.stubGlobal('scrollIntoView', vi.fn())
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    document.body.innerHTML = ''
  })

  it('空态展示报告数据来源摘要', () => {
    const wrapper = mountPanel()

    expect(wrapper.text()).toContain('清洗审计')
    expect(wrapper.text()).toContain('默认分析')
    expect(wrapper.text()).toContain('深度统计')
    const sourceCards = wrapper.findAll('.source-card')
    expect(sourceCards).toHaveLength(3)
    expect(sourceCards[2].text()).toContain('2')
    expect(sourceCards[2].text()).toContain('个分析模块')
    expect(wrapper.text()).toContain('10 行')
    wrapper.unmount()
  })

  it('流式文本 100ms 节流并在结束时立即 flush，同时生成可点击 TOC', async () => {
    let finishStream
    const reader = {
      read: vi
        .fn()
        .mockResolvedValueOnce({
          done: false,
          value: new TextEncoder().encode('## 第一段\n\n首个结论'),
        })
        .mockImplementationOnce(
          () =>
            new Promise((resolve) => {
              finishStream = resolve
            }),
        )
        .mockResolvedValueOnce({ done: true }),
    }
    fetch.mockResolvedValue({
      ok: true,
      body: { getReader: () => reader },
    })

    const wrapper = mountPanel()
    const generate = wrapper.findAll('button').find((button) => button.text().includes('生成报告'))
    expect(generate).toBeTruthy()
    await generate.trigger('click')
    await flushPromises()

    expect(wrapper.find('article').text()).toBe('')
    await vi.advanceTimersByTimeAsync(99)
    await nextTick()
    expect(wrapper.find('article').text()).toBe('')

    await vi.advanceTimersByTimeAsync(1)
    await nextTick()
    expect(wrapper.find('article').text()).toContain('首个结论')

    finishStream({ done: false, value: new TextEncoder().encode('\n\n### 补充说明\n\n最终文本') })
    await flushPromises()
    expect(wrapper.find('article').text()).toContain('最终文本')
    const article = wrapper.find('article').element
    expect(article.querySelector('h2').id).toMatch(/^h-[a-z0-9-]+$/)
    expect(article.querySelector('h3').id).toMatch(/^h-[a-z0-9-]+$/)

    const tocButton = wrapper.findAll('.toc-link').find((button) => button.text().includes('第一段'))
    expect(tocButton).toBeTruthy()
    await tocButton.trigger('click')
    expect(tocButton.classes()).toContain('toc-link-active')
    wrapper.unmount()
  })
})
