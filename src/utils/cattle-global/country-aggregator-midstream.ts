/**
 * CP2/CP3 中游段 + 大表采样 + R-05 屠宰细分 子模块
 * ===================================================
 *
 * 抽离动机：避免 country-aggregator.ts 继续膨胀（基线 1453 + 增量 207 → 1660 行）。
 * 集中存放：
 *   - CP2: 4 个大表采样配置（LARGE_TABLE_SAMPLE）
 *   - CP2: R-05 美国 6 表清单（USA_SLAUGHTER_R05_TABLES）
 *   - CP2: 跨库待验清单（MLA_PENDING_CROSS_SOURCE）
 *   - CP3: 中游段抽取器（extractSlaughterDetail / extractWeekly / extractMidstreamInventory / extractCountryPrices）
 *
 * 调用方：country-aggregator.ts 通过 re-export 暴露同路径 import。
 */
import type { CountryId, ProductionItem, SlaughterDetail, PricePoint } from '@/types/cattle-global'
import {
  sampleUsaNassCattleData,
  sampleEuropeMeatProd,
  sampleAustraliaMlaSaleyard,
  sampleUruguayWeeklyDressing
} from '@/api/market/cattle-global'

// 子文件内部 helper（精简版，复制自 country-aggregator.ts 避免循环依赖）
const num = (v: any): number => {
  if (v == null) return 0
  const n = Number(v)
  return isNaN(n) ? 0 : n
}
const tbl = (tables: Record<string, any[]>, name: string): any[] => tables[name] ?? []
const normDate = (d: string): string => {
  if (!d) return ''
  const s = String(d).slice(0, 10)
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s
  if (/^\d{4}-\d{2}$/.test(s)) return `${s}-01`
  if (/^\d{4}$/.test(s)) return `${s}-01-01`
  return s
}

// ═══ CP2: 大表采样配置 ═══
interface LargeTableSampleConfig {
  countryId: CountryId
  table: string
  defaultTopN: number
  fetch: (params: {
    topN?: number
  }) => Promise<{ data: Array<Record<string, any>>; total: number; sampleNote: string }>
}

export const LARGE_TABLE_SAMPLE: Record<string, LargeTableSampleConfig> = {
  nass_cattle_data: {
    countryId: 'usa',
    table: 'nass_cattle_data',
    // 双采样：INVENTORY（161 行，覆盖 extractInventory + extractInventoryByCategory）
    // + SLAUGHTERED（覆盖 extractSlaughterProduction 屠宰头数）
    defaultTopN: 500,
    fetch: async (p) => {
      const [invRes, slRes] = await Promise.all([
        sampleUsaNassCattleData({
          topN: p.topN,
          category: 'INVENTORY',
          agg_level: 'NATIONAL',
          commodity: 'CATTLE'
        }),
        sampleUsaNassCattleData({
          topN: 2000,
          category: 'SLAUGHTERED',
          agg_level: 'NATIONAL',
          commodity: 'CATTLE'
        })
      ])
      return {
        data: [...(invRes.data || []), ...(slRes.data || [])],
        total: (invRes.total || 0) + (slRes.total || 0),
        sampleNote: 'INVENTORY + SLAUGHTERED 双采样'
      }
    }
  },
  euro_meat_prod: {
    countryId: 'europe',
    table: 'euro_meat_prod',
    defaultTopN: 500,
    fetch: (p) => sampleEuropeMeatProd({ topN: p.topN })
  },
  mla_report6_indicators_by_saleyard: {
    countryId: 'australia',
    table: 'mla_report6_indicators_by_saleyard',
    defaultTopN: 100,
    fetch: (p) => sampleAustraliaMlaSaleyard({ topN: p.topN })
  },
  inac_weekly_dressing_dcp3_bdd: {
    countryId: 'uruguay',
    table: 'inac_weekly_dressing_dcp3_bdd',
    // 13 年全量（3 万行，月聚合后约 156 月点）
    defaultTopN: 32000,
    fetch: (p) => sampleUruguayWeeklyDressing({ topN: p.topN })
  }
}

// R-05 美国 6 表（行数 < 500 走常规分页）
export const USA_SLAUGHTER_R05_TABLES: readonly string[] = [
  'usda_slaughter_pct_change',
  'usda_slaughter_calves_commercial',
  'usda_slaughter_hogs_fi',
  'usda_slaughter_sheep_fi',
  'usda_slaughter_red_meat_comm',
  'usda_livestock_slaughter'
]

// 跨库待验（mla_report2/4/8/9 跨 DB 验证中）
export const MLA_PENDING_CROSS_SOURCE: readonly string[] = [
  'mla_report2',
  'mla_report4',
  'mla_report8',
  'mla_report9'
]

// ═══ CP3: 中游段抽取器 ═══

function rowToProductionItem(row: Record<string, any>, fallbackIdx: number): ProductionItem {
  const date = normDate(
    String(row.date ?? row.period ?? row.year_id ?? row.year ?? row.refdate ?? row.REF_DATE ?? '')
  )
  const numericKeys = Object.keys(row).filter((k) => {
    if (['date', 'period', 'year_id', 'year', 'refdate', 'REF_DATE'].includes(k)) return false
    return typeof row[k] === 'number' || (row[k] != null && !isNaN(Number(row[k])))
  })
  return {
    date: date || `idx-${fallbackIdx}`,
    slaughter: num(row[numericKeys[0]]) || num(row.slaughter) || num(row.value) || 0,
    production: num(row[numericKeys[1]]) || num(row.production) || 0,
    inventory: num(row[numericKeys[2]]) || num(row.inventory) || 0
  }
}

function tableToProductionItems(
  tables: Record<string, any[]>,
  tableName: string
): ProductionItem[] {
  return tbl(tables, tableName).map((r, i) => rowToProductionItem(r, i))
}

/** R-05 6 表 → data.midstream.slaughter subkey（CA/NZ = null） */
export function extractSlaughterDetail(
  countryId: CountryId,
  tables: Record<string, any[]>
): SlaughterDetail | null {
  if (countryId === 'canada' || countryId === 'new_zealand') return null
  return {
    pctChange: tableToProductionItems(tables, 'usda_slaughter_pct_change'),
    calvesCommercial: tableToProductionItems(tables, 'usda_slaughter_calves_commercial'),
    hogsFi: tableToProductionItems(tables, 'usda_slaughter_hogs_fi'),
    sheepFi: tableToProductionItems(tables, 'usda_slaughter_sheep_fi'),
    redMeatComm: tableToProductionItems(tables, 'usda_slaughter_red_meat_comm'),
    livestockSummary: tableToProductionItems(tables, 'usda_livestock_slaughter')
  }
}

/** 周度产量（US 0 行时 [] → insufficient-data） */
export function extractWeekly(
  countryId: CountryId,
  tables: Record<string, any[]>
): ProductionItem[] {
  if (countryId !== 'usa') return []
  return tableToProductionItems(tables, 'usda_weekly_meat_production')
}

/**
 * 中游段存栏（与 overview.inventory 复用同源）。
 *   - 欧盟: null（euro_cattle_herds 已移除）
 *   - 其他国家: 调用主文件 extractInventory
 */
export function extractMidstreamInventory(
  countryId: CountryId,
  tables: Record<string, any[]>,
  extractInventory: (c: CountryId, t: Record<string, any[]>) => ProductionItem[]
): ProductionItem[] | null {
  if (countryId === 'europe') return null
  return extractInventory(countryId, tables)
}

/** 价格序列抽取（EU/NZ 缺表时 null） */
export function extractCountryPrices(
  countryId: CountryId,
  tables: Record<string, any[]>,
  primaryTable: string,
  dateField = 'date',
  valueField = 'value'
): PricePoint[] | null {
  if (countryId === 'europe' || countryId === 'new_zealand') return null
  const t = tbl(tables, primaryTable)
  return t.map((r) => ({
    date: normDate(String(r[dateField] ?? r.year ?? '')),
    value: num(r[valueField])
  }))
}
