/**
 * 全球供需 balance 数据聚合器 (GlobalDashboard 用,2026-07-11 升级)
 * =====================================================
 * 拉取 10 国 × 牛肉供需平衡表 + 中国 4 段公式表,合并为 GlobalAggregatedData。
 *
 * 4 步并行(任一国家失败不阻塞其他):
 *   1. balanceSheet × 10  (单国 raw PS&D, /balance-sheet/{code}, Promise.all)
 *   2. balance             (10 国 5 指标矩阵, /global/balance, 旧版保留)
 *   3. chinaTable          (中国 4 段公式表)
 *   4. chinaKpi            (中国最新年度 KPI)
 *
 * 派生指标(自给率/进口依存/出口占比/库存消费比) + YoY + 恒等式校验由前端实时计算
 * (utils/cattle-global/balance-sheet-calculator.ts)
 *
 * 失败策略:
 *   - 单国失败 → fallback 空结构 + warning(不阻塞其他)
 *   - 中国失败 → 抛错(中国是核心板块)
 */
import type { GlobalAggregatedData, CountryBalanceSheet } from '@/types/cattle-global'
import {
  getCountryBalanceSheet,
  getGlobalBalance,
  getChinaTableData,
  getChinaKpi
} from '@/api/market/global-balance'
import { TARGET_COUNTRIES_PSD } from './global-target-countries'

export async function aggregateGlobalData(
  _dateStart: string | null = null,
  _dateEnd: string | null = null
): Promise<GlobalAggregatedData> {
  const warnings: string[] = []

  // ── 1. 10 国牛肉供需平衡表(并行,任一失败不影响其他,raw only,前端实时算派生) ──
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
            note: `加载失败: ${msg}`
          } as CountryBalanceSheet
        ] as const
      }
    })
  )
  const countries: Record<string, CountryBalanceSheet> = Object.fromEntries(countryResults)

  // ── 2. 10 国 5 指标矩阵(旧版,允许失败 → 用空结构) ──
  let balance
  try {
    balance = await getGlobalBalance()
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : String(e)
    warnings.push(`USDA PS&D 10 国矩阵加载失败: ${msg}`)
    balance = {
      years: [],
      countries: [],
      metrics: [],
      data: {},
      source: 'USDA FAS PS&D',
      note: '矩阵版本,数据未加载',
      configured: false
    }
  }

  // ── 3 + 4. 中国(并行,任一失败抛错) ──
  const [chinaTable, chinaKpi] = await Promise.all([getChinaTableData(), getChinaKpi()])

  return {
    countries,
    balance,
    chinaTable,
    chinaKpi,
    warnings
  }
}
