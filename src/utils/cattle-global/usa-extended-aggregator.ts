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
  getDroughtMonitor
} from '@/api/market/cattle-global'
import {
  getBoxedBeefCutout,
  getFeederCattlePrices,
  getWeeklySlaughter,
  getFeedlotCost
} from '@/api/market/mars-market'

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
      cftcData = {
        liveCattle: (raw.liveCattle || []) as CftcCotPoint[],
        feederCattle: (raw.feederCattle || []) as CftcCotPoint[]
      }
    } else if (Array.isArray(raw)) {
      // 单 commodity 返回
      cftcData = { liveCattle: raw as CftcCotPoint[], feederCattle: [] }
    }
  }

  // NASS 作物进度
  let nassCropProgress: NassCropProgressPoint[] = []
  if (cropRes.status === 'fulfilled' && cropRes.value?.success) {
    nassCropProgress = (cropRes.value.data || []) as NassCropProgressPoint[]
  }

  // MARS Boxed Beef Cutout
  let boxedBeefCutout: BoxedBeefPoint[] | null = null
  if (boxedBeefRes.status === 'fulfilled' && boxedBeefRes.value?.success) {
    boxedBeefCutout = (boxedBeefRes.value.data || []) as BoxedBeefPoint[]
  }

  // MARS Feeder Cattle
  let feederCattleMkt: FeederCattlePoint[] | null = null
  if (feederCattleRes.status === 'fulfilled' && feederCattleRes.value?.success) {
    feederCattleMkt = (feederCattleRes.value.data || []) as FeederCattlePoint[]
  }

  // T03 P1: MARS Weekly Slaughter
  let weeklySlaughter: WeeklySlaughterPoint[] | null = null
  if (weeklySlaughterRes.status === 'fulfilled' && weeklySlaughterRes.value?.success) {
    weeklySlaughter = (weeklySlaughterRes.value.data || []) as WeeklySlaughterPoint[]
  }

  // T03 P1: MARS Feedlot Cost
  let feedlotCost: FeedlotCostPoint[] | null = null
  if (feedlotCostRes.status === 'fulfilled' && feedlotCostRes.value?.success) {
    feedlotCost = (feedlotCostRes.value.data || []) as FeedlotCostPoint[]
  }

  // T03: NASS Cold Storage
  let coldStorage: ColdStoragePoint[] | null = null
  if (coldStorageRes.status === 'fulfilled' && coldStorageRes.value?.success) {
    coldStorage = (coldStorageRes.value.data || []) as ColdStoragePoint[]
  }

  // P2: ERS Feed Grains + ERS Livestock Outlook + NASS Cattle Inventory（并行）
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
    ersFeedGrains = (ersFeedGrainsRes.value.data || []) as ErsFeedGrainPoint[]
  }

  let ersLivestockOutlook: ErsLivestockOutlookPoint[] | null = null
  if (ersLivestockOutlookRes.status === 'fulfilled' && ersLivestockOutlookRes.value?.success) {
    ersLivestockOutlook = (ersLivestockOutlookRes.value.data || []) as ErsLivestockOutlookPoint[]
  }

  let nassCattleInventory: NassCattleInventoryPoint[] | null = null
  if (nassCattleInvRes.status === 'fulfilled' && nassCattleInvRes.value?.success) {
    nassCattleInventory = (nassCattleInvRes.value.data || []) as NassCattleInventoryPoint[]
  }

  // AMS LMR: 活牛价格 + 盒装牛肉价格 + 干旱监测（并行）
  const amsParams = {
    start_date: dateStart || undefined,
    end_date: dateEnd || undefined
  }
  const [amsLmrCattleRes, amsLmrBoxedRes, droughtMonitorRes] = await Promise.allSettled([
    getAmsLmrCattlePrices(amsParams),
    getAmsLmrBoxedBeef(amsParams),
    getDroughtMonitor({ start_date: dateStart || undefined, end_date: dateEnd || undefined })
  ])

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

  // US Drought Monitor
  let droughtMonitor: DroughtMonitorPoint[] | null = null
  if (droughtMonitorRes.status === 'fulfilled' && droughtMonitorRes.value?.length > 0) {
    droughtMonitor = droughtMonitorRes.value.map((row) => ({
      date: row.date,
      d0: Number(row.d0) || 0,
      d1: Number(row.d1) || 0,
      d2: Number(row.d2) || 0,
      d3: Number(row.d3) || 0,
      d4: Number(row.d4) || 0,
      none: Number(row.none) || 0,
      population_affected: Number(row.population_affected) || 0,
      area_sqmi: Number(row.area_sqmi) || 0,
      total_area_pct: Number(row.total_area_pct) || 0
    })) as DroughtMonitorPoint[]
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
    droughtMonitor
  }
}
