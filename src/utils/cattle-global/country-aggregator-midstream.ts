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
const num = (v: unknown): number => {
  if (v == null) return 0
  const n = Number(v)
  return isNaN(n) ? 0 : n
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
const tbl = (tables: Record<string, unknown[]>, name: string): any[] => tables[name] ?? []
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
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  }) => Promise<{ data: Array<Record<string, any>>; total: number; sampleNote: string }>
}

export const LARGE_TABLE_SAMPLE: Record<string, LargeTableSampleConfig> = {
  nass_cattle_data: {
    countryId: 'usa',
    table: 'nass_cattle_data',
    // 双采样：INVENTORY（161 行，覆盖 extractInventory + extractInventoryByCategory）
    // + SLAUGHTERED（覆盖 extractSlaughterProduction 屠宰头数）
    defaultTopN: 5000,
    fetch: async (p) => {
      const [invRes, slRes] = await Promise.all([
        sampleUsaNassCattleData({
          topN: p.topN,
          category: 'INVENTORY',
          agg_level: 'NATIONAL',
          commodity: 'CATTLE'
        }),
        sampleUsaNassCattleData({
          topN: 5000,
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
    defaultTopN: 2000,
    fetch: (p) => sampleEuropeMeatProd({ topN: p.topN })
  },
  mla_report6_indicators_by_saleyard: {
    countryId: 'australia',
    table: 'mla_report6_indicators_by_saleyard',
    defaultTopN: 500,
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

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
  tables: Record<string, unknown[]>,
  tableName: string
): ProductionItem[] {
  return tbl(tables, tableName).map((r, i) => rowToProductionItem(r, i))
}

/** R-05 6 表 → data.midstream.slaughter subkey（CA/NZ = null） */
export function extractSlaughterDetail(
  countryId: CountryId,
  tables: Record<string, unknown[]>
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

/** 月份缩写 → 数字映射 */
const MONTH_ABBR: Record<string, string> = {
  Jan: '01',
  Feb: '02',
  Mar: '03',
  Apr: '04',
  May: '05',
  Jun: '06',
  Jul: '07',
  Aug: '08',
  Sep: '09',
  Oct: '10',
  Nov: '11',
  Dec: '12'
}

/** 解析 "27-Jun-26" → "2026-06-27" */
function parseWeeklyDate(dateStr: string): string {
  const m = dateStr.match(/^(\d{1,2})-([A-Za-z]{3})-(\d{2})$/)
  if (!m) return dateStr
  const day = m[1].padStart(2, '0')
  const month = MONTH_ABBR[m[2]] || '01'
  const year = '20' + m[3]
  return `${year}-${month}-${day}`
}

/**
 * 周度产量 — 专用于 usda_weekly_meat_production 表。
 *
 * 后端 _fetch_sj_ls712 使用 INSERT OR REPLACE 按 week_ending 累积历史数据，
 * 每期报告包含 3 周数据（当周、上周、去年同期）。
 * 优先使用结构化列（week_ending, beef_million_lbs, cattle_slaughter_head），
 * 若结构化列缺失则降级解析 raw_report 文本。
 * ProductionItem 映射：
 *   - date: 周末日期（YYYY-MM-DD）
 *   - slaughter: 牛屠宰头数（头）
 *   - production: 牛肉产量（百万磅）
 *   - inventory: 0（周度报告无存栏数据）
 */
export function extractWeekly(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): ProductionItem[] {
  if (countryId !== 'usa') return []
  const rows = tbl(tables, 'usda_weekly_meat_production')
  if (rows.length === 0) return []

  const items: ProductionItem[] = []
  // 用 date 去重（同一日期取最后一条）
  const seen = new Map<string, ProductionItem>()

  for (const row of rows) {
    // 优先使用结构化列
    const weekEnding = String(row.week_ending || '').trim()
    const beefLbs = parseFloat(row.beef_million_lbs) || 0
    const cattleHead = parseInt(row.cattle_slaughter_head, 10) || 0

    if (weekEnding && (beefLbs > 0 || cattleHead > 0)) {
      const dateStr = parseWeeklyDate(weekEnding)
      seen.set(dateStr, {
        date: dateStr,
        slaughter: cattleHead,
        production: beefLbs,
        inventory: 0
      })
      continue // 结构化列可用，跳过 raw_report 解析
    }

    // 降级：解析 raw_report 文本
    const rawReport = String(row.raw_report || '')
    if (!rawReport) continue

    // 解析肉品产量行: "27-Jun-26  477.6  1.2  516.3  2.0  997.1"
    // 5 个浮点数：Beef, Calf/Veal, Pork, Lamb/Mutton, Totals
    const prodRegex =
      /(\d{1,2}-[A-Za-z]{3}-\d{2})\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)/g

    // 解析屠宰头数行: "27-Jun-26  537,000  5,000  2,371,000  35,000"
    // 4 个逗号分隔整数：Cattle, Calves, Hogs, Sheep
    const slaughterRegex =
      /(\d{1,2}-[A-Za-z]{3}-\d{2})\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)/g

    const prodMap = new Map<string, { beef: number; total: number }>()
    const slaughterMap = new Map<string, number>()

    let m: RegExpExecArray | null
    while ((m = prodRegex.exec(rawReport)) !== null) {
      const dateStr = parseWeeklyDate(m[1])
      prodMap.set(dateStr, {
        beef: parseFloat(m[2]),
        total: parseFloat(m[6])
      })
    }

    while ((m = slaughterRegex.exec(rawReport)) !== null) {
      const dateStr = parseWeeklyDate(m[1])
      slaughterMap.set(dateStr, parseInt(m[2].replace(/,/g, ''), 10))
    }

    // 合并产量和屠宰数据
    for (const [date, prod] of prodMap) {
      seen.set(date, {
        date,
        slaughter: slaughterMap.get(date) || 0,
        production: prod.beef,
        inventory: 0
      })
    }
    // 补充仅有屠宰头数但无产量数据的日期
    for (const [date, cattle] of slaughterMap) {
      if (!seen.has(date)) {
        seen.set(date, { date, slaughter: cattle, production: 0, inventory: 0 })
      }
    }
  }

  for (const item of seen.values()) items.push(item)
  return items.sort((a, b) => a.date.localeCompare(b.date))
}

/**
 * 中游段存栏（与 overview.inventory 复用同源）。
 *   - 欧盟: null（euro_cattle_herds v1 已从数据库删除，v2 由 extractors-core 直接消费）
 *   - 其他国家: 调用主文件 extractInventory
 */
export function extractMidstreamInventory(
  countryId: CountryId,
  tables: Record<string, unknown[]>,
  extractInventory: (c: CountryId, t: Record<string, unknown[]>) => ProductionItem[]
): ProductionItem[] | null {
  if (countryId === 'europe') return null
  return extractInventory(countryId, tables)
}

/** 价格序列抽取（EU/NZ 缺表时 null） */
export function extractCountryPrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>,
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
