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

import type { CountryId, CountryAggregatedData } from '@/types/cattle-global'
import { fetchCountryTables, fetchCrossSourceData, COUNTRY_META_MAP } from './fetcher'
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
  extractUruguayWeeklyDressing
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
  extractCanadaLivestockValue,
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
  extractEuroMilk,
  extractSlaughterByEstablishment,
  extractSlaughterByEstablecimientoMes,
  extractPesoEspecie,
  extractSlaughterSerieFaena,
  extractMonthlyWeightsBovinos,
  extractWeeklySlaughterBovinos,
  extractWeeklyDressingGrafico,
  extractAnnualSlaughterByDept,
  extractDairyMilkProd,
  extractDairySituation,
  extractFeederSupply,
  extractUsaSlaughterByYear,
  extractAusSlaughterVsMeat,
  extractNzSlaughterByTypeAndArea,
  extractEuroCattleHerdsV1
} from './extractors-extended'
import {
  extractSlaughterDetail,
  extractWeekly,
  extractCountryPrices,
  extractMidstreamInventory
} from './country-aggregator-midstream'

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

// ── 主聚合函数 ──

/**
 * 按国家聚合所有数据
 * 返回 CountryAggregatedData，供各子 Tab 组件使用。
 * 包含 warnings（截断告警 + 跨源失败信息）和各图表的 meta 元数据。
 */
export async function aggregateCountryData(countryId: CountryId): Promise<CountryAggregatedData> {
  const [countryResult, crossResult] = await Promise.all([
    fetchCountryTables(countryId),
    fetchCrossSourceData(countryId)
  ])

  // 合并所有数据
  const allTables = { ...countryResult.data, ...crossResult.data }

  // 合并告警：截断告警 + 跨源失败
  const warnings: string[] = [...countryResult.warnings, ...crossResult.errors]

  // 获取该国家的元数据映射
  const meta = COUNTRY_META_MAP[countryId]

  // 构建聚合数据
  return {
    countryId,
    warnings,
    overview: {
      kpis: extractKpis(countryId, allTables),
      priceTrend: extractPriceTrend(countryId, allTables),
      priceTrendMeta: meta.price,
      slaughterProduction: extractSlaughterProduction(countryId, allTables),
      slaughterProductionMeta: meta.slaughter,
      inventory: extractInventory(countryId, allTables),
      inventoryMeta: meta.inventory
    },
    price: {
      multiLine: extractMultiLinePrices(countryId, allTables, meta.price),
      multiLineMeta: meta.price,
      ohlc: extractOhlc(countryId, allTables),
      ohlcMeta: meta.futures,
      calendarHeatmap: extractCalendarHeatmap(countryId, allTables),
      calendarHeatmapMeta: meta.price,
      // CP3 T06.2: 欧盟 / 新西兰 prices = null（架构 §4.2 缺漏占位）
      prices:
        countryId === 'europe' || countryId === 'new_zealand'
          ? null
          : extractPriceTrend(countryId, allTables)
    },
    production: {
      stacked: extractStackedSlaughter(countryId, allTables),
      stackedMeta: meta.slaughter,
      area: extractProductionArea(countryId, allTables),
      areaMeta: meta.production,
      dualLine: extractDualLine(countryId, allTables),
      dualLineMeta: meta.slaughter,
      // CP3 T06.2: 周度产量（美国 B15 / usda_weekly_meat_production 0 行 → EmptyState insufficient-data）
      weekly: extractWeekly(countryId, allTables)
    },
    // CP3 T06.2: 中游段字段（R-05 6 表 + 加拿大/新西兰/欧盟 null 占位）
    midstream: {
      slaughter: extractSlaughterDetail(countryId, allTables),
      inventory: extractMidstreamInventory(countryId, allTables, extractInventory),
      inventoryByCategory: extractInventoryByCategory(countryId, allTables),
      inventoryByCountry: extractInventoryByCountry(countryId, allTables)
    },
    trade: {
      mixed: extractTradeFlow(countryId, allTables),
      mixedMeta: meta.trade,
      partners: extractTradePartners(countryId, allTables),
      partnersMeta: meta.trade,
      netTrade: extractNetTrade(countryId, allTables),
      netTradeMeta: meta.trade
    },
    // 独立 weekly dressing（仅乌拉圭，本地 inac_weekly_dressing_dcp3_bdd 表）
    weeklyDressing: countryId === 'uruguay' ? extractUruguayWeeklyDressing(allTables) : null,
    // CP5 T08.1: 6 国 tab 补全（18 个新 extractor）
    extended: {
      slaughterByAge: extractSlaughterByAge(countryId, allTables),
      slaughterByEspecie: extractSlaughterByEspecie(countryId, allTables),
      pesoCategoria: extractPesoCategoria(countryId, allTables),
      exportByMercado: extractExportByMercado(countryId, allTables),
      exportByProducto: extractExportByProducto(countryId, allTables),
      exportByExporter: extractExportByExporter(countryId, allTables),
      exportEvolucion: extractExportEvolucion(countryId, allTables),
      farmPrices: extractFarmPrices(countryId, allTables),
      canadaLivestockValue: extractCanadaLivestockValue(countryId, allTables),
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
      ausExportPriceIdx: extractAusExportPriceIdx(countryId, allTables),
      nzSlaughterByType: extractNzSlaughterByType(countryId, allTables),
      euroMeatProd: extractEuroMeatProd(countryId, allTables),
      euroMilk: extractEuroMilk(countryId, allTables),
      // CP6 T09.1: 6 国全量补全（11 个新 extractor）
      slaughterByEstablishment: extractSlaughterByEstablishment(countryId, allTables),
      slaughterByEstablecimientoMes: extractSlaughterByEstablecimientoMes(countryId, allTables),
      pesoEspecie: extractPesoEspecie(countryId, allTables),
      slaughterSerieFaena: extractSlaughterSerieFaena(countryId, allTables),
      monthlyWeightsBovinos: extractMonthlyWeightsBovinos(countryId, allTables),
      weeklySlaughterBovinos: extractWeeklySlaughterBovinos(countryId, allTables),
      weeklyDressingGrafico: extractWeeklyDressingGrafico(countryId, allTables),
      annualSlaughterByDept: extractAnnualSlaughterByDept(countryId, allTables),
      dairyMilkProd: extractDairyMilkProd(countryId, allTables),
      dairySituation: extractDairySituation(countryId, allTables),
      feederSupply: extractFeederSupply(countryId, allTables),
      // 5 国全量补全（2026-07-09）
      usaSlaughterByYear: extractUsaSlaughterByYear(countryId, allTables),
      ausSlaughterVsMeat: extractAusSlaughterVsMeat(countryId, allTables),
      nzSlaughterByTypeAndArea: extractNzSlaughterByTypeAndArea(countryId, allTables),
      euroCattleHerdsV1: extractEuroCattleHerdsV1(countryId, allTables),
      // 2026-07-09 20:36: AUS 数据补全
      ausExportByHsCode: extractAusExportByHsCode(countryId, allTables)
    }
  }
}
