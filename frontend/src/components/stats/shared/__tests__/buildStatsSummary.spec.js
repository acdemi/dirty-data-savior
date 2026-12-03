import { describe, expect, it } from 'vitest'
import fixture from '../__fixtures__/deep-stats-api.json'
import { buildDeepStatsSummary } from '../buildStatsSummary.js'

describe('buildDeepStatsSummary', () => {
  it('将四类真实 API 响应压缩成报告可消费的摘要', () => {
    const summary = buildDeepStatsSummary(fixture)

    expect(summary).toMatchObject({
      generated_from: 'Tab2 专业统计分析工作台',
      included_modes: [
        '回归与 R² 分析',
        '组间差异与效应量',
        '深度相关性分析',
        'PCA 降维与载荷',
      ],
      regression: {
        source: 'cleaned',
        rows: 66,
        target_y: 'yield_g',
        feature_xs: ['growth_rate', 'water_ml'],
      },
      difference: {
        group_col: 'group',
        metric: 'yield_g',
        test_mode_used: 'parametric',
      },
      correlation: {
        method: 'pearson',
        metrics: ['yield_g', 'growth_rate', 'water_ml'],
      },
      pca: {
        n_samples: 66,
        n_features: 3,
      },
    })

    expect(summary.regression.model.r2).toBeCloseTo(0.920617)
    expect(summary.regression.coefficients).toHaveLength(3)
    expect(summary.regression.coefficients[1]).toEqual({
      variable: 'growth_rate',
      coef: 41.66656,
      std_err: 9.550181,
      t_stat: 4.3629,
      p_value: 0.000049,
      vif: 7.8788,
      collinearity_warning: false,
    })
    expect(summary.difference.anova.eta_squared).toBeCloseTo(0.913591)
    expect(summary.difference.posthoc.comparisons[0]).toMatchObject({
      group: 'B_标准组',
      n: 22,
      p_adj: 0,
      sig_label: '***',
    })
    expect(summary.difference.cld.groups.map((item) => item.letters)).toEqual([
      'a',
      'b',
      'c',
    ])
    expect(summary.correlation.top_pairs[0]).toMatchObject({
      var1: 'yield_g',
      var2: 'water_ml',
      r: 0.9469,
      sig_label: '***',
    })
    expect(summary.pca.components_summary).toHaveLength(3)
    expect(summary.pca.dominant_loadings.pc1).toEqual({
      variable: 'yield_g',
      loading: 0.989553,
    })
  })

  it('剔除散点、矩阵、得分等大数组，只保留报告摘要字段', () => {
    const summary = buildDeepStatsSummary(fixture)

    expect(summary.correlation).not.toHaveProperty('r_matrix')
    expect(summary.correlation).not.toHaveProperty('p_matrix')
    expect(summary.pca).not.toHaveProperty('scores')
    expect(summary.regression).not.toHaveProperty('file_id')
    expect(summary.regression.univariate).toBeNull()
    expect(summary.regression.model).not.toHaveProperty('actual_vs_predicted')
    expect(summary.difference.posthoc.comparisons[0]).not.toHaveProperty('statistic')
    expect(summary.pca.loadings[0]).toEqual({
      variable: 'yield_g',
      pc1: 0.989553,
      pc2: -0.061321,
      pc3: 0.180023,
    })
  })

  it('支持单变量拟合、仅部分模式和空输入', () => {
    const partial = {
      regression: {
        source: 'parsed',
        rows: 8,
        n_obs: 7,
        target_y: 'y',
        feature_xs: ['x'],
        univariate: {
          x: 'x',
          linear: {
            r2: 0.8,
            p_value: 0.01,
            points: [[1, 1], [2, 2]],
          },
          quadratic: null,
          error_detail: null,
        },
        multiple: {},
      },
      pca: {
        loadings: [
          { variable: 'a', pc1: null, pc2: 0.2, pc3: null },
          { variable: 'b', pc1: -0.7, pc2: 0.9, pc3: -0.3 },
        ],
      },
    }

    const summary = buildDeepStatsSummary(partial)
    expect(summary.included_modes).toEqual(['回归与 R² 分析', 'PCA 降维与载荷'])
    expect(summary.regression.univariate.linear).toEqual({
      r2: 0.8,
      adj_r2: undefined,
      rmse: undefined,
      p_value: 0.01,
      formula: undefined,
      slope: undefined,
      intercept: undefined,
    })
    expect(summary.regression.model).toBeNull()
    expect(summary.pca.dominant_loadings).toEqual({
      pc1: { variable: 'b', loading: -0.7 },
      pc2: { variable: 'b', loading: 0.9 },
      pc3: { variable: 'b', loading: -0.3 },
    })

    expect(buildDeepStatsSummary(null)).toBeNull()
    expect(buildDeepStatsSummary({})).toBeNull()
  })

  it('保留后端失败原因和提示文本', () => {
    const summary = buildDeepStatsSummary({
      difference: {
        group_col: 'group',
        metric: 'y',
        warnings: ['样本量不足'],
        error_detail: '无法完成检验',
      },
      correlation: {
        metrics: ['x'],
        warnings: ['常数列已跳过'],
      },
    })

    expect(summary.difference.warnings).toEqual(['样本量不足'])
    expect(summary.difference.error_detail).toBe('无法完成检验')
    expect(summary.difference.assumptions.normality.tests).toEqual([])
    expect(summary.correlation.top_pairs).toEqual([])
    expect(summary.correlation.error_detail).toBeUndefined()
  })

  it('压缩 V7 五类新统计并剔除 ROC、矩阵、单元明细等大数组', () => {
    const summary = buildDeepStatsSummary({
      ttest: {
        mode: 'independent',
        metric: 'yield',
        parametric: { method: 'Welch', statistic: 2.4, p_value: 0.02 },
        nonparametric: { method: 'Mann-Whitney', statistic: 101, p_value: 0.03 },
        effect_sizes: { cohen_d: 0.6, hedges_g: 0.59 },
        plot: [[1, 2]],
      },
      contingency: {
        row_col: 'group',
        col_col: 'result',
        primary_test: { method: 'Fisher', statistic: 2.1, p_value: 0.01 },
        cramers_v: 0.31,
        observed: [[10, 4], [3, 12]],
      },
      twoway: {
        factor_a: 'temperature',
        factor_b: 'treatment',
        metric: 'yield',
        ss_type: 2,
        anova: [
          { term: 'interaction', label: '交互作用', f_stat: 4.2, p_value: 0.02, partial_eta_sq: 0.1 },
        ],
        cell_stats: [{ factor_a: 'A', factor_b: 'X', n: 3 }],
      },
      distribution: {
        results: [
          {
            metric: 'yield',
            n: 30,
            skewness: 0.2,
            kurtosis: -0.3,
            normality: { p_value: 0.06 },
            histogram: { counts: [1, 2, 3] },
            qq: { points: [[1, 2]] },
          },
        ],
      },
      logistic: {
        target_y: 'pass',
        feature_xs: ['yield'],
        positive_label: 'yes',
        coefficients: [{ variable: 'yield', coef: 1.2, odds_ratio: 3.3, p_value: 0.01 }],
        model: { n: 30, pseudo_r2: 0.2 },
        metrics: { auc: 0.83 },
        roc: { points: [[0, 0], [1, 1]] },
      },
    })

    expect(summary.included_modes).toEqual(
      expect.arrayContaining([
        'T 检验工作台',
        '列联表与卡方',
        '双因素 ANOVA',
        '分布与正态诊断',
        '二分类逻辑回归',
      ])
    )
    expect(summary.ttest.parametric.p_value).toBe(0.02)
    expect(summary.contingency).not.toHaveProperty('observed')
    expect(summary.twoway).not.toHaveProperty('cell_stats')
    expect(summary.distribution.results[0]).not.toHaveProperty('histogram')
    expect(summary.distribution.results[0]).not.toHaveProperty('qq')
    expect(summary.logistic).not.toHaveProperty('roc')
    expect(summary.logistic.coefficients[0].odds_ratio).toBe(3.3)
  })
})
