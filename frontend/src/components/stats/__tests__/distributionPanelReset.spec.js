// @vitest-environment jsdom
import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import DistributionPanel from '../DistributionPanel.vue'

vi.mock('echarts', () => ({
  init: () => ({
    setOption: vi.fn(),
    resize: vi.fn(),
    clear: vi.fn(),
    dispose: vi.fn(),
    getDataURL: vi.fn(() => 'data:image/png;base64,test'),
  }),
}))

describe('DistributionPanel dataset reset contract', () => {
  it('exposes the required props and clears result when datasetKey changes', async () => {
    const wrapper = mount(DistributionPanel, {
      props: {
        fileId: 'file-a',
        datasetKey: 'file-a#Sheet1#0',
        columnsInfo: [{ name: '温度 (℃)', suggested_role: 'numeric' }],
        groupCol: '',
        groups: [],
        active: true,
      },
    })
    expect(wrapper.props()).toMatchObject({
      fileId: 'file-a',
      datasetKey: 'file-a#Sheet1#0',
      columnsInfo: [{ name: '温度 (℃)', suggested_role: 'numeric' }],
      groupCol: '',
      groups: [],
      active: true,
    })
    expect(wrapper.text()).toContain('温度 (℃)')
    await wrapper.setProps({ datasetKey: 'file-a#Sheet2#1' })
    expect(wrapper.emitted('result')?.at(-1)).toEqual([null])
  })
})
