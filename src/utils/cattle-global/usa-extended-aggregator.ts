/**
 * USA 扩展数据聚合器（Phase 1 + MARS Phase 2 + P1 + Cold Storage）
 *
 * 为 USA Tab 提供 CFTC COT 持仓 + NASS 牧场/作物数据 + MARS 6 产品 + Cold Storage。
 * 从后端 /api/v1/cattle-global/climate/* 和 /api/v1/cattle-global/boxed-beef/* 等端点拉取。
 *
 * 使用方式：
 *   import { aggregateUSAData } from '@/utils/cattle-global/usa-extended-aggregator'
 *   const usaExtended = await aggregateUSAData(startDate, endDate)
 */

import type {
  USAExtendedData,
  CftcCotPoint,
  NassCropProgressPoint,
  BoxedBeefPoint,
  FeederCattlePoint,
  WeeklySlaughterPoint,
  FeedlotCostPoint,
  ColdStoragePoint,
  ErsFeedGrainPoint,
  ErsLivestockOutlookPoint,
  NassCattleInventoryPoint,
  AmsLmrCattlePricePoint,
  AmsLmrBoxedBeefPoint,
  AmsLmrBoxedBeefCutPoint,
  DroughtMonitorPoint
} from '@/types/cattle-global'
import {
  getCftcCot,
  getNassCropProgress,
  getColdStorage,
  getErsFeedGrains,
  getErsLivestockOutlook,
  getNassCattleInventory,
  getAmsLmrCattlePrices,
  getAmsLmrBoxedBeef,
  getAmsLmrBoxedBeefCuts,
  getDroughtMonitor
} from '@/api/market/cattle-global'
import {
  getBoxedBeefCutout,
  getFeederCattlePrices,
  getWeeklySlaughter,
  getFeedlotCost
} from '@/api/market/mars-market'

/**
 * 从 API 响应中提取数据数组，兼容两种后端格式：
 * - 扁平数组：data = [item1, item2, ...]（climate_extra 系列端点）
 * - 嵌套对象：data = { items: [...] } 或 data = { data: [...] }（MARS / NASS 端点）
 */
function extractDataArray<T>(raw: unknown): T[] {
  if (Array.isArray(raw)) return raw as T[]
  if (raw && typeof raw === 'object') {
    const obj = raw as Record<string, unknown>
    if (Array.isArray(obj.items)) return obj.items as T[]
    if (Array.isArray(obj.data)) return obj.data as T[]
  }
  return []
}

/**
 * 聚合 USA 专属扩展数据（CFTC + NASS + MARS 6 产品 + Cold Storage）
 *
 * @param dateStart - 起始日期 YYYY-MM-DD
 * @param dateEnd - 结束日期 YYYY-MM-DD
 * @returns USAExtendedData
 */
export async function aggregateUSAData(
  dateStart: string | null = null,
  dateEnd: string | null = null
): Promise<USAExtendedData> {
  const params = {
    start: dateStart || undefined,
    end: dateEnd || undefined
  }

  // 并行拉取 2 个 Phase 1 数据源
  const [cftcRes, cropRes] = await Promise.allSettled([
    getCftcCot(params),
    getNassCropProgress({ ...params, start: dateStart?.slice(0, 4), end: dateEnd?.slice(0, 4) })
  ])

  // Phase 2: MARS Boxed Beef + Feeder Cattle（并行）
  const [boxedBeefRes, feederCattleRes] = await Promise.allSettled([
    getBoxedBeefCutout({ start: dateStart || undefined, end: dateEnd || undefined }),
    getFeederCattlePrices({ start: dateStart || undefined, end: dateEnd || undefined })
  ])

  // T03 P1: MARS 2 产品（Weekly Slaughter / Feedlot Cost）+ Cold Storage
  const [weeklySlaughterRes, feedlotCostRes, coldStorageRes] = await Promise.allSettled([
    getWeeklySlaughter({ start: dateStart || undefined, end: dateEnd || undefined }),
    getFeedlotCost({ start: dateStart || undefined, end: dateEnd || undefined }),
    getColdStorage({ start: dateStart?.slice(0, 4), end: dateEnd?.slice(0, 4) })
  ])

  // CFTC COT 数据
  let cftcData: { liveCattle: CftcCotPoint[]; feederCattle: CftcCotPoint[] } = {
    liveCattle: [],
    feederCattle: []
  }
  if (cftcRes.status === 'fulfilled' && cftcRes.value?.success) {
    const raw = cftcRes.value.data
    if (raw && typeof raw === 'object' && !Array.isArray(raw)) {
      const obj = raw as Record<string, unknown>
      cftcData = {
        liveCattle: ((obj.live_cattle ?? obj.liveCattle) || []) as CftcCotPoint[],
        feederCattle: ((obj.feeder_cattle ?? obj.feederCattle) || []) as CftcCotPoint[]
      }
    } else if (Array.isArray(raw)) {
      // 单 commodity 返回
      cftcData = { liveCattle: raw as CftcCotPoint[], feederCattle: [] }
    }
  }

  // NASS 作物进度
  let nassCropProgress: NassCropProgressPoint[] = []
  if (cropRes.status === 'fulfilled' && cropRes.value?.success) {
    nassCropProgress = extractDataArray<NassCropProgressPoint>(cropRes.value.data)
  }

  // MARS Boxed Beef Cutout
  let boxedBeefCutout: BoxedBeefPoint[] | null = null
  if (boxedBeefRes.status === 'fulfilled' && boxedBeefRes.value?.success) {
    boxedBeefCutout = extractDataArray<BoxedBeefPoint>(boxedBeefRes.value.data)
  }

  // MARS Feeder Cattle
  let feederCattleMkt: FeederCattlePoint[] | null = null
  if (feederCattleRes.status === 'fulfilled' && feederCattleRes.value?.success) {
    feederCattleMkt = extractDataArray<FeederCattlePoint>(feederCattleRes.value.data)
  }

  // T03 P1: MARS Weekly Slaughter
  let weeklySlaughter: WeeklySlaughterPoint[] | null = null
  if (weeklySlaughterRes.status === 'fulfilled' && weeklySlaughterRes.value?.success) {
    weeklySlaughter = extractDataArray<WeeklySlaughterPoint>(weeklySlaughterRes.value.data)
  }

  // T03 P1: MARS Feedlot Cost
  let feedlotCost: FeedlotCostPoint[] | null = null
  if (feedlotCostRes.status === 'fulfilled' && feedlotCostRes.value?.success) {
    feedlotCost = extractDataArray<FeedlotCostPoint>(feedlotCostRes.value.data)
  }

  // T03: NASS Cold Storage
  let coldStorage: ColdStoragePoint[] | null = null
  if (coldStorageRes.status === 'fulfilled' && coldStorageRes.value?.success) {
    coldStorage = extractDataArray<ColdStoragePoint>(coldStorageRes.value.data)
  }

  // P2: ERS Feed Grains + ERS Livestock Outlook + NASS Cattle Inventory（并行）
  // 3 个年度数据源按数据周期（dateStart/dateEnd 提取年份）过滤，x 轴显示周期范围内的数据。
  const [ersFeedGrainsRes, ersLivestockOutlookRes, nassCattleInvRes] = await Promise.allSettled([
    getErsFeedGrains({
      start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined,
      end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined
    }),
    getErsLivestockOutlook({
      start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined,
      end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined
    }),
    getNassCattleInventory({
      start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined,
      end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined
    })
  ])

  let ersFeedGrains: ErsFeedGrainPoint[] | null = null
  if (ersFeedGrainsRes.status === 'fulfilled' && ersFeedGrainsRes.value?.success) {
    ersFeedGrains = extractDataArray<ErsFeedGrainPoint>(ersFeedGrainsRes.value.data)
  }

  let ersLivestockOutlook: ErsLivestockOutlookPoint[] | null = null
  if (ersLivestockOutlookRes.status === 'fulfilled' && ersLivestockOutlookRes.value?.success) {
    ersLivestockOutlook = extractDataArray<ErsLivestockOutlookPoint>(
      ersLivestockOutlookRes.value.data
    )
  }

  let nassCattleInventory: NassCattleInventoryPoint[] | null = null
  if (nassCattleInvRes.status === 'fulfilled' && nassCattleInvRes.value?.success) {
    nassCattleInventory = extractDataArray<NassCattleInventoryPoint>(nassCattleInvRes.value.data)
  }

  // AMS LMR: 活牛价格 + 盒装牛肉价格 + 干旱监测（并行）
  const amsParams = {
    start_date: dateStart || undefined,
    end_date: dateEnd || undefined
  }
  const [amsLmrCattleRes, amsLmrBoxedRes, amsLmrCutsRes, droughtMonitorRes] =
    await Promise.allSettled([
      getAmsLmrCattlePrices(amsParams),
      getAmsLmrBoxedBeef(amsParams),
      getAmsLmrBoxedBeefCuts(amsParams),
      getDroughtMonitor({ start_date: dateStart || undefined, end_date: dateEnd || undefined })
    ])

  // #2 修复：聚合器此前对 rejected 的 AMS LMR 请求静默置 null，故障不可见。
  // 这里显式记录，避免「无数据」被误判为「无数据可显示」。
  if (amsLmrCattleRes.status === 'rejected') {
    console.warn('[aggregator] AMS LMR cattle-prices 请求失败:', amsLmrCattleRes.reason)
  }
  if (amsLmrBoxedRes.status === 'rejected') {
    console.warn('[aggregator] AMS LMR boxed-beef 请求失败:', amsLmrBoxedRes.reason)
  }
  if (amsLmrCutsRes.status === 'rejected') {
    console.warn('[aggregator] AMS LMR boxed-beef-cuts 请求失败:', amsLmrCutsRes.reason)
  }

  let amsLmrCattlePrices: AmsLmrCattlePricePoint[] | null = null
  if (amsLmrCattleRes.status === 'fulfilled') {
    const raw = amsLmrCattleRes.value
    if (raw && raw.length > 0) {
      amsLmrCattlePrices = raw.map((row) => ({
        date: row.date,
        quality_grade: row.quality_grade || '',
        weight_range: row.weight_range || '',
        trade_type: row.trade_type || '',
        price_type: row.price_type || '',
        avg_price_cwt: Number(row.avg_price_cwt) || 0,
        avg_dress_pct: Number(row.avg_dress_pct) || 0,
        head_count: Number(row.head_count) || 0,
        region: row.region || ''
      })) as AmsLmrCattlePricePoint[]
    }
  }

  let amsLmrBoxedBeef: AmsLmrBoxedBeefPoint[] | null = null
  if (amsLmrBoxedRes.status === 'fulfilled') {
    const raw = amsLmrBoxedRes.value
    if (raw && raw.length > 0) {
      amsLmrBoxedBeef = raw.map((row) => ({
        date: row.date,
        cutout_name: row.cutout_name || '',
        quality_grade: row.quality_grade || '',
        cut_type: row.cut_type || '',
        load_count: Number(row.load_count) || 0,
        avg_price_cwt: Number(row.avg_price_cwt) || 0,
        change_prev_week: Number(row.change_prev_week) || 0,
        change_prev_year: Number(row.change_prev_year) || 0,
        region: row.region || ''
      })) as AmsLmrBoxedBeefPoint[]
    }
  }

  let amsLmrBoxedBeefCuts: AmsLmrBoxedBeefCutPoint[] | null = null
  if (amsLmrCutsRes.status === 'fulfilled') {
    const raw = amsLmrCutsRes.value
    if (raw && raw.length > 0) {
      amsLmrBoxedBeefCuts = raw.map((row) => ({
        date: row.date,
        section_name: row.section_name || '',
        cut_description: row.cut_description || '',
        quality_grade: row.quality_grade || '',
        avg_price_cwt: Number(row.avg_price_cwt) || 0,
        price_range_low: Number(row.price_range_low) || 0,
        price_range_high: Number(row.price_range_high) || 0,
        number_trades: Number(row.number_trades) || 0,
        total_pounds: Number(row.total_pounds) || 0
      })) as AmsLmrBoxedBeefCutPoint[]
    }
  }

  // US Drought Monitor
  let droughtMonitor: DroughtMonitorPoint[] | null = null
  if (droughtMonitorRes.status === 'fulfilled' && droughtMonitorRes.value?.length > 0) {
    droughtMonitor = droughtMonitorRes.value.map((row) => {
      // API 返回的是累积值（D0 ≥ D1 ≥ D2 ≥ D3 ≥ D4），需转为独立值供堆叠图使用
      const d4 = Number(row.d4) || 0
      const d3_cum = Number(row.d3) || 0
      const d2_cum = Number(row.d2) || 0
      const d1_cum = Number(row.d1) || 0
      const d0_cum = Number(row.d0) || 0

      return {
        date: row.date,
        d0: Math.max(0, d0_cum - d1_cum),
        d1: Math.max(0, d1_cum - d2_cum),
        d2: Math.max(0, d2_cum - d3_cum),
        d3: Math.max(0, d3_cum - d4),
        d4,
        none: Math.max(0, 100 - d0_cum),
        population_affected: Number(row.population_affected) || 0,
        area_sqmi: Number(row.area_sqmi) || 0,
        total_area_pct: Number(row.total_area_pct) || 0
      }
    }) as DroughtMonitorPoint[]
  }

  return {
    cftcCot: cftcData,
    nassCropProgress,
    boxedBeefCutout,
    feederCattleMkt,
    coldStorage,
    marketDepth: {
      weeklySlaughter,
      feedlotCost
    },
    ersFeedGrains,
    ersLivestockOutlook,
    nassCattleInventory,
    amsLmrCattlePrices,
    amsLmrBoxedBeef,
    amsLmrBoxedBeefCuts,
    droughtMonitor
  }
}
