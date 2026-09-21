/**
 * 全球供需 balance 数据聚合器 (GlobalDashboard 用,2026-07-11 升级)
 * =====================================================
 * 拉取 11 国 × 牛肉供需平衡表 + 中国 4 段公式表,合并为 GlobalAggregatedData。
 *
 * 3 步并行(任一国家失败不阻塞其他):
 *   1. balanceSheet × 11  (单国 raw PS&D, /balance-sheet/{code}, Promise.all)
 *   2. chinaTable          (中国 4 段公式表)
 *   3. chinaKpi            (中国最新年度 KPI)
 *
 * 派生指标(自给率/进口依存/出口占比/库存消费比) + YoY + 恒等式校验由前端实时计算
 * (utils/cattle-global/balance-sheet-calculator.ts)
 *
 * 失败策略:
 *   - 单国失败 → fallback 空结构 + warning(不阻塞其他)
 *   - 中国失败 → chinaTable/chinaKpi 降级为 null + warning(不阻塞 Dashboard)
 *
 * 安全加固(2026-07):
 *   - 中国板块改用 Promise.allSettled,单个 API 失败不导致整体崩溃
 *   - Comtrade / FAS / FAO 扩展数据使用独立 try-catch,失败仅置降级标记
 */
import type {
  GlobalAggregatedData,
  CountryBalanceSheet,
  GlobalExtendedData,
  ComtradeFlowPoint,
  FaoSupplyDemandPoint
} from '@/types/cattle-global'
import { getCountryBalanceSheet, getChinaTableData, getChinaKpi } from '@/api/market/global-balance'
import { getTableData, getFaoSupplyDemand } from '@/api/market/cattle-global'
import { TARGET_COUNTRIES_PSD } from './global-target-countries'

/**
 * 牛肉贸易流向桑基图白名单（4 位 HS 纯牛肉口径）。
 * 仅保留真牛肉胴体相关编码，剔除乳制品(0401/0402/0405/0406)、生牛皮(4101)
 * 与活牛(0102)，同时排除 6 位子类码(如 020230)以避免父类总计与子类 double-count。
 * 2026-09-15 用户要求剔除活牛(0102)。
 * 2026-09-18 用户要求剔除 0206：实测 UN Comtrade 的 4 位 0206 是「全物种种食用杂碎」
 *   标题码（牛+猪+羊+山羊+马），并非牛杂碎，混入会污染"牛肉"口径
 *   （如 EU27 的 0206 中"牛"占比仅约 10.6%）。故最终仅保留 0201 鲜冷牛肉 / 0202 冻牛肉。
 */
const BEEF_FLOW_HS_4D = ['0201', '0202']

/**
 * 聚合全球供需平衡表 + 中国 4 段公式表 + 气候/贸易扩展数据。
 *
 * 所有子 API 调用均独立降级:单个失败不影响其他板块,
 * 失败信息收集到 warnings 数组供前端展示。
 *
 * @param dateStart 可选日期范围起始(YYYY-MM-DD)
 * @param dateEnd 可选日期范围结束(YYYY-MM-DD)
 * @returns 聚合后的全局数据,含 countries/chinaTable/chinaKpi/warnings/extended
 */
export async function aggregateGlobalData(
  _dateStart: string | null = null,
  _dateEnd: string | null = null
): Promise<GlobalAggregatedData> {
  const warnings: string[] = []

  // ── 1. 11 国牛肉供需平衡表(并行,任一失败不影响其他,raw only,前端实时算派生) ──
  const countryResults = await Promise.all(
    Object.entries(TARGET_COUNTRIES_PSD).map(async ([iso, name]) => {
      try {
        const data = (await getCountryBalanceSheet(iso)) as CountryBalanceSheet
        return [iso, data] as const
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : String(e)
        warnings.push(`${name} (${iso}) 供需平衡表加载失败: ${msg}`)
        return [
          iso,
          {
            country: { code: iso, name, isEU: iso === 'EU' },
            years: [],
            beef: [],
            commodity: { code: '0111000', name_zh: '牛肉及小牛肉' },
            source: 'USDA FAS PS&D',
            dbPath: '',
            note: `加载失败: ${msg}`,
            // P1-3: 标记降级数据，前端可根据此标记显示警告
            _degraded: true
          } as CountryBalanceSheet & { _degraded?: boolean }
        ] as const
      }
    })
  )
  const countries: Record<string, CountryBalanceSheet> = Object.fromEntries(countryResults)

  // ── 2 + 3. 中国板块数据(并行,任一失败降级为 null,不阻塞 Dashboard) ──
  // 使用 Promise.allSettled 确保单个 API 失败不影响另一个
  let chinaTable: GlobalAggregatedData['chinaTable'] = null
  let chinaKpi: GlobalAggregatedData['chinaKpi'] = null

  const [chinaTableResult, chinaKpiResult] = await Promise.allSettled([
    getChinaTableData(),
    getChinaKpi()
  ])

  if (chinaTableResult.status === 'fulfilled') {
    chinaTable = chinaTableResult.value
  } else {
    const msg =
      chinaTableResult.reason instanceof Error
        ? chinaTableResult.reason.message
        : String(chinaTableResult.reason)
    warnings.push(`中国供需平衡表数据加载失败: ${msg}`)
  }

  if (chinaKpiResult.status === 'fulfilled') {
    chinaKpi = chinaKpiResult.value
  } else {
    const msg =
      chinaKpiResult.reason instanceof Error
        ? chinaKpiResult.reason.message
        : String(chinaKpiResult.reason)
    warnings.push(`中国关键指标数据加载失败: ${msg}`)
  }

  // ── 4. 扩展数据降级标记容器（Comtrade / FAS / FAO 失败时置位）──
  //     （原 Phase 1 全球气候指数 PDSI/SPEI/NDVI 拉取已删除：该数据与牧区/美国
  //       PDSI section 完全重复，PDSI 热力图切换已并入 PasturePdsiSection / UsaPdsiSection）
  const degradedFlags: Record<string, boolean> = {}

  // ── 5. Comtrade 贸易流向数据 ──
  let comtradeFlows: ComtradeFlowPoint[] | null = null
  try {
    // BUGFIX: 桑基图需要 reporter→partner 流向数据
    // comtrade_trade 只有 reporter 信息（无 partner），改用 comtrade_trade_by_partner 表
    const comtradeRes = await getTableData('comtrade', 'comtrade_trade_by_partner', 1, 50000)

    // P2-3: 防御性检查 — getTableData 返回的 columns/rows 可能为 undefined
    if (!comtradeRes?.columns?.length || !comtradeRes?.rows?.length) {
      warnings.push('Comtrade 数据为空或格式异常，跳过贸易流向展示')
      comtradeFlows = null
    } else {
      // getTableData 返回 QueryResult，rows 是 any[][]（二维数组），需结合 columns 重建对象
      const comtradeCols = comtradeRes.columns.map((c) => c?.name ?? '')

      // ── Comtrade by_partner: 正确映射 reporter + partner ──
      comtradeFlows = comtradeRes.rows
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .map((row: any[]) => {
          // P2-3: 防御性 — row 可能为 null/undefined 或长度不匹配
          if (!Array.isArray(row) || row.length === 0) return null
          try {
            const obj = Object.fromEntries(comtradeCols.map((col, i) => [col, row?.[i] ?? null]))
            const rawFlow = obj?.flow
            let flow: 'import' | 'export'
            // rawFlow 可能是数字(1/2)、完整单词("import"/"export")、或 Comtrade 单字母码("M"/"X")
            if (
              rawFlow === 1 ||
              rawFlow === '1' ||
              rawFlow === 'import' ||
              rawFlow === 'Import' ||
              rawFlow === 'M'
            ) {
              flow = 'import'
            } else if (
              rawFlow === 2 ||
              rawFlow === '2' ||
              rawFlow === 'export' ||
              rawFlow === 'Export' ||
              rawFlow === 'X'
            ) {
              flow = 'export'
            } else {
              flow = 'import' // fallback
            }
            return {
              reporter: obj?.reporter_name ?? '',
              partner: obj?.partner_name_cn ?? obj?.partner_name_en ?? '',
              commodity: String(obj?.hs_code ?? ''),
              flow,
              value_usd: Number(obj?.value_usd ?? 0),
              netweight_kg: Number(obj?.qty_kg ?? 0),
              year: Number(obj?.year ?? 0),
              month: 0 // 该表无 month 列
            } as ComtradeFlowPoint
          } catch {
            // P2-3: 单行映射失败不影响其他行
            return null
          }
        })
        .filter((item): item is ComtradeFlowPoint => item !== null)
        // 仅保留出口视角（flow='export' / Comtrade 'X'）：进口(M)记录若一并进入桑基图，
        // 会与出口(X)形成"双向边"被错误去重/反转方向（如"中国从乌拉圭进口"被画成"中国→乌拉圭"）。
        // 单一出口视角下每条边方向唯一、正确（reporter 出口到 partner = partner 的进口）。
        .filter((item) => item.flow === 'export')
        // 仅保留牛肉口径 4 位 HS（剔除 6 位子类码、乳制品 040x、生牛皮 4101）
        .filter((item) => BEEF_FLOW_HS_4D.includes(String(item.commodity ?? '')))

      if (comtradeFlows.length === 0) comtradeFlows = null
    }
  } catch (e: unknown) {
    warnings.push(`Comtrade 数据加载失败: ${e instanceof Error ? e.message : String(e)}`)
    // P1-3: 标记 Comtrade 降级
    degradedFlags.comtrade = true
  }

  // ── 5.5 FAS GATS 牛肉贸易流向数据（全量，桑基图展示）──
  let fasFlows: ComtradeFlowPoint[] | null = null
  try {
    const fasRes = await getTableData('fas_gats', 'fas_gats_beef_trade', 1, 50000)
    if (!fasRes?.columns?.length || !fasRes?.rows?.length) {
      warnings.push('FAS GATS 数据为空或格式异常，跳过 FAS 贸易流向展示')
      fasFlows = null
    } else {
      const fasCols = fasRes.columns.map((c) => c?.name ?? '')
      fasFlows = fasRes.rows
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .map((row: any[]) => {
          if (!Array.isArray(row) || row.length === 0) return null
          try {
            const obj = Object.fromEntries(fasCols.map((col, i) => [col, row?.[i] ?? null]))
            return {
              reporter: obj?.reporter_name ?? String(obj?.reporter_code ?? ''),
              partner:
                obj?.partner_name_cn ?? obj?.partner_name_en ?? String(obj?.partner_code ?? ''),
              commodity: String(obj?.hs_code ?? ''),
              flow: obj?.flow === 'import' ? 'import' : 'export',
              value_usd: Number(obj?.value_usd ?? 0),
              netweight_kg: Number(obj?.quantity_kg ?? 0),
              year: Number(String(obj?.date ?? '').slice(0, 4) || 0),
              month: 0
            } as ComtradeFlowPoint
          } catch {
            return null
          }
        })
        .filter((item): item is ComtradeFlowPoint => item !== null)

      if (fasFlows.length === 0) fasFlows = null
    }
  } catch (e: unknown) {
    warnings.push(`FAS GATS 数据加载失败: ${e instanceof Error ? e.message : String(e)}`)
    degradedFlags.fas = true
  }

  // ── 6. FAO 供需平衡数据 ──
  let faoSupplyDemand: FaoSupplyDemandPoint[] | null = null
  try {
    const faoData = await getFaoSupplyDemand()
    // 后端 fao_router.py 将 Producer Price (USD/tonne) 填充进 production_tonnes（代理字段）。
    // 此处归一化为 price_usd_per_tonne，供前端 FaoSection 只画真实价格序列（不画代理产量）。
    faoSupplyDemand =
      faoData.length > 0
        ? faoData.map((d) => ({ ...d, price_usd_per_tonne: d.production_tonnes }))
        : null
  } catch (e: unknown) {
    warnings.push(`FAO 供需平衡数据加载失败: ${e instanceof Error ? e.message : String(e)}`)
    // P1-3: 标记 FAO 降级
    degradedFlags.fao = true
  }

  // 组装 extended：仅保留贸易流向 + FAO 供需 + 降级标记（不再包含气候指数）
  const finalExtended: GlobalExtendedData = {
    comtradeFlows,
    fasFlows,
    faoSupplyDemand
  }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  if (degradedFlags.comtrade) (finalExtended as any)._degradedComtrade = true
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  if (degradedFlags.fas) (finalExtended as any)._degradedFas = true
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  if (degradedFlags.fao) (finalExtended as any)._degradedFAO = true

  // P1-3: 计算降级统计
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const degradedCountries = Object.values(countries).filter((c: any) => c._degraded === true).length
  const degradedSections: string[] = []
  if (degradedCountries > 0) degradedSections.push(`${degradedCountries} 国平衡表`)
  if (degradedFlags.comtrade) degradedSections.push('Comtrade')
  if (degradedFlags.fas) degradedSections.push('FAS GATS')
  if (degradedFlags.fao) degradedSections.push('FAO')
  if (!chinaTable) degradedSections.push('中国平衡表')
  if (!chinaKpi) degradedSections.push('中国KPI')

  return {
    countries,
    chinaTable,
    chinaKpi,
    warnings,
    extended: finalExtended,
    // P1-3: 数据健康摘要
    _health: {
      totalWarnings: warnings.length,
      degradedSections,
      degradedCountryCount: degradedCountries,
      isPartiallyDegraded: degradedSections.length > 0
    }
  }
}
