export const SCI_PALETTE = [
  '#0072B2',
  '#E69F00',
  '#009E73',
  '#CC79A7',
  '#56B4E9',
  '#D55E00',
  '#F0E442',
  '#334155',
]

const BASE_GRID = {
  top: 44,
  right: 28,
  bottom: 48,
  left: 60,
  containLabel: true,
}

const BASE_LEGEND = {
  top: 6,
  left: 'center',
  orient: 'horizontal',
  icon: 'roundRect',
  itemWidth: 10,
  itemHeight: 7,
  itemGap: 14,
  textStyle: {
    color: '#475569',
    fontSize: 11,
  },
}

function mergeNamedGrid(grid) {
  if (Array.isArray(grid)) {
    return grid.map((item) => ({ ...BASE_GRID, ...(item || {}) }))
  }
  return { ...BASE_GRID, ...(grid || {}) }
}

function withAxisDefaults(axis, isYAxis) {
  const apply = (item) => {
    const source = item || {}
    const hasName = Boolean(source.name)
    return {
      axisLine: { lineStyle: { color: '#94A3B8' } },
      axisTick: { lineStyle: { color: '#94A3B8' } },
      axisLabel: { color: '#64748B', fontSize: 11 },
      splitLine: {
        lineStyle: {
          color: '#E2E8F0',
          type: 'dashed',
        },
      },
      ...source,
      ...(hasName
        ? {
            nameLocation: source.nameLocation || 'middle',
            nameGap: source.nameGap ?? (isYAxis ? 48 : 34),
            nameTextStyle: {
              color: '#64748B',
              fontSize: 11,
              ...(source.nameTextStyle || {}),
            },
          }
        : {}),
    }
  }
  return Array.isArray(axis) ? axis.map(apply) : apply(axis)
}

export function withSciChartDefaults(option = {}) {
  const legend = option.legend === false
    ? false
    : {
        ...BASE_LEGEND,
        ...(option.legend || {}),
        textStyle: {
          ...BASE_LEGEND.textStyle,
          ...((option.legend && option.legend.textStyle) || {}),
        },
      }
  return {
    color: SCI_PALETTE,
    animationDuration: 360,
    textStyle: {
      color: '#334155',
      fontFamily: 'Inter, "Noto Sans SC", "Microsoft YaHei", sans-serif',
      ...(option.textStyle || {}),
    },
    tooltip: {
      backgroundColor: 'rgba(255, 255, 255, 0.98)',
      borderColor: '#E2E8F0',
      borderWidth: 1,
      textStyle: { color: '#1E293B', fontSize: 12 },
      extraCssText: 'box-shadow: 0 8px 24px rgba(15, 23, 42, 0.10); border-radius: 8px;',
      ...(option.tooltip || {}),
    },
    ...option,
    grid: mergeNamedGrid(option.grid),
    legend,
    xAxis: withAxisDefaults(option.xAxis, false),
    yAxis: withAxisDefaults(option.yAxis, true),
  }
}
