/**
 * 全球供需 balance 数据聚合器 (GlobalDashboard 用)
 * =============================================
 * 拉取 USDA PS&D (7 国 5 指标) + 中国 4 段公式表,合并为 GlobalAggregatedData。
 *
 * 拆为 4 步并行请求,任一失败不阻塞其他:
 *   1. balance    (USDA PS&D 7 国矩阵, /global/balance)
 *   2. country×7  (单国 4 段 deep dive, /global/balance/country/{code}, Promise.all)
 *   3. chinaTable (中国 4 段公式表)
 *   4. chinaKpi   (中国最新年度 KPI)
 *
 * 失败策略:
 *   - balance 失败 → 用空结构 + warning
 *   - country 失败 → 单国 fallback 空结构 + warning
 *   - china 失败   → 抛错(中国是核心板块)
 */
import type { GlobalAggregatedData, CountryBalanceData } from '@/types/cattle-global'
import {
  getGlobalBalance,
  getChinaTableData,
  getChinaKpi,
  getCountryBalance
} from '@/api/market/global-balance'
import { TARGET_COUNTRIES_PSD as _TARGET_COUNTRIES } from './global-target-countries'

export async function aggregateGlobalData(
  _dateStart: string | null = null,
  _dateEnd: string | null = null
): Promise<GlobalAggregatedData> {
  const warnings: string[] = []

  // ── 1. USDA PS&D 平衡表(7 国矩阵,允许失败 → 用空结构) ──
  let balance
  try {
    balance = await getGlobalBalance()
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e)
    warnings.push(`USDA PS&D 平衡表加载失败: ${msg}`)
    balance = {
      years: [],
      countries: [],
      metrics: [],
      data: {},
      source: 'USDA FAS PS&D',
      note: '骨架版本,数据未加载',
      configured: false
    }
  }

  // ── 2. 7 国单国 4 段 deep dive(并行,任一失败不影响其他) ──
  const countryResults = await Promise.all(
    Object.entries(_TARGET_COUNTRIES).map(async ([iso, name]) => {
      try {
        const data = (await getCountryBalance(iso)) as CountryBalanceData
        return [iso, data] as const
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : String(e)
        warnings.push(`${name} (${iso}) PS&D deep dive 加载失败: ${msg}`)
        return [
          iso,
          {
            country: { code: iso, name, tabName: iso.toLowerCase() },
            years: [],
            metrics: [],
            data: {
              production: {},
              imports: {},
              exports: {},
              domesticConsumption: {},
              endingStocks: {}
            },
            source: 'USDA FAS PS&D',
            note: `加载失败: ${msg}`,
            configured: true
          } as CountryBalanceData
        ] as const
      }
    })
  )
  const countries: Record<string, CountryBalanceData> = Object.fromEntries(countryResults)

  // ── 3 + 4. 中国(并行,任一失败抛错) ──
  const [chinaTable, chinaKpi] = await Promise.all([getChinaTableData(), getChinaKpi()])

  return {
    balance,
    countries,
    chinaTable,
    chinaKpi,
    warnings
  }
}
