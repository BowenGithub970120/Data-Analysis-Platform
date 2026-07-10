/**
 * 数据清洗器 — 处理已知数据质量问题
 * =========================================
 * 所有函数为纯函数，不修改输入。
 *
 * 处理的24处已知问题：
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
 *  11. 美国 USDA slaughter_*：row_type='t'/'h'/'u'/'f' 是 HTML 残渣
 *  12. 加拿大 StatCan：REF_DATE 半年分割（"January to June" / "July to December"）
 *  13. 阿根廷 magyp：text 数值列 cast
 *  14. 美国 usda_dairy_cows_state：year/value 文本 → number
 *  15. 美国 usda_dairy_situation：year/period/Value 文本拼接 date + cast
 *  16. 美国 usda_*_supply/herd/feeding：text amount → number
 *  17. 乌拉圭 inac_precios：variacao "16,59%" → 16.59
 *  18. 欧洲 euro_slaughter：month_period "May-June" → YYYY-MM-01
 *  19. 欧洲 euro_meat_prod/milk/cattle_herds_v2：date 列统一
 *  20. NASS Value：千分位逗号去除 + freq_desc + reference_period_desc 拼接 date
 *  21. FAO element：归一化为 usd/lcu/slc/index 短名 + 添加 date 列
 *  22. 乌拉圭 inac_exportacion_evolucion：过滤未来月份占位 (ano/mes>当前 && total=0)
 *  23. 阿根廷 magyp：西语长列名映射为 normalized_* 英文短名
 *  24. NASS 提取的清洗规则支持 4 种 freq_desc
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

// ── 11. 美国 USDA slaughter_*：row_type='t'/'h'/'u'/'f' 是 HTML 残渣 ──
// 这些表是 HTML 表格的原始抓取结果：
//   't' = title（表格标题）
//   'h' = header（列名）
//   'u' = unit（单位行）
//   'd' = data（真正的数据）
//   'c' = comment（注释行）
//   'f' = footnote（脚注）
// 我们只保留 'd'（data）行，其他都是 HTML 残渣
const USDA_SLAUGHTER_VALID_ROW_TYPES = new Set(['d'])
export function cleanUsdaSlaughterHtmlResidue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const rowType = String(row.row_type || '').trim()
    // 没有 row_type 字段的行保留（说明不是 HTML 残渣表）
    if (!rowType) return true
    return USDA_SLAUGHTER_VALID_ROW_TYPES.has(rowType)
  })
}

// ── 12. 加拿大 StatCan：REF_DATE 半年分割 ──
// REF_DATE 形如 "2000"（年份），Survey_date 形如 "January to June" / "July to December"
// 转换为标准 YYYY-MM 格式
//   "January to June" -> "YYYY-01" (上半年起始)
//   "July to December" -> "YYYY-07" (下半年起始)
const STATCAN_SURVEY_MONTH: Record<string, string> = {
  'january to june': '01',
  'july to december': '07',
  'at january 1': '01',
  'at july 1': '07',
  annual: '01'
}
export function cleanStatcanSurveyDate(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // 已经有 date 字段跳过
    if (cleaned.date) return cleaned

    const refDate = String(cleaned.REF_DATE || cleaned.ref_date || '').trim()
    const surveyDate = String(cleaned.Survey_date || cleaned.survey_date || '')
      .trim()
      .toLowerCase()

    if (!refDate) return cleaned

    // 尝试从 REF_DATE 直接解析（已支持 "YYYY-MM"、"YYYY" 等）
    const year = refDate.match(/^\d{4}/)?.[0]
    if (!year) return cleaned

    // 优先使用 Survey_date
    const month = STATCAN_SURVEY_MONTH[surveyDate]
    if (month) {
      cleaned.date = `${year}-${month}-01`
    } else if (/^\d{4}-\d{2}$/.test(refDate)) {
      // "1985-01" 格式直接转 date
      cleaned.date = `${refDate}-01`
    } else if (/^\d{4}$/.test(refDate)) {
      // 纯年份用 01-01 兜底
      cleaned.date = `${refDate}-01-01`
    }

    return cleaned
  })
}

// ── 13. 阿根廷 magyp：text 数值列 cast（增强版 castArgSlaughterValues） ──
// magyp_cattle_slaughter 实际数据库列已经为 REAL（不是 TEXT）
// 但 magyp_industry_indicators 等其他表仍可能是 TEXT
// 这个函数是 castArgSlaughterValues 的别名，保持向后兼容
export const castMagypValues = castArgSlaughterValues

// ── 14. 美国 USDA dairy_cows_state：year 是 4 位文本 + value 是文本 ──
// usda_dairy_cows_state: year('1970' 文本) + value('59' 或 '13.5' 文本) + units('Thousand head')
// 转换: year->数字、value->数字、添加 date 列
export function cleanUsdaDairyCowsState(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // value 列 cast 为数字
    if (cleaned.value !== null && cleaned.value !== undefined) {
      const n = Number(String(cleaned.value).replace(/,/g, ''))
      cleaned.value = isNaN(n) ? 0 : n
    }
    // year 列转为数字
    if (typeof cleaned.year === 'string') {
      cleaned.year = cleaned.year.trim()
    }
    // 添加 date 列
    if (!cleaned.date && cleaned.year) {
      cleaned.date = `${cleaned.year}-01-01`
    }
    return cleaned
  })
}

// ── 15. 美国 USDA dairy_situation：year + period + timeperiod_id 拼接 ──
// usda_dairy_situation: year('2024') + period('Annual') + timeperiod_id('17' 文本) + Value(文本)
// 转换: timeperiod_id 转数字、Value 转数字、添加 date 列
export function cleanUsdaDairySituation(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // Value 列 cast 为数字
    if (cleaned.Value !== null && cleaned.Value !== undefined) {
      const n = Number(String(cleaned.Value).replace(/,/g, ''))
      cleaned.Value = isNaN(n) ? 0 : n
    }
    if (cleaned.value !== null && cleaned.value !== undefined && cleaned.value !== cleaned.Value) {
      const n = Number(String(cleaned.value).replace(/,/g, ''))
      cleaned.value = isNaN(n) ? 0 : n
    }
    // timeperiod_id 转数字
    if (typeof cleaned.timeperiod_id === 'string') {
      cleaned.timeperiod_id = cleaned.timeperiod_id.trim()
    }
    // 添加 date 列
    if (!cleaned.date && cleaned.year_id) {
      const year = String(cleaned.year_id).trim()
      const period = String(cleaned.period || '')
        .trim()
        .toUpperCase()
      const tp = String(cleaned.timeperiod_id || '').trim()
      // 月度 timeperiod_id 1-12
      if (/^\d{1,2}$/.test(tp)) {
        const m = Number(tp)
        if (m >= 1 && m <= 12) {
          cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
          return cleaned
        }
      }
      // Annual / Monthly / Quarterly 兜底
      cleaned.date = `${year}-01-01`
    }
    return cleaned
  })
}

// ── 16. 美国 USDA *_supply / *_herd / *_feeding：text 数值列 cast ──
// usda_feeder_supply: amount('14356.3' 文本)
// usda_heifers_herd: amount('40539.2' 文本)
// usda_cattle_feeding: amount('2040.5' 文本)
// 添加 date 列 (year_id-based)
export function castUsdaTextNumber(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // amount/value 列 cast 为数字
    for (const key of ['amount', 'value', 'Value']) {
      if (cleaned[key] !== null && cleaned[key] !== undefined) {
        const n = Number(String(cleaned[key]).replace(/,/g, ''))
        cleaned[key] = isNaN(n) ? 0 : n
      }
    }
    // 添加 date 列 (year_id-based)
    if (!cleaned.date) {
      const year = String(cleaned.year_id || '').trim()
      if (year) {
        const month = String(cleaned.month_id || '').trim()
        if (month && /^\d{1,2}$/.test(month)) {
          const m = Number(month)
          if (m >= 1 && m <= 12) {
            cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
            return cleaned
          }
        }
        // 兜底
        cleaned.date = `${year}-01-01`
      }
    }
    return cleaned
  })
}

// ── 17. 乌拉圭 inac_precios：variacao 字段是带逗号小数的百分比字符串 ──
// "16,59%" -> 16.59 (number)
// 其他数值列直接 cast
export function cleanInacPrecios(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // variacao 字段特殊处理
    if (typeof cleaned.variacao === 'string') {
      const s = cleaned.variacao.replace(/[%\s]/g, '').replace(',', '.')
      cleaned.variacao = Number(s) || 0
    }
    if (typeof cleaned.variacion === 'string') {
      const s = cleaned.variacion.replace(/[%\s]/g, '').replace(',', '.')
      cleaned.variacion = Number(s) || 0
    }
    // 其他数值列
    for (const key of [
      'precio_actual',
      'precio_anterior',
      'value',
      'usd_mensual',
      'usd_acumulado'
    ]) {
      if (typeof cleaned[key] === 'string') {
        const n = Number(cleaned[key].replace(/,/g, ''))
        if (!isNaN(n)) cleaned[key] = n
      }
    }
    return cleaned
  })
}

// ── 18. 欧洲 month_period：英文双月文本转 YYYY-MM ──
// euro_slaughter.month_period: "May-June" / "November - December" / "January-March" 等
// 取前半段的月份作为起始月
const EURO_MONTH_PERIOD: Record<string, number> = {
  january: 1,
  february: 2,
  march: 3,
  april: 4,
  may: 5,
  june: 6,
  july: 7,
  august: 8,
  september: 9,
  october: 10,
  november: 11,
  december: 12
}
export function cleanEuroMonthPeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.date) return cleaned
    const mp = String(cleaned.month_period || '')
      .trim()
      .toLowerCase()
    const year = cleaned.year
    if (!mp || !year) return cleaned
    // "May-June" -> "may"
    const firstMonth = mp.split(/[-\s]/, 1)[0]
    const month = EURO_MONTH_PERIOD[firstMonth]
    if (month) {
      cleaned.date = `${year}-${String(month).padStart(2, '0')}-01`
    }
    return cleaned
  })
}

// ── 19. 欧洲数据 date 列统一 ──
// euro_meat_prod: period('2025-01') + year('2025')
// euro_cattle_herds_v2: year('1993') only
// euro_milk: year('2025') only
// euro_cattle_herds: freq/unit/animals/month/geo/value (no year) - 已被 fixEuroCattleHerds 处理
export function cleanEuroAnnualToDate(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.date) return cleaned
    // euro_meat_prod 已经有 period(YYYY-MM) 字段
    if (cleaned.period && /^\d{4}-\d{2}/.test(String(cleaned.period))) {
      cleaned.date = String(cleaned.period).substring(0, 10) + '-01'
      return cleaned
    }
    // year only - 用 01-01
    if (cleaned.year) {
      cleaned.date = `${cleaned.year}-01-01`
    }
    return cleaned
  })
}

// ── 20. NASS Value 千分位清洗 + 完整 date 列构造 ──
// nass_cattle_data 423,560 行中 131,777 (31.1%) 的 Value 含千分位逗号: '446,600'
// 当前所有 NASS 前端图表会因 Number('446,600') 报 NaN 而丢失 31% 数据
// 此清洗器:
//   1) 去除 Value 中逗号并转 number
//   2) 根据 freq_desc (ANNUAL/MONTHLY/WEEKLY/POINT IN TIME) + year + reference_period_desc
//      拼接统一 date 列 (YYYY-MM-01 或 YYYY-Qn)
// 3) 保留关键字段便于后续按 state_name/commercial_desc/short_desc 过滤
const NASS_MONTH_MAP: Record<string, number> = {
  JAN: 1,
  FEB: 2,
  MAR: 3,
  APR: 4,
  MAY: 5,
  JUN: 6,
  JUL: 7,
  AUG: 8,
  SEP: 9,
  OCT: 10,
  NOV: 11,
  DEC: 12
}
const NASS_QUARTER_MAP: Record<string, number> = {
  'FIRST OF JAN': 1,
  'FIRST OF FEB': 2,
  'FIRST OF MAR': 3,
  'FIRST OF APR': 4,
  'FIRST OF MAY': 5,
  'FIRST OF JUN': 6,
  'FIRST OF JUL': 7,
  'FIRST OF AUG': 8,
  'FIRST OF SEP': 9,
  'FIRST OF OCT': 10,
  'FIRST OF NOV': 11,
  'FIRST OF DEC': 12,
  'END OF DEC': 12,
  'END OF JUN': 6,
  'END OF MAR': 3,
  'END OF SEP': 9
}
export function cleanNassValue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // Value 含逗号则去逗号 + 转 number
    if (typeof cleaned.Value === 'string') {
      const stripped = cleaned.Value.replace(/,/g, '').trim()
      const n = Number(stripped)
      cleaned.Value = isNaN(n) ? 0 : n
    } else if (typeof cleaned.Value === 'number') {
      // 已经是 number 跳过
    } else if (cleaned.Value === null || cleaned.Value === undefined) {
      cleaned.Value = 0
    }
    // year 转字符串（后续拼接用）
    const year = String(cleaned.year || '').trim()
    if (!cleaned.date && year) {
      const freq = String(cleaned.freq_desc || '')
        .trim()
        .toUpperCase()
      const ref = String(cleaned.reference_period_desc || '')
        .trim()
        .toUpperCase()
      // ANNUAL + YEAR -> YYYY-01-01
      if (freq === 'ANNUAL' || ref === 'YEAR' || ref === 'MARKETING YEAR') {
        cleaned.date = `${year}-01-01`
      }
      // MONTHLY + JAN/FEB/... -> YYYY-MM-01
      else if (freq === 'MONTHLY' && NASS_MONTH_MAP[ref]) {
        const m = NASS_MONTH_MAP[ref]
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
      }
      // POINT IN TIME + FIRST OF JAN/... -> YYYY-MM-01
      else if (freq === 'POINT IN TIME' && NASS_QUARTER_MAP[ref]) {
        const m = NASS_QUARTER_MAP[ref]
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
      }
      // WEEKLY - 跳过精细日期
      else {
        cleaned.date = `${year}-01-01`
      }
    }
    return cleaned
  })
}

// ── 21. FAO 元素拆分（按 element 维度拆为多张虚拟表）──
// fao_prices 同一 (area, item, year) 有 4 种 element:
//   Producer Price (LCU/tonne), SLC/tonne, USD/tonne, Index (2014-2016=100)
// 当前前端拉全 75509 行浪费 70% 网络，本清洗器:
//   1) 将 element 字段归一化为短名: usd/lcu/slc/index
//   2) 添加 normalized_element 字段便于 SQL WHERE
//   3) value 转 number（castFaoPriceValue 已做，这里加强元素归一化）
const FAO_ELEMENT_MAP: Record<string, string> = {
  'Producer Price (USD/tonne)': 'usd',
  'Producer Price (LCU/tonne)': 'lcu',
  'Producer Price (SLC/tonne)': 'slc',
  'Producer Price Index (2014-2016 = 100)': 'index'
}
export function cleanFaoElement(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // 元素归一化
    const elem = String(cleaned.element || '').trim()
    const norm = FAO_ELEMENT_MAP[elem]
    if (norm) {
      cleaned.normalized_element = norm
    }
    // year + item 拼接 date (FAO 只有 year, 用 01-01)
    if (!cleaned.date) {
      const year = String(cleaned.year || '').trim()
      if (year) {
        cleaned.date = `${year}-01-01`
      }
    }
    // value cast
    if (typeof cleaned.value === 'string') {
      const n = Number(cleaned.value)
      cleaned.value = isNaN(n) ? 0 : n
    }
    return cleaned
  })
}

// ── 22. 乌拉圭 inac_exportacion_evolucion 未来月份占位过滤 ──
// inac_exportacion_evolucion 24 行中 7 行 (29.2%) 是 ano/mes > 当前年月
// 且 total_usd_mil=0 的占位行，这些行会让折线图末端出现"陡降"误导
// 过滤规则: total_usd_mil=0 AND (ano, mes) > 当前 (ano, mes) 的行
export function cleanInacExportacionEvolucion(rows: Record<string, any>[]): Record<string, any>[] {
  const now = new Date()
  const currentYear = now.getFullYear()
  const currentMonth = now.getMonth() + 1
  return rows.filter((row) => {
    const ano = Number(row.ano || 0)
    const mes = Number(row.mes || 0)
    const total = Number(row.total_usd_mil || 0)
    // 未来月份占位
    if (ano > currentYear || (ano === currentYear && mes > currentMonth)) {
      // 是未来月份 + total=0 → 过滤
      if (total === 0) return false
    }
    return true
  })
}

// ── 23. Argentina magyp 西语列名映射（精简为英文短名）──
// magyp_cattle_slaughter 等表的列名是西语长字符串（带换行符）
// 例如: 'TRANSFORMACIÓN / Faena Total País (Cabezas)' 长 50+ 字符
// 本清洗器将西语长列名映射为英文短名，简化前端引用
//
// 映射规则：
//   'TRANSFORMACIÓN / Faena Total País (Cabezas)' -> 'faena_total_cabezas'
//   'TRANSFORMACIÓN / % Hembras' -> 'pct_hembras'
//   'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)' -> 'produccion_miles_ton'
//   'TRANSFORMACIÓN / Peso promedio Res' -> 'peso_promedio_res'
//   'CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas' -> 'vaquillonas'
//   'CLASIFICACIÓN POR SEXO Y EDAD / Vacas' -> 'vacas'
//   'CLASIFICACIÓN POR SEXO Y EDAD / MEJ' -> 'mej'
//   'CLASIFICACIÓN POR SEXO Y EDAD / Novillitos' -> 'novillitos'
//   'CLASIFICACIÓN POR SEXO Y EDAD / Novillos' -> 'novillos'
//   'CLASIFICACIÓN POR SEXO Y EDAD / Toros' -> 'toros'
//   'TERNERO / Precio (KgVivo en Pesos)' -> 'ternero_precio_pesos'
//   'LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)' -> 'liviano_precio_pesos'
//   'NOVILLOS / Precio (KgVivo en Pesos)' -> 'novillos_precio_pesos'
//   'NOVILLOS / Precio (Kg Vivo en Dólares)' -> 'novillos_precio_usd'
//   'MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]' -> 'minorista_precio_indec'
//   'MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)' -> 'consumo_aparente_miles_ton'
//   'MERCADO INTERNO / Consumo per Capita (Kg./Hab.)' -> 'consumo_per_capita'
//   'MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL\n[kg./hab./año]' -> 'consumo_per_capita_movil'
//   'EXPORTACION DE CARNE VACUNA / Volumen...' -> 'export_volumen_ton'
//   'EXPORTACION DE CARNE VACUNA / Valor...' -> 'export_valor_miles_usd'
//   'EXPORTACION DE CARNE VACUNA / Precio...' -> 'export_precio_usd_ton'
//   'Mes/Año' -> 'mes_anio'
//   'Mes y año' -> 'mes_anio'
//   'Periodo' -> 'periodo'
//   'Periodo_2_es' -> 'periodo_es'
//   'Argentina' -> 'argentina'
//   'Brasil - SP (San Pablo)' -> 'brasil_sp'
//   'Brasil - MT (Rondonópolis)' -> 'brasil_mt'
//   'Brasil - MS (Três Lagoas)' -> 'brasil_ms'
//   'Uruguay' -> 'uruguay'
//   'Paraguay' -> 'paraguay'
//   'EE.UU / Novillo Choice' -> 'usa_novillo_choice'
//
// 保留原列名以便回溯，添加 normalized_* 短名便于前端引用
const ARG_MAGYP_COLUMN_MAP: Record<string, string> = {
  'TRANSFORMACIÓN / Faena Total País (Cabezas)': 'faena_total_cabezas',
  'TRANSFORMACIÓN / % Hembras': 'pct_hembras',
  'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)': 'produccion_miles_ton',
  'TRANSFORMACIÓN / Producción (en miles de toneladas res con hueso)': 'produccion_miles_ton',
  'TRANSFORMACIÓN / Peso promedio Res': 'peso_promedio_res',
  'CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas': 'vaquillonas',
  'CLASIFICACIÓN POR SEXO Y EDAD / Vacas': 'vacas',
  'CLASIFICACIÓN POR SEXO Y EDAD / MEJ': 'mej',
  'CLASIFICACIÓN POR SEXO Y EDAD / Novillitos': 'novillitos',
  'CLASIFICACIÓN POR SEXO Y EDAD / Novillos': 'novillos',
  'CLASIFICACIÓN POR SEXO Y EDAD / Toros': 'toros',
  'TERNERO 160-180 / Precio (KgVivo en Pesos)': 'ternero_precio_pesos',
  'TERNERO / Precio (KgVivo en Pesos)': 'ternero_precio_pesos',
  'LIVIANO HASTA 390 Kg Vivo / Precio (KgVivo en Pesos)': 'liviano_precio_pesos',
  'NOVILLOS / Precio (KgVivo en Pesos)': 'novillos_precio_pesos',
  'NOVILLOS / Precio (Kg Vivo en Dólares)': 'novillos_precio_usd',
  'MINORISTA / Precio integrado 4 cortes INDEC [$/Kg]': 'minorista_precio_indec',
  'MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)':
    'consumo_aparente_miles_ton',
  'MERCADO INTERNO / Consumo per Capita (Kg./Hab.)': 'consumo_per_capita',
  'MERCADO INTERNO / PER CAPITA - PROMEDIO MOVIL\n[kg./hab./año]': 'consumo_per_capita_movil',
  'EXPORTACION DE CARNE VACUNA / Volumen                 (en toneladas equivalentes  res con hueso)':
    'export_volumen_ton',
  'EXPORTACION DE CARNE VACUNA / Volumen (en toneladas equivalentes  res con hueso)':
    'export_volumen_ton',
  'EXPORTACION DE CARNE VACUNA / Valor                        (en Miles de USD)':
    'export_valor_miles_usd',
  'EXPORTACION DE CARNE VACUNA / Valor (en Miles de USD)': 'export_valor_miles_usd',
  'EXPORTACION DE CARNE VACUNA / Precio (USD/toneladas res c/hueso)': 'export_precio_usd_ton',
  'Mes/Año': 'mes_anio',
  'Mes y año': 'mes_anio',
  Periodo: 'periodo',
  Periodo_2_es: 'periodo_es',
  Argentina: 'argentina',
  'Brasil - SP (San Pablo)': 'brasil_sp',
  'Brasil - MT (Rondonópolis)': 'brasil_mt',
  'Brasil - MS (Três Lagoas)': 'brasil_ms',
  Uruguay: 'uruguay',
  Paraguay: 'paraguay',
  'EE.UU / Novillo Choice': 'usa_novillo_choice'
}

/**
 * 导出列名映射，方便前端直接引用
 */
export const ARG_MAGYP_COLUMNS: Record<string, string> = ARG_MAGYP_COLUMN_MAP

export function cleanArgMagypColumns(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    const cleaned: Record<string, any> = { ...row }
    // 给每个西语长列名添加 normalized_* 短名版本
    for (const [esName, enName] of Object.entries(ARG_MAGYP_COLUMN_MAP)) {
      if (esName in cleaned) {
        cleaned[`normalized_${enName}`] = cleaned[esName]
        // 同步尝试 cast 为 number（如果不是保留列）
        if (
          ![
            'period',
            'row_hash',
            'crawled_at',
            'year',
            'month',
            'mes_anio',
            'periodo',
            'periodo_es'
          ].includes(enName)
        ) {
          const v = cleaned[esName]
          if (v !== null && v !== undefined) {
            const n = Number(String(v).replace(/,/g, ''))
            cleaned[`normalized_${enName}`] = isNaN(n) ? 0 : n
          }
        }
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
  { sourceDb: 'usa', tableName: 'usda_wholesale_prices', cleaner: cleanUsdaDairyPeriod },
  // USA HTML 残渣表（17 张 slaughter_* / cattle_* inventory / marketings / operations / heifers 等）
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_cattle_commercial',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_cattle_fi',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_calves_commercial',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_avg_dressed_weight',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_avg_live_weight',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_pct_change',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_red_meat_comm',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_red_meat_prod',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  {
    sourceDb: 'usa',
    tableName: 'usda_slaughter_red_meat_prod_state',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  { sourceDb: 'usa', tableName: 'usda_slaughter_hogs_fi', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_slaughter_sheep_fi', cleaner: cleanUsdaSlaughterHtmlResidue },
  {
    sourceDb: 'usa',
    tableName: 'usda_cattle_all_inventory',
    cleaner: cleanUsdaSlaughterHtmlResidue
  },
  { sourceDb: 'usa', tableName: 'usda_cattle_calf_crop', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_cows', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_heifers', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_inshipments', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_inventory', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_marketings', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_operations', cleaner: cleanUsdaSlaughterHtmlResidue },
  { sourceDb: 'usa', tableName: 'usda_cattle_steers', cleaner: cleanUsdaSlaughterHtmlResidue },
  // 加拿大 StatCan 9 张表
  { sourceDb: 'canada', tableName: 'statcan_cattle_inventory', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_cattle_supply_disp', cleaner: cleanStatcanSurveyDate },
  {
    sourceDb: 'canada',
    tableName: 'statcan_livestock_value_per_head',
    cleaner: cleanStatcanSurveyDate
  },
  { sourceDb: 'canada', tableName: 'statcan_hog_carcass_grades', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_sheep_supply_disp', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_hog_stats', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_farm_product_prices', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_crop_acreage', cleaner: cleanStatcanSurveyDate },
  { sourceDb: 'canada', tableName: 'statcan_seed_crush', cleaner: cleanStatcanSurveyDate },
  // USA 其他表 (text 数值列 cast + date 拼接)
  { sourceDb: 'usa', tableName: 'usda_dairy_cows_state', cleaner: cleanUsdaDairyCowsState },
  { sourceDb: 'usa', tableName: 'usda_dairy_situation', cleaner: cleanUsdaDairySituation },
  { sourceDb: 'usa', tableName: 'usda_feeder_supply', cleaner: castUsdaTextNumber },
  { sourceDb: 'usa', tableName: 'usda_heifers_herd', cleaner: castUsdaTextNumber },
  { sourceDb: 'usa', tableName: 'usda_cattle_feeding', cleaner: castUsdaTextNumber },
  // 乌拉圭 inac_precios variacao 清洗
  { sourceDb: 'uruguay', tableName: 'inac_precios', cleaner: cleanInacPrecios },
  // 欧洲 date 列统一
  { sourceDb: 'europe', tableName: 'euro_slaughter', cleaner: cleanEuroMonthPeriod },
  { sourceDb: 'europe', tableName: 'euro_meat_prod', cleaner: cleanEuroAnnualToDate },
  { sourceDb: 'europe', tableName: 'euro_milk', cleaner: cleanEuroAnnualToDate },
  { sourceDb: 'europe', tableName: 'euro_cattle_herds_v2', cleaner: cleanEuroAnnualToDate },
  // 第四批 - 独立审查发现
  { sourceDb: 'usa', tableName: 'nass_cattle_data', cleaner: cleanNassValue },
  { sourceDb: 'fao', tableName: 'fao_prices', cleaner: cleanFaoElement },
  {
    sourceDb: 'uruguay',
    tableName: 'inac_exportacion_evolucion',
    cleaner: cleanInacExportacionEvolucion
  },
  { sourceDb: 'argentina', tableName: 'magyp_industry_indicators', cleaner: cleanArgMagypColumns },
  { sourceDb: 'argentina', tableName: 'magyp_cattle_price', cleaner: cleanArgMagypColumns },
  { sourceDb: 'argentina', tableName: 'magyp_monthly_summary', cleaner: cleanArgMagypColumns },
  { sourceDb: 'argentina', tableName: 'magyp_mercosur_price', cleaner: cleanArgMagypColumns },
  { sourceDb: 'argentina', tableName: 'magyp_international_price', cleaner: cleanArgMagypColumns },
  { sourceDb: 'argentina', tableName: 'magyp_cattle_slaughter', cleaner: cleanArgMagypColumns }
]

export function applyCleaning(
  sourceDb: string,
  tableName: string,
  rows: Record<string, any>[]
): Record<string, any>[] {
  const rule = CLEANING_RULES.find((r) => r.sourceDb === sourceDb && r.tableName === tableName)
  return rule ? rule.cleaner(rows) : rows
}
