import { beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => {
  const get = vi.fn()
  const post = vi.fn()
  const use = vi.fn()
  return {
    axios: {
      create: vi.fn(() => ({
        get,
        post,
        interceptors: { response: { use } },
      })),
    },
    get,
    post,
    use,
  }
})

vi.mock('axios', () => ({ default: mocks.axios }))

import {
  analyzeDataFile,
  checkHealth,
  getApiErrorMessage,
  getDownloadUrl,
  runRegressionAnalysis,
} from '../client.js'

describe('API 客户端', () => {
  beforeEach(() => {
    mocks.get.mockReset()
    mocks.post.mockReset()
  })

  it('响应拦截器直接返回响应体', () => {
    const onFulfilled = mocks.use.mock.calls[0][0]
    expect(onFulfilled({ data: { status: 'ok' } })).toEqual({ status: 'ok' })
  })

  it('将字符串 detail 转成可读错误', async () => {
    const onRejected = mocks.use.mock.calls[0][1]
    await expect(
      onRejected({ response: { data: { detail: '文件格式不支持' } } })
    ).rejects.toThrow('文件格式不支持')
  })

  it('将 FastAPI 校验数组转成可读错误', () => {
    expect(
      getApiErrorMessage({
        response: {
          data: {
            detail: [
              { loc: ['body', 'metric'], msg: 'Field required' },
              '分组列不存在',
              { code: 'custom_error' },
            ],
          },
        },
      })
    ).toBe('Field required；分组列不存在；{"code":"custom_error"}')
  })

  it('兼容对象 detail、网络错误和未知错误', () => {
    expect(
      getApiErrorMessage({
        response: { data: { detail: { msg: '指标不可为空' } } },
      })
    ).toBe('指标不可为空')
    expect(
      getApiErrorMessage({
        response: { data: { detail: { code: 'E_STATS' } } },
      })
    ).toBe('{"code":"E_STATS"}')
    expect(getApiErrorMessage({ message: 'Network Error' })).toBe('Network Error')
    expect(getApiErrorMessage({})).toBe('网络请求异常，请确认后端服务是否已启动')
  })

  it('封装健康检查、下载和回归请求', async () => {
    mocks.get.mockResolvedValue({ status: 'ok' })
    mocks.post.mockResolvedValue({ rows: 10 })
    const payload = {
      file_id: 'abc',
      target_y: 'y',
      feature_xs: ['x'],
    }

    await expect(checkHealth()).resolves.toEqual({ status: 'ok' })
    await expect(analyzeDataFile('a b')).resolves.toEqual({ status: 'ok' })
    await expect(runRegressionAnalysis(payload)).resolves.toEqual({ rows: 10 })
    expect(mocks.get).toHaveBeenCalledWith('/health')
    expect(mocks.get).toHaveBeenCalledWith('/analyze/a%20b')
    expect(mocks.post).toHaveBeenCalledWith('/stats/regression', payload)
    expect(getDownloadUrl('a b')).toBe('/api/download/a%20b')
  })
})
