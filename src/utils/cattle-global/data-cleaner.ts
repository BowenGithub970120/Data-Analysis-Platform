/**
 * 数据清洗器 — 处理已知数据质量问题
 * =========================================
 * 所有函数为纯函数，不修改输入。
 *
 * 处理的5处已知问题：
 *   1. USDA 屠宰表：列名被标题行污染
 *   2. 新西兰周度屠宰：TEXT → number
 *   3. FAO 价格：TEXT value → number
 *   4. 欧盟牛群存栏：geo/animals 为空时过滤
 *   5. 阿根廷屠宰：所有数值列为 TEXT，需 cast
 */

// ── 1. USDA 屠宰表：跳过列名被标题行污染的行 ──
// usda_livestock_slaughter 表的列名包含了CSV标题行内容
// 这些行的 row_hash 对应的是标题行，需要过滤掉
export function cleanUsdaSlaughter(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    // 如果行数据中 key 为 "1" 或 "t" 且值为非数字字符串，跳过
    const val = row['1'] || row['t']
    if (val !== undefined && val !== null) {
      return !isNaN(Number(val))
    }
    return true
  })
}

// ── 2. 新西兰周度屠宰：TEXT → number ──
export function castNzSlaughterValues(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => ({
    ...row,
    thisperiod: Number(row.thisperiod) || 0,
    lastperiod: Number(row.lastperiod) || 0,
    thiscumulative: Number(row.thiscumulative) || 0,
    lastcumulative: Number(row.lastcumulative) || 0
  }))
}

// ── 3. FAO 价格：TEXT value → number ──
export function castFaoPriceValue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => ({
    ...row,
    value: Number(row.value) || 0
  }))
}

// ── 4. 欧盟牛群存栏：geo/animals 字段为空时，从其他字段推断 ──
// 注意：euro_cattle_herds 表已从后端移除，此函数保留以备后续恢复
export function fixEuroCattleHerds(rows: Record<string, any>[]): Record<string, any>[] {
  return rows
    .filter((row) => {
      // 如果 geo 和 animals 都为空，跳过该行（无法归属）
      if (!row.geo && !row.animals) return false
      return row.value !== null && row.value !== undefined
    })
    .map((row) => ({
      ...row,
      // 确保 value 是数字
      value: Number(row.value) || 0
    }))
}

// ── 5. 阿根廷屠宰：所有数值列为 TEXT，需 cast ──
export function castArgSlaughterValues(rows: Record<string, any>[]): Record<string, any>[] {
  // magyp_cattle_slaughter 所有值都是 TEXT，需转为数字
  return rows.map((row) => {
    const cleaned: Record<string, any> = {}
    for (const [key, val] of Object.entries(row)) {
      // 保留非数值列（period, row_hash, crawled_at 等）
      if (['id', 'row_hash', 'crawled_at', 'period', 'Mes', 'Ano', 'year', 'month'].includes(key)) {
        cleaned[key] = val
      } else {
        cleaned[key] = val !== null && val !== undefined ? Number(val) : 0
      }
    }
    return cleaned
  })
}

// ── 通用清洗调度 ──

export interface CleaningRule {
  sourceDb: string
  tableName: string
  cleaner: (rows: Record<string, any>[]) => Record<string, any>[]
}

export const CLEANING_RULES: CleaningRule[] = [
  { sourceDb: 'usa', tableName: 'usda_livestock_slaughter', cleaner: cleanUsdaSlaughter },
  { sourceDb: 'new_zealand', tableName: 'nz_weekly_slaughter', cleaner: castNzSlaughterValues },
  { sourceDb: 'fao', tableName: 'fao_prices', cleaner: castFaoPriceValue },
  { sourceDb: 'argentina', tableName: 'magyp_cattle_slaughter', cleaner: castArgSlaughterValues }
]

export function applyCleaning(
  sourceDb: string,
  tableName: string,
  rows: Record<string, any>[]
): Record<string, any>[] {
  const rule = CLEANING_RULES.find((r) => r.sourceDb === sourceDb && r.tableName === tableName)
  return rule ? rule.cleaner(rows) : rows
}
