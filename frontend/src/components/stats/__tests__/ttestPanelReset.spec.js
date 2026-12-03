// @vitest-environment jsdom
import { shallowMount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TTestPanel from '../TTestPanel.vue'

describe('TTestPanel dataset contract', () => {
  it('follows the shared panel contract and clears the parent result on datasetKey change', async () => {
    const wrapper = shallowMount(TTestPanel, {
      props: {
        fileId: 'file-1',
        datasetKey: 'file-1#Sheet1#0',
        columnsInfo: [
          { name: 'score', suggested_role: 'numeric' },
          { name: 'group', suggested_role: 'group' },
        ],
        groupCol: 'group',
        groups: ['A', 'B'],
        active: true,
      },
    })

    await wrapper.setProps({ datasetKey: 'file-1#Sheet2#0' })

    expect(wrapper.emitted('result')).toBeTruthy()
    expect(wrapper.emitted('result').some((args) => args[0] === null)).toBe(true)
    wrapper.unmount()
  })
})
