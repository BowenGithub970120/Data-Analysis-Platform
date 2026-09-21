/**
 * 国家维度数据聚合器（barrel re-export）
 * ===================
 * 原始 4065 行单文件已拆分为 6 个模块：
 *   - helpers.ts          通用辅助函数
 *   - fetcher.ts           数据获取层
 *   - extractors-core.ts   核心 15 个 extractor
 *   - extractors-extended.ts 35 个 extended extractor
 *   - brazil-aggregator.ts 巴西专属聚合
 *   - climate-aggregator.ts 气候数据聚合
 *
 * 本文件保留 aggregateCountryData 入口函数 + barrel re-export，
 * 确保所有外部消费者的 import 路径不变。
 */

import type { CountryId, CountryAggregatedData, PriceSeries } from '@/types/cattle-global'
import { fetchCountryTables, fetchCrossSourceData, COUNTRY_META_MAP } from './fetcher'
import { filterByDateRange } from './date-filter'
import {
  extractKpis,
  extractPriceTrend,
  extractSlaughterProduction,
  extractInventory,
  extractMultiLinePrices,
  extractOhlc,
  extractCalendarHeatmap,
  extractStackedSlaughter,
  extractProductionArea,
  extractDualLine,
  extractTradeFlow,
  extractTradePartners,
  extractInventoryByCategory,
  extractInventoryByCountry,
  extractNetTrade,
  extractAusExportByHsCode,
  extractUruguayWeeklyDressing,
  extractCountryPriceSeries,
  extractGradePrices,
  extractRegionalBreakdown,
  extractCategoryBreakdown,
  extractUKRetailPrices,
  extractUKDeadweightByDimension,
  extractUKSlaughterByDimension,
  extractTradeByDimension
} from './extractors-core'
import {
  extractSlaughterByAge,
  extractSlaughterByEspecie,
  extractPesoCategoria,
  extractExportByMercado,
  extractExportByProducto,
  extractExportByExporter,
  extractExportEvolucion,
  extractFarmPrices,
  extractCanadaCropAcreage,
  extractCanadaSeedCrush,
  extractDairyAnnual,
  extractDairyByState,
  extractDairySupply,
  extractWholesalePrices,
  extractMeatStats,
  extractCattleFeeding,
  extractHeifersHerd,
  extractStateMeatProd,
  extractAusExportPriceIdx,
  extractNzSlaughterByType,
  extractEuroMeatProd,
  extractEuroMeatBalance,
  extractEuroMilk,
  extractSlaughterByEstablishment,
  extractSlaughterByEstablecimientoMes,
  extractPesoEspecie,
  extractSlaughterSerieFaena,
  extractMonthlyWeightsBovinos,
  extractWeeklySlaughterBovinos,
  extractAnnualSlaughterByDept,
  extractSlaughterByDeptPivot,
  extractDairyMilkProd,
  extractDairySituation,
  extractFeederSupply,
  extractUsaSlaughterByYear,
  extractAusSlaughterVsMeat,
  extractNzSlaughterByTypeAndArea,
  extractForagePriceUsd,
  extractForagePricePpi,
  extractUsaPdsi,
  extractComextFoodTrade,
  extractEuroBeefTrade,
  extractNassCattleOnFeed,
  extractEuroSlaughterByAge,
  extractEuroPriceIndex,
  extractEuroFatprot,
  extractEuroMilkPrice,
  extractEuroCropPrice,
  extractCanSlaughterByCategory,
  extractCanWeeklySlaughter,
  extractIneIpc,
  extractEquinosPrice,
  extractRheBovinos,
  extractRheOvinos,
  extractCueroPrice,
  extractGanadoEnPieExport,
  extractMinoristaPrice
} from './extractors-extended'
import {
  extractSlaughterDetail,
  extractWeekly,
  extractMidstreamInventory
} from './country-aggregator-midstream'
import {
  extractAgridataLivePricesFromTables,
  extractAgridataCerealsFromTables,
  extractAgridataCarcassPricesFromTables,
  extractAgridataDairyFromTables,
  extractAgridataRawMilkFromTables
} from '@/views/market-analysis/cattle-global/utils/extractors-agridata'

// ── EU Tab 补全：外部 API ──
import { getCountryBalanceSheet } from '@/api/market/global-balance'
import type { UsdaPsdBalanceSheetData } from '@/types/cattle-global/country'

// ── GAP2：日本产量提取 ──
import {
  extractEstatProduction,
  extractEstatSlaughter,
  extractEstatPricePoints,
  extractEstatInventory,
  extractEstatTrade
} from './japan-estat-extractor'

// ── Re-export ──

// helpers
export { detectFrequency, formatDateLabel } from './helpers'
export type { DateFrequency } from './helpers'

// midstream re-export（保持原路径不变）
export {
  extractSlaughterDetail,
  extractWeekly,
  extractCountryPrices,
  extractMidstreamInventory
} from './country-aggregator-midstream'

// brazil
export { aggregateBrazilData } from './brazil-aggregator'

// climate
export { aggregateClimateData, CLIMATE_META, NINO_REGIONS } from './climate-aggregator'

// global
export { aggregateGlobalData } from './global-aggregator'

// Phase 1: USA 扩展数据聚合
export { aggregateUSAData } from './usa-extended-aggregator'

// ── 主聚合函数 ──

/**
 * 按国家聚合所有数据
 * 返回 CountryAggregatedData，供各子 Tab 组件使用。
 * 包含 warnings（截断告警 + 跨源失败信息）和各图表的 meta 元数据。
 */
export async function aggregateCountryData(
  countryId: CountryId,
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<CountryAggregatedData> {
  // 构建 dateRange 传给后端 SQL 过滤，避免全量拉取后 pageSize 截断
  const dateRange = dateStart && dateEnd ? { start: dateStart, end: dateEnd } : undefined

  const [countryResult, crossResult] = await Promise.all([
    fetchCountryTables(countryId, dateRange),
    fetchCrossSourceData(countryId)
  ])

  // 合并所有数据
  const allTables = { ...countryResult.data, ...crossResult.data }

  // AUS 的 aus_slaughter_v2 / aus_meat_prod_v2 每期存 3 个 tsest 口径（Original / Seasonally Adjusted / Trend），
  // 下游抽取按 (period, category) 累加会把三态相加 → 数值 3× 虚高。此处统一只保留 Original 口径。
  for (const tableName of ['aus_slaughter_v2', 'aus_meat_prod_v2']) {
    const rows = allTables[tableName]
    if (Array.isArray(rows) && rows.length) {
      allTables[tableName] = rows.filter((r) => r.tsest === 'Original')
    }
  }

  // 合并告警：截断告警 + 跨源失败
  const warnings: string[] = [...countryResult.warnings, ...crossResult.errors]

  // 获取该国家的元数据映射
  const meta = COUNTRY_META_MAP[countryId]

  // 构建聚合数据

  // ── EU Tab 补全：USDA PSD EU-27 供需平衡表 ──
  let usdaPsdBalanceSheet: UsdaPsdBalanceSheetData | undefined
  if (countryId === 'europe') {
    try {
      const balanceRes = await getCountryBalanceSheet('EU')
      if (balanceRes && balanceRes.beef) {
        usdaPsdBalanceSheet = {
          years: balanceRes.years || [],
          beef: balanceRes.beef.map((d) => ({
            year: d.year,
            production: d.production,
            domesticConsumption: d.domestic_consumption,
            exports: d.exports,
            imports: d.imports,
            is_forecast: d.is_forecast
          })),
          cattle: (balanceRes.cattle || []).map((d) => ({
            year: d.year,
            beginningStocks: d.beginning_stocks,
            production: d.production,
            imports: d.imports,
            totalSupply: d.total_supply,
            exports: d.exports,
            totalConsumption: d.total_distribution,
            endingStocks: d.ending_stocks,
            is_forecast: d.is_forecast
          })),
          source: balanceRes.source || 'USDA FAS PSD'
        }
      }
    } catch {
      // USDA PSD 失败不阻塞
    }
  }

  const result: CountryAggregatedData = {
    countryId,
    warnings,
    overview: {
      kpis: extractKpis(countryId, allTables),
      priceTrend: filterByDateRange(
        extractPriceTrend(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      priceTrendMeta: meta.price,
      slaughterProduction: filterByDateRange(
        extractSlaughterProduction(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      slaughterProductionMeta: meta.slaughter,
      inventory: filterByDateRange(
        extractInventory(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      inventoryMeta: meta.inventory
    },
    price: {
      multiLine: extractMultiLinePrices(countryId, allTables, meta.price).map((s) => ({
        ...s,
        data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
      })),
      multiLineMeta: meta.price,
      ohlc: filterByDateRange(extractOhlc(countryId, allTables), dateStart, dateEnd, 'date'),
      ohlcMeta: meta.futures,
      calendarHeatmap: filterByDateRange(
        extractCalendarHeatmap(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      calendarHeatmapMeta: meta.price,
      pricesMeta: meta.price,
      prices:
        countryId === 'europe' || countryId === 'new_zealand'
          ? null
          : filterByDateRange(extractPriceTrend(countryId, allTables), dateStart, dateEnd, 'date')
    },
    production: {
      stacked: filterByDateRange(
        extractStackedSlaughter(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      stackedMeta: meta.slaughter,
      area: filterByDateRange(
        extractProductionArea(countryId, allTables),
        dateStart,
        dateEnd,
        'period'
      ),
      areaMeta: meta.production,
      dualLine: extractDualLine(countryId, allTables).map((s) => ({
        ...s,
        data: filterByDateRange(s.data, dateStart, dateEnd, 'period')
      })),
      dualLineMeta: meta.slaughter,
      weekly: extractWeekly(countryId, allTables)
    },
    midstream: {
      slaughter: extractSlaughterDetail(countryId, allTables),
      inventory: extractMidstreamInventory(countryId, allTables, extractInventory),
      inventoryByCategory: extractInventoryByCategory(countryId, allTables),
      inventoryByCountry: extractInventoryByCountry(countryId, allTables)
    },
    trade: {
      mixed: filterByDateRange(extractTradeFlow(countryId, allTables), dateStart, dateEnd, 'date'),
      mixedMeta: meta.trade,
      partners: extractTradePartners(countryId, allTables),
      partnersMeta: meta.trade,
      netTrade: filterByDateRange(
        extractNetTrade(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      netTradeMeta: meta.trade
    },
    weeklyDressing: countryId === 'uruguay' ? extractUruguayWeeklyDressing(allTables) : null,
    extended: {
      slaughterByAge: extractSlaughterByAge(countryId, allTables),
      slaughterByEspecie: extractSlaughterByEspecie(countryId, allTables),
      pesoCategoria: extractPesoCategoria(countryId, allTables),
      exportByMercado: extractExportByMercado(countryId, allTables),
      exportByProducto: extractExportByProducto(countryId, allTables),
      exportByExporter: extractExportByExporter(countryId, allTables),
      exportEvolucion: extractExportEvolucion(countryId, allTables),
      farmPrices: extractFarmPrices(countryId, allTables),
      canadaCropAcreage: extractCanadaCropAcreage(countryId, allTables),
      canadaSeedCrush: extractCanadaSeedCrush(countryId, allTables),
      dairyAnnual: extractDairyAnnual(countryId, allTables),
      dairyByState: extractDairyByState(countryId, allTables),
      dairySupply: extractDairySupply(countryId, allTables),
      wholesalePrices: extractWholesalePrices(countryId, allTables),
      meatStats: extractMeatStats(countryId, allTables),
      cattleFeeding: extractCattleFeeding(countryId, allTables),
      heifersHerd: extractHeifersHerd(countryId, allTables),
      stateMeatProd: extractStateMeatProd(countryId, allTables),
      ausExportPriceIdx: filterByDateRange(
        extractAusExportPriceIdx(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      nzSlaughterByType: extractNzSlaughterByType(countryId, allTables),
      euroMeatProd: extractEuroMeatProd(countryId, allTables),
      euroMilk: extractEuroMilk(countryId, allTables),
      slaughterByEstablishment: extractSlaughterByEstablishment(countryId, allTables),
      slaughterByEstablecimientoMes: extractSlaughterByEstablecimientoMes(countryId, allTables),
      pesoEspecie: extractPesoEspecie(countryId, allTables),
      slaughterSerieFaena: extractSlaughterSerieFaena(countryId, allTables),
      monthlyWeightsBovinos: extractMonthlyWeightsBovinos(countryId, allTables),
      weeklySlaughterBovinos: extractWeeklySlaughterBovinos(countryId, allTables),
      annualSlaughterByDept: extractAnnualSlaughterByDept(countryId, allTables),
      slaughterByDeptPivot: extractSlaughterByDeptPivot(countryId, allTables),
      dairyMilkProd: extractDairyMilkProd(countryId, allTables),
      dairySituation: extractDairySituation(countryId, allTables),
      feederSupply: extractFeederSupply(countryId, allTables),
      usaSlaughterByYear: extractUsaSlaughterByYear(countryId, allTables),
      ausSlaughterVsMeat: (() => {
        const raw = extractAusSlaughterVsMeat(countryId, allTables)
        return {
          slaughter: {
            ...raw.slaughter,
            data: filterByDateRange(raw.slaughter.data, dateStart, dateEnd, 'date')
          },
          production: {
            ...raw.production,
            data: filterByDateRange(raw.production.data, dateStart, dateEnd, 'date')
          }
        }
      })(),
      nzSlaughterByTypeAndArea: extractNzSlaughterByTypeAndArea(countryId, allTables),
      ausExportByHsCode: filterByDateRange(
        extractAusExportByHsCode(countryId, allTables),
        dateStart,
        dateEnd,
        'date'
      ),
      // 饲料原料生产者价格 / 价格指数：按数据周期过滤每条 series 的内部 data（date 字段）
      // 注：PriceSeries 结构为 { name, data: {date,value}[], ... }，需过滤 data 数组本身，
      //     不能直接对 series 数组调用 filterByDateRange（series 无顶层 date 字段，会静默无效）。
      // europe 分支保持原样（EU 专属 Agridata 数据源，非本期范围）。
      foragePriceUsd:
        countryId === 'europe'
          ? filterByDateRange(
              extractAgridataCerealsFromTables(allTables, 'Feed wheat'),
              dateStart,
              dateEnd,
              'date'
            )
          : extractForagePriceUsd(countryId, allTables).map((s) => ({
              ...s,
              data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
            })),
      foragePricePpi: extractForagePricePpi(countryId, allTables).map((s) => ({
        ...s,
        data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
      })),
      usaPdsi: filterByDateRange(extractUsaPdsi(countryId, allTables), dateStart, dateEnd, 'date'),
      // Agridata EU 数据（仅 europe 有值，其他国家为 []）
      agridataLivePrices:
        countryId === 'europe'
          ? filterByDateRange(
              extractAgridataLivePricesFromTables(allTables),
              dateStart,
              dateEnd,
              'date'
            )
          : ([] as PriceSeries[]),
      agridataCereals:
        countryId === 'europe'
          ? filterByDateRange(
              extractAgridataCerealsFromTables(allTables),
              dateStart,
              dateEnd,
              'date'
            )
          : ([] as PriceSeries[]),
      agridataCarcassPrices:
        countryId === 'europe'
          ? filterByDateRange(
              extractAgridataCarcassPricesFromTables(allTables),
              dateStart,
              dateEnd,
              'date'
            )
          : ([] as PriceSeries[]),

      // ── EU Tab 补全 ──
      usdaPsdBalanceSheet,
      comextFoodTrade: extractComextFoodTrade(countryId, allTables),
      euroBeefTrade: extractEuroBeefTrade(countryId, allTables),
      nassCattleOnFeed: extractNassCattleOnFeed(countryId, allTables),
      euroSlaughterByAge: extractEuroSlaughterByAge(countryId, allTables),
      euroPriceIndex: extractEuroPriceIndex(countryId, allTables),
      euroFatprot: extractEuroFatprot(countryId, allTables),
      euroMilkPrice: extractEuroMilkPrice(countryId, allTables),
      euroCropPrice: extractEuroCropPrice(countryId, allTables),
      euroMeatBalance: extractEuroMeatBalance(countryId, allTables),
      // Agridata EU 乳制品 / 原料奶价格（仅 europe 有值）
      agridataDairyPrices: countryId === 'europe' ? extractAgridataDairyFromTables(allTables) : [],
      agridataRawMilkPrices:
        countryId === 'europe' ? extractAgridataRawMilkFromTables(allTables) : [],

      // ── 6 国补全 ──
      countryPrices: extractCountryPriceSeries(countryId, allTables),
      gradePrices: extractGradePrices(countryId, allTables),
      regionalBreakdown: extractRegionalBreakdown(countryId, allTables),
      categoryBreakdown: extractCategoryBreakdown(countryId, allTables),
      // ── 乌拉圭 INAC Power BI 扩展（6 张新表）──
      // INE 官方 IPC（乌拉圭 CPI 唯一来源，Base Oct 2022=100）
      ineIpc: extractIneIpc(countryId, allTables),
      equinosPrice: extractEquinosPrice(countryId, allTables),
      rheBovinos: extractRheBovinos(countryId, allTables),
      rheOvinos: extractRheOvinos(countryId, allTables),
      cueroPrice: extractCueroPrice(countryId, allTables),
      ganadoEnPieExport: extractGanadoEnPieExport(countryId, allTables),
      minoristaPrice: extractMinoristaPrice(countryId, allTables),
      canadaSlaughterByCategory: extractCanSlaughterByCategory(countryId, allTables),
      canadaWeeklySlaughter: extractCanWeeklySlaughter(countryId, allTables)
    }
  }

  // ── UK: 注入专属扩展数据（零售价格 + 胴体价格分维度 + 屠宰分维度） ──
  if (countryId === 'uk') {
    result.extended = {
      ...result.extended,
      ukRetailPrices: extractUKRetailPrices(allTables),
      ukDeadweightByEurop: extractUKDeadweightByDimension(allTables, 'europ_grade'),
      ukDeadweightByRegion: extractUKDeadweightByDimension(allTables, 'region'),
      ukSlaughterByCategory: extractUKSlaughterByDimension(allTables, 'category'),
      ukSlaughterByRegion: extractUKSlaughterByDimension(allTables, 'region')
    }
  }

  // ── GAP2：日本产量趋势（japan_estat_production → japan_production 回退） ──
  if (countryId === 'japan') {
    result.extended = {
      ...result.extended,
      japanEstatProduction: extractEstatProduction(allTables),
      japanEstatSlaughter: extractEstatSlaughter(allTables),
      japanEstatPricePoints: extractEstatPricePoints(allTables),
      japanEstatInventory: extractEstatInventory(allTables),
      japanEstatTrade: extractEstatTrade(allTables)
    }
  }

  // ── GAP3：五国贸易维度（mexico/paraguay/korea/japan） ──
  const GAP3_COUNTRIES: CountryId[] = ['mexico', 'paraguay', 'korea', 'japan']
  if (GAP3_COUNTRIES.includes(countryId)) {
    result.extended = {
      ...result.extended,
      tradeByDimension: extractTradeByDimension(countryId, allTables)
    }
  }

  return result
}
