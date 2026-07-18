import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 通过 mock import.meta.env 来启用清洗 ──
// data-cleaner 内部在模块顶层判断 ENABLE_CLEANING，必须 mock 后再动态导入

vi.mock('@/utils/cattle-global/data-cleaner', async () => {
  // 强制启用清洗
  vi.stubEnv('VITE_ENABLE_FRONTEND_CLEANING', 'true')
  const actual = await vi.importActual<typeof import('@/utils/cattle-global/data-cleaner')>(
    '@/utils/cattle-global/data-cleaner'
  )
  return actual
})

// ── 因为 data-cleaner 在模块顶层读取 env，vitest 环境变量在测试运行前注入 ──
// 直接在测试中 import 即可（vitest 会自动在加载前应用 stubEnv）

import {
  cleanUsdaSlaughter,
  castNzSlaughterValues,
  castFaoPriceValue,
  fixEuroCattleHerds,
  castArgSlaughterValues,
  cleanInacWeeklySlaughter,
  cleanBrazilIbgePeriod,
  cleanNzLivestockYear,
  cleanUsdaDairyPeriod,
  cleanUsdaSlaughterHtmlResidue,
  cleanStatcanSurveyDate,
  cleanUsdaDairyCowsState,
  cleanUsdaDairySituation,
  castUsdaTextNumber,
  cleanInacPrecios,
  cleanEuroMonthPeriod,
  cleanEuroAnnualToDate,
  cleanNassValue,
  cleanFaoElement,
  cleanInacExportacionEvolucion,
  cleanArgMagypColumns,
  applyCleaning,
  CLEANING_RULES,
  ARG_MAGYP_COLUMNS
} from '@/utils/cattle-global/data-cleaner'

// ── cleanUsdaSlaughter ────────────────────────────────────────────────────────

describe('cleanUsdaSlaughter', () => {
  it('should keep rows with valid numeric value in column "1"', () => {
    const rows = [
      { '1': '12345', t: null },
      { '1': null, t: '67890' },
      { '1': 'abc', t: null }
    ]
    const result = cleanUsdaSlaughter(rows)
    expect(result).toHaveLength(2)
    expect(result[0]['1']).toBe('12345')
    expect(result[1].t).toBe('67890')
  })

  it('should keep rows without value/t column (no filter applied)', () => {
    const rows = [{ other: 'data' }, { name: 'test' }]
    const result = cleanUsdaSlaughter(rows)
    expect(result).toHaveLength(2)
  })

  it('should filter out NaN values', () => {
    const rows = [{ '1': 'not-a-number' }]
    const result = cleanUsdaSlaughter(rows)
    expect(result).toHaveLength(0)
  })

  it('should handle empty array', () => {
    expect(cleanUsdaSlaughter([])).toEqual([])
  })
})

// ── castNzSlaughterValues ─────────────────────────────────────────────────────

describe('castNzSlaughterValues', () => {
  it('should cast numeric fields to numbers', () => {
    const rows = [
      { thisperiod: '1234', lastperiod: '1100', thiscumulative: '5000', lastcumulative: '4500' }
    ]
    const result = castNzSlaughterValues(rows)
    expect(result[0].thisperiod).toBe(1234)
    expect(result[0].lastperiod).toBe(1100)
    expect(result[0].thiscumulative).toBe(5000)
    expect(result[0].lastcumulative).toBe(4500)
  })

  it('should default invalid values to 0', () => {
    const rows = [{ thisperiod: 'abc', lastperiod: null, thiscumulative: undefined }]
    const result = castNzSlaughterValues(rows)
    expect(result[0].thisperiod).toBe(0)
    expect(result[0].lastperiod).toBe(0)
    expect(result[0].thiscumulative).toBe(0)
  })
})

// ── castFaoPriceValue ─────────────────────────────────────────────────────────

describe('castFaoPriceValue', () => {
  it('should cast value to number', () => {
    const rows = [{ value: '123.45', area: 'Brazil' }]
    const result = castFaoPriceValue(rows)
    expect(result[0].value).toBe(123.45)
    expect(result[0].area).toBe('Brazil')
  })

  it('should default invalid value to 0', () => {
    const rows = [{ value: 'N/A' }]
    const result = castFaoPriceValue(rows)
    expect(result[0].value).toBe(0)
  })
})

// ── fixEuroCattleHerds ────────────────────────────────────────────────────────

describe('fixEuroCattleHerds', () => {
  it('should filter rows missing geo and animals', () => {
    const rows = [
      { geo: 'DE', animals: 'Cattle', value: 1000 },
      { geo: null, animals: null, value: 500 },
      { geo: 'FR', animals: 'Cattle', value: null }
    ]
    const result = fixEuroCattleHerds(rows)
    // row 1: has geo + animals + value → kept
    // row 2: no geo and no animals → removed
    // row 3: has geo + animals but value null → removed
    expect(result).toHaveLength(1)
    expect(result[0].value).toBe(1000)
  })

  it('should cast value to number', () => {
    const rows = [{ geo: 'DE', animals: 'Cattle', value: '2000' }]
    const result = fixEuroCattleHerds(rows)
    expect(result[0].value).toBe(2000)
  })
})

// ── castArgSlaughterValues ────────────────────────────────────────────────────

describe('castArgSlaughterValues', () => {
  it('should preserve id/row_hash/crawled_at fields as-is', () => {
    const rows = [{ id: 1, row_hash: 'abc', crawled_at: '2024-01-01', period: '2024-Q1', faena: '1000' }]
    const result = castArgSlaughterValues(rows)
    expect(result[0].id).toBe(1)
    expect(result[0].row_hash).toBe('abc')
    expect(result[0].crawled_at).toBe('2024-01-01')
    expect(result[0].period).toBe('2024-Q1')
  })

  it('should cast numeric fields to numbers', () => {
    const rows = [{ faena: '5000', peso: '250.5' }]
    const result = castArgSlaughterValues(rows)
    expect(result[0].faena).toBe(5000)
    expect(result[0].peso).toBe(250.5)
  })

  it('should default null/undefined numeric fields to 0', () => {
    const rows = [{ faena: null, peso: undefined }]
    const result = castArgSlaughterValues(rows)
    expect(result[0].faena).toBe(0)
    expect(result[0].peso).toBe(0)
  })
})

// ── cleanInacWeeklySlaughter ──────────────────────────────────────────────────

describe('cleanInacWeeklySlaughter', () => {
  it('should keep rows with valid start_date format', () => {
    const rows = [
      { start_date: '2024-01-15', value: 100 },
      { start_date: '2024-12-31', value: 200 }
    ]
    const result = cleanInacWeeklySlaughter(rows)
    expect(result).toHaveLength(2)
  })

  it('should filter out rows with invalid start_date', () => {
    const rows = [
      { start_date: '2024-01-15' },
      { start_date: '' },
      { start_date: 'invalid' }
    ]
    const result = cleanInacWeeklySlaughter(rows)
    expect(result).toHaveLength(1)
  })
})

// ── cleanBrazilIbgePeriod ─────────────────────────────────────────────────────

describe('cleanBrazilIbgePeriod', () => {
  it('should normalize "1º trimestre 2024" to "2024-Q1"', () => {
    const rows = [{ period: '1º trimestre 2024' }]
    const result = cleanBrazilIbgePeriod(rows)
    expect(result[0].period).toBe('2024-Q1')
  })

  it('should normalize "3° trimestre 2023" to "2023-Q3"', () => {
    const rows = [{ trimestre: '3° trimestre 2023' }]
    const result = cleanBrazilIbgePeriod(rows)
    expect(result[0].trimestre).toBe('2023-Q3')
  })

  it('should handle multiple period key variants', () => {
    const rows = [{ Periodo: '2ª trimestre 2024' }]
    const result = cleanBrazilIbgePeriod(rows)
    expect(result[0].Periodo).toBe('2024-Q2')
  })

  it('should not modify non-matching values', () => {
    const rows = [{ period: '2024-01-01' }]
    const result = cleanBrazilIbgePeriod(rows)
    expect(result[0].period).toBe('2024-01-01')
  })
})

// ── cleanNzLivestockYear ──────────────────────────────────────────────────────

describe('cleanNzLivestockYear', () => {
  it('should extract 4-digit year from string', () => {
    const rows = [{ year: '2023-24', value: 100 }]
    const result = cleanNzLivestockYear(rows)
    expect(result[0].year).toBe('2023')
  })

  it('should not modify numeric year', () => {
    const rows = [{ year: 2023 }]
    const result = cleanNzLivestockYear(rows)
    expect(result[0].year).toBe(2023)
  })

  it('should keep string without year unchanged', () => {
    const rows = [{ year: 'unknown' }]
    const result = cleanNzLivestockYear(rows)
    expect(result[0].year).toBe('unknown')
  })
})

// ── cleanUsdaDairyPeriod ──────────────────────────────────────────────────────

describe('cleanUsdaDairyPeriod', () => {
  it('should set date from year_id and timeperiod_id', () => {
    const rows = [{ year_id: '2024', period: '', timeperiod_id: '3' }]
    const result = cleanUsdaDairyPeriod(rows)
    expect(result[0].date).toBe('2024-03-01')
  })

  it('should set date for JAN-MAR period', () => {
    const rows = [{ year_id: '2024', period: 'JAN-MAR', timeperiod_id: '' }]
    const result = cleanUsdaDairyPeriod(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should set date for OCT-DEC period', () => {
    const rows = [{ year_id: '2024', period: 'OCT-DEC', timeperiod_id: '' }]
    const result = cleanUsdaDairyPeriod(rows)
    expect(result[0].date).toBe('2024-10-01')
  })

  it('should set date for ANNUAL period', () => {
    const rows = [{ year_id: '2024', period: 'ANNUAL', timeperiod_id: '' }]
    const result = cleanUsdaDairyPeriod(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should not overwrite existing date', () => {
    const rows = [{ year_id: '2024', period: 'ANNUAL', date: '2024-06-15' }]
    const result = cleanUsdaDairyPeriod(rows)
    expect(result[0].date).toBe('2024-06-15')
  })
})

// ── cleanUsdaSlaughterHtmlResidue ─────────────────────────────────────────────

describe('cleanUsdaSlaughterHtmlResidue', () => {
  it('should keep rows with row_type "d"', () => {
    const rows = [{ row_type: 'd', value: 100 }]
    const result = cleanUsdaSlaughterHtmlResidue(rows)
    expect(result).toHaveLength(1)
  })

  it('should filter out rows with row_type "h" (header/html residue)', () => {
    const rows = [
      { row_type: 'd', value: 100 },
      { row_type: 'h', value: 200 },
      { row_type: '', value: 300 }
    ]
    const result = cleanUsdaSlaughterHtmlResidue(rows)
    // row_type 'd' → kept (in valid set)
    // row_type 'h' → filtered (not in valid set)
    // row_type ''  → kept (falsy rowType → return true)
    expect(result).toHaveLength(2)
    expect(result[0].row_type).toBe('d')
    expect(result[1].row_type).toBe('')
  })

  it('should keep rows without row_type', () => {
    const rows = [{ value: 100 }]
    const result = cleanUsdaSlaughterHtmlResidue(rows)
    expect(result).toHaveLength(1)
  })
})

// ── cleanStatcanSurveyDate ────────────────────────────────────────────────────

describe('cleanStatcanSurveyDate', () => {
  it('should set date for "At January 1" survey', () => {
    const rows = [{ REF_DATE: '2024', Survey_date: 'At January 1' }]
    const result = cleanStatcanSurveyDate(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should set date for "At July 1" survey', () => {
    const rows = [{ REF_DATE: '2024', Survey_date: 'At July 1' }]
    const result = cleanStatcanSurveyDate(rows)
    expect(result[0].date).toBe('2024-07-01')
  })

  it('should set date for "january to june" survey', () => {
    const rows = [{ REF_DATE: '2024', Survey_date: 'January to June' }]
    const result = cleanStatcanSurveyDate(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should not overwrite existing date', () => {
    const rows = [{ REF_DATE: '2024', Survey_date: 'At January 1', date: '2023-06-15' }]
    const result = cleanStatcanSurveyDate(rows)
    expect(result[0].date).toBe('2023-06-15')
  })
})

// ── cleanUsdaDairyCowsState ───────────────────────────────────────────────────

describe('cleanUsdaDairyCowsState', () => {
  it('should cast comma-separated value to number', () => {
    const rows = [{ value: '1,234,567', year: '2024' }]
    const result = cleanUsdaDairyCowsState(rows)
    expect(result[0].value).toBe(1234567)
  })

  it('should set date from year if missing', () => {
    const rows = [{ value: '5000', year: '2024' }]
    const result = cleanUsdaDairyCowsState(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should not overwrite existing date', () => {
    const rows = [{ value: '5000', year: '2024', date: '2024-06-15' }]
    const result = cleanUsdaDairyCowsState(rows)
    expect(result[0].date).toBe('2024-06-15')
  })
})

// ── cleanInacPrecios ──────────────────────────────────────────────────────────

describe('cleanInacPrecios', () => {
  it('should strip % and convert variacao to number', () => {
    const rows = [{ variacao: '12.5%' }]
    const result = cleanInacPrecios(rows)
    expect(result[0].variacao).toBe(12.5)
  })

  it('should handle comma as decimal separator', () => {
    const rows = [{ variacao: '12,5%' }]
    const result = cleanInacPrecios(rows)
    expect(result[0].variacao).toBe(12.5)
  })

  it('should cast comma-separated numeric strings', () => {
    const rows = [{ precio_actual: '1,234.56' }]
    const result = cleanInacPrecios(rows)
    expect(result[0].precio_actual).toBe(1234.56)
  })
})

// ── cleanNassValue ────────────────────────────────────────────────────────────

describe('cleanNassValue', () => {
  it('should strip commas from Value string', () => {
    const rows = [{ Value: '86,662,000', year: '2024', freq_desc: 'ANNUAL', reference_period_desc: 'YEAR' }]
    const result = cleanNassValue(rows)
    expect(result[0].Value).toBe(86662000)
  })

  it('should set date for ANNUAL frequency', () => {
    const rows = [{ Value: '5000', year: '2024', freq_desc: 'ANNUAL', reference_period_desc: '' }]
    const result = cleanNassValue(rows)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should set date for MONTHLY frequency', () => {
    const rows = [{ Value: '5000', year: '2024', freq_desc: 'MONTHLY', reference_period_desc: 'MAR' }]
    const result = cleanNassValue(rows)
    expect(result[0].date).toBe('2024-03-01')
  })

  it('should default null Value to 0', () => {
    const rows = [{ Value: null, year: '2024', freq_desc: 'ANNUAL', reference_period_desc: 'YEAR' }]
    const result = cleanNassValue(rows)
    expect(result[0].Value).toBe(0)
  })
})

// ── cleanFaoElement ───────────────────────────────────────────────────────────

describe('cleanFaoElement', () => {
  it('should normalize Producer Price (USD/tonne) to usd', () => {
    const rows = [{ element: 'Producer Price (USD/tonne)', year: '2024', value: '1200' }]
    const result = cleanFaoElement(rows)
    expect(result[0].normalized_element).toBe('usd')
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should normalize Producer Price Index', () => {
    const rows = [{ element: 'Producer Price Index (2014-2016 = 100)', year: '2024' }]
    const result = cleanFaoElement(rows)
    expect(result[0].normalized_element).toBe('index')
  })

  it('should cast value to number', () => {
    const rows = [{ element: 'Unknown', year: '2024', value: '123.45' }]
    const result = cleanFaoElement(rows)
    expect(result[0].value).toBe(123.45)
  })
})

// ── cleanArgMagypColumns ──────────────────────────────────────────────────────

describe('cleanArgMagypColumns', () => {
  it('should normalize Spanish column names', () => {
    const rows = [
      { 'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1,200,000', period: '2024-01' }
    ]
    const result = cleanArgMagypColumns(rows)
    expect(result[0].normalized_faena_total_cabezas).toBe(1200000)
  })

  it('should keep period columns as-is', () => {
    // The map key is 'Periodo' (capital P), not 'period'
    const rows = [
      { 'Mes/Año': 'Enero 2024', Periodo: '2024-01' }
    ]
    const result = cleanArgMagypColumns(rows)
    expect(result[0].normalized_mes_anio).toBe('Enero 2024')
    expect(result[0].normalized_periodo).toBe('2024-01')
  })

  it('should handle empty rows', () => {
    expect(cleanArgMagypColumns([])).toEqual([])
  })
})

// ── applyCleaning (integration) ───────────────────────────────────────────────

describe('applyCleaning', () => {
  it('should apply matching cleaning rule', () => {
    const rows = [{ '1': '12345' }, { '1': 'abc' }]
    const result = applyCleaning('usa', 'usda_livestock_slaughter', rows)
    expect(result).toHaveLength(1)
  })

  it('should pass through when no rule matches', () => {
    const rows = [{ value: 100 }]
    const result = applyCleaning('unknown', 'unknown_table', rows)
    expect(result).toEqual(rows)
  })

  it('should pass through for unknown sourceDb/tableName', () => {
    const rows = [{ value: 100 }]
    const result = applyCleaning('nonexistent', 'nonexistent', rows)
    expect(result).toEqual(rows)
  })
})

// ── ARG_MAGYP_COLUMNS ─────────────────────────────────────────────────────────

describe('ARG_MAGYP_COLUMNS', () => {
  it('should export column map', () => {
    expect(ARG_MAGYP_COLUMNS).toBeDefined()
    expect(ARG_MAGYP_COLUMNS['TRANSFORMACIÓN / Faena Total País (Cabezas)']).toBe('faena_total_cabezas')
    expect(ARG_MAGYP_COLUMNS['NOVILLOS / Precio (KgVivo en Pesos)']).toBe('novillos_precio_pesos')
  })
})
