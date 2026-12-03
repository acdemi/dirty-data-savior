import axios from 'axios'

const apiClient = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

function stringifyDetail(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item
        if (item && typeof item === 'object') {
          return item.msg || item.detail || JSON.stringify(item)
        }
        return String(item)
      })
      .filter(Boolean)
      .join('；')
  }
  if (detail && typeof detail === 'object') {
    return detail.msg || detail.detail || JSON.stringify(detail)
  }
  return ''
}

export function getApiErrorMessage(error) {
  const detail = stringifyDetail(error?.response?.data?.detail)
  if (detail) return detail
  return error?.message || '网络请求异常，请确认后端服务是否已启动'
}

// 响应拦截器：统一提取后端错误信息
apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    return Promise.reject(new Error(getApiErrorMessage(error)))
  }
)

/**
 * 检查后端健康状态
 */
export function checkHealth() {
  return apiClient.get('/health')
}

/**
 * 上传 CSV / XLSX 文件并获取数据体检报告
 * @param {File} file
 * @param {Function} onUploadProgress
 * @param {string} [sheetName] - 可选的 Excel Sheet 名称
 */
export function uploadDataFile(file, onUploadProgress, sheetName = null) {
  const formData = new FormData()
  formData.append('file', file)

  const params = sheetName ? { sheet_name: sheetName } : undefined
  return apiClient.post('/upload', formData, {
    params,
    headers: {
      'Content-Type': 'multipart/form-data',
    },
    onUploadProgress,
  })
}

/**
 * 切换已上传 Excel 文件的工作表 (Sheet)
 * @param {string} fileId
 * @param {string} sheetName
 */
export function switchExcelSheet(fileId, sheetName) {
  return apiClient.post('/switch-sheet', {
    file_id: fileId,
    sheet_name: sheetName,
  })
}

/**
 * 一键加载内置示例脏数据并获取数据体检报告
 * @param {string} sampleName - 'sensor_logs_dirty.csv' | 'experiment_groups_dirty.csv'
 */
export function loadSampleDataset(sampleName) {
  return apiClient.post(`/samples/${encodeURIComponent(sampleName)}`)
}

/**
 * 提交清洗策略并执行自动清洗
 * @param {Object} payload - { file_id, drop_duplicates, missing_strategy, outlier_method, outlier_action, group_col, group_wise_clean, ignore_cols }
 */
export function cleanDataFile(payload) {
  return apiClient.post('/clean', payload)
}

/**
 * 获取清洗后 CSV 的下载 URL
 * @param {string} fileId
 */
export function getDownloadUrl(fileId) {
  return `/api/download/${encodeURIComponent(fileId)}`
}

/**
 * 获取默认一键自动字段分类、统计检验与可视化图表数据
 * @param {string} fileId
 */
export function analyzeDataFile(fileId) {
  return apiClient.get(`/analyze/${encodeURIComponent(fileId)}`)
}

/**
 * 提交自选分组、对照组与自选图表类型执行深度分析
 * @param {Object} payload - { file_id, group_col, selected_groups, control_group, selected_metrics, chart_types, sort_by }
 */
export function customAnalyzeDataFile(payload) {
  return apiClient.post('/analyze/custom', payload)
}

/**
 * 回归与 R² 解释度分析（一元线性/二次拟合对比 + 多元 OLS + 特征重要性）
 * @param {Object} payload - { file_id, group_col, selected_groups, target_y, feature_xs }
 */
export function runRegressionAnalysis(payload) {
  return apiClient.post('/stats/regression', payload)
}

/**
 * 组间差异、前提体检与效应量分析（Shapiro-Wilk / Levene / ANOVA / Kruskal / Post-hoc / CLD）
 * @param {Object} payload - { file_id, group_col, selected_groups, metric, control_group, test_mode }
 */
export function runDifferenceAnalysis(payload) {
  return apiClient.post('/stats/difference', payload)
}

/**
 * 深度相关性分析（r / p / r² / 显著性矩阵 + Top 强相关对）
 * @param {Object} payload - { file_id, group_col, selected_groups, metrics, method }
 */
export function runCorrelationAnalysis(payload) {
  return apiClient.post('/stats/correlation', payload)
}

/**
 * PCA 主成分降维与载荷分析
 * @param {Object} payload - { file_id, group_col, selected_groups, metrics }
 */
export function runPcaAnalysis(payload) {
  return apiClient.post('/stats/pca', payload)
}

/** T 检验工作台：独立 / 配对 / 单样本。 */
export function runTTestAnalysis(payload) {
  return apiClient.post('/stats/ttest', payload)
}

/** 分类变量列联表检验。 */
export function runContingencyAnalysis(payload) {
  return apiClient.post('/stats/contingency', payload)
}

/** 双因素方差分析。 */
export function runTwoWayAnovaAnalysis(payload) {
  return apiClient.post('/stats/twoway', payload)
}

/** 分布、分位数、正态性与 Q-Q 诊断。 */
export function runDistributionAnalysis(payload) {
  return apiClient.post('/stats/distribution', payload)
}

/** 二分类逻辑回归。 */
export function runLogisticAnalysis(payload) {
  return apiClient.post('/stats/logistic', payload)
}

/** 一键打包清洗数据、报告与统计摘要。 */
export function exportAnalysisBundle(payload) {
  return apiClient.post('/export/bundle', payload, {
    responseType: 'blob',
    timeout: 120000,
  })
}

export default apiClient
