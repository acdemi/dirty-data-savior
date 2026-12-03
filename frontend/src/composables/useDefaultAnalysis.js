import { ref } from 'vue'

import { analyzeDataFile, getApiErrorMessage } from '../api/client.js'

export function useDefaultAnalysis({
  getFileId,
  getDatasetKey,
  analyze = analyzeDataFile,
  formatError = getApiErrorMessage,
}) {
  const analysisResult = ref(null)
  const analysisDatasetKey = ref('')
  const analysisLoading = ref(false)
  const analysisError = ref('')

  let requestSerial = 0
  let activeRequest = null
  let activeDatasetKey = ''

  function resetDefaultAnalysis() {
    requestSerial += 1
    activeRequest = null
    activeDatasetKey = ''
    analysisResult.value = null
    analysisDatasetKey.value = ''
    analysisLoading.value = false
    analysisError.value = ''
  }

  async function refreshDefaultAnalysis() {
    const fileId = getFileId()
    const datasetKey = getDatasetKey()
    if (!fileId || !datasetKey) {
      resetDefaultAnalysis()
      return null
    }

    if (activeRequest && activeDatasetKey === datasetKey) {
      return activeRequest
    }

    const serial = ++requestSerial
    activeDatasetKey = datasetKey
    analysisLoading.value = true
    analysisError.value = ''
    if (analysisDatasetKey.value !== datasetKey) {
      analysisResult.value = null
      analysisDatasetKey.value = ''
    }

    const request = Promise.resolve()
      .then(() => analyze(fileId))
      .then((result) => {
        if (
          serial !== requestSerial ||
          datasetKey !== getDatasetKey() ||
          fileId !== getFileId()
        ) {
          return null
        }
        analysisResult.value = result
        analysisDatasetKey.value = datasetKey
        return result
      })
      .catch((error) => {
        if (serial === requestSerial && datasetKey === getDatasetKey()) {
          analysisResult.value = null
          analysisDatasetKey.value = ''
          analysisError.value = formatError(error)
        }
        return null
      })
      .finally(() => {
        if (serial === requestSerial) {
          activeRequest = null
          activeDatasetKey = ''
          analysisLoading.value = false
        }
      })

    activeRequest = request
    return request
  }

  async function ensureCurrentAnalysis() {
    const datasetKey = getDatasetKey()
    if (analysisResult.value && analysisDatasetKey.value === datasetKey) {
      return analysisResult.value
    }
    return refreshDefaultAnalysis()
  }

  return {
    analysisResult,
    analysisDatasetKey,
    analysisLoading,
    analysisError,
    refreshDefaultAnalysis,
    ensureCurrentAnalysis,
    resetDefaultAnalysis,
  }
}
