import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock auth-fetch at module level
vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: vi.fn()
}))

import { createApi, createRawApi } from '@/utils/http/api-base'
import { authFetch } from '@/utils/http/auth-fetch'

const mockedAuthFetch = vi.mocked(authFetch)

function mockJsonResponse(data: unknown, ok = true, status = 200) {
  return {
    ok,
    status,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null)
    },
    json: async () => data,
    text: async () => JSON.stringify(data)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  } as any
}

function mockHtmlResponse(ok = true, status = 200) {
  return {
    ok,
    status,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'text/html' : null)
    },
    json: async () => ({}),
    text: async () => '<!doctype html><html></html>'
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  } as any
}

beforeEach(() => {
  mockedAuthFetch.mockReset()
})

describe('createApi', () => {
  describe('post', () => {
    it('calls authFetch with correct URL and method', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.post('/items')
      expect(mockedAuthFetch).toHaveBeenCalledTimes(1)
      const [url, options] = mockedAuthFetch.mock.calls[0]
      expect(url).toBe('/api/test/items')
      expect(options?.method).toBe('POST')
    })

    it('sets Content-Type header when body is provided', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.post('/items', { name: 'foo' })
      const [, options] = mockedAuthFetch.mock.calls[0]
      expect((options?.headers as Record<string, string> | undefined)?.['Content-Type']).toBe(
        'application/json'
      )
      expect(options?.body).toBe(JSON.stringify({ name: 'foo' }))
    })

    it('does not set Content-Type when no body', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.post('/items')
      const [, options] = mockedAuthFetch.mock.calls[0]
      expect(options?.headers).toBeUndefined()
      expect(options?.body).toBeUndefined()
    })

    it('extracts result.data from response', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: { id: 1 } }))
      const api = createApi('/api/test')
      const result = await api.post('/items', { name: 'foo' })
      expect(result).toEqual({ id: 1 })
    })

    it('accepts string config as basePath', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'ok' }))
      const api = createApi('/api/my-module')
      await api.get('/list')
      expect(mockedAuthFetch.mock.calls[0][0]).toBe('/api/my-module/list')
    })

    it('accepts object config with basePath', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'ok' }))
      const api = createApi({ basePath: '/api/obj' })
      await api.get('/list')
      expect(mockedAuthFetch.mock.calls[0][0]).toBe('/api/obj/list')
    })
  })

  describe('get', () => {
    it('calls authFetch with correct URL', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.get('/items')
      expect(mockedAuthFetch.mock.calls[0][0]).toBe('/api/test/items')
    })

    it('builds query string from params', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.get('/items', { page: 1, size: 10 })
      const url = mockedAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('?')
      expect(url).toContain('page=1')
      expect(url).toContain('size=10')
    })

    it('filters undefined, null, and empty string from params', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.get('/items', { a: 1, b: undefined, c: null, d: '', e: 'valid' })
      const url = mockedAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('a=1')
      expect(url).toContain('e=valid')
      expect(url).not.toContain('b=')
      expect(url).not.toContain('c=')
      expect(url).not.toContain('d=')
    })

    it('does not append ? when no params', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.get('/items')
      const url = mockedAuthFetch.mock.calls[0][0] as string
      expect(url).not.toContain('?')
    })
  })

  describe('put', () => {
    it('calls authFetch with PUT method', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.put('/items/1', { name: 'updated' })
      const [url, options] = mockedAuthFetch.mock.calls[0]
      expect(url).toBe('/api/test/items/1')
      expect(options?.method).toBe('PUT')
      expect((options?.headers as Record<string, string> | undefined)?.['Content-Type']).toBe(
        'application/json'
      )
    })
  })

  describe('del', () => {
    it('calls authFetch with DELETE method', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: undefined }))
      const api = createApi('/api/test')
      await api.del('/items/1')
      const [url, options] = mockedAuthFetch.mock.calls[0]
      expect(url).toBe('/api/test/items/1')
      expect(options?.method).toBe('DELETE')
    })
  })

  describe('req', () => {
    it('supports custom method via options', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.req('/items', { method: 'PATCH', body: { status: 1 } })
      const [url, options] = mockedAuthFetch.mock.calls[0]
      expect(url).toBe('/api/test/items')
      expect(options?.method).toBe('PATCH')
      expect((options?.headers as Record<string, string> | undefined)?.['Content-Type']).toBe(
        'application/json'
      )
    })

    it('defaults to GET when no method specified', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ data: 'test' }))
      const api = createApi('/api/test')
      await api.req('/items')
      const [, options] = mockedAuthFetch.mock.calls[0]
      expect(options?.method).toBe('GET')
    })
  })

  describe('error handling', () => {
    it('throws on non-2xx response', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ message: 'Not found' }, false, 404))
      const api = createApi('/api/test')
      await expect(api.get('/items')).rejects.toThrow('Not found')
    })

    it('throws on non-JSON response', async () => {
      mockedAuthFetch.mockResolvedValue(mockHtmlResponse(true, 200))
      const api = createApi('/api/test')
      await expect(api.get('/items')).rejects.toThrow()
    })

    it('throws when result.error is present', async () => {
      mockedAuthFetch.mockResolvedValue(mockJsonResponse({ error: 'Something went wrong' }))
      const api = createApi('/api/test')
      await expect(api.get('/items')).rejects.toThrow('Something went wrong')
    })

    it('uses custom extractError function', async () => {
      mockedAuthFetch.mockResolvedValue(
        mockJsonResponse({ code: 42, detail: 'custom error' }, false, 500)
      )
      const api = createApi({
        basePath: '/api/test',
        extractError: (result) => `Code ${result.code}: ${result.detail}`
      })
      await expect(api.get('/items')).rejects.toThrow('Code 42: custom error')
    })
  })
})

describe('createRawApi', () => {
  it('returns full JSON response without extracting data', async () => {
    const fullResponse = { records: [1, 2, 3], total: 3 }
    mockedAuthFetch.mockResolvedValue(mockJsonResponse(fullResponse))
    const raw = createRawApi('/api/raw')
    const result = await raw.get('/list')
    expect(result).toEqual(fullResponse)
  })

  it('builds query string for get with params', async () => {
    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ ok: true }))
    const raw = createRawApi('/api/raw')
    await raw.get('/list', { page: 2, filter: 'all' })
    const url = mockedAuthFetch.mock.calls[0][0] as string
    expect(url).toContain('page=2')
    expect(url).toContain('filter=all')
  })

  it('post sets Content-Type with body', async () => {
    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ ok: true }))
    const raw = createRawApi('/api/raw')
    await raw.post('/save', { data: 1 })
    const [, options] = mockedAuthFetch.mock.calls[0]
    expect(options?.method).toBe('POST')
    expect((options?.headers as Record<string, string> | undefined)?.['Content-Type']).toBe(
      'application/json'
    )
  })

  it('throws on non-2xx for raw API', async () => {
    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ message: 'Forbidden' }, false, 403))
    const raw = createRawApi('/api/raw')
    await expect(raw.get('/list')).rejects.toThrow('Forbidden')
  })

  it('throws on non-JSON response for raw API', async () => {
    mockedAuthFetch.mockResolvedValue(mockHtmlResponse(true, 200))
    const raw = createRawApi('/api/raw')
    await expect(raw.get('/list')).rejects.toThrow()
  })

  it('supports put and del methods', async () => {
    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ ok: true }))
    const raw = createRawApi('/api/raw')
    await raw.put('/item/1', { name: 'x' })
    expect(mockedAuthFetch.mock.calls[0][1]?.method).toBe('PUT')

    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ ok: true }))
    await raw.del('/item/1')
    expect(mockedAuthFetch.mock.calls[1][1]?.method).toBe('DELETE')
  })

  it('supports req with custom options', async () => {
    mockedAuthFetch.mockResolvedValue(mockJsonResponse({ ok: true }))
    const raw = createRawApi('/api/raw')
    await raw.req('/custom', { method: 'POST', body: { a: 1 } })
    const [url, options] = mockedAuthFetch.mock.calls[0]
    expect(url).toBe('/api/raw/custom')
    expect(options?.method).toBe('POST')
    expect((options?.headers as Record<string, string> | undefined)?.['Content-Type']).toBe(
      'application/json'
    )
  })
})
