// @vitest-environment jsdom

import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import StatsTable from '../StatsTable.vue'
import StatsVerdictBanner from '../StatsVerdictBanner.vue'
import { SCI_PALETTE, withSciChartDefaults } from '../../../utils/chartTheme.js'

describe('U1 scientific UI base components', () => {
  it('formats integer and CI columns without pseudo precision', () => {
    const wrapper = mount(StatsTable, {
      props: {
        title: '学术表格',
        columns: [
          { key: 'group', label: '组别', align: 'left' },
          { key: 'n', label: 'n', format: 'int' },
          { key: 'ci', label: '95% CI', format: 'ci', lowKey: 'ci_low', highKey: 'ci_high' },
        ],
        rows: [
          { group: 'A_对照组', n: 67, ci_low: -1.5, ci_high: 2.5 },
          { group: 'B_标准组', n: 4, ci_low: null, ci_high: Number.POSITIVE_INFINITY },
        ],
      },
    })

    expect(wrapper.text()).toContain('67')
    expect(wrapper.text()).not.toContain('67.0000')
    expect(wrapper.text()).toContain('[-1.5000, 2.5000]')
    expect(wrapper.text()).toContain('—')
    expect(wrapper.find('table').classes()).toContain('academic-table')
    expect(wrapper.find('tbody td').classes()).toContain('academic-sticky')
  })

  it('renders a semantic verdict banner', () => {
    const wrapper = mount(StatsVerdictBanner, {
      props: {
        status: 'significant',
        title: '两组差异显著',
        detail: 't = 3.21, p = 0.0021',
        badge: 'Welch t',
      },
    })

    expect(wrapper.attributes('data-status')).toBe('significant')
    expect(wrapper.text()).toContain('两组差异显著')
    expect(wrapper.text()).toContain('显著')
    expect(wrapper.text()).toContain('Welch t')
  })

  it('provides an accessible scientific chart theme', () => {
    expect(SCI_PALETTE.length).toBeGreaterThanOrEqual(8)
    const option = withSciChartDefaults({
      xAxis: { type: 'value', name: '理论分位数' },
      yAxis: { type: 'value', name: '样本分位数', nameGap: 52 },
      series: [],
    })

    expect(option.grid).toMatchObject({ top: 44, right: 28, bottom: 48, left: 60 })
    expect(option.legend).toMatchObject({ top: 6, left: 'center' })
    expect(option.xAxis.nameLocation).toBe('middle')
    expect(option.yAxis.nameGap).toBe(52)
  })
})
