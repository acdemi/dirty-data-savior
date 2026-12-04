function columnName(column) {
  return typeof column === 'string' ? column : column?.name
}

export function numericColumnsOf(columnsInfo = []) {
  return (columnsInfo || [])
    .filter((column) => typeof column === 'string' || column?.suggested_role === 'numeric')
    .map(columnName)
    .filter(Boolean)
}

export function categoricalColumnsOf(columnsInfo = []) {
  return (columnsInfo || [])
    .filter((column) => ['group', 'categorical', 'text'].includes(column?.suggested_role))
    .map(columnName)
    .filter(Boolean)
}

function take(items, count) {
  return items.slice(0, count)
}

/**
 * 只返回建议值，不自动发起请求。调用方必须保留用户已有的非空选择。
 */
export function suggestPanelPreset(mode, columnsInfo = [], groupCol = '', groups = []) {
  const numeric = numericColumnsOf(columnsInfo)
  const categorical = categoricalColumnsOf(columnsInfo)
  const availableGroups = Array.isArray(groups) ? groups : []
  const binaryTarget =
    categorical.find((name) => String(name).toLowerCase().includes('outcome')) ||
    categorical.find((name) => String(name).toLowerCase().includes('class')) ||
    categorical.at(-1) ||
    ''

  const presets = {
    ttest: {
      metric: numeric[0] || '',
      metricA: numeric[0] || '',
      metricB: numeric[1] || '',
      groupA: availableGroups[0] || '',
      groupB: availableGroups[1] || '',
    },
    difference: {
      metric: numeric[0] || '',
      controlGroup: availableGroups[0] || '',
    },
    contingency: {
      rowCol: categorical[0] || groupCol || '',
      colCol: categorical.find((name) => name !== (categorical[0] || groupCol)) || '',
    },
    twoway: {
      factorA: categorical[0] || '',
      factorB: categorical.find((name) => name !== categorical[0]) || '',
      metric: numeric[0] || '',
    },
    distribution: {
      metrics: take(numeric, 3),
    },
    correlation: {
      metrics: take(numeric, 4),
    },
    regression: {
      targetY: numeric[0] || '',
      features: take(numeric.slice(1), 3),
    },
    pca: {
      metrics: take(numeric, 4),
    },
    logistic: {
      targetY: binaryTarget,
      features: take(numeric, 3),
    },
  }
  return presets[mode] || {}
}

export function firstEmptyValue(current, suggested, isArray = false) {
  if (isArray) return Array.isArray(current) && current.length ? current : [...(suggested || [])]
  return current || suggested || ''
}
