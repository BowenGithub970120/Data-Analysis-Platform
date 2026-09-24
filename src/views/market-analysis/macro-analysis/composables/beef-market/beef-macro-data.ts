/**
 * useBeefMarketAnalysis 拆分模块 — 宏观数据 / 八件套 / 巴西出口 的取数与派生状态
 *
 * 三个数据源均为模块级单例共享（见 shared-state.ts），任一实例只触发一次网络请求。
 */
import { computed } from 'vue'
import { getMacroData, type MacroDataRecord } from '@/api/market/macro-data'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { getBrazilExportChartData } from '@/api/market/market-insight'
import { normalizePartName } from '../usePartNameMap'
import { extractDate } from '../beef/merged-record'
import { CHART_GROUPS } from './chart-groups'
import { beefMarketSharedState as _shared } from './shared-state'
import { medianOf } from './series-utils'
import type { MacroTimeSeries } from './types'

export function useBeefMacroData() {
  const loading = _shared.loading
  const error = _shared.error
  const allData = _shared.allData
  const exportReady = _shared.exportReady

  // 进口牛肉八件套中位数（必孚数据 / 巴西 / 牛前八件套 / 中间价），单位 元/公斤
  // 与"牛肉各部位价格走势"图取数口径一致
  const importedBeef8pc = _shared.importedBeef8pc

  // 所有图表用到的全部 factorNames
  const allFactorNames = computed(() => {
    const names = new Set<string>()
    for (const group of CHART_GROUPS) {
      if (group.subGroups) {
        for (const sg of group.subGroups) {
          sg.factorNames.forEach((n) => names.add(n))
        }
      } else {
        group.factorNames.forEach((n) => names.add(n))
      }
    }
    // 牛肉-猪肉对比图所需因子（不属于任何静态 CHART_GROUP 分组，单独补齐取数）
    names.add('猪肉批发价格')
    return Array.from(names)
  })

  // 统一时间轴：所有数据的日期并集，排序去重
  const unifiedDates = computed(() => {
    const dateSet = new Set<string>()
    for (const series of Object.values(allData.value)) {
      series.dates.forEach((d) => dateSet.add(d))
    }
    return Array.from(dateSet).sort()
  })

  const dates = computed(() => unifiedDates.value)

  /**
   * 加载所有宏观数据（分页拉取全量，按日期范围过滤）
   *
   * 优化：
   * - 防重复请求（多 composable 实例并发调用只发一次）
   * - 日期范围缓存：相同范围不重复请求
   * - 首请求探总量 → 剩余页并发拉取
   */
  async function fetchAllData(startDate?: string, endDate?: string) {
    // 日期范围缓存命中 → 跳过
    if (_shared._fetchMacroPromise) return _shared._fetchMacroPromise
    if (
      _shared.allData.value &&
      Object.keys(_shared.allData.value).length > 0 &&
      (!startDate || _shared._cachedStart <= startDate) &&
      (!endDate || _shared._cachedEnd >= endDate)
    ) {
      return
    }

    loading.value = true
    error.value = null

    _shared._fetchMacroPromise = (async () => {
      const factorMap: Record<
        string,
        { dates: string[]; values: number[]; unit?: string; source?: string }
      > = {}

      try {
        const pageSize = 500
        const buildParams = (page: number): Record<string, unknown> => {
          const p: Record<string, unknown> = {
            page,
            pageSize,
            factorName: allFactorNames.value.join(','),
            sortBy: 'date',
            sortOrder: 'asc'
          }
          if (startDate) p.startDate = startDate
          if (endDate) p.endDate = endDate
          return p
        }

        const processPage = (data: MacroDataRecord[]) => {
          for (const item of data) {
            const name = item.factor_name
            if (!name) continue
            if (!factorMap[name]) {
              factorMap[name] = {
                dates: [],
                values: [],
                unit: item.unit,
                source: (item.source ||
                  (item as unknown as Record<string, unknown>).macro_source) as string | undefined
              }
            }
            factorMap[name].dates.push(item.date)
            factorMap[name].values.push(item.metric_value)
          }
        }

        // 第一步：请求第 1 页，获取 total 和首页数据
        const firstResult = await getMacroData(buildParams(1))
        if (!firstResult || !firstResult.data) {
          error.value = '数据加载失败'
          loading.value = false
          return
        }
        const firstData = firstResult.data || []
        const totalCount = firstResult.total || 0
        processPage(firstData)

        if (totalCount === 0 || firstData.length >= totalCount) {
          // 只有一页数据，直接完成
        } else {
          // 第二步：剩余页并发拉取（最多 49 页）
          const totalPages = Math.ceil(totalCount / pageSize)
          if (totalPages > 1) {
            const remainingPages = Array.from({ length: totalPages - 1 }, (_, i) => i + 2)
            const results = await Promise.all(
              remainingPages.map((page) => getMacroData(buildParams(page)))
            )
            for (const result of results) {
              if (!result || !result.data) {
                // 单页失败不阻断，记录日志后继续
                console.warn(`[MacroAnalysis] 第 ${result.page || '?'} 页加载失败`)
                continue
              }
              processPage(result.data || [])
            }
          }
        }

        // 转换为 MacroTimeSeries 格式
        const seriesMap: Record<string, MacroTimeSeries> = {}
        for (const [name, entry] of Object.entries(factorMap)) {
          seriesMap[name] = {
            factorName: name,
            dates: entry.dates,
            values: entry.values,
            unit: entry.unit,
            source: entry.source
          }
        }

        allData.value = seriesMap
        exportReady.value = true
        _shared._cachedStart = startDate || ''
        _shared._cachedEnd = endDate || ''
      } catch (e: unknown) {
        error.value = (e as Error)?.message || '数据加载失败'
      } finally {
        loading.value = false
        _shared._fetchMacroPromise = null
      }
    })()
    return _shared._fetchMacroPromise
  }

  /**
   * 拉取"进口牛肉八件套中位数"：必孚数据 + 巴西 + 牛前8件套（归一化为牛前八件套）+ 现货，
   * 按日计算所有厂号价格的中位数（中间价），单位由 元/吨 换算为 元/公斤。
   * 取数口径与"牛肉各部位价格走势"图保持一致。
   *
   * P1 优化：直接调用 getMarketPrices 传入 dataSource/origin/supplyType/productName
   * 服务端过滤，返回 ~4K 条（vs 原 store.fetchAll 拉全量 266K 条再前端过滤，98.3% 减少）。
   * 单页即可完成（pageSize=10000），无需游标分页。
   * 防重复（同 _shared 模块级单例）。
   */
  async function fetchImportedBeef8pcPrice(startDate?: string, endDate?: string) {
    if (_shared._fetch8pcPromise) return _shared._fetch8pcPromise

    _shared._fetch8pcPromise = (async () => {
      try {
        const targetPart = normalizePartName('牛前8件套')
        // 归一化映射表中所有映射到"牛前八件套"的原始名（含空格/全半角变体）
        const productNameVariants = '牛前8件套,牛前八件套,八件套,前八,八切,牛前 8 件套'
        const params: Record<string, unknown> = {
          page: 1,
          pageSize: 10000,
          productCategory: '牛产品',
          dataSource: '必孚数据',
          origin: '巴西',
          supplyType: '现货',
          productName: productNameVariants
        }
        if (startDate) params.startDate = startDate
        if (endDate) params.endDate = endDate

        const res = await getMarketPrices(params)
        if (!res || !res.data) throw new Error('进口八件套数据获取失败')

        const allRecords: MarketPriceRecord[] = [...res.data]

        // 后续页：游标分页（数据量 ~4K，通常 1 页即可，保留游标以处理边界）
        if (res.total > res.data.length) {
          let cursorDate: string | null = null
          let cursorId: number | null = null
          if (res.data.length > 0) {
            const last = res.data[res.data.length - 1]
            cursorDate = String(last.date ?? '')
            cursorId = Number(last.id ?? 0)
          }
          const totalPages = Math.ceil(res.total / 10000)
          for (let p = 2; p <= totalPages; p++) {
            if (!cursorDate || !cursorId) break
            try {
              const pageRes = await getMarketPrices({
                ...params,
                cursorDate,
                cursorId
              })
              if (!pageRes || !pageRes.data || pageRes.data.length === 0) break
              allRecords.push(...pageRes.data)
              const last = pageRes.data[pageRes.data.length - 1]
              cursorDate = String(last.date ?? '')
              cursorId = Number(last.id ?? 0)
            } catch (err) {
              console.warn(`[BeefMarket] 8pc cursor page ${p} failed:`, err)
              break
            }
          }
        }

        // 前端过滤：归一化 product_name 匹配牛前8件套
        const grouped = new Map<string, number[]>()
        for (const r of allRecords) {
          if (normalizePartName(String(r.product_name ?? '')) !== targetPart) continue
          const d = extractDate(String(r.date ?? ''))
          const price = Number(r.price ?? 0)
          if (!d || !price || price <= 0) continue
          if (!grouped.has(d)) grouped.set(d, [])
          grouped.get(d)!.push(price)
        }

        const sortedDates = Array.from(grouped.keys()).sort()
        const values = sortedDates.map((d) => Number((medianOf(grouped.get(d)!) / 1000).toFixed(2)))
        importedBeef8pc.value = { dates: sortedDates, values }
      } catch (e) {
        console.warn('[BeefMarket] 进口牛肉八件套均价加载失败:', e)
        importedBeef8pc.value = { dates: [], values: [] }
      } finally {
        _shared._fetch8pcPromise = null
      }
    })()
    return _shared._fetch8pcPromise
  }

  // ==================== 巴西牛肉出口（数据来自 market_insight DB） ====================

  const brazilExportData = _shared.brazilExportData

  async function fetchBrazilExportData() {
    if (_shared._fetchBrazilPromise) return _shared._fetchBrazilPromise
    _shared._fetchBrazilPromise = (async () => {
      const { data, error } = await getBrazilExportChartData()
      if (error || !data) {
        console.warn('[BeefMarket] 巴西出口数据加载失败:', error)
        return
      }
      brazilExportData.value = data
    })()
    return _shared._fetchBrazilPromise
  }

  return {
    loading,
    error,
    allData,
    exportReady,
    importedBeef8pc,
    brazilExportData,
    allFactorNames,
    unifiedDates,
    dates,
    fetchAllData,
    fetchImportedBeef8pcPrice,
    fetchBrazilExportData
  }
}
