/**
 * src/api/market 模块 API 测试
 *
 * 覆盖：cattle-global, macro-analysis, market-data, market-insight, market-price,
 *      usda-market-price, mars-market, cost-benefit, overseas-live-cattle,
 *      shipping, base-data, agridata-eu, global-balance, industry-data,
 *      futures-discount, minerva-price
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - 验证请求构造（method + path + params + body）和响应处理（解包 / 兜底）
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

// ── mock authFetch ─────────────────────────────────────────────────────────────
function makeResponse(body: unknown, init: { ok?: boolean; status?: number } = {}) {
  const ok = init.ok ?? true
  const status = init.status ?? 200
  return {
    ok,
    status,
    headers: {
      get: (name: string) =>
        name.toLowerCase() === 'content-type' ? 'application/json' : null
    },
    json: async () => body,
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
    blob: async () => new Blob([JSON.stringify(body)])
  } as unknown as Response
}

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import * as cattleGlobal from '../cattle-global'
import * as macroAnalysis from '../macro-analysis'
import * as marketData from '../market-data'
import * as marketInsight from '../market-insight'
import * as marketPrice from '../market-price'
import * as usdaMarketPrice from '../usda-market-price'
import * as marsMarket from '../mars-market'
import * as costBenefit from '../cost-benefit'
import * as overseasLiveCattle from '../overseas-live-cattle'
import * as shipping from '../shipping'
import * as baseData from '../base-data'
import * as agridataEu from '../agridata-eu'
import * as globalBalance from '../global-balance'
import * as industryData from '../industry-data'
import * as futuresDiscount from '../futures-discount'
import * as minervaPrice from '../minerva-price'

describe('api/market 模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockClient.get.mockResolvedValue({})
    mockClient.post.mockResolvedValue({})
    mockClient.put.mockResolvedValue({})
    mockClient.del.mockResolvedValue(undefined)
    mockClient.req.mockResolvedValue({})
    mockAuthFetch.mockResolvedValue(makeResponse({}))
  })

  // ── cattle-global.ts ──────────────────────────────────────────────────────
  describe('cattle-global', () => {
    it('getSourceTables 从 /sources/:source 提取表名', async () => {
      mockClient.get.mockResolvedValueOnce({
        tables: [{ table: 't1' }, { table: 't2' }]
      })
      const result = await cattleGlobal.getSourceTables('brazil')
      expect(mockClient.get).toHaveBeenCalledWith('/sources/brazil')
      expect(result).toEqual(['t1', 't2'])
    })

    it('getTableData 并行获取 schema 和数据，并组装二维数组', async () => {
      mockClient.get
        .mockResolvedValueOnce({
          columns: [{ name: 'date', type: 'text' }, { name: 'value', type: 'real' }]
        })
        .mockResolvedValueOnce({
          success: true,
          data: {
            rows: [{ date: '2024-01', value: 1 }, { date: '2024-02', value: 2 }],
            total: 2,
            page: 1,
            page_size: 50
          }
        })
      const result = await cattleGlobal.getTableData('argentina', 'tbl', 1, 50)
      expect(mockClient.get).toHaveBeenCalledTimes(2)
      expect(result.columns).toHaveLength(2)
      expect(result.rows).toEqual([
        ['2024-01', 1],
        ['2024-02', 2]
      ])
      expect(result.total).toBe(2)
    })

    it('getColdStorage 调用 /cold-storage/ 并透传结果', async () => {
      const payload = { success: true, total: 1 }
      mockClient.get.mockResolvedValueOnce(payload)
      const res = await cattleGlobal.getColdStorage({ commodity: 'beef' })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/cold-storage/',
        expect.objectContaining({ commodity: 'beef' })
      )
      expect(res).toBe(payload)
    })

    it('getCftcCot 调用 climate/cftc-cot 端点', async () => {
      await cattleGlobal.getCftcCot({ commodity: 'live-cattle' })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/climate/cftc-cot',
        expect.objectContaining({ commodity: 'live-cattle' })
      )
    })

    it('getOecdMeatConsumption 调用 /oecd/meat-consumption', async () => {
      const payload = { data: [] }
      mockClient.get.mockResolvedValueOnce(payload)
      const res = await cattleGlobal.getOecdMeatConsumption()
      expect(mockClient.get).toHaveBeenCalledWith('/oecd/meat-consumption')
      expect(res).toBe(payload)
    })

    it('fetchOecdData 走 POST /oecd/fetch', async () => {
      mockClient.post.mockResolvedValueOnce({
        success: true,
        rows_inserted: 10
      })
      const res = await cattleGlobal.fetchOecdData()
      expect(mockClient.post).toHaveBeenCalledWith('/oecd/fetch', {})
      expect(res.rows_inserted).toBe(10)
    })

    it('getFaoSupplyDemand success=false 时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce({ success: false, data: null })
      const res = await cattleGlobal.getFaoSupplyDemand({ start_year: 2020 })
      expect(res).toEqual([])
    })

    it('getFaoSupplyDemand success=true 时返回 data', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: [{ year: 2020 }]
      })
      const res = await cattleGlobal.getFaoSupplyDemand()
      expect(res).toEqual([{ year: 2020 }])
    })

    it('getWasdeCommodities 从 data.commodities 提取', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: { commodities: ['beef', 'pork'] }
      })
      const res = await cattleGlobal.getWasdeCommodities()
      expect(res).toEqual(['beef', 'pork'])
    })

    it('getSecexTradeDetail 无数据时返回兜底分页结构', async () => {
      mockClient.get.mockResolvedValueOnce({ success: false, data: null })
      const res = await cattleGlobal.getSecexTradeDetail({ page: 2, page_size: 5 })
      expect(res).toEqual({ rows: [], total: 0, page: 2, page_size: 5 })
    })

    it('getGraceTrend 拼接 ?months= 参数', async () => {
      mockClient.get.mockResolvedValueOnce({ success: true, data: { slope: 0.1 } })
      const res = await cattleGlobal.getGraceTrend('region-a', 36)
      expect(mockClient.get).toHaveBeenCalledWith('/grace/trend/region-a?months=36')
      expect(res).toEqual({ slope: 0.1 })
    })

    it('sampleUsaNassCattleData 将 select 数组拼接为逗号分隔', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 0 })
      await cattleGlobal.sampleUsaNassCattleData({ select: ['a', 'b'], topN: 10 })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/usa/nass-cattle-data/sample',
        expect.objectContaining({ select: 'a,b', topN: 10 })
      )
    })
  })

  // ── macro-analysis.ts ─────────────────────────────────────────────────────
  describe('macro-analysis', () => {
    it('getMacroSourceConfig 调用 /source-config', async () => {
      mockClient.get.mockResolvedValueOnce({ data_source_mode: 'database' })
      const res = await macroAnalysis.getMacroSourceConfig()
      expect(mockClient.get).toHaveBeenCalledWith('/source-config')
      expect(res.data).toEqual({ data_source_mode: 'database' })
      expect(res.error).toBeNull()
    })

    it('saveMacroRuntimeConfig 走 POST /runtime-config', async () => {
      const cfg = { mode: 'auto' } as any
      await macroAnalysis.saveMacroRuntimeConfig(cfg)
      expect(mockClient.post).toHaveBeenCalledWith('/runtime-config', cfg)
    })

    it('getMacroAvailableColumns 失败时返回空数组 + 错误信息', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('boom'))
      const res = await macroAnalysis.getMacroAvailableColumns()
      expect(res.data).toEqual([])
      expect(res.error).toBe('boom')
    })

    it('uploadMacroSource 使用 authFetch POST form-data', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { filename: 'x.xlsx' } })
      )
      const file = new File(['x'], 'x.xlsx')
      const res = await macroAnalysis.uploadMacroSource(file)
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      const [, init] = mockAuthFetch.mock.calls[0]
      expect(init?.method).toBe('POST')
      expect(init?.body).toBeInstanceOf(FormData)
      expect(res.data).toEqual({ filename: 'x.xlsx' })
    })

    it('uploadMacroSource 后端返回 error 时透传', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ error: '文件格式错误' })
      )
      const res = await macroAnalysis.uploadMacroSource(new File(['x'], 'x.xlsx'))
      expect(res.data).toBeNull()
      expect(res.error).toBe('文件格式错误')
    })

    it('downloadMacroTemplate 调用 authFetch 并返回 data:true', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      const res = await macroAnalysis.downloadMacroTemplate()
      expect(res.data).toBe(true)
      expect(res.error).toBeNull()
    })
  })

  // ── market-data.ts ────────────────────────────────────────────────────────
  describe('market-data', () => {
    it('getProducts 透传分页参数并组装返回结构', async () => {
      mockClient.get.mockResolvedValueOnce({
        data: [{ id: 1 }],
        total: 1,
        page: 1,
        pageSize: 20
      })
      const res = await marketData.getProducts({ page: 1, pageSize: 20, keyword: '牛' })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/products',
        expect.objectContaining({ page: '1', pageSize: '20', keyword: '牛' })
      )
      expect(res.data).toEqual([{ id: 1 }])
      expect(res.total).toBe(1)
      expect(res.error).toBeNull()
    })

    it('getProducts 兼容直接返回数组的情况', async () => {
      mockClient.get.mockResolvedValueOnce([{ id: 1 }, { id: 2 }])
      const res = await marketData.getProducts()
      expect(res.data).toHaveLength(2)
      expect(res.total).toBe(2)
    })

    it('getProducts 网络错误时返回兜底空结构', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('network down'))
      const res = await marketData.getProducts()
      expect(res.data).toEqual([])
      expect(res.error).toBe('network down')
    })

    it('createProduct 走 POST /products', async () => {
      await marketData.createProduct({ 厂号: '123' } as any)
      expect(mockClient.post).toHaveBeenCalledWith('/products', { 厂号: '123' })
    })

    it('updateProduct 走 PUT /products/:id', async () => {
      await marketData.updateProduct(42, { 价格: '100' } as any)
      expect(mockClient.put).toHaveBeenCalledWith('/products/42', { 价格: '100' })
    })

    it('deleteProduct 走 DELETE /products/:id', async () => {
      await marketData.deleteProduct(42)
      expect(mockClient.del).toHaveBeenCalledWith('/products/42')
    })

    it('batchDeleteProducts 走 POST /products/batch-delete', async () => {
      await marketData.batchDeleteProducts([1, 2, 3])
      expect(mockClient.post).toHaveBeenCalledWith('/products/batch-delete', { ids: [1, 2, 3] })
    })

    it('getAllDistinctValues 解包中文 key', async () => {
      mockClient.get.mockResolvedValueOnce({
        厂号: ['a'],
        产品名称: ['b'],
        产品分类: ['c'],
        供货类型: ['d'],
        产地: ['e'],
        仓库: ['f']
      })
      const res = await marketData.getAllDistinctValues()
      expect(res.data.factoryNumbers).toEqual(['a'])
      expect(res.data.productNames).toEqual(['b'])
      expect(res.error).toBeNull()
    })

    it('getProductsCount 优先读取 result.total', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 99 })
      const res = await marketData.getProductsCount()
      expect(res.data).toBe(99)
    })
  })

  // ── market-insight.ts ─────────────────────────────────────────────────────
  describe('market-insight', () => {
    it('getMarketInsightAvailableColumns 透传数组', async () => {
      mockClient.get.mockResolvedValueOnce([{ col_key: 'a' }])
      const res = await marketInsight.getMarketInsightAvailableColumns()
      expect(mockClient.get).toHaveBeenCalledWith('/available-columns')
      expect(res.data).toEqual([{ col_key: 'a' }])
    })

    it('getMarketInsightReport 将数组 backcast_targets 合并为字符串', async () => {
      mockClient.get.mockResolvedValueOnce({ summary: {} } as any)
      await marketInsight.getMarketInsightReport({
        backcast_targets: ['2024-01', '2024-02'],
        enabled_models: ['arima', 'ets']
      })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/report',
        expect.objectContaining({
          backcast_targets: '2024-01,2024-02',
          enabled_models: 'arima,ets'
        })
      )
    })

    it('saveMarketInsightRuntimeConfig 走 POST /runtime-config', async () => {
      const cfg = { min_train_size: 12 } as any
      await marketInsight.saveMarketInsightRuntimeConfig(cfg)
      expect(mockClient.post).toHaveBeenCalledWith('/runtime-config', { runtime_config: cfg })
    })

    it('deleteMarketInsightForecastVersion 走 DELETE /forecast-versions/:id', async () => {
      await marketInsight.deleteMarketInsightForecastVersion('v1')
      expect(mockClient.req).toHaveBeenCalledWith('/forecast-versions/v1', { method: 'DELETE' })
    })

    it('getFactorAnalysis 将 variables 数组序列化为逗号分隔', async () => {
      mockClient.get.mockResolvedValueOnce({ eigenvalues: [] } as any)
      await marketInsight.getFactorAnalysis({
        method: 'pca',
        variables: ['a', 'b'],
        n_components: 3
      })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/factor-analysis',
        expect.objectContaining({ method: 'pca', variables: 'a,b', n_components: 3 })
      )
    })

    it('uploadMarketInsightSource 使用 authFetch POST form-data', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { sheets: [] } })
      )
      const res = await marketInsight.uploadMarketInsightSource(new File(['x'], 'x.xlsx'))
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(res.data).toEqual({ sheets: [] })
    })
  })

  // ── market-price.ts ───────────────────────────────────────────────────────
  describe('market-price', () => {
    it('getMarketPrices 透传 params 到根路径', async () => {
      const payload = { data: [], total: 0 }
      mockClient.get.mockResolvedValueOnce(payload)
      const res = await marketPrice.getMarketPrices({ page: 1 })
      expect(mockClient.get).toHaveBeenCalledWith('', { page: 1 })
      expect(res).toBe(payload)
    })

    it('getMarketPriceDistinct 调用 /distinct-all', async () => {
      await marketPrice.getMarketPriceDistinct()
      expect(mockClient.get).toHaveBeenCalledWith('/distinct-all')
    })

    it('deleteMarketPrice 走 DELETE /:id', async () => {
      await marketPrice.deleteMarketPrice(7)
      expect(mockClient.del).toHaveBeenCalledWith('/7')
    })

    it('batchDeleteMarketPrices 走 POST /batch-delete', async () => {
      mockClient.post.mockResolvedValueOnce({ message: 'ok' })
      const res = await marketPrice.batchDeleteMarketPrices([1, 2])
      expect(mockClient.post).toHaveBeenCalledWith('/batch-delete', { ids: [1, 2] })
      expect(res.message).toBe('ok')
    })
  })

  // ── usda-market-price.ts ──────────────────────────────────────────────────
  describe('usda-market-price', () => {
    it('fetchUSDAMarketYears 调用 /usda-market-price/years', async () => {
      mockClient.get.mockResolvedValueOnce([2020, 2021])
      const res = await usdaMarketPrice.fetchUSDAMarketYears()
      expect(mockClient.get).toHaveBeenCalledWith('/usda-market-price/years')
      expect(res).toEqual([2020, 2021])
    })

    it('fetchUSDAMarketReportTypes 调用 /usda-market-price/report-types', async () => {
      await usdaMarketPrice.fetchUSDAMarketReportTypes()
      expect(mockClient.get).toHaveBeenCalledWith('/usda-market-price/report-types')
    })

    it('fetchUSDAMarketPrices 透传 start_year/end_year/report_types', async () => {
      await usdaMarketPrice.fetchUSDAMarketPrices(2020, 2022, ['type-a', 'type-b'])
      expect(mockClient.get).toHaveBeenCalledWith(
        '/usda-market-price/prices',
        { params: { start_year: 2020, end_year: 2022, report_types: 'type-a,type-b' } }
      )
    })
  })

  // ── mars-market.ts ────────────────────────────────────────────────────────
  describe('mars-market', () => {
    it('getBoxedBeefCutout 调用 /boxed-beef/cutout', async () => {
      mockClient.get.mockResolvedValueOnce({ success: true, data: [] })
      await marsMarket.getBoxedBeefCutout({ start: '2024-01-01' })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/boxed-beef/cutout',
        expect.objectContaining({ start: '2024-01-01' })
      )
    })

    it('getFeederCattlePrices 调用 /feeder-cattle/prices', async () => {
      await marsMarket.getFeederCattlePrices({ state: 'TX' } as any)
      expect(mockClient.get).toHaveBeenCalledWith(
        '/feeder-cattle/prices',
        expect.any(Object)
      )
    })
  })

  // ── cost-benefit.ts ───────────────────────────────────────────────────────
  describe('cost-benefit', () => {
    it('fetchCostBenefitData 调用 /cost-benefit', async () => {
      mockClient.get.mockResolvedValueOnce({ data: { years: [2020] } })
      const res = await costBenefit.fetchCostBenefitData()
      expect(mockClient.get).toHaveBeenCalledWith('/cost-benefit')
      expect(res.data.years).toEqual([2020])
    })
  })

  // ── overseas-live-cattle.ts ───────────────────────────────────────────────
  describe('overseas-live-cattle', () => {
    it('getCepeaPrices 透传 start_date / end_date 查询参数', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [{ date: '2024-01' }] })
      const res = await overseasLiveCattle.getCepeaPrices({
        startDate: '2024-01-01',
        endDate: '2024-02-01'
      })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/prices',
        { start_date: '2024-01-01', end_date: '2024-02-01' }
      )
      expect(res.data).toEqual([{ date: '2024-01' }])
    })

    it('getCepeaPrices 后端返回 error 时透传', async () => {
      mockClient.get.mockResolvedValueOnce({ error: '数据库不可用' })
      const res = await overseasLiveCattle.getCepeaPrices()
      expect(res.data).toEqual([])
      expect(res.error).toBe('数据库不可用')
    })

    it('uploadCepeaData 使用 authFetch POST form-data', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { rowCount: 5 } }))
      const res = await overseasLiveCattle.uploadCepeaData(new File(['x'], 'c.xlsx'))
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(res.data).toEqual({ rowCount: 5 })
    })
  })

  // ── shipping.ts ───────────────────────────────────────────────────────────
  describe('shipping', () => {
    it('getRoutes 带 source 参数走 GET /routes', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [{ id: 1 }] })
      const res = await shipping.getRoutes('scfi')
      expect(mockClient.get).toHaveBeenCalledWith('/routes', { source: 'scfi' })
      expect(res).toEqual([{ id: 1 }])
    })

    it('getRoutes 无 source 时不传第二参数', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [] })
      await shipping.getRoutes()
      expect(mockClient.get).toHaveBeenCalledWith('/routes', undefined)
    })

    it('getPrices 将 routeIds 数组转为逗号分隔 route_ids', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [] })
      await shipping.getPrices({ routeIds: [1, 2, 3] } as any)
      expect(mockClient.get).toHaveBeenCalledWith(
        '/prices',
        expect.objectContaining({ route_ids: '1,2,3' })
      )
    })

    it('triggerCrawl 走 POST /crawl/:source', async () => {
      mockClient.post.mockResolvedValueOnce({ data: { recordsCount: 7, status: 'ok' } })
      const res = await shipping.triggerCrawl('wci')
      expect(mockClient.post).toHaveBeenCalledWith('/crawl/wci', {})
      expect(res.recordsCount).toBe(7)
    })

    it('getStats 返回 null 兜底', async () => {
      mockClient.get.mockResolvedValueOnce({ data: null })
      const res = await shipping.getStats()
      expect(res).toBeNull()
    })

    it('uploadShippingExcel 使用 authFetch POST form-data', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ success: true, data: { message: 'ok' } })
      )
      const res = await shipping.uploadShippingExcel(new File(['x'], 's.xlsx'))
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(res.success).toBe(true)
    })
  })

  // ── base-data.ts ──────────────────────────────────────────────────────────
  describe('base-data', () => {
    it('getCountries 解包 country_name 字段', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse([{ country_name: 'Brazil' }, { country_name: 'Argentina' }])
      )
      const res = await baseData.getCountries()
      expect(res).toEqual([
        { name: 'Brazil', enabled: true },
        { name: 'Argentina', enabled: true }
      ])
    })

    it('getCountryPaymentDays 失败时返回 0', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse(null, { ok: false, status: 500 }))
      const res = await baseData.getCountryPaymentDays('Brazil')
      expect(res).toBe(0)
    })

    it('getCountryPaymentDays 读取 default_payment_days', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ default_payment_days: 30 })
      )
      const res = await baseData.getCountryPaymentDays('Brazil')
      expect(res).toBe(30)
    })
  })

  // ── agridata-eu.ts ────────────────────────────────────────────────────────
  describe('agridata-eu', () => {
    it('getAgridataBeefPrices 调用 /data/agridata/agridata_beef_prices', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: { rows: [{ id: 1 }], total: 1, page: 1, page_size: 500 }
      })
      const res = await agridataEu.getAgridataBeefPrices({
        member_state_codes: ['DE', 'FR']
      })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/data/agridata/agridata_beef_prices',
        expect.objectContaining({
          member_state_codes: 'DE,FR',
          page: 1,
          page_size: 500
        })
      )
      expect(res).toHaveLength(1)
    })

    it('getAgridataCerealPrices 调用 cereal_prices 表', async () => {
      mockClient.get.mockResolvedValueOnce({ success: true, data: { rows: [] } })
      await agridataEu.getAgridataCerealPrices()
      expect(mockClient.get).toHaveBeenCalledWith(
        '/data/agridata/agridata_cereal_prices',
        expect.any(Object)
      )
    })
  })

  // ── global-balance.ts ─────────────────────────────────────────────────────
  describe('global-balance', () => {
    it('getBalanceSheetCountries 调用 /balance-sheet/countries', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: { countries: [{ code: 'BR', name: 'Brazil' }] }
      })
      const res = await globalBalance.getBalanceSheetCountries()
      expect(mockClient.get).toHaveBeenCalledWith('/balance-sheet/countries')
      expect(res).toEqual([{ code: 'BR', name: 'Brazil' }])
    })

    it('getCountryBalanceSheet 调用 /balance-sheet/:code', async () => {
      mockClient.get.mockResolvedValueOnce({ success: true, data: {} })
      await globalBalance.getCountryBalanceSheet('BR')
      expect(mockClient.get).toHaveBeenCalledWith('/balance-sheet/BR')
    })

    it('getBalanceSheetStatus 调用 admin/status', async () => {
      mockClient.get.mockResolvedValueOnce({ latest: null })
      await globalBalance.getBalanceSheetStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/balance-sheet/admin/status')
    })

    it('triggerUsdaPsdPull 走 POST admin/pull', async () => {
      mockClient.post.mockResolvedValueOnce({ log_id: 1, status: 'success' })
      await globalBalance.triggerUsdaPsdPull('manual')
      expect(mockClient.post).toHaveBeenCalledWith(
        '/balance-sheet/admin/pull',
        { trigger: 'manual', countries: null }
      )
    })
  })

  // ── industry-data.ts ──────────────────────────────────────────────────────
  describe('industry-data', () => {
    it('getTableData 调用 /data/:source/:table 并兜底分页字段', async () => {
      mockClient.get.mockResolvedValueOnce({
        rows: [{ a: 1 }],
        total: 1,
        page: 2,
        pageSize: 50
      })
      const res = await industryData.getTableData('china_imports', 'monthly_imports', {
        page: 2,
        page_size: 50
      })
      expect(mockClient.get).toHaveBeenCalledWith(
        '/data/china_imports/monthly_imports',
        { page: 2, page_size: 50 }
      )
      expect(res.rows).toEqual([{ a: 1 }])
      expect(res.pageSize).toBe(50)
    })

    it('getTableData 后端返回空时使用默认值', async () => {
      mockClient.get.mockResolvedValueOnce({})
      const res = await industryData.getTableData('src', 'tbl')
      expect(res.rows).toEqual([])
      expect(res.total).toBe(0)
      expect(res.page).toBe(1)
      expect(res.pageSize).toBe(500)
    })

    it('getSources 调用 /sources', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: [
          {
            source: 'src1',
            country: 'CN',
            sourceType: 'api',
            tables: [{ table: 't', rows: 100, lastFetched: null }]
          }
        ]
      })
      const res = await industryData.getSources()
      expect(mockClient.get).toHaveBeenCalledWith('/sources')
      expect(res).toHaveLength(1)
      expect(res[0].source).toBe('src1')
    })
  })

  // ── futures-discount.ts ───────────────────────────────────────────────────
  describe('futures-discount', () => {
    it('getDataSources 拼接 supply_type 到查询字符串', async () => {
      mockClient.get.mockResolvedValueOnce({ origins: [] })
      const res = await futuresDiscount.getDataSources('futures')
      expect(mockClient.get).toHaveBeenCalledWith(
        '/filter-options/data-sources?supply_type=futures'
      )
      expect(res.data).toEqual({ origins: [] })
    })

    it('getOrigins 追加 data_sources 参数', async () => {
      await futuresDiscount.getOrigins('spot', 'src1,src2')
      expect(mockClient.get).toHaveBeenCalledWith(
        '/filter-options?supply_type=spot&data_sources=src1%2Csrc2'
      )
    })

    it('calculateFuturesDiscount 走 POST /calculate', async () => {
      const req = { startDate: '2024-01', endDate: '2024-02', params: {} as any }
      await futuresDiscount.calculateFuturesDiscount(req)
      expect(mockClient.post).toHaveBeenCalledWith('/calculate', req)
    })

    it('calculateFuturesDiscount 失败时返回 error', async () => {
      mockClient.post.mockRejectedValueOnce(new Error('calc failed'))
      const res = await futuresDiscount.calculateFuturesDiscount({} as any)
      expect(res.data).toBeNull()
      expect(res.error).toBe('calc failed')
    })
  })

  // ── minerva-price.ts ──────────────────────────────────────────────────────
  describe('minerva-price', () => {
    it('getMinervaData 解包 data 数组', async () => {
      mockClient.get.mockResolvedValueOnce({
        data: [{ date: '2024-01', index_value: 1 }]
      })
      const res = await minervaPrice.getMinervaData()
      expect(mockClient.get).toHaveBeenCalledWith('/data')
      expect(res.data).toHaveLength(1)
    })

    it('getMinervaData 后端返回 error 时透传', async () => {
      mockClient.get.mockResolvedValueOnce({ error: '数据未就绪' })
      const res = await minervaPrice.getMinervaData()
      expect(res.data).toEqual([])
      expect(res.error).toBe('数据未就绪')
    })

    it('refreshMinervaData 走 POST /refresh', async () => {
      mockClient.post.mockResolvedValueOnce({ data: { ok: true } })
      await minervaPrice.refreshMinervaData()
      expect(mockClient.post).toHaveBeenCalledWith('/refresh', {})
    })

    it('updateMinervaConfig 走 POST /config', async () => {
      mockClient.post.mockResolvedValueOnce({ data: { source_path: 'p' } })
      await minervaPrice.updateMinervaConfig('/new/path')
      expect(mockClient.post).toHaveBeenCalledWith('/config', { source_path: '/new/path' })
    })

    it('importMinervaExcel 使用 authFetch POST form-data', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { ok: true } }))
      const res = await minervaPrice.importMinervaExcel(new File(['x'], 'm.xlsx'))
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(res.data).toEqual({ ok: true })
    })
  })
})
