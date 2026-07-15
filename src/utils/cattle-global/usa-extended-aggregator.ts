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
  NassPasturePoint,
  NassCropProgressPoint,
  BoxedBeefPoint,
  FeederCattlePoint,
  HayPricePoint,
  WeeklySlaughterPoint,
  PackerMarginPoint,
  FeedlotCostPoint,
  ColdStoragePoint,
  ErsFeedGrainPoint,
  ErsLivestockOutlookPoint,
  NassCattleInventoryPoint
} from '@/types/cattle-global'
import { getCftcCot, getNassPasture, getNassCropProgress, getColdStorage, getErsFeedGrains, getErsLivestockOutlook, getNassCattleInventory } from '@/api/market/cattle-global'
import {
  getBoxedBeefCutout,
  getFeederCattlePrices,
  getHayPrices,
  getWeeklySlaughter,
  getPackerMargins,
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

  // 并行拉取 3 个 Phase 1 数据源
  const [cftcRes, pastureRes, cropRes] = await Promise.allSettled([
    getCftcCot(params),
    getNassPasture({ ...params, start: dateStart?.slice(0, 4), end: dateEnd?.slice(0, 4) }),
    getNassCropProgress({ ...params, start: dateStart?.slice(0, 4), end: dateEnd?.slice(0, 4) })
  ])

  // Phase 2: MARS Boxed Beef + Feeder Cattle（并行）
  const [boxedBeefRes, feederCattleRes] = await Promise.allSettled([
    getBoxedBeefCutout({ start: dateStart || undefined, end: dateEnd || undefined }),
    getFeederCattlePrices({ start: dateStart || undefined, end: dateEnd || undefined })
  ])

  // T03 P1: MARS 4 产品（Hay Prices / Weekly Slaughter / Packer Margins / Feedlot Cost）+ Cold Storage
  const [hayPricesRes, weeklySlaughterRes, packerMarginsRes, feedlotCostRes, coldStorageRes] =
    await Promise.allSettled([
      getHayPrices({ start: dateStart || undefined, end: dateEnd || undefined }),
      getWeeklySlaughter({ start: dateStart || undefined, end: dateEnd || undefined }),
      getPackerMargins({ start: dateStart || undefined, end: dateEnd || undefined }),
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

  // NASS 牧场状况
  let nassPasture: NassPasturePoint[] = []
  if (pastureRes.status === 'fulfilled' && pastureRes.value?.success) {
    nassPasture = (pastureRes.value.data || []) as NassPasturePoint[]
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

  // T03 P1: MARS Hay Prices
  let hayPrices: HayPricePoint[] | null = null
  if (hayPricesRes.status === 'fulfilled' && hayPricesRes.value?.success) {
    hayPrices = (hayPricesRes.value.data || []) as HayPricePoint[]
  }

  // T03 P1: MARS Weekly Slaughter
  let weeklySlaughter: WeeklySlaughterPoint[] | null = null
  if (weeklySlaughterRes.status === 'fulfilled' && weeklySlaughterRes.value?.success) {
    weeklySlaughter = (weeklySlaughterRes.value.data || []) as WeeklySlaughterPoint[]
  }

  // T03 P1: MARS Packer Margins
  let packerMargins: PackerMarginPoint[] | null = null
  if (packerMarginsRes.status === 'fulfilled' && packerMarginsRes.value?.success) {
    packerMargins = (packerMarginsRes.value.data || []) as PackerMarginPoint[]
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
    getErsFeedGrains({ start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined, end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined }),
    getErsLivestockOutlook(),
    getNassCattleInventory({ start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined, end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined })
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

  return {
    cftcCot: cftcData,
    nassPasture,
    nassCropProgress,
    boxedBeefCutout,
    feederCattleMkt,
    coldStorage,
    marketDepth: {
      hayPrices,
      weeklySlaughter,
      packerMargins,
      feedlotCost
    },
    ersFeedGrains,
    ersLivestockOutlook,
    nassCattleInventory
  }
}
