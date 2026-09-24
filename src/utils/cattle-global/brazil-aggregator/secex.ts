/**
 * SECEX 月度贸易聚合（进出口金额 / HS8 细分 / 运输方式 / 海关口岸 / 运保费趋势）。
 * 这两段走后端 API（@/api/market/cattle-global），与 allTables 内存抽取互不依赖。
 *
 * 从 brazil-aggregator.ts（1527 行单体）拆分而来。
 */

import type { PricePoint, PriceSeries } from '@/types/cattle-global'
import { sortByDate } from '../helpers'
import {
  getSecexTradeSummary,
  getSecexTradeDetail,
  getSecexTradeByTransport,
  getSecexTradeByCustoms,
  getSecexTradeFreightTrend
} from '@/api/market/cattle-global'
import { SECEX_HS6_LABELS } from './dicts'

export async function aggregateSecexData(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<{
  secexExport: PriceSeries[]
  secexImport: PriceSeries[]
  secexCombined: PriceSeries[]
  secexExportHs8: PriceSeries[]
  secexImportHs8: PriceSeries[]
  secexCombinedHs8: PriceSeries[]
  /** 净出口（出口-进口），按月聚合为单条 PriceSeries */
  secexNetExport: PriceSeries[]
  secexNetExportHs8: PriceSeries[]
}> {
  try {
    const rows = await getSecexTradeSummary({
      country: 'brazil',
      date_start: dateStart ?? undefined,
      date_end: dateEnd ?? undefined
    })

    if (!rows.length) {
      return {
        secexExport: [],
        secexImport: [],
        secexCombined: [],
        secexExportHs8: [],
        secexImportHs8: [],
        secexCombinedHs8: [],
        secexNetExport: [],
        secexNetExportHs8: []
      }
    }

    // 按 hs6_label + flow 分组
    const exportByHs6 = new Map<string, PricePoint[]>()
    const importByHs6 = new Map<string, PricePoint[]>()

    for (const row of rows) {
      const label = SECEX_HS6_LABELS[row.hs6] || row.hs6
      const point: PricePoint = { date: row.period, value: row.total_usd }

      if (row.flow === 'export') {
        if (!exportByHs6.has(label)) exportByHs6.set(label, [])
        exportByHs6.get(label)!.push(point)
      } else if (row.flow === 'import') {
        if (!importByHs6.has(label)) importByHs6.set(label, [])
        importByHs6.get(label)!.push(point)
      }
    }

    // 生成 PriceSeries（按 hs6 分组）
    const secexExport: PriceSeries[] = []
    for (const [name, data] of exportByHs6) {
      if (data.length > 0) {
        secexExport.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    const secexImport: PriceSeries[] = []
    for (const [name, data] of importByHs6) {
      if (data.length > 0) {
        secexImport.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── HS6 合并数据：同一 HS 编码的出口和进口线放在一起 ──
    const secexCombined: PriceSeries[] = []
    const allHs6Names = new Set([...exportByHs6.keys(), ...importByHs6.keys()])
    for (const name of allHs6Names) {
      const expData = exportByHs6.get(name)
      const impData = importByHs6.get(name)
      if (expData?.length) {
        secexCombined.push({
          name: `${name}-出口`,
          data: sortByDate(expData),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
      if (impData?.length) {
        secexCombined.push({
          name: `${name}-进口`,
          data: sortByDate(impData),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── HS8 (NCM 8位编码) 数据聚合 ──
    let secexExportHs8: PriceSeries[] = []
    let secexImportHs8: PriceSeries[] = []
    let secexCombinedHs8: PriceSeries[] = []
    try {
      const detailRes = await getSecexTradeDetail({
        start_date: dateStart ?? undefined,
        end_date: dateEnd ?? undefined,
        page: 1,
        page_size: 100000
      })
      const detailRows = detailRes.data ?? []

      // 按月 + ncm + flow 聚合
      const exportByNcm = new Map<string, Map<string, number>>() // ncm -> month -> usd
      const importByNcm = new Map<string, Map<string, number>>()

      for (const row of detailRows) {
        const month = (row.period || '').slice(0, 7) // YYYY-MM
        if (!month) continue
        const ncm = row.ncm || row.hs6 // ncm 是8位编码
        // NCM 前6位 = HS6，优先查中文映射表；找不到则 fallback 到 NCM 原始编码
        const label = SECEX_HS6_LABELS[ncm.slice(0, 6)] || ncm
        const map = row.flow === 'export' ? exportByNcm : importByNcm
        if (!map.has(label)) map.set(label, new Map())
        map.get(label)!.set(month, (map.get(label)!.get(month) || 0) + (row.value_usd || 0))
      }

      // 转成 PriceSeries[]
      const toPriceSeries = (map: Map<string, Map<string, number>>): PriceSeries[] => {
        const result: PriceSeries[] = []
        for (const [name, monthMap] of map) {
          const data: PricePoint[] = []
          for (const [date, value] of monthMap) {
            data.push({ date, value })
          }
          if (data.length > 0) {
            result.push({
              name,
              data: sortByDate(data),
              unit: 'USD',
              frequency: '月度',
              source: 'SECEX'
            })
          }
        }
        return result
      }

      secexExportHs8 = toPriceSeries(exportByNcm)
      secexImportHs8 = toPriceSeries(importByNcm)

      // ── HS8 合并数据 ──
      // 需要从原始分组 Map 构建合并数据
      const allNcmNames = new Set([...exportByNcm.keys(), ...importByNcm.keys()])
      for (const name of allNcmNames) {
        const expMap = exportByNcm.get(name)
        const impMap = importByNcm.get(name)
        if (expMap?.size) {
          const data: PricePoint[] = []
          for (const [date, value] of expMap) data.push({ date, value })
          secexCombinedHs8.push({
            name: `${name}-出口`,
            data: sortByDate(data),
            unit: 'USD',
            frequency: '月度',
            source: 'SECEX'
          })
        }
        if (impMap?.size) {
          const data: PricePoint[] = []
          for (const [date, value] of impMap) data.push({ date, value })
          secexCombinedHs8.push({
            name: `${name}-进口`,
            data: sortByDate(data),
            unit: 'USD',
            frequency: '月度',
            source: 'SECEX'
          })
        }
      }
    } catch {
      // HS8 数据获取失败时，返回空数组，视图层 fallback 到 HS6
      secexExportHs8 = []
      secexImportHs8 = []
      secexCombinedHs8 = []
    }

    // ── 计算净出口（HS6 和 HS8） ──
    const calcNetExport = (
      exportSeries: PriceSeries[],
      importSeries: PriceSeries[]
    ): PriceSeries[] => {
      // 按月聚合：exp 总和 - imp 总和
      const netByMonth = new Map<string, number>()
      for (const s of exportSeries) {
        for (const p of s.data) {
          netByMonth.set(p.date, (netByMonth.get(p.date) || 0) + p.value)
        }
      }
      for (const s of importSeries) {
        for (const p of s.data) {
          netByMonth.set(p.date, (netByMonth.get(p.date) || 0) - p.value)
        }
      }
      const data: PricePoint[] = []
      for (const [date, value] of netByMonth) data.push({ date, value })
      if (!data.length) return []
      return [
        {
          name: '净出口',
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        }
      ]
    }

    const secexNetExport = calcNetExport(secexExport, secexImport)
    const secexNetExportHs8 = calcNetExport(secexExportHs8, secexImportHs8)

    return {
      secexExport,
      secexImport,
      secexCombined,
      secexExportHs8,
      secexImportHs8,
      secexCombinedHs8,
      secexNetExport,
      secexNetExportHs8
    }
  } catch {
    return {
      secexExport: [],
      secexImport: [],
      secexCombined: [],
      secexExportHs8: [],
      secexImportHs8: [],
      secexCombinedHs8: [],
      secexNetExport: [],
      secexNetExportHs8: []
    }
  }
}

/**
 * 聚合 SECEX 运输方式/海关口岸/运费趋势数据
 *
 * 调用 3 个新增 API，返回适合堆积折线图的 PriceSeries[]。
 *
 * @param dateStart - 可选日期范围起始
 * @param dateEnd - 可选日期范围结束
 * @returns { secexTransportByFlow, secexCustomsTop, secexFreightTrend }
 */
export async function aggregateSecexTransportCustomsFreight(
  dateStart?: string | null,
  dateEnd?: string | null
): Promise<{
  secexTransportByFlow: PriceSeries[]
  secexCustomsTop: PriceSeries[]
  secexFreightTrend: PriceSeries[]
}> {
  const empty = {
    secexTransportByFlow: [] as PriceSeries[],
    secexCustomsTop: [] as PriceSeries[],
    secexFreightTrend: [] as PriceSeries[]
  }

  try {
    const [transportRows, customsRows, freightRows] = await Promise.all([
      getSecexTradeByTransport({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      }),
      getSecexTradeByCustoms({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      }),
      getSecexTradeFreightTrend({
        country: 'brazil',
        date_start: dateStart ?? undefined,
        date_end: dateEnd ?? undefined
      })
    ])

    // ── 运输方式×流向 → PriceSeries[] ──
    const TRANSPORT_MAP: Record<string, string> = {
      MARITIMA: '海运',
      RODOVIARIA: '公路',
      AEREA: '空运',
      FERROVIARIA: '铁路',
      'CONDUTO/REDE DE TRANSMISSAO': '管道',
      DUTOS: '管道',
      'EM MAOS': '随身携带',
      LACUSTRE: '湖运',
      'MEIOS PROPRIOS': '自有运输',
      'POR REBOQUE': '拖运',
      'VIA NAO DECLARADA': '未申报'
    }
    const transportByFlow = new Map<string, PricePoint[]>()
    for (const row of transportRows) {
      const transportZh = TRANSPORT_MAP[row.transport] || row.transport
      const key = `${transportZh}-${row.flow}` // e.g. "海运-出口"
      if (!transportByFlow.has(key)) transportByFlow.set(key, [])
      transportByFlow.get(key)!.push({ date: row.period, value: row.total_usd })
    }
    const secexTransportByFlow: PriceSeries[] = []
    for (const [name, data] of transportByFlow) {
      if (data.length > 0) {
        secexTransportByFlow.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── 海关口岸 Top 10 + Other → PriceSeries[] ──
    /** 巴西主要海关口岸英文/葡语名 → 中文映射 */
    const CUSTOMS_NAME_MAP: Record<string, string> = {
      'PORTO DE SANTOS': '桑托斯港',
      ITAJAI: '伊塔雅伊港',
      'PORTO DE PARANAGUA': '巴拉那瓜港',
      'PORTO DE RIO GRANDE': '里奥格兰德港',
      'PORTO DE SALVADOR': '萨尔瓦多港',
      'PORTO DE VITORIA': '维多利亚港',
      'PORTO DE SAO FRANCISCO DO SUL': '南圣弗朗西斯科港',
      'PORTO DE RIO DE JANEIRO': '里约热内卢港',
      'PORTO DE MANAUS': '马瑙斯港',
      'PORTO DE PECEM': '佩森港',
      'PORTO DE SUAPE': '苏阿佩港',
      'PORTO DE ITAPOA': '伊塔波阿港',
      'PORTO DE IMBITUBA': '因比图巴港',
      'PORTO DE FORTALEZA': '福塔莱萨港',
      'PORTO DE BELEM': '贝伦港',
      'AEROPORTO INTERNACIONAL DE VIRACOPOS': '维拉科波斯国际机场',
      'AEROPORTO INTERNACIONAL DE GUARULHOS': '瓜鲁柳斯国际机场',
      'PORTO DE SANTAREM': '圣塔伦港',
      'PORTO DE VILA DO CONDE': '维拉杜孔德港',
      'PORTO DE ARATU': '阿拉图港',
      'SAO SEBASTIAO': '圣塞巴斯蒂昂港',
      'ALF - FOZ DO IGUAÇU': '伊瓜苏海关',
      'ALF - DIONÍSIO CERQUEIRA': '迪奥尼西奥塞凯拉海关',
      'IRF - SÃO BORJA': '圣博尔哈海关',
      'ALF - BELÉM': '贝伦海关'
    }
    const customsByOffice = new Map<string, PricePoint[]>()
    for (const row of customsRows) {
      const rawName = row.customs_office || 'Unknown'
      let name: string
      if (rawName === 'Other') {
        name = '其他'
      } else {
        const cleaned = rawName.replace(/^\d+\s*-\s*/, '')
        name = CUSTOMS_NAME_MAP[cleaned] || cleaned
      }
      if (!customsByOffice.has(name)) customsByOffice.set(name, [])
      customsByOffice.get(name)!.push({ date: row.period, value: row.total_usd })
    }
    const secexCustomsTop: PriceSeries[] = []
    for (const [name, data] of customsByOffice) {
      if (data.length > 0) {
        secexCustomsTop.push({
          name,
          data: sortByDate(data),
          unit: 'USD',
          frequency: '月度',
          source: 'SECEX'
        })
      }
    }

    // ── 运费 & 保险费趋势 → PriceSeries[] ──
    const secexFreightTrend: PriceSeries[] = []
    const freightData: PricePoint[] = []
    const insuranceData: PricePoint[] = []
    for (const row of freightRows) {
      freightData.push({ date: row.period, value: row.total_freight_usd })
      insuranceData.push({ date: row.period, value: row.total_insurance_usd })
    }
    if (freightData.length > 0) {
      secexFreightTrend.push({
        name: '运费(Freight)',
        data: sortByDate(freightData),
        unit: 'USD',
        frequency: '月度',
        source: 'SECEX'
      })
    }
    if (insuranceData.length > 0) {
      secexFreightTrend.push({
        name: '保险费(Insurance)',
        data: sortByDate(insuranceData),
        unit: 'USD',
        frequency: '月度',
        source: 'SECEX'
      })
    }

    return { secexTransportByFlow, secexCustomsTop, secexFreightTrend }
  } catch {
    return empty
  }
}

/**
 * 加载巴西 Dashboard 所需的全部数据
 *
 * 数据来源：
 *   - 本国 DB（cattle_brazil）：cepea_precos / b3_bgi_futures / ipea_* / ibge_slaughter_*
 *   - 跨国 DB（cattle_fao / cattle_comtrade）
 */
