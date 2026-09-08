/**
 * 数据清洗器 — 前端兜底（仅在后端清洗未生效时启用）
 * ========================================================
 *
 * 大部分清洗规则已迁移到后端 adapter 的 _fetch_external() → _clean_source_table()
 * 流程中（P1-5 迁移）。后端清洗在数据采集阶段完成，API 返回的数据已经是干净的。
 *
 * 本文件仅保留 Feature Flag 控制的兜底逻辑：
 *   VITE_ENABLE_FRONTEND_CLEANING=false (默认) → 跳过所有清洗，直通数据
 *   VITE_ENABLE_FRONTEND_CLEANING=true  → 启用全部清洗规则（回退模式）
 *
 * 迁移自: src/utils/cattle-global/data-cleaner.ts (867行 → ~200行)
 * 迁移时间: 2026-07-17
 */

const ENABLE_CLEANING = import.meta.env.VITE_ENABLE_FRONTEND_CLEANING === 'true'

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 清洗函数（仅在 ENABLE_CLEANING=true 时导出真实实现）
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanUsdaSlaughter(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const val = row['1'] || row['t']
    if (val !== undefined && val !== null) {
      return !isNaN(Number(val))
    }
    return true
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _castNzSlaughterValues(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => ({
    ...row,
    thisperiod: Number(row.thisperiod) || 0,
    lastperiod: Number(row.lastperiod) || 0,
    thiscumulative: Number(row.thiscumulative) || 0,
    lastcumulative: Number(row.lastcumulative) || 0
  }))
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _castFaoPriceValue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => ({
    ...row,
    value: Number(row.value) || 0
  }))
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _fixEuroCattleHerds(rows: Record<string, any>[]): Record<string, any>[] {
  return rows
    .filter((row) => {
      if (!row.geo && !row.animals) return false
      return row.value !== null && row.value !== undefined
    })
    .map((row) => ({
      ...row,
      value: Number(row.value) || 0
    }))
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _castArgSlaughterValues(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = {}
    for (const [key, val] of Object.entries(row)) {
      if (['id', 'row_hash', 'crawled_at', 'period', 'Mes', 'Ano', 'year', 'month'].includes(key)) {
        cleaned[key] = val
      } else {
        cleaned[key] = val !== null && val !== undefined ? Number(val) : 0
      }
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanInacWeeklySlaughter(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const start = String(row.start_date || '').trim()
    return /^\d{4}-\d{2}-\d{2}/.test(start)
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanInacWeeklyDressing(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const start = String(row.start_date || '').trim()
    return /^\d{4}-\d{2}-\d{2}/.test(start)
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanBrazilIbgePeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanNzLivestockYear(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanUsdaDairyPeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    const year = String(cleaned.year_id || '').trim()
    const period = String(cleaned.period || '')
      .trim()
      .toUpperCase()
    const timeperiodId = String(cleaned.timeperiod_id || '').trim()
    if (cleaned.date || cleaned.period_date) return cleaned
    if (!year) return cleaned
    if (timeperiodId && /^\d{1,2}$/.test(timeperiodId)) {
      const m = Number(timeperiodId)
      if (m >= 1 && m <= 12) {
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
        return cleaned
      }
    }
    if (period === 'JAN-MAR') cleaned.date = `${year}-01-01`
    else if (period === 'APR-JUN') cleaned.date = `${year}-04-01`
    else if (period === 'JUL-SEP') cleaned.date = `${year}-07-01`
    else if (period === 'OCT-DEC') cleaned.date = `${year}-10-01`
    else if (period === 'ANNUAL') cleaned.date = `${year}-01-01`
    else cleaned.date = `${year}-01-01`
    return cleaned
  })
}

const _USDA_SLAUGHTER_VALID_ROW_TYPES = new Set(['d'])
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanUsdaSlaughterHtmlResidue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.filter((row) => {
    const rowType = String(row.row_type || '').trim()
    if (!rowType) return true
    return _USDA_SLAUGHTER_VALID_ROW_TYPES.has(rowType)
  })
}

const _STATCAN_SURVEY_MONTH: Record<string, string> = {
  'january to june': '01',
  'july to december': '07',
  'at january 1': '01',
  'at july 1': '07',
  annual: '01'
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanStatcanSurveyDate(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.date) return cleaned
    const refDate = String(cleaned.REF_DATE || cleaned.ref_date || '').trim()
    const surveyDate = String(cleaned.Survey_date || cleaned.survey_date || '')
      .trim()
      .toLowerCase()
    if (!refDate) return cleaned
    const year = refDate.match(/^\d{4}/)?.[0]
    if (!year) return cleaned
    const month = _STATCAN_SURVEY_MONTH[surveyDate]
    if (month) {
      cleaned.date = `${year}-${month}-01`
    } else if (/^\d{4}-\d{2}$/.test(refDate)) {
      cleaned.date = `${refDate}-01`
    } else if (/^\d{4}$/.test(refDate)) {
      cleaned.date = `${refDate}-01-01`
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanUsdaDairyCowsState(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.value !== null && cleaned.value !== undefined) {
      const n = Number(String(cleaned.value).replace(/,/g, ''))
      cleaned.value = isNaN(n) ? 0 : n
    }
    if (typeof cleaned.year === 'string') {
      cleaned.year = cleaned.year.trim()
    }
    if (!cleaned.date && cleaned.year) {
      cleaned.date = `${cleaned.year}-01-01`
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanUsdaDairySituation(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.Value !== null && cleaned.Value !== undefined) {
      const n = Number(String(cleaned.Value).replace(/,/g, ''))
      cleaned.Value = isNaN(n) ? 0 : n
    }
    if (cleaned.value !== null && cleaned.value !== undefined && cleaned.value !== cleaned.Value) {
      const n = Number(String(cleaned.value).replace(/,/g, ''))
      cleaned.value = isNaN(n) ? 0 : n
    }
    if (typeof cleaned.timeperiod_id === 'string') {
      cleaned.timeperiod_id = cleaned.timeperiod_id.trim()
    }
    if (!cleaned.date && cleaned.year_id) {
      const year = String(cleaned.year_id).trim()
      const tp = String(cleaned.timeperiod_id || '').trim()
      if (/^\d{1,2}$/.test(tp)) {
        const m = Number(tp)
        if (m >= 1 && m <= 12) {
          cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
          return cleaned
        }
      }
      cleaned.date = `${year}-01-01`
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _castUsdaTextNumber(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    for (const key of ['amount', 'value', 'Value']) {
      if (cleaned[key] !== null && cleaned[key] !== undefined) {
        const n = Number(String(cleaned[key]).replace(/,/g, ''))
        cleaned[key] = isNaN(n) ? 0 : n
      }
    }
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
        cleaned.date = `${year}-01-01`
      }
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanInacPrecios(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (typeof cleaned.variacao === 'string') {
      const s = cleaned.variacao.replace(/[%\s]/g, '').replace(',', '.')
      cleaned.variacao = Number(s) || 0
    }
    if (typeof cleaned.variacion === 'string') {
      const s = cleaned.variacion.replace(/[%\s]/g, '').replace(',', '.')
      cleaned.variacion = Number(s) || 0
    }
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

const _EURO_MONTH_PERIOD: Record<string, number> = {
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
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanEuroMonthPeriod(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.date) return cleaned
    const mp = String(cleaned.month_period || '')
      .trim()
      .toLowerCase()
    const year = cleaned.year
    if (!mp || !year) return cleaned
    const firstMonth = mp.split(/[-\s]/, 1)[0]
    const month = _EURO_MONTH_PERIOD[firstMonth]
    if (month) {
      cleaned.date = `${year}-${String(month).padStart(2, '0')}-01`
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanEuroAnnualToDate(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    if (cleaned.date) return cleaned
    if (cleaned.period && /^\d{4}-\d{2}/.test(String(cleaned.period))) {
      cleaned.date = String(cleaned.period).substring(0, 10) + '-01'
      return cleaned
    }
    if (cleaned.year) {
      cleaned.date = `${cleaned.year}-01-01`
    }
    return cleaned
  })
}

const _NASS_MONTH_MAP: Record<string, number> = {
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
const _NASS_QUARTER_MAP: Record<string, number> = {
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
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanNassValue(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    // P3 列名归一化（小写+NFD）：接口返回键为 value，兼容旧大写 Value
    const nassValue = cleaned.Value ?? cleaned.value
    if (typeof nassValue === 'string') {
      const stripped = nassValue.replace(/,/g, '').trim()
      const n = Number(stripped)
      cleaned.Value = isNaN(n) ? 0 : n
    } else if (nassValue === null || nassValue === undefined) {
      cleaned.Value = 0
    }
    const year = String(cleaned.year || '').trim()
    if (!cleaned.date && year) {
      const freq = String(cleaned.freq_desc || '')
        .trim()
        .toUpperCase()
      const ref = String(cleaned.reference_period_desc || '')
        .trim()
        .toUpperCase()
      if (freq === 'ANNUAL' || ref === 'YEAR' || ref === 'MARKETING YEAR') {
        cleaned.date = `${year}-01-01`
      } else if (freq === 'MONTHLY' && _NASS_MONTH_MAP[ref]) {
        const m = _NASS_MONTH_MAP[ref]
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
      } else if (freq === 'POINT IN TIME' && _NASS_QUARTER_MAP[ref]) {
        const m = _NASS_QUARTER_MAP[ref]
        cleaned.date = `${year}-${String(m).padStart(2, '0')}-01`
      } else {
        cleaned.date = `${year}-01-01`
      }
    }
    return cleaned
  })
}

const _FAO_ELEMENT_MAP: Record<string, string> = {
  'Producer Price (USD/tonne)': 'usd',
  'Producer Price (LCU/tonne)': 'lcu',
  'Producer Price (SLC/tonne)': 'slc',
  'Producer Price Index (2014-2016 = 100)': 'index'
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanFaoElement(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    const elem = String(cleaned.element || '').trim()
    const norm = _FAO_ELEMENT_MAP[elem]
    if (norm) {
      cleaned.normalized_element = norm
    }
    if (!cleaned.date) {
      const year = String(cleaned.year || '').trim()
      if (year) {
        cleaned.date = `${year}-01-01`
      }
    }
    if (typeof cleaned.value === 'string') {
      const n = Number(cleaned.value)
      cleaned.value = isNaN(n) ? 0 : n
    }
    return cleaned
  })
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanInacExportacionEvolucion(rows: Record<string, any>[]): Record<string, any>[] {
  const now = new Date()
  const currentYear = now.getFullYear()
  const currentMonth = now.getMonth() + 1
  return rows.filter((row) => {
    const ano = Number(row.ano || 0)
    const mes = Number(row.mes || 0)
    const total = Number(row.total_usd_mil || 0)
    if (ano > currentYear || (ano === currentYear && mes > currentMonth)) {
      if (total === 0) return false
    }
    return true
  })
}

// P3 根因修复（缺口2）：键全部翻为后端 normalize_column_name 的产出（小写+去重音，保留 _/空格/斜杠/括号/%）。
// 与 column_normalization_map.txt 权威映射逐字核对；注意 Mes/Año -> 'mes/ano'（o 非 i）。
const _ARG_MAGYP_COLUMN_MAP: Record<string, string> = {
  'transformacion / faena total pais (cabezas)': 'faena_total_cabezas',
  'transformacion / % hembras': 'pct_hembras',
  'transformacion / produccion    (en miles de toneladas res con hueso)': 'produccion_miles_ton',
  'transformacion / produccion (en miles de toneladas res con hueso)': 'produccion_miles_ton',
  'transformacion / peso promedio res': 'peso_promedio_res',
  'clasificacion por sexo y edad / vaquillonas': 'vaquillonas',
  'clasificacion por sexo y edad / vacas': 'vacas',
  'clasificacion por sexo y edad / mej': 'mej',
  'clasificacion por sexo y edad / novillitos': 'novillitos',
  'clasificacion por sexo y edad / novillos': 'novillos',
  'clasificacion por sexo y edad / toros': 'toros',
  'ternero 160-180 / precio (kgvivo en pesos)': 'ternero_precio_pesos',
  'ternero / precio (kgvivo en pesos)': 'ternero_precio_pesos',
  'liviano hasta 390 kg vivo / precio (kgvivo en pesos)': 'liviano_precio_pesos',
  'novillos / precio (kgvivo en pesos)': 'novillos_precio_pesos',
  'novillos / precio (kg vivo en dolares)': 'novillos_precio_usd',
  'minorista / precio integrado 4 cortes indec [$/kg]': 'minorista_precio_indec',
  'mercado interno / consumo aparente (en miles de toneladas res  c/hueso)':
    'consumo_aparente_miles_ton',
  'mercado interno / consumo per capita (kg./hab.)': 'consumo_per_capita',
  'mercado interno / per capita - promedio movil\n[kg./hab./ano]': 'consumo_per_capita_movil',
  'exportacion de carne vacuna / volumen                 (en toneladas equivalentes  res con hueso)':
    'export_volumen_ton',
  'exportacion de carne vacuna / valor                        (en miles de usd)':
    'export_valor_miles_usd',
  'exportacion de carne vacuna / valor (en miles de usd)': 'export_valor_miles_usd',
  'exportacion de carne vacuna / precio (usd/toneladas res c/hueso)': 'export_precio_usd_ton',
  'mes/ano': 'mes_anio',
  'mes y ano': 'mes_anio',
  periodo: 'periodo',
  periodo_2_es: 'periodo_es',
  argentina: 'argentina',
  'brasil - sp (san pablo)': 'brasil_sp',
  'brasil - mt (rondonopolis)': 'brasil_mt',
  'brasil - ms (tres lagoas)': 'brasil_ms',
  uruguay: 'uruguay',
  paraguay: 'paraguay',
  'ee.uu / novillo choice': 'usa_novillo_choice'
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function _cleanArgMagypColumns(rows: Record<string, any>[]): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const cleaned: Record<string, any> = { ...row }
    for (const [esName, enName] of Object.entries(_ARG_MAGYP_COLUMN_MAP)) {
      if (esName in cleaned) {
        cleaned[`normalized_${enName}`] = cleaned[esName]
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

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 条件导出：Feature Flag 控制是否启用清洗
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
const _noop = (rows: Record<string, any>[]) => rows

export const cleanUsdaSlaughter = ENABLE_CLEANING ? _cleanUsdaSlaughter : _noop
export const castNzSlaughterValues = ENABLE_CLEANING ? _castNzSlaughterValues : _noop
export const castFaoPriceValue = ENABLE_CLEANING ? _castFaoPriceValue : _noop
export const fixEuroCattleHerds = ENABLE_CLEANING ? _fixEuroCattleHerds : _noop
export const castArgSlaughterValues = ENABLE_CLEANING ? _castArgSlaughterValues : _noop
export const cleanInacWeeklySlaughter = ENABLE_CLEANING ? _cleanInacWeeklySlaughter : _noop
export const cleanInacWeeklyDressing = ENABLE_CLEANING ? _cleanInacWeeklyDressing : _noop
export const cleanBrazilIbgePeriod = ENABLE_CLEANING ? _cleanBrazilIbgePeriod : _noop
export const cleanNzLivestockYear = ENABLE_CLEANING ? _cleanNzLivestockYear : _noop
export const cleanUsdaDairyPeriod = ENABLE_CLEANING ? _cleanUsdaDairyPeriod : _noop
export const cleanUsdaSlaughterHtmlResidue = ENABLE_CLEANING
  ? _cleanUsdaSlaughterHtmlResidue
  : _noop
export const cleanStatcanSurveyDate = ENABLE_CLEANING ? _cleanStatcanSurveyDate : _noop
export const castMagypValues = ENABLE_CLEANING ? _castArgSlaughterValues : _noop
export const cleanUsdaDairyCowsState = ENABLE_CLEANING ? _cleanUsdaDairyCowsState : _noop
export const cleanUsdaDairySituation = ENABLE_CLEANING ? _cleanUsdaDairySituation : _noop
export const castUsdaTextNumber = ENABLE_CLEANING ? _castUsdaTextNumber : _noop
export const cleanInacPrecios = ENABLE_CLEANING ? _cleanInacPrecios : _noop
export const cleanEuroMonthPeriod = ENABLE_CLEANING ? _cleanEuroMonthPeriod : _noop
export const cleanEuroAnnualToDate = ENABLE_CLEANING ? _cleanEuroAnnualToDate : _noop
export const cleanNassValue = ENABLE_CLEANING ? _cleanNassValue : _noop
export const cleanFaoElement = ENABLE_CLEANING ? _cleanFaoElement : _noop
export const cleanInacExportacionEvolucion = ENABLE_CLEANING
  ? _cleanInacExportacionEvolucion
  : _noop
export const cleanArgMagypColumns = ENABLE_CLEANING ? _cleanArgMagypColumns : _noop
export const ARG_MAGYP_COLUMNS: Record<string, string> = _ARG_MAGYP_COLUMN_MAP

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 通用清洗调度（保持接口兼容）
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export interface CleaningRule {
  sourceDb: string
  tableName: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  cleaner: (rows: Record<string, any>[]) => Record<string, any>[]
}

export const CLEANING_RULES: CleaningRule[] = ENABLE_CLEANING
  ? [
      { sourceDb: 'usa', tableName: 'usda_livestock_slaughter', cleaner: _cleanUsdaSlaughter },
      {
        sourceDb: 'new_zealand',
        tableName: 'nz_weekly_slaughter',
        cleaner: _castNzSlaughterValues
      },
      { sourceDb: 'fao', tableName: 'fao_prices', cleaner: _castFaoPriceValue },
      {
        sourceDb: 'argentina',
        tableName: 'magyp_cattle_slaughter',
        cleaner: _castArgSlaughterValues
      },
      {
        sourceDb: 'uruguay',
        tableName: 'inac_weekly_slaughter_bovinos',
        cleaner: _cleanInacWeeklySlaughter
      },
      {
        sourceDb: 'uruguay',
        tableName: 'inac_weekly_dressing_dcp3_bdd',
        cleaner: _cleanInacWeeklyDressing
      },
      { sourceDb: 'brazil', tableName: 'ibge_slaughter_monthly', cleaner: _cleanBrazilIbgePeriod },
      { sourceDb: 'brazil', tableName: 'ibge_slaughter_state', cleaner: _cleanBrazilIbgePeriod },
      { sourceDb: 'new_zealand', tableName: 'nz_livestock', cleaner: _cleanNzLivestockYear },
      { sourceDb: 'usa', tableName: 'usda_dairy_annual', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_dairy_milk_prod', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_dairy_milk_supply', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_dairy_product_supply', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_dairy_situation', cleaner: _cleanUsdaDairySituation },
      { sourceDb: 'usa', tableName: 'usda_meat_stats', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_meat_supply', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_livestock_prices', cleaner: _cleanUsdaDairyPeriod },
      { sourceDb: 'usa', tableName: 'usda_wholesale_prices', cleaner: _cleanUsdaDairyPeriod },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_cattle_commercial',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_cattle_fi',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_calves_commercial',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_avg_dressed_weight',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_avg_live_weight',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_pct_change',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_red_meat_comm',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_red_meat_prod',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_red_meat_prod_state',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_hogs_fi',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_slaughter_sheep_fi',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_all_inventory',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_calf_crop',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      { sourceDb: 'usa', tableName: 'usda_cattle_cows', cleaner: _cleanUsdaSlaughterHtmlResidue },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_heifers',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_inshipments',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_inventory',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_marketings',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      {
        sourceDb: 'usa',
        tableName: 'usda_cattle_operations',
        cleaner: _cleanUsdaSlaughterHtmlResidue
      },
      { sourceDb: 'usa', tableName: 'usda_cattle_steers', cleaner: _cleanUsdaSlaughterHtmlResidue },
      {
        sourceDb: 'canada',
        tableName: 'cattle_inventory',
        cleaner: _cleanStatcanSurveyDate
      },
      {
        sourceDb: 'canada',
        tableName: 'cattle_supply_disp',
        cleaner: _cleanStatcanSurveyDate
      },
      {
        sourceDb: 'canada',
        tableName: 'livestock_value_head',
        cleaner: _cleanStatcanSurveyDate
      },
      {
        sourceDb: 'canada',
        tableName: 'statcan_hog_carcass_grades',
        cleaner: _cleanStatcanSurveyDate
      },
      {
        sourceDb: 'canada',
        tableName: 'statcan_sheep_supply_disp',
        cleaner: _cleanStatcanSurveyDate
      },
      { sourceDb: 'canada', tableName: 'statcan_hog_stats', cleaner: _cleanStatcanSurveyDate },
      {
        sourceDb: 'canada',
        tableName: 'farm_prices',
        cleaner: _cleanStatcanSurveyDate
      },
      { sourceDb: 'canada', tableName: 'statcan_crop_acreage', cleaner: _cleanStatcanSurveyDate },
      { sourceDb: 'canada', tableName: 'statcan_seed_crush', cleaner: _cleanStatcanSurveyDate },
      { sourceDb: 'usa', tableName: 'usda_dairy_cows_state', cleaner: _cleanUsdaDairyCowsState },
      { sourceDb: 'usa', tableName: 'usda_feeder_supply', cleaner: _castUsdaTextNumber },
      { sourceDb: 'usa', tableName: 'usda_heifers_herd', cleaner: _castUsdaTextNumber },
      { sourceDb: 'usa', tableName: 'usda_cattle_feeding', cleaner: _castUsdaTextNumber },
      { sourceDb: 'uruguay', tableName: 'inac_precios', cleaner: _cleanInacPrecios },
      { sourceDb: 'europe', tableName: 'euro_slaughter', cleaner: _cleanEuroMonthPeriod },
      { sourceDb: 'europe', tableName: 'euro_meat_prod', cleaner: _cleanEuroAnnualToDate },
      { sourceDb: 'europe', tableName: 'euro_milk', cleaner: _cleanEuroAnnualToDate },
      { sourceDb: 'europe', tableName: 'euro_cattle_herds_v2', cleaner: _cleanEuroAnnualToDate },
      { sourceDb: 'usa', tableName: 'nass_cattle_data', cleaner: _cleanNassValue },
      { sourceDb: 'fao', tableName: 'fao_prices', cleaner: _cleanFaoElement },
      {
        sourceDb: 'uruguay',
        tableName: 'inac_exportacion_evolucion',
        cleaner: _cleanInacExportacionEvolucion
      },
      {
        sourceDb: 'argentina',
        tableName: 'magyp_industry_indicators',
        cleaner: _cleanArgMagypColumns
      },
      { sourceDb: 'argentina', tableName: 'magyp_cattle_price', cleaner: _cleanArgMagypColumns },
      { sourceDb: 'argentina', tableName: 'magyp_monthly_summary', cleaner: _cleanArgMagypColumns },
      { sourceDb: 'argentina', tableName: 'magyp_cattle_slaughter', cleaner: _cleanArgMagypColumns }
    ]
  : []

export function applyCleaning(
  sourceDb: string,
  tableName: string,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  rows: Record<string, any>[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Record<string, any>[] {
  if (!ENABLE_CLEANING) return rows
  const rule = CLEANING_RULES.find((r) => r.sourceDb === sourceDb && r.tableName === tableName)
  return rule ? rule.cleaner(rows) : rows
}
