/**
 * 数据清洗器 — 处理已知数据质量问题
 * =========================================
 * 所有函数为纯函数，不修改输入。
 *
 * 处理的10处已知问题：
 *   1. USDA 屠宰表：列名被标题行污染
 *   2. 新西兰周度屠宰：TEXT → number
 *   3. FAO 价格：TEXT value → number
 *   4. 欧盟牛群存栏：geo/animals 为空时过滤
 *   5. 阿根廷屠宰：所有数值列为 TEXT，需 cast
 *   6. 乌拉圭 INAC 周度屠宰：前 4-5 行是西班牙语标题混入
 *   7. 乌拉圭 INAC dressing DCP3：前 4 行是西班牙语标题混入
 *   8. 巴西 IBGE slaughter：period 字段是 "1º trimestre 1997" 葡语
 *   9. 新西兰 livestock：year 字段是 "As at June 30 1994" 文本
 *  10. 美国 USDA dairy：日期分散在 year_id + timeperiod_id 多列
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

// ── 6. 乌拉圭 INAC 周度屠宰：前 4-5 行是西班牙语标题混入 ──
// 标题行示例:
//   "FAENA SEMANAL DE BOVINOS" / "EN ESTABLECIMIENTOS HABILITADOS A NIVEL NACIONAL"
//   "En número de cabezas" / "Desde el 02/01/2005" / "Novillos" / "Vacas"
// 真正的数据行 start_date 形如 "2005-01-02 00:00:00"
export function cleanInacWeeklySlaughter(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const start = String(row.start_date || '').trim()
    // 保留 ISO 日期格式或 YYYY-MM-DD HH:MM:SS 格式
    return /^\d{4}-\d{2}-\d{2}/.test(start)
  })
}

// ── 7. 乌拉圭 INAC dressing DCP3：前 4 行是西班牙语标题 ──
// 标题行 start_date 为空字符串，end_date 为空，category 为 'Ini'/'Fin'/'Año' 等
// 真正的数据行 start_date 形如 "2013-09-22 00:00:00"
export function cleanInacWeeklyDressing(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const start = String(row.start_date || '').trim()
    return /^\d{4}-\d{2}-\d{2}/.test(start)
  })
}

// ── 8. 巴西 IBGE slaughter：period 字段是 "1º trimestre 1997" 葡语 ──
// 转换为 "1997-Q1" 标准格式（与 parseDateValue 季度格式对齐）
export function cleanBrazilIbgePeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    for (const key of ['period', 'trimestre', 'Periodo', 'TRIMESTRE']) {
      const v = cleaned[key]
      if (v && typeof v === 'string') {
        const m = v.match(/^(\d+)[ºª°]?\s*trimestre\s+(\d{4})$/i)
        if (m) {
          cleaned[key] = `${m[2]}-Q${m[1]}`
        }
      }
    }
    return cleaned
  })
}

// ── 9. 新西兰 livestock：year 字段是 "As at June 30 1994" 文本 ──
// 提取年份数字
export function cleanNzLivestockYear(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    if (typeof cleaned.year === 'string') {
      const m = cleaned.year.match(/(\d{4})/)
      if (m) {
        cleaned.year = m[1]
      }
    }
    return cleaned
  })
}

// ── 10. 美国 USDA dairy：日期分散在 year_id + timeperiod_id 多列 ──
// 拼接为统一 date 列（"YYYY-MM-01" 月度 / "YYYY-Qn" 季度 / "YYYY-01-01" 年度）
export function cleanUsdaDairyPeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    const year = String(cleaned.year_id || '').trim()
    const period = String(cleaned.period || '')
      .trim()
      .toUpperCase()
    const timeperiodId = String(cleaned.timeperiod_id || '').trim()

    // 已经有 date 字段则跳过
    if (cleaned.date || cleaned.period_date) return cleaned

    if (!year) return cleaned

    // 月度: timeperiod_id 为 "1"-"12"
    if (timeperiodId && /^\d{1,2}$/.test(timeperiodId)) {
      const m = Number(timeperiodId)
      if (m >= 1 && m <= 12) {
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
        return cleaned
      }
    }

    // 季度: period 为 "JAN-MAR"/"APR-JUN"/"JUL-SEP"/"OCT-DEC"
    if (period === 'JAN-MAR') cleaned.date = `${year}-01-01`
    else if (period === 'APR-JUN') cleaned.date = `${year}-04-01`
    else if (period === 'JUL-SEP') cleaned.date = `${year}-07-01`
    else if (period === 'OCT-DEC') cleaned.date = `${year}-10-01`
    else if (period === 'ANNUAL') cleaned.date = `${year}-01-01`
    // 兜底: 仅用 year
    else cleaned.date = `${year}-01-01`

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
  { sourceDb: 'argentina', tableName: 'magyp_cattle_slaughter', cleaner: castArgSlaughterValues },
  {
    sourceDb: 'uruguay',
    tableName: 'inac_weekly_slaughter_bovinos',
    cleaner: cleanInacWeeklySlaughter
  },
  {
    sourceDb: 'uruguay',
    tableName: 'inac_weekly_slaughter_ovinos',
    cleaner: cleanInacWeeklySlaughter
  },
  {
    sourceDb: 'uruguay',
    tableName: 'inac_weekly_dressing_dcp3_bdd',
    cleaner: cleanInacWeeklyDressing
  },
  { sourceDb: 'brazil', tableName: 'ibge_slaughter_monthly', cleaner: cleanBrazilIbgePeriod },
  { sourceDb: 'brazil', tableName: 'ibge_slaughter_state', cleaner: cleanBrazilIbgePeriod },
  { sourceDb: 'new_zealand', tableName: 'nz_livestock', cleaner: cleanNzLivestockYear },
  { sourceDb: 'usa', tableName: 'usda_dairy_annual', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_dairy_milk_prod', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_dairy_milk_supply', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_dairy_product_supply', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_dairy_situation', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_meat_stats', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_meat_supply', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_livestock_prices', cleaner: cleanUsdaDairyPeriod },
  { sourceDb: 'usa', tableName: 'usda_wholesale_prices', cleaner: cleanUsdaDairyPeriod }
]

export function applyCleaning(
  sourceDb: string,
  tableName: string,
  rows: Record<string, any>[]
): Record<string, any>[] {
  const rule = CLEANING_RULES.find((r) => r.sourceDb === sourceDb && r.tableName === tableName)
  return rule ? rule.cleaner(rows) : rows
}
