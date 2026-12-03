// @vitest-environment jsdom

import { defineComponent, h, nextTick } from 'vue'
import { mount, shallowMount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AnalysisPanel from '../AnalysisPanel.vue'
import RegressionPanel from '../RegressionPanel.vue'
import DifferencePanel from '../DifferencePanel.vue'
import CorrelationPanel from '../CorrelationPanel.vue'
import PcaPanel from '../PcaPanel.vue'
import DistributionPanel from '../DistributionPanel.vue'
import TTestPanel from '../TTestPanel.vue'
import ContingencyPanel from '../ContingencyPanel.vue'
import TwoWayAnovaPanel from '../TwoWayAnovaPanel.vue'
import LogisticPanel from '../LogisticPanel.vue'

const nullStats = {
  regression: null,
  difference: null,
  correlation: null,
  pca: null,
  distribution: null,
  ttest: null,
  contingency: null,
  twoway: null,
  logistic: null,
}

function panelStub(name) {
  return defineComponent({
    name,
    emits: ['result'],
    props: {
      datasetKey: { type: String, default: '' },
      active: { type: Boolean, default: false },
    },
    setup() {
      return () => h('div', { 'data-panel': name })
    },
  })
}

const panelStubs = {
  RegressionPanel: panelStub('RegressionPanel'),
  DifferencePanel: panelStub('DifferencePanel'),
  CorrelationPanel: panelStub('CorrelationPanel'),
  PcaPanel: panelStub('PcaPanel'),
  DistributionPanel: panelStub('DistributionPanel'),
  TTestPanel: panelStub('TTestPanel'),
  ContingencyPanel: panelStub('ContingencyPanel'),
  TwoWayAnovaPanel: panelStub('TwoWayAnovaPanel'),
  LogisticPanel: panelStub('LogisticPanel'),
}

function childProps(overrides = {}) {
  return {
    fileId: 'file-1',
    groupCol: 'site',
    groups: ['A', 'B'],
    metricColumns: ['temperature', 'humidity', 'yield'],
    datasetKey: 'file-1#Sheet1#0',
    isActive: true,
    ...overrides,
  }
}

describe('dataset switch reset', () => {
  it('clears group selection, panel results, and upstream badges when datasetKey changes', async () => {
    const wrapper = mount(AnalysisPanel, {
      props: {
        fileId: 'file-1',
        columnsInfo: [
          { name: 'temperature', suggested_role: 'numeric' },
          { name: 'humidity', suggested_role: 'numeric' },
          { name: 'yield', suggested_role: 'numeric' },
        ],
        groupCandidates: { site: ['A', 'B'] },
        datasetKey: 'file-1#Sheet1#0',
        isActive: true,
      },
      global: { stubs: panelStubs },
    })

    expect(wrapper.text()).toContain('子集：site')

    for (const name of Object.keys(panelStubs)) {
      wrapper.findComponent({ name }).vm.$emit('result', { panel: name })
    }
    await nextTick()
    expect((wrapper.text().match(/已运行/g) || [])).toHaveLength(9)

    const eventCountBeforeReset = wrapper.emitted('stats-updated')?.length || 0
    await wrapper.setProps({
      datasetKey: 'file-1#Sheet2#0',
      groupCandidates: { treatment: ['control', 'treated'] },
    })
    await nextTick()

    const statsEvents = wrapper.emitted('stats-updated') || []
    expect(statsEvents.length).toBeGreaterThan(eventCountBeforeReset)
    expect(statsEvents.at(-1)[0]).toEqual(nullStats)
    expect(wrapper.text()).not.toContain('已运行')
    expect(wrapper.text()).not.toContain('子集：site')
    expect(wrapper.text()).toContain('全样本（未附加分组筛选）')

    for (const name of Object.keys(panelStubs)) {
      expect(wrapper.findComponent({ name }).props('datasetKey')).toBe('file-1#Sheet2#0')
    }

    await wrapper.find('select').setValue('treatment')
    expect(wrapper.text()).toContain('子集：treatment')

    wrapper.findComponent({ name: 'RegressionPanel' }).vm.$emit('result', { model: 'new' })
    await nextTick()
    expect((wrapper.emitted('stats-updated') || []).at(-1)[0].regression).toEqual({ model: 'new' })
  })

  it.each([
    ['regression', RegressionPanel],
    ['difference', DifferencePanel],
    ['correlation', CorrelationPanel],
    ['pca', PcaPanel],
  ])('notifies the parent from the %s panel and clears local metric selections', async (_name, component) => {
    const wrapper = shallowMount(component, { props: childProps() })

    if (component === RegressionPanel) {
      await wrapper.find('select').setValue('temperature')
      await wrapper.find('input[type="checkbox"]').setValue(true)
    } else if (component === DifferencePanel) {
      await wrapper.find('select').setValue('temperature')
      expect(wrapper.find('select').element.value).toBe('temperature')
    } else {
      await wrapper.find('input[type="checkbox"]').setValue(true)
    }
    if (component !== DifferencePanel) {
      expect(wrapper.text()).toContain('已选 1 项')
    }

    await wrapper.setProps({ datasetKey: 'file-1#Sheet2#0' })
    await nextTick()

    expect(wrapper.emitted('result').at(-1)).toEqual([null])
    if (component === RegressionPanel || component === DifferencePanel) {
      expect(wrapper.find('select').element.value).toBe('')
    } else {
      expect(wrapper.text()).toContain('已选 0 项')
    }
  })

  it.each([
    ['distribution', DistributionPanel],
    ['ttest', TTestPanel],
    ['contingency', ContingencyPanel],
    ['twoway', TwoWayAnovaPanel],
    ['logistic', LogisticPanel],
  ])('emits a null result from the %s panel when datasetKey changes', async (_name, component) => {
    const wrapper = shallowMount(component, { props: childProps() })
    await wrapper.setProps({ datasetKey: 'file-1#Sheet2#0' })
    await nextTick()
    expect(wrapper.emitted('result').at(-1)).toEqual([null])
  })
})
