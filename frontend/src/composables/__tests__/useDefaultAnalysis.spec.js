import { describe, expect, it, vi } from 'vitest'
import { nextTick, ref } from 'vue'

import { useDefaultAnalysis } from '../useDefaultAnalysis.js'

function deferred() {
  let resolve
  let reject
  const promise = new Promise((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })
  return { promise, resolve, reject }
}

describe('useDefaultAnalysis', () => {
  it('fetches the current dataset and exposes the result', async () => {
    const fileId = ref('file-1')
    const datasetKey = ref('file-1#Sheet1#0')
    const analyze = vi.fn().mockResolvedValue({ rows: 12 })
    const state = useDefaultAnalysis({
      getFileId: () => fileId.value,
      getDatasetKey: () => datasetKey.value,
      analyze,
    })

    await state.refreshDefaultAnalysis()

    expect(analyze).toHaveBeenCalledOnce()
    expect(analyze).toHaveBeenCalledWith('file-1')
    expect(state.analysisResult.value).toEqual({ rows: 12 })
    expect(state.analysisDatasetKey.value).toBe('file-1#Sheet1#0')
    expect(state.analysisLoading.value).toBe(false)
  })

  it('discards a stale response and keeps the newest dataset result', async () => {
    const fileId = ref('file-1')
    const datasetKey = ref('file-1#Sheet1#0')
    const first = deferred()
    const second = deferred()
    const analyze = vi.fn()
      .mockReturnValueOnce(first.promise)
      .mockReturnValueOnce(second.promise)
    const state = useDefaultAnalysis({
      getFileId: () => fileId.value,
      getDatasetKey: () => datasetKey.value,
      analyze,
    })

    const oldRequest = state.refreshDefaultAnalysis()
    datasetKey.value = 'file-1#Sheet2#0'
    const newRequest = state.refreshDefaultAnalysis()
    second.resolve({ rows: 20, source: 'parsed' })
    await newRequest
    first.resolve({ rows: 10, source: 'parsed' })
    await oldRequest
    await nextTick()

    expect(state.analysisResult.value).toEqual({ rows: 20, source: 'parsed' })
    expect(state.analysisDatasetKey.value).toBe('file-1#Sheet2#0')
  })

  it('deduplicates in-flight work and refreshes only after a key change', async () => {
    const fileId = ref('file-1')
    const datasetKey = ref('file-1#Sheet1#0')
    const pending = deferred()
    const analyze = vi.fn()
      .mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce({ rows: 21 })
    const state = useDefaultAnalysis({
      getFileId: () => fileId.value,
      getDatasetKey: () => datasetKey.value,
      analyze,
    })

    const initial = state.refreshDefaultAnalysis()
    const duplicate = state.refreshDefaultAnalysis()
    await Promise.resolve()
    expect(analyze).toHaveBeenCalledOnce()
    pending.resolve({ rows: 11 })
    await Promise.all([initial, duplicate])
    await state.ensureCurrentAnalysis()
    expect(analyze).toHaveBeenCalledOnce()

    datasetKey.value = 'file-1#Sheet1#1'
    await state.ensureCurrentAnalysis()
    expect(analyze).toHaveBeenCalledTimes(2)
    expect(state.analysisResult.value).toEqual({ rows: 21 })
  })
})
