/**
 * 全球供需 balance 数据聚合器 (GlobalDashboard 用)
 * =============================================
 * 拉取 USDA PS&D(骨架版) + 中国 4 段公式表,合并为 GlobalAggregatedData。
 *
 * 拆为 3 步并行请求,任一失败不阻塞其他:
 *   1. balance (USDA PS&D 骨架)
 *   2. chinaTable (中国 4 段公式表)
 *   3. chinaKpi (中国最新年度 KPI)
 *
 * 失败策略:balance 失败 → 用空结构 + warning;china 失败 → 抛错(中国是核心板块)
 */
import type { GlobalAggregatedData } from '@/types/cattle-global'
import { getGlobalBalance, getChinaTableData, getChinaKpi } from '@/api/market/global-balance'

/** 拉取并聚合全球 dashboard 所需数据 */
export async function aggregateGlobalData(
  _dateStart: string | null = null,
  _dateEnd: string | null = null
): Promise<GlobalAggregatedData> {
  const warnings: string[] = []

  // ── 1. USDA PS&D 平衡表(骨架,允许失败 → 用空结构) ──
  let balance
  try {
    balance = await getGlobalBalance()
  } catch (e: any) {
    warnings.push(`USDA PS&D 平衡表加载失败: ${e?.message ?? e}`)
    balance = {
      years: [],
      countries: [],
      metrics: [],
      data: {},
      source: 'USDA PS&D',
      note: '骨架版本,数据未加载'
    }
  }

  // ── 2 + 3. 中国(并行,任一失败抛错) ──
  const [chinaTable, chinaKpi] = await Promise.all([getChinaTableData(), getChinaKpi()])

  return {
    balance,
    chinaTable,
    chinaKpi,
    warnings
  }
}
