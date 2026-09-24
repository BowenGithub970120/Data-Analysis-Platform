/**
 * 巴西 Dashboard 数据聚合的唯一对外入口 aggregateBrazilData。
 *
 * 本文件只做**编排 + 结果装配**：按原单体的阶段号依次调用 ./pipeline-stages 里
 * 的具名阶段函数，最后把各阶段结果按日期区间过滤后装配成 BrazilAggregatedData。
 * 装配块（return 对象）与原实现逐行一致，未改任何字段名或过滤逻辑。
 *
 * @see ./pipeline-stages.ts — 各阶段计算
 * @see ./secex.ts / ./slaughter.ts / ./b3.ts / ./helpers.ts / ./dicts.ts — 支撑模块
 */

import type { BrazilAggregatedData } from '@/types/cattle-global'
import { extractSecexVolumeByHs } from '../secex-volume-extractor'
import { filterByDateRange } from '../date-filter'
import { sortByDate } from '../helpers'
import {
  buildBeefCattleRatio,
  buildB3Futures,
  buildCepea,
  buildComtrade,
  buildFaoPrices,
  buildIbgeSlaughter,
  buildIpeaSlaughter,
  loadBrazilTables,
  loadSecex
} from './pipeline-stages'

export async function aggregateBrazilData(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<BrazilAggregatedData> {
  // ── 阶段 1-2：装载巴西本国表 + 跨国源（FAO / Comtrade）──
  const { allTables, warnings } = await loadBrazilTables(dateStart, dateEnd)

  // ── 阶段 3-3.5：FAO 牛肉价格 + 饲料原料价格 ──
  const { faoPriceUsd, faoPricePpi, foragePriceUsd, foragePricePpi } = buildFaoPrices(allTables)

  // ── 阶段 4：UN Comtrade 进出口 ──
  const { comtradeBeefCategory, comtradeBeefNetTrade, comtradeDataNote } = buildComtrade(
    allTables,
    warnings
  )

  // ── 阶段 5-5c：IBGE 分州 / 全国 / 生皮 ──
  const {
    stateSlaughterQuantity,
    stateSlaughterQuantityShare,
    stateSlaughterQuantityHalfYear,
    stateSlaughterQuantityHalfYearShare,
    stateSlaughterQuantityYear,
    stateSlaughterQuantityYearShare,
    stateSlaughterWeight,
    stateSlaughterWeightShare,
    stateSlaughterWeightHalfYear,
    stateSlaughterWeightHalfYearShare,
    stateSlaughterWeightYear,
    stateSlaughterWeightYearShare,
    stateSlaughterUnits,
    stateSlaughterUnitsShare,
    stateSlaughterUnitsHalfYear,
    stateSlaughterUnitsHalfYearShare,
    stateSlaughterUnitsYear,
    stateSlaughterUnitsYearShare,
    nationalSlaughterQuantity,
    nationalSlaughterWeight,
    cattleHides,
    cattleHidesInformants
  } = buildIbgeSlaughter(allTables)

  // ── 阶段 6：IPEA 分品类屠宰量 / 重量 / 均重 ──
  const { categoryQuantity, categoryWeight, categoryAvgWeight } = buildIpeaSlaughter(allTables)

  // ── 阶段 7-7a：CEPEA / IPEA 双轴 + CEPEA 多价 + 饲料谷物 ──
  const {
    cepeaIpeaDual,
    cepeaMultiPriceBrl,
    cepeaMultiPriceUsd,
    cepeaBezerroPeso,
    cepeaBrlData,
    cepeaFeedBrl,
    cepeaFeedUsd
  } = buildCepea(allTables)

  // ── 阶段 8：IPEA 牛肉/活牛价比 ──
  const beefCattleRatio = buildBeefCattleRatio(allTables)

  // ── 阶段 9：B3 期货 ──
  const { b3Futures, b3ContractGroups, b3ContinuousByMonth } = buildB3Futures(allTables)

  // ── 阶段 10：SECEX 月度贸易（API 并行拉取）──
  const {
    secexExport,
    secexImport,
    secexCombined,
    secexExportHs8,
    secexImportHs8,
    secexCombinedHs8,
    secexNetExport,
    secexNetExportHs8,
    secexTransportByFlow,
    secexCustomsTop,
    secexFreightTrend
  } = await loadSecex(dateStart, dateEnd)

  // ── GAP1：巴西牛肉出口量（吨，按 HS 编码）内存抽取 ──
  const secexVolume = extractSecexVolumeByHs(allTables, dateStart, dateEnd)

  return {
    warnings,
    faoPriceUsd: faoPriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    faoPricePpi: faoPricePpi.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    foragePriceUsd: foragePriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    foragePricePpi: foragePricePpi.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaFeedBrl: cepeaFeedBrl.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaFeedUsd: cepeaFeedUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeBeefCategory: comtradeBeefCategory.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeBeefNetTrade: comtradeBeefNetTrade.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    comtradeDataNote,
    secexExport,
    secexImport,
    secexNetExport,
    secexExportHs8,
    secexImportHs8,
    secexNetExportHs8,
    secexCombined,
    secexCombinedHs8,
    secexTransportByFlow,
    secexCustomsTop,
    secexFreightTrend,
    // ── GAP1：巴西牛肉出口量（吨，按 HS 编码）──
    secexVolumeByHs: secexVolume.hs6,
    secexVolumeByHs8: secexVolume.hs8,
    stateSlaughterQuantity: stateSlaughterQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityShare: stateSlaughterQuantityShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityHalfYear: stateSlaughterQuantityHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityHalfYearShare: stateSlaughterQuantityHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityYear: stateSlaughterQuantityYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterQuantityYearShare: stateSlaughterQuantityYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeight: stateSlaughterWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightShare: stateSlaughterWeightShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightHalfYear: stateSlaughterWeightHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightHalfYearShare: stateSlaughterWeightHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightYear: stateSlaughterWeightYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterWeightYearShare: stateSlaughterWeightYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnits: stateSlaughterUnits.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsShare: stateSlaughterUnitsShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsHalfYear: stateSlaughterUnitsHalfYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsHalfYearShare: stateSlaughterUnitsHalfYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsYear: stateSlaughterUnitsYear.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    stateSlaughterUnitsYearShare: stateSlaughterUnitsYearShare.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryQuantity: categoryQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryWeight: categoryWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    categoryAvgWeight: categoryAvgWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaIpeaDual: {
      cepea: filterByDateRange(cepeaIpeaDual.cepea, dateStart, dateEnd, 'date'),
      ipea: filterByDateRange(cepeaIpeaDual.ipea, dateStart, dateEnd, 'date')
    },
    cepeaMultiPriceBrl: cepeaMultiPriceBrl.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaMultiPriceUsd: cepeaMultiPriceUsd.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cepeaBezerroPeso: filterByDateRange(sortByDate(cepeaBezerroPeso), dateStart, dateEnd, 'date'),
    cepeaBoiGordo: [
      {
        name: '育肥牛现货（CEPEA/ESALQ）',
        data: filterByDateRange(sortByDate(cepeaBrlData), dateStart, dateEnd, 'date'),
        unit: 'BRL/arroba',
        frequency: '日度'
      }
    ],
    beefCattleRatio: beefCattleRatio.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    b3Futures: filterByDateRange(b3Futures, dateStart, dateEnd, 'date'),
    b3ContractGroups: b3ContractGroups.map((g) => ({
      ...g,
      ohlc: filterByDateRange(g.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(g.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(g.contractPoints, dateStart, dateEnd, 'date')
    })),
    b3ContinuousByMonth: b3ContinuousByMonth.map((c) => ({
      ...c,
      ohlc: filterByDateRange(c.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(c.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(c.contractPoints, dateStart, dateEnd, 'date')
    })),
    b3AvailableMonths: b3ContractGroups.map((g) => ({
      ...g,
      ohlc: filterByDateRange(g.ohlc, dateStart, dateEnd, 'date'),
      volume: filterByDateRange(g.volume, dateStart, dateEnd, 'date'),
      contractPoints: filterByDateRange(g.contractPoints, dateStart, dateEnd, 'date')
    })),
    nationalSlaughterQuantity: nationalSlaughterQuantity.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    nationalSlaughterWeight: nationalSlaughterWeight.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cattleHides: cattleHides.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    })),
    cattleHidesInformants: cattleHidesInformants.map((s) => ({
      ...s,
      data: filterByDateRange(s.data, dateStart, dateEnd, 'date')
    }))
  }
}
