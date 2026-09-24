/**
 * src/api/beef 模块 API 测试
 *
 * 覆盖：beef-cattle, beef-crawler, beefo-data, article-sqlite
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock 辅助工具（logger / getErrorMessage）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const { mockClient, mockAuthFetch } = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  const mockAuthFetch = vi.fn()
  return { mockClient, mockAuthFetch }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
}))

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── mock 辅助工具 ─────────────────────────────────────────────────────────────
vi.mock('@/utils/logger', () => ({
  logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn(), debug: vi.fn() }
}))

vi.mock('@/utils/error', () => ({
  getErrorMessage: vi.fn((e: unknown) => (e instanceof Error ? e.message : String(e)))
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import * as beefoData from '../beefo-data'

describe('beefo-data.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getBeefoChinaProducts', () => {
    it('无参数调用 GET /products', async () => {
      const mockData = [{ id: 1, 供货类型: '现货' }]
      mockClient.get.mockResolvedValueOnce({ data: mockData, total: 1, page: 1, pageSize: 20 })
      const result = await beefoData.getBeefoChinaProducts()
      expect(mockClient.get).toHaveBeenCalledWith('/products', {})
      expect(result.data).toEqual(mockData)
      expect(result.total).toBe(1)
      expect(result.error).toBeNull()
    })

    it('有筛选参数时构造 query', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [], total: 0, page: 1, pageSize: 20 })
      await beefoData.getBeefoChinaProducts({
        page: 2,
        pageSize: 10,
        keyword: '牛肉',
        supplyType: '现货',
        sortBy: '价格',
        sortOrder: 'desc'
      })
      expect(mockClient.get).toHaveBeenCalledWith('/products', {
        page: '2',
        pageSize: '10',
        keyword: '牛肉',
        supplyType: '现货',
        sortBy: '价格',
        sortOrder: 'desc'
      })
    })

    it('返回数组格式时自动包装', async () => {
      const mockArr = [{ id: 1 }, { id: 2 }]
      mockClient.get.mockResolvedValueOnce(mockArr)
      const result = await beefoData.getBeefoChinaProducts()
      expect(result.data).toEqual(mockArr)
      expect(result.total).toBe(2)
    })

    it('异常时返回 error', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('network'))
      const result = await beefoData.getBeefoChinaProducts()
      expect(result.data).toEqual([])
      expect(result.error).toBe('network')
    })
  })

  describe('getBeefoChinaProductsCount', () => {
    it('返回 total 字段', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 42 })
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(42)
      expect(result.error).toBeNull()
    })

    it('返回 data 数组时取长度', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [1, 2, 3] })
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(3)
    })

    it('异常返回 0 + error', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('fail'))
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(0)
      expect(result.error).toBe('fail')
    })
  })

  describe('getBeefoChinaProductById', () => {
    it('调用 GET /products/:id', async () => {
      mockClient.get.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.getBeefoChinaProductById(1)
      expect(mockClient.get).toHaveBeenCalledWith('/products/1')
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('createBeefoChinaProduct', () => {
    it('调用 POST /products', async () => {
      const payload = {
        供货类型: '现货',
        产地: '巴西',
        部位: '牛腩',
        货币类型: 'CNY',
        更新时间: '2024-01-01'
      }
      mockClient.post.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.createBeefoChinaProduct(payload)
      expect(mockClient.post).toHaveBeenCalledWith('/products', payload)
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('updateBeefoChinaProduct', () => {
    it('调用 PUT /products/:id', async () => {
      const payload = { 产地: '阿根廷' }
      mockClient.put.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.updateBeefoChinaProduct(1, payload)
      expect(mockClient.put).toHaveBeenCalledWith('/products/1', payload)
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('deleteBeefoChinaProduct', () => {
    it('调用 DELETE /products/:id', async () => {
      mockClient.del.mockResolvedValueOnce({ ok: true })
      const result = await beefoData.deleteBeefoChinaProduct(1)
      expect(mockClient.del).toHaveBeenCalledWith('/products/1')
      expect(result.data).toEqual({ ok: true })
    })
  })

  describe('batchDeleteBeefoChinaProducts', () => {
    it('调用 POST /products/batch-delete', async () => {
      mockClient.post.mockResolvedValueOnce({ deleted: 3 })
      const result = await beefoData.batchDeleteBeefoChinaProducts([1, 2, 3])
      expect(mockClient.post).toHaveBeenCalledWith('/products/batch-delete', { ids: [1, 2, 3] })
      expect(result.data).toEqual({ deleted: 3 })
    })
  })

  describe('getBeefoChinaAllDistinctValues', () => {
    it('调用 GET /distinct-all 并映射中文字段', async () => {
      mockClient.get.mockResolvedValueOnce({
        供货类型: ['现货', '期货'],
        产地: ['巴西', '阿根廷'],
        部位: ['牛腩'],
        等级: ['A'],
        厂号: ['1234'],
        饲养方式: ['草饲'],
        货币类型: ['CNY'],
        更新时间: ['2024-01-01']
      })
      const result = await beefoData.getBeefoChinaAllDistinctValues()
      expect(mockClient.get).toHaveBeenCalledWith('/distinct-all')
      expect(result.data.supplyTypes).toEqual(['现货', '期货'])
      expect(result.data.locations).toEqual(['巴西', '阿根廷'])
      expect(result.data.parts).toEqual(['牛腩'])
      expect(result.data.grades).toEqual(['A'])
      expect(result.data.factoryNumbers).toEqual(['1234'])
      expect(result.data.feedingMethods).toEqual(['草饲'])
      expect(result.data.currencyTypes).toEqual(['CNY'])
      expect(result.data.updatedAtValues).toEqual(['2024-01-01'])
      expect(result.error).toBeNull()
    })

    it('异常时返回空数组', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('fail'))
      const result = await beefoData.getBeefoChinaAllDistinctValues()
      expect(result.data.supplyTypes).toEqual([])
      expect(result.error).toBe('fail')
    })
  })

  describe('getBeefoChinaDistinctValues', () => {
    it('从 allDistinctValues 中按字段提取', async () => {
      mockClient.get.mockResolvedValueOnce({
        供货类型: ['现货', '期货'],
        产地: ['巴西']
      })
      // getBeefoChinaAllDistinctValues 映射为英文 key（supplyTypes / locations / ...）
      const result = await beefoData.getBeefoChinaDistinctValues('supplyTypes')
      expect(result.data).toEqual(['现货', '期货'])
      expect(result.error).toBeNull()
    })

    it('字段不存在时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce({ 供货类型: ['现货'] })
      const result = await beefoData.getBeefoChinaDistinctValues('不存在')
      expect(result.data).toEqual([])
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// article-sqlite.ts（authFetch）
// ═══════════════════════════════════════════════════════════════════════════════
