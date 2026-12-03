// 将 Tab2 九个统计接口的最新结果压缩为精简摘要，供 Tab3 报告使用（剔除散点/矩阵等大数组）

function pickUnivariateFit(fit) {
  if (!fit) return null
  return {
    r2: fit.r2,
    adj_r2: fit.adj_r2,
    rmse: fit.rmse,
    p_value: fit.p_value,
    formula: fit.formula,
    slope: fit.slope,
    intercept: fit.intercept,
  }
}

function summarizeRegression(data) {
  const multiple = data.multiple || {}
  const uni = data.univariate
  return {
    source: data.source,
    rows: data.rows,
    n_obs: data.n_obs,
    group_col: data.group_col,
    selected_groups: data.selected_groups,
    target_y: data.target_y,
    feature_xs: data.feature_xs,
    univariate: uni
      ? {
          x: uni.x,
          linear: pickUnivariateFit(uni.linear),
          quadratic: pickUnivariateFit(uni.quadratic),
          error_detail: uni.error_detail,
        }
      : null,
    model: multiple.model || null,
    coefficients: (multiple.coefficients || []).map((c) => ({
      variable: c.variable,
      coef: c.coef,
      std_err: c.std_err,
      t_stat: c.t_stat,
      p_value: c.p_value,
      vif: c.vif,
      collinearity_warning: c.collinearity_warning,
    })),
    collinearity_warning: Boolean(multiple.collinearity_warning),
    feature_importances: data.feature_importances || [],
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeDifference(data) {
  const assumptions = data.assumptions || {}
  const normality = assumptions.normality || {}
  const levene = assumptions.levene || {}
  const posthoc = data.posthoc || {}
  const cld = data.cld || {}
  return {
    source: data.source,
    rows: data.rows,
    group_col: data.group_col,
    selected_groups: data.selected_groups,
    metric: data.metric,
    control_group: data.control_group,
    test_mode: data.test_mode,
    test_mode_used: data.test_mode_used,
    descriptives: (data.descriptives || []).map((d) => ({
      group: d.group,
      n: d.n,
      mean: d.mean,
      sd: d.sd,
      median: d.median,
    })),
    assumptions: {
      normality: {
        all_normal: normality.all_normal,
        skipped_groups: normality.skipped_groups || [],
        note: normality.note,
        tests: (normality.tests || []).map((t) => ({
          group: t.group,
          n: t.n,
          p_value: t.p_value,
          is_normal: t.is_normal,
        })),
      },
      levene: {
        stat: levene.stat,
        p_value: levene.p_value,
        is_homogeneous: levene.is_homogeneous,
        note: levene.note,
      },
      recommendation: assumptions.recommendation,
    },
    anova: data.anova || null,
    kruskal: data.kruskal || null,
    posthoc: {
      method: posthoc.method,
      control_group: posthoc.control_group,
      note: posthoc.note,
      comparisons: (posthoc.comparisons || []).map((c) => ({
        group: c.group,
        n: c.n,
        mean: c.mean,
        sd: c.sd,
        median: c.median,
        p_value: c.p_value,
        p_adj: c.p_adj,
        sig_label: c.sig_label,
      })),
    },
    cld: {
      available: cld.available,
      method: cld.method,
      note: cld.note,
      groups: (cld.groups || []).map((g) => ({
        group: g.group,
        mean: g.mean,
        n: g.n,
        letters: g.letters,
      })),
    },
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeCorrelation(data) {
  return {
    source: data.source,
    rows: data.rows,
    method: data.method,
    metrics: data.metrics || [],
    group_col: data.group_col,
    selected_groups: data.selected_groups,
    top_pairs: (data.top_pairs || []).slice(0, 10),
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizePca(data) {
  const loadings = data.loadings || []
  const components = data.components_summary || []
  const dominant = {}
  for (const key of ['pc1', 'pc2', 'pc3']) {
    let best = null
    for (const item of loadings) {
      const value = item[key]
      if (value === null || value === undefined) continue
      if (!best || Math.abs(value) > Math.abs(best.value)) {
        best = { variable: item.variable, value }
      }
    }
    if (best) dominant[key] = { variable: best.variable, loading: best.value }
  }
  return {
    source: data.source,
    rows: data.rows,
    group_col: data.group_col,
    selected_groups: data.selected_groups,
    metrics: data.metrics || [],
    n_samples: data.n_samples,
    n_features: data.n_features,
    components_summary: components.slice(0, 6),
    loadings: loadings.map((l) => ({
      variable: l.variable,
      pc1: l.pc1,
      pc2: l.pc2,
      pc3: l.pc3,
    })),
    dominant_loadings: dominant,
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeTTest(data) {
  const testRecord = (item) => item && {
    method: item.method,
    statistic_name: item.statistic_name,
    statistic: item.statistic,
    df: item.df,
    p_value: item.p_value,
    mean_difference: item.mean_difference,
    ci_low: item.ci_low,
    ci_high: item.ci_high,
    sig_label: item.sig_label,
  }
  return {
    mode: data.mode,
    alternative: data.alternative,
    alpha: data.alpha,
    group_col: data.group_col,
    selected_groups: data.selected_groups || [],
    metric: data.metric,
    metric_a: data.metric_a,
    metric_b: data.metric_b,
    test_value: data.test_value,
    recommended_parametric: data.recommended_parametric,
    parametric: testRecord(data.parametric),
    nonparametric: testRecord(data.nonparametric),
    effect_sizes: data.effect_sizes || {},
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeContingency(data) {
  const testRecord = (item) => item && {
    method: item.method,
    statistic: item.statistic,
    p_value: item.p_value,
    dof: item.dof,
    odds_ratio: item.odds_ratio,
    sig_label: item.sig_label,
  }
  return {
    row_col: data.row_col,
    col_col: data.col_col,
    n_obs: data.n_obs,
    primary_test: testRecord(data.primary_test),
    pearson: testRecord(data.pearson),
    yates: testRecord(data.yates),
    fisher: testRecord(data.fisher),
    cramers_v: data.cramers_v,
    min_expected: data.min_expected,
    expected_lt5_ratio: data.expected_lt5_ratio,
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeTwoWay(data) {
  return {
    factor_a: data.factor_a,
    factor_b: data.factor_b,
    metric: data.metric,
    ss_type: data.ss_type,
    anova: (data.anova || []).map((item) => ({
      term: item.term,
      label: item.label,
      sum_sq: item.sum_sq,
      df: item.df,
      mean_sq: item.mean_sq,
      f_stat: item.f_stat,
      p_value: item.p_value,
      sig_label: item.sig_label,
      partial_eta_sq: item.partial_eta_sq,
    })),
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeDistribution(data) {
  return {
    results: (data.results || []).map((item) => ({
      metric: item.metric,
      n: item.n,
      missing: item.missing,
      mean: item.mean,
      sd: item.sd,
      skewness: item.skewness,
      kurtosis: item.kurtosis,
      min: item.min,
      p5: item.p5,
      p25: item.p25,
      p50: item.p50,
      p75: item.p75,
      p95: item.p95,
      max: item.max,
      iqr: item.iqr,
      normality: item.normality || null,
      warnings: item.warnings || [],
      error_detail: item.error_detail,
    })),
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

function summarizeLogistic(data) {
  return {
    target_y: data.target_y,
    feature_xs: data.feature_xs || [],
    positive_label: data.positive_label,
    negative_label: data.negative_label,
    coefficients: (data.coefficients || []).map((item) => ({
      variable: item.variable,
      coef: item.coef,
      std_err: item.std_err,
      z_stat: item.z_stat,
      p_value: item.p_value,
      sig_label: item.sig_label,
      odds_ratio: item.odds_ratio,
      or_ci_low: item.or_ci_low,
      or_ci_high: item.or_ci_high,
    })),
    model: data.model || null,
    confusion_matrix: data.confusion_matrix || null,
    metrics: data.metrics || null,
    warnings: data.warnings || [],
    error_detail: data.error_detail,
  }
}

export function buildDeepStatsSummary(results) {
  if (!results) return null
  const summary = {}
  if (results.regression) summary.regression = summarizeRegression(results.regression)
  if (results.difference) summary.difference = summarizeDifference(results.difference)
  if (results.correlation) summary.correlation = summarizeCorrelation(results.correlation)
  if (results.pca) summary.pca = summarizePca(results.pca)
  if (results.ttest) summary.ttest = summarizeTTest(results.ttest)
  if (results.contingency) summary.contingency = summarizeContingency(results.contingency)
  if (results.twoway) summary.twoway = summarizeTwoWay(results.twoway)
  if (results.distribution) summary.distribution = summarizeDistribution(results.distribution)
  if (results.logistic) summary.logistic = summarizeLogistic(results.logistic)
  if (!Object.keys(summary).length) return null
  const modes = Object.keys(summary).map((key) => ({
    regression: '回归与 R² 分析',
    difference: '组间差异与效应量',
    correlation: '深度相关性分析',
    pca: 'PCA 降维与载荷',
    ttest: 'T 检验工作台',
    contingency: '列联表与卡方',
    twoway: '双因素 ANOVA',
    distribution: '分布与正态诊断',
    logistic: '二分类逻辑回归',
  })[key])
  return {
    generated_from: 'Tab2 专业统计分析工作台',
    included_modes: modes,
    ...summary,
  }
}
