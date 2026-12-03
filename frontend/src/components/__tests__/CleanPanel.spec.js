// @vitest-environment jsdom

import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import CleanPanel from '../CleanPanel.vue'

vi.mock('../../api/client.js', () => ({
  cleanDataFile: vi.fn(),
  getDownloadUrl: vi.fn(() => '/api/download/file-1'),
}))

import { cleanDataFile } from '../../api/client.js'

const cleanResponse = {
  before_stats: { rows: 71, cols: 4, total_missing: 12, duplicate_rows: 5 },
  after_stats: { rows: 65, cols: 4, total_missing: 0, duplicate_rows: 0 },
  logs: ['清理空格', '删除重复行', '填充缺失值', '处理组内异常值', '导出清洗表'],
  preview: [{ group: 'A', value: 1 }],
}

describe('CleanPanel v0.7 diff experience', () => {
  beforeEach(() => {
    cleanDataFile.mockReset()
    cleanDataFile.mockResolvedValue(cleanResponse)
  })

  it('renders a compact before/after diff and expands audit logs', async () => {
    const wrapper = mount(CleanPanel, {
      props: {
        fileId: 'file-1',
        duplicateRows: 5,
        columns: [
          { name: 'group', suggested_role: 'group', missing_count: 0 },
          { name: 'value', suggested_role: 'numeric', missing_count: 12 },
        ],
      },
    })

    const runButton = wrapper.findAll('button').find((button) => button.text().includes('执行清洗'))
    expect(runButton).toBeTruthy()
    await runButton.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('清洗前后 Diff')
    expect(wrapper.text()).toContain('71')
    expect(wrapper.text()).toContain('65')
    expect(wrapper.text()).toContain('-6')
    expect(wrapper.text()).toContain('展开全部 5 条')

    const expandButton = wrapper.findAll('button').find((button) => button.text().includes('展开全部'))
    await expandButton.trigger('click')
    expect(wrapper.text()).toContain('导出清洗表')
    expect(wrapper.emitted('cleaned')).toHaveLength(1)
  })
})
