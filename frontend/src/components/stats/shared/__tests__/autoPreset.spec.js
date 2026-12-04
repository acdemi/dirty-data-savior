import { describe, expect, it } from 'vitest'
import { firstEmptyValue, suggestPanelPreset } from '../autoPreset.js'

const columns = [
  { name: 'growth_rate', suggested_role: 'numeric' },
  { name: 'yield_g', suggested_role: 'numeric' },
  { name: 'water_ml', suggested_role: 'numeric' },
  { name: 'ph', suggested_role: 'numeric' },
  { name: 'group', suggested_role: 'group' },
  { name: 'batch', suggested_role: 'text' },
  { name: 'outcome', suggested_role: 'categorical' },
]

describe('suggestPanelPreset', () => {
  it('prefills t-test metrics and the first two groups', () => {
    expect(suggestPanelPreset('ttest', columns, 'group', ['A', 'B', 'C'])).toEqual({
      metric: 'growth_rate',
      metricA: 'growth_rate',
      metricB: 'yield_g',
      groupA: 'A',
      groupB: 'B',
    })
  })

  it('prefills the expected variable counts for multivariate panels', () => {
    expect(suggestPanelPreset('distribution', columns).metrics).toEqual([
      'growth_rate',
      'yield_g',
      'water_ml',
    ])
    expect(suggestPanelPreset('correlation', columns).metrics).toHaveLength(4)
    expect(suggestPanelPreset('pca', columns).metrics).toHaveLength(4)
  })

  it('chooses categorical factors and outcome without duplicating them', () => {
    expect(suggestPanelPreset('twoway', columns).factorA).toBe('group')
    expect(suggestPanelPreset('twoway', columns).factorB).toBe('batch')
    expect(suggestPanelPreset('contingency', columns)).toMatchObject({
      rowCol: 'group',
      colCol: 'batch',
    })
    expect(suggestPanelPreset('logistic', columns).targetY).toBe('outcome')
  })
})

describe('firstEmptyValue', () => {
  it('never overrides an existing scalar or non-empty array', () => {
    expect(firstEmptyValue('user', 'suggested')).toBe('user')
    expect(firstEmptyValue(['user'], ['suggested'], true)).toEqual(['user'])
  })

  it('uses a suggested value when current state is empty', () => {
    expect(firstEmptyValue('', 'suggested')).toBe('suggested')
    expect(firstEmptyValue([], ['suggested'], true)).toEqual(['suggested'])
  })
})
