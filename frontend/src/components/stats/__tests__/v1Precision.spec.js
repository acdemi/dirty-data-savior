// @vitest-environment jsdom

import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import StatsChartCard from '../StatsChartCard.vue'
import DifferencePanel from '../DifferencePanel.vue'

const echartsMock = vi.hoisted(() => {
  const instance = {
    setOption: vi.fn(),
    clear: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    getDataURL: vi.fn(() => 'data:image/png;base64,non-empty'),
  }
  return {
    instance,
    init: vi.fn(() => instance),
  }
})

vi.mock('../../../utils/echarts.js', () => ({
  init: echartsMock.init,
}))

const clientMock = vi.hoisted(() => ({
  runDifferenceAnalysis: vi.fn(),
}))

vi.mock('../../../api/client.js', () => ({
  runDifferenceAnalysis: clientMock.runDifferenceAnalysis,
}))

describe('V1 precision fixes', () => {
  beforeEach(() => {
    vi.stubGlobal('ResizeObserver', class {
      observe() {}
      disconnect() {}
    })
    vi.stubGlobal('requestAnimationFrame', (callback) => {
      callback()
      return 1
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('expands a collapsed chart and exports a rendered PNG', async () => {
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {})
    const wrapper = mount(StatsChartCard, {
      attachTo: document.body,
      props: {
        title: '导出测试',
        option: { series: [{ type: 'bar', data: [1, 2, 3] }] },
        defaultOpen: false,
      },
    })

    expect(wrapper.text()).toContain('展开图表')
    await wrapper.findAll('button')[0].trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('收起图表')
    expect(echartsMock.instance.resize).toHaveBeenCalled()
    expect(echartsMock.instance.getDataURL).toHaveBeenCalledWith(
      expect.objectContaining({
        type: 'png',
        pixelRatio: 3,
        excludeComponents: ['toolbox'],
      })
    )
    expect(click).toHaveBeenCalled()
    wrapper.unmount()
    click.mockRestore()
  })

  it('shows a dash instead of 0 for singleton SD', async () => {
    clientMock.runDifferenceAnalysis.mockResolvedValue({
      metric: 'metric',
      group_col: 'group',
      selected_groups: ['A', 'B'],
      control_group: 'B',
      test_mode_used: 'parametric',
      warnings: [],
      assumptions: {
        normality: { tests: [], all_normal: null, skipped_groups: [], note: '' },
        levene: { is_homogeneous: null, note: '' },
        recommendation: '',
      },
      anova: {},
      kruskal: {},
      descriptives: [
        { group: 'A', n: 1, mean: 12.5, sd: null, median: 12.5, min: 12.5, q1: 12.5, q3: 12.5, max: 12.5 },
        { group: 'B', n: 2, mean: 13.0, sd: 1.0, median: 13.0, min: 12.0, q1: 12.5, q3: 13.5, max: 14.0 },
      ],
      posthoc: { comparisons: [] },
      cld: { groups: [], available: false },
      dunn_cld: null,
      welch_anova: null,
    })

    const wrapper = mount(DifferencePanel, {
      attachTo: document.body,
      props: {
        fileId: 'file-1',
        groupCol: 'group',
        groups: ['A', 'B'],
        metricColumns: ['metric'],
        datasetKey: 'file-1#Sheet1#0',
        isActive: true,
      },
      global: { stubs: { StatsChartCard: true } },
    })
    await wrapper.find('select').setValue('metric')
    await wrapper.findAll('button').find((button) => button.text().includes('运行差异分析')).trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('12.500 ± —')
    wrapper.unmount()
  })

  it('opens the fullscreen chart modal and closes it with Escape', async () => {
    const wrapper = mount(StatsChartCard, {
      attachTo: document.body,
      props: {
        title: '全屏图表',
        option: { series: [{ type: 'bar', data: [1, 2, 3] }] },
      },
    })

    const fullscreenButton = wrapper.findAll('button').find((button) => button.text().includes('全屏查看'))
    expect(fullscreenButton).toBeTruthy()
    await fullscreenButton.trigger('click')
    await flushPromises()

    expect(document.body.querySelector('[role="dialog"]')).toBeTruthy()
    expect(echartsMock.init).toHaveBeenCalledTimes(2)

    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(document.body.querySelector('[role="dialog"]')).toBeFalsy()
    wrapper.unmount()
  })
})
