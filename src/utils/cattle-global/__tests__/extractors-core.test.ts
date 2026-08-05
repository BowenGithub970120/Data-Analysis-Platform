import { describe, it, expect } from 'vitest'
import type { ChartMeta } from '@/types/cattle-global'
import {
  extractKpis,
  extractKpiSparkline,
  extractPriceTrend,
  extractSlaughterProduction,
  extractInventory,
  extractMultiLinePrices,
  extractOhlc,
  extractCalendarHeatmap,
  extractStackedSlaughter,
  extractProductionArea,
  extractDualLine,
  extractTradeFlow,
  _extractComtradePartnersForReporter,
  extractTradePartners,
  extractInventoryByCategory,
  extractInventoryByCountry,
  extractNetTrade,
  extractAusExportByHsCode,
  extractUruguayWeeklyDressing
} from '@/utils/cattle-global/extractors-core'

// ── Helpers ───────────────────────────────────────────────────────────────────

function makeTables(overrides: Record<string, any[]> = {}): Record<string, any[]> {
  return { ...overrides }
}

const defaultMeta: ChartMeta = {
  frequency: '月度',
  source: 'Test',
  unit: 'unit'
}

// ── extractKpis ───────────────────────────────────────────────────────────────

describe('extractKpis', () => {
  it('should return comtrade export KPI for any country with comtrade data', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade: [
        { year: '2024', flow: 'X', value_usd: '5000000' },
        { year: '2023', flow: 'X', value_usd: '4000000' },
        { year: '2024', flow: 'M', value_usd: '1000000' }
      ]
    })
    const kpis = extractKpis('usa', tables)
    const exportKpi = kpis.find((k) => k.label === '出口额')
    expect(exportKpi).toBeDefined()
    expect(exportKpi!.value).toBe(5000000)
    expect(exportKpi!.yoy).toBe(25)
    expect(exportKpi!.trend).toBe('up')
  })

  it('should return empty array for empty tables', () => {
    const kpis = extractKpis('usa', makeTables())
    expect(kpis).toEqual([])
  })

  it('should return Brazil-specific CEPEA price KPI', () => {
    const tables = makeTables({
      cepea_precos: [
        { data: '2024-06-15', brl_arroba: 320 },
        { data: '2024-06-14', brl_arroba: 315 }
      ]
    })
    const kpis = extractKpis('brazil', tables)
    const priceKpi = kpis.find((k) => k.label === '活牛价格' && k.source === 'CEPEA')
    expect(priceKpi).toBeDefined()
  })

  it('should return Argentina-specific MAGYP KPI', () => {
    const tables = makeTables({
      magyp_industry_indicators: [
        {
          period: '2024-06',
          'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1200000',
          'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)': '250'
        }
      ]
    })
    const kpis = extractKpis('argentina', tables)
    expect(kpis.length).toBeGreaterThanOrEqual(2)
  })

  it('should not return Uruguay slaughter KPI (removed)', () => {
    const currentYear = new Date().getFullYear()
    const tables = makeTables({
      inac_faena_bovinos_mensual: [
        { year: currentYear - 1, month: 1, total: '180000' },
        { year: currentYear, month: 6, total: '200000' }
      ]
    })
    const kpis = extractKpis('uruguay', tables)
    const slaughterKpi = kpis.find((k) => k.label === '月度屠宰量')
    expect(slaughterKpi).toBeUndefined()
  })

  it('should cap at 6 KPIs', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade: [
        { year: '2024', flow: 'X', value_usd: '5000000' },
        { year: '2023', flow: 'X', value_usd: '4000000' }
      ],
      magyp_industry_indicators: Array.from({ length: 10 }, (_, i) => ({
        period: `2024-0${i + 1}`,
        'TRANSFORMACIÓN / Faena Total País (Cabezas)': `${1000000 + i * 10000}`,
        'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)': `${200 + i * 5}`
      }))
    })
    const kpis = extractKpis('argentina', tables)
    expect(kpis.length).toBeLessThanOrEqual(6)
  })
})

// ── extractKpiSparkline ───────────────────────────────────────────────────────

describe('extractKpiSparkline', () => {
  it('should return Uruguay slaughter sparkline', () => {
    const tables = makeTables({
      inac_faena_bovinos_mensual: [
        { year: 2023, month: 1, total: '180000' },
        { year: 2023, month: 2, total: '185000' },
        { year: 2024, month: 1, total: '190000' }
      ]
    })
    const spark = extractKpiSparkline('uruguay', tables, 'slaughter')
    expect(spark.length).toBeGreaterThanOrEqual(2)
    expect(spark[0].date).toBeDefined()
    expect(spark[0].value).toBeGreaterThan(0)
  })

  it('should return Brazil price sparkline (last 60)', () => {
    const rows = Array.from({ length: 80 }, (_, i) => ({
      data: `2024-${String(Math.floor(i / 4) + 1).padStart(2, '0')}-${String((i % 28) + 1).padStart(2, '0')}`,
      brl_arroba: 300 + i * 0.5
    }))
    const tables = makeTables({ cepea_precos: rows })
    const spark = extractKpiSparkline('brazil', tables, 'price')
    expect(spark.length).toBeLessThanOrEqual(60)
  })

  it('should return empty for unsupported country', () => {
    const spark = extractKpiSparkline('usa', makeTables(), 'slaughter')
    expect(spark).toEqual([])
  })

  it('should return Argentina slaughter sparkline', () => {
    const tables = makeTables({
      magyp_industry_indicators: [
        {
          period: '2024-01',
          'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1100000'
        },
        {
          period: '2024-02',
          'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1050000'
        }
      ]
    })
    const spark = extractKpiSparkline('argentina', tables, 'slaughter')
    expect(spark.length).toBeGreaterThanOrEqual(2)
  })
})

// ── extractPriceTrend ─────────────────────────────────────────────────────────

describe('extractPriceTrend', () => {
  it('should extract Brazil CEPEA price trend', () => {
    const tables = makeTables({
      cepea_precos: [
        { data: '2024-01-15', brl_arroba: 310 },
        { data: '2024-02-15', brl_arroba: 320 }
      ]
    })
    const trend = extractPriceTrend('brazil', tables)
    expect(trend).toHaveLength(2)
    expect(trend[0].value).toBe(310)
    expect(trend[0].date).toBe('2024-01-15')
  })

  it('should extract Argentina MAGYP price trend', () => {
    const tables = makeTables({
      magyp_cattle_price: [
        { period: '2024-01', 'NOVILLOS / Precio (KgVivo en Pesos)': '1800' },
        { period: '2024-02', 'NOVILLOS / Precio (KgVivo en Pesos)': '1850' }
      ]
    })
    const trend = extractPriceTrend('argentina', tables)
    expect(trend).toHaveLength(2)
    expect(trend[0].value).toBe(1800)
  })

  it('should extract Uruguay INAC price trend (Novillos gordos, En pie)', () => {
    const tables = makeTables({
      inac_precios: [
        {
          year: 2024,
          month: 1,
          categoria: 'Novillos gordos',
          tipo_precio: 'En pie',
          value: '3.85'
        },
        { year: 2024, month: 1, categoria: 'Vacas gordas', tipo_precio: 'En pie', value: '3.20' }
      ]
    })
    const trend = extractPriceTrend('uruguay', tables)
    expect(trend).toHaveLength(1)
    expect(trend[0].value).toBe(3.85)
  })

  it('should extract USA USDA livestock price trend', () => {
    const tables = makeTables({
      usda_livestock_prices: [
        {
          year_id: '2024',
          month_id: '1',
          commodity_desc: 'Cattle',
          attribute_desc: 'Steers, Medium & Large #1',
          amount: '175.50'
        },
        {
          year_id: '2024',
          month_id: '2',
          commodity_desc: 'Cattle',
          attribute_desc: 'Steers, Medium & Large #1',
          amount: '180.25'
        }
      ]
    })
    const trend = extractPriceTrend('usa', tables)
    expect(trend).toHaveLength(2)
    expect(trend[0].value).toBe(175.5)
  })

  it('should return empty for New Zealand (no price data)', () => {
    const trend = extractPriceTrend('new_zealand', makeTables())
    expect(trend).toEqual([])
  })

  it('should return empty for Europe (no price data)', () => {
    const trend = extractPriceTrend('europe', makeTables())
    expect(trend).toEqual([])
  })

  it('should return sorted results', () => {
    const tables = makeTables({
      cepea_precos: [
        { data: '2024-03-15', brl_arroba: 330 },
        { data: '2024-01-15', brl_arroba: 310 },
        { data: '2024-02-15', brl_arroba: 320 }
      ]
    })
    const trend = extractPriceTrend('brazil', tables)
    expect(trend[0].date).toBe('2024-01-15')
    expect(trend[2].date).toBe('2024-03-15')
  })
})

// ── extractSlaughterProduction ────────────────────────────────────────────────

describe('extractSlaughterProduction', () => {
  it('should extract Brazil slaughter data', () => {
    const tables = makeTables({
      ipea_abate12_abqubo12: [
        { refdate: '2024-01', value: '1500000' },
        { refdate: '2024-02', value: '1450000' }
      ]
    })
    const result = extractSlaughterProduction('brazil', tables)
    expect(result).toHaveLength(2)
    expect(result[0].slaughter).toBe(1500000)
    expect(result[0].date).toBe('2024-01-01')
  })

  it('should extract Argentina slaughter with production', () => {
    const tables = makeTables({
      magyp_cattle_slaughter: [
        {
          period: '2024-01',
          'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1200000',
          'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)': '250'
        }
      ]
    })
    const result = extractSlaughterProduction('argentina', tables)
    expect(result).toHaveLength(1)
    expect(result[0].slaughter).toBe(1200000)
    expect(result[0].production).toBe(250000) // * 1000
  })

  it('should extract USA meat supply production', () => {
    const tables = makeTables({
      nass_cattle_data: [],
      usda_meat_supply: [
        {
          year_id: '2024',
          commodity_desc: 'Beef',
          attribute_desc: 'Commercial Production',
          amount: '27000',
          timeperiod_desc: 'Yr Jan-Dec'
        }
      ]
    })
    const result = extractSlaughterProduction('usa', tables)
    expect(result).toHaveLength(1)
    expect(result[0].production).toBe(27000)
  })

  it('should extract Canada slaughter (via AAFC federal slaughter monthly)', () => {
    const tables = makeTables({
      canada_federal_slaughter_monthly: [
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Steers',
          head_count: 800000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Heifers',
          head_count: 700000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Cows',
          head_count: 1000000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Bulls',
          head_count: 400000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Calves',
          head_count: 300000
        }
      ]
    })
    const result = extractSlaughterProduction('canada', tables)
    expect(result).toHaveLength(1)
    // 800000+700000+1000000+400000+300000 = 3200000
    expect(result[0].slaughter).toBe(3200000)
    // 头数级代理：无吨级胴体产量表，production 以联邦检疫屠宰头数近似（meta production.unit='头'，
    // UI 经 slaughterProductionMeta（meta.slaughter，unit='头'）渲染为"头"而非"吨"，与 brazil production:0、
    // uruguay 吨级派生相区分）
    expect(result[0].production).toBe(3200000)
  })

  it('should extract Uruguay slaughter with production (derived)', () => {
    const tables = makeTables({
      inac_faena_bovinos_mensual: [{ year: 2024, month: 1, total: '200000' }],
      inac_faena_peso_especie: [{ year: 2024, month: 1, especie: 'Bovinos', kg_4ta: '250' }]
    })
    const result = extractSlaughterProduction('uruguay', tables)
    expect(result).toHaveLength(1)
    expect(result[0].slaughter).toBe(200000)
    // production = 200000 * 250 / 1000 = 50000
    expect(result[0].production).toBe(50000)
  })
})

// ── extractInventory ──────────────────────────────────────────────────────────

describe('extractInventory', () => {
  it('should extract USA NASS inventory', () => {
    const tables = makeTables({
      nass_cattle_data: [
        {
          year: '2024',
          commodity_desc: 'CATTLE',
          statisticcat_desc: 'INVENTORY',
          agg_level_desc: 'NATIONAL',
          class_desc: 'ALL CLASSES',
          unit_desc: 'HEAD',
          Value: '86,662,000'
        }
      ]
    })
    const result = extractInventory('usa', tables)
    expect(result).toHaveLength(1)
    expect(result[0].inventory).toBe(86662000)
  })

  it('should extract Canada statcan inventory', () => {
    const tables = makeTables({
      statcan_cattle_inventory: [
        {
          GEO: 'Canada',
          Livestock: 'Total cattle',
          REF_DATE: '2024',
          Survey_date: 'At January 1',
          Farm_type: 'On all cattle operations',
          value: '11000000'
        }
      ]
    })
    const result = extractInventory('canada', tables)
    expect(result).toHaveLength(1)
    expect(result[0].inventory).toBe(11000000)
  })

  it('should return empty for Australia (no inventory table)', () => {
    const result = extractInventory('australia', makeTables())
    expect(result).toEqual([])
  })

  it('should extract New Zealand livestock inventory', () => {
    const tables = makeTables({
      nz_livestock: [
        { year: '2024', area: 'Total New Zealand', livestock: 'Beef cattle', value: '3800000' },
        { year: '2024', area: 'Total New Zealand', livestock: 'Dairy cows', value: '4700000' }
      ]
    })
    const result = extractInventory('new_zealand', tables)
    expect(result).toHaveLength(1)
    expect(result[0].inventory).toBe(8500000)
  })
})

// ── extractOhlc ───────────────────────────────────────────────────────────────

describe('extractOhlc', () => {
  it('should extract Brazil B3 futures OHLC data', () => {
    const tables = makeTables({
      b3_bgi_futures: [
        { refdate: '2024-01-15', open: '310.5', high: '315.0', low: '308.0', close: '312.5' },
        { refdate: '2024-01-16', open: '312.5', high: '318.0', low: '311.0', close: '316.0' }
      ]
    })
    const result = extractOhlc('brazil', tables)
    expect(result).toHaveLength(2)
    expect(result[0].open).toBe(310.5)
    expect(result[0].close).toBe(312.5)
  })

  it('should filter out rows without open/close', () => {
    const tables = makeTables({
      b3_bgi_futures: [
        { refdate: '2024-01-15', open: '310.5', high: '315.0', low: '308.0', close: null },
        { refdate: '2024-01-16', open: null, high: '318.0', low: '311.0', close: '316.0' }
      ]
    })
    const result = extractOhlc('brazil', tables)
    expect(result).toHaveLength(0)
  })

  it('should return empty for non-Brazil countries', () => {
    expect(extractOhlc('usa', makeTables())).toEqual([])
    expect(extractOhlc('argentina', makeTables())).toEqual([])
  })
})

// ── extractCalendarHeatmap ────────────────────────────────────────────────────

describe('extractCalendarHeatmap', () => {
  it('should extract Brazil CEPEA heatmap data', () => {
    const tables = makeTables({
      cepea_precos: [
        { data: '2024-01-15', brl_arroba: 310 },
        { data: '2024-02-15', brl_arroba: 320 }
      ]
    })
    const result = extractCalendarHeatmap('brazil', tables)
    expect(result).toHaveLength(2)
    expect(result[0].date).toBe('2024-01-15')
  })

  it('should fall back to price trend for non-Brazil countries', () => {
    const tables = makeTables({
      magyp_cattle_price: [{ period: '2024-01', 'NOVILLOS / Precio (KgVivo en Pesos)': '1800' }]
    })
    const result = extractCalendarHeatmap('argentina', tables)
    // Falls back to extractPriceTrend which converts -01 to -15
    expect(result).toHaveLength(1)
    expect(result[0].date).toBe('2024-01-15')
    expect(result[0].value).toBe(1800)
  })
})

// ── extractStackedSlaughter ───────────────────────────────────────────────────

describe('extractStackedSlaughter', () => {
  it('should extract Argentina stacked slaughter by category', () => {
    const tables = makeTables({
      magyp_cattle_slaughter: [
        {
          period: '2024-01',
          'CLASIFICACIÓN POR SEXO Y EDAD / Vaquillonas': '200000',
          'CLASIFICACIÓN POR SEXO Y EDAD / Vacas': '400000',
          'CLASIFICACIÓN POR SEXO Y EDAD / Novillitos': '150000',
          'CLASIFICACIÓN POR SEXO Y EDAD / Novillos': '350000',
          'CLASIFICACIÓN POR SEXO Y EDAD / Toros': '50000'
        }
      ]
    })
    const result = extractStackedSlaughter('argentina', tables)
    expect(result).toHaveLength(1)
    expect(result[0].categories.Vaquillonas).toBe(200000)
    expect(result[0].categories.Toros).toBe(50000)
  })

  it('should extract Uruguay stacked slaughter', () => {
    const tables = makeTables({
      inac_faena_bovinos_mensual: [
        {
          year: 2024,
          month: 1,
          novillos: '100000',
          vacas: '60000',
          terneros: '20000',
          toros: '5000'
        }
      ]
    })
    const result = extractStackedSlaughter('uruguay', tables)
    expect(result).toHaveLength(1)
    expect(result[0].categories.Novillos).toBe(100000)
  })

  it('should extract Canada federal slaughter stacked by category', () => {
    const tables = makeTables({
      canada_federal_slaughter_monthly: [
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Steers',
          head_count: 800000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Heifers',
          head_count: 700000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Cows',
          head_count: 1000000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Bulls',
          head_count: 400000
        },
        {
          month: '2024-01',
          commodity_en: 'Cattle',
          category_en: 'Calves',
          head_count: 300000
        }
      ]
    })
    const result = extractStackedSlaughter('canada', tables)
    expect(result).toHaveLength(1)
    // 800000+700000+1000000+400000+300000 = 3200000
    expect(result[0].categories['阉牛']).toBe(800000)
    expect(result[0].categories['小母牛']).toBe(700000)
    expect(result[0].categories['母牛']).toBe(1000000)
    expect(result[0].categories['公牛']).toBe(400000)
    expect(result[0].categories['犊牛']).toBe(300000)
  })
})

// ── extractDualLine ───────────────────────────────────────────────────────────

describe('extractDualLine', () => {
  it('should extract slaughter and production lines for Brazil', () => {
    const tables = makeTables({
      ipea_abate12_abqubo12: [
        { refdate: '2024-01', value: '1500000' },
        { refdate: '2024-02', value: '1450000' }
      ]
    })
    const result = extractDualLine('brazil', tables)
    const slaughterLine = result.find((l) => l.name === '屠宰量')
    expect(slaughterLine).toBeDefined()
    expect(slaughterLine!.data).toHaveLength(2)
  })

  it('should include inventory for USA', () => {
    const tables = makeTables({
      usda_meat_supply: [
        {
          year_id: '2024',
          commodity_desc: 'Beef',
          attribute_desc: 'Commercial Production',
          amount: '27000'
        }
      ],
      nass_cattle_data: [
        {
          year: '2024',
          commodity_desc: 'CATTLE',
          statisticcat_desc: 'INVENTORY',
          agg_level_desc: 'NATIONAL',
          class_desc: 'ALL CLASSES',
          unit_desc: 'HEAD',
          Value: '86,662,000'
        }
      ]
    })
    const result = extractDualLine('usa', tables)
    const invLine = result.find((l) => l.name === '存栏量')
    expect(invLine).toBeDefined()
  })

  it('should cap at 3 lines', () => {
    const tables = makeTables({
      magyp_cattle_slaughter: [
        {
          period: '2024-01',
          'TRANSFORMACIÓN / Faena Total País (Cabezas)': '1200000',
          'TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)': '250'
        }
      ]
    })
    const result = extractDualLine('argentina', tables)
    expect(result.length).toBeLessThanOrEqual(3)
  })
})

// ── extractTradeFlow ──────────────────────────────────────────────────────────

describe('extractTradeFlow', () => {
  it('should extract trade flow from comtrade', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade: [
        { year: '2024', flow: 'X', value_usd: '5000000', qty_kg: '1000000' },
        { year: '2024', flow: 'M', value_usd: '1000000', qty_kg: '200000' },
        { year: '2023', flow: 'X', value_usd: '4000000', qty_kg: '800000' }
      ]
    })
    const result = extractTradeFlow('brazil', tables)
    expect(result).toHaveLength(2)
    const y2024 = result.find((r) => r.date === '2024-01-01')
    expect(y2024!.exportValue).toBe(5000000)
    expect(y2024!.importValue).toBe(1000000)
    expect(y2024!.exportVolume).toBe(1000000)
    expect(y2024!.importVolume).toBe(200000)
  })

  it('should return empty when no comtrade data', () => {
    const result = extractTradeFlow('brazil', makeTables())
    expect(result).toEqual([])
  })
})

// ── _extractComtradePartnersForReporter ───────────────────────────────────────

describe('_extractComtradePartnersForReporter', () => {
  it('should extract top 15 partners', () => {
    const partners = Array.from({ length: 20 }, (_, i) => ({
      year: '2024',
      flow: 'X',
      reporter_name: '巴西',
      partner_name_cn: `国家${i + 1}`,
      hs_code: '0201',
      value_usd: `${(20 - i) * 1000000}`
    }))
    const tables = makeTables({ cattle_comtrade__comtrade_trade_by_partner: partners })
    const result = _extractComtradePartnersForReporter(tables, '巴西')
    expect(result.length).toBeLessThanOrEqual(15)
    expect(result[0].value).toBeGreaterThan(result[1].value)
  })

  it('should filter by reporter_name and flow X only', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade_by_partner: [
        {
          flow: 'X',
          reporter_name: '巴西',
          partner_name_cn: '中国',
          hs_code: '0201',
          value_usd: '5000000'
        },
        {
          flow: 'M',
          reporter_name: '巴西',
          partner_name_cn: '阿根廷',
          hs_code: '0201',
          value_usd: '1000000'
        },
        {
          flow: 'X',
          reporter_name: '阿根廷',
          partner_name_cn: '中国',
          hs_code: '0201',
          value_usd: '3000000'
        }
      ]
    })
    const result = _extractComtradePartnersForReporter(tables, '巴西')
    expect(result).toHaveLength(1)
    expect(result[0].name).toBe('中国')
  })

  it('should return empty for missing table', () => {
    const result = _extractComtradePartnersForReporter(makeTables(), '巴西')
    expect(result).toEqual([])
  })
})

// ── extractNetTrade ───────────────────────────────────────────────────────────

describe('extractNetTrade', () => {
  it('should calculate net export (export - import)', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade: [
        { year: '2024', flow: 'X', value_usd: '5000000', qty_kg: '1000000' },
        { year: '2024', flow: 'M', value_usd: '1000000', qty_kg: '200000' }
      ]
    })
    const result = extractNetTrade('brazil', tables)
    expect(result).toHaveLength(1)
    expect(result[0].netExport).toBe(4000000)
  })
})

// ── extractAusExportByHsCode ──────────────────────────────────────────────────

describe('extractAusExportByHsCode', () => {
  it('should extract Australia HS code breakdown', () => {
    const tables = makeTables({
      cattle_comtrade__comtrade_trade: [
        {
          year: '2024',
          reporter_name: '澳大利亚',
          flow: 'X',
          hs_code: '0201',
          hs_name: 'Fresh beef',
          value_usd: '3000000'
        },
        {
          year: '2024',
          reporter_name: '澳大利亚',
          flow: 'X',
          hs_code: '0202',
          hs_name: 'Frozen beef',
          value_usd: '2000000'
        }
      ]
    })
    const result = extractAusExportByHsCode('australia', tables)
    expect(result).toHaveLength(1)
    expect(result[0].categories['Fresh beef']).toBe(3000000)
    expect(result[0].categories['Frozen beef']).toBe(2000000)
  })

  it('should return empty for non-Australia', () => {
    const result = extractAusExportByHsCode('brazil', makeTables())
    expect(result).toEqual([])
  })
})

// ── extractUruguayWeeklyDressing ──────────────────────────────────────────────

describe('extractUruguayWeeklyDressing', () => {
  it('should extract weekly dressing data', () => {
    const tables = makeTables({
      inac_weekly_dressing_dcp3_bdd: [
        {
          year: 2024,
          month: 1,
          category: 'Novillos',
          head_count: '1000',
          yield_4th: '54.5',
          yield_3rd: '52.0'
        },
        {
          year: 2024,
          month: 1,
          category: 'Novillos',
          head_count: '1200',
          yield_4th: '55.0',
          yield_3rd: '52.5'
        },
        {
          year: 2024,
          month: 1,
          category: 'Vacas',
          head_count: '800',
          yield_4th: '50.0',
          yield_3rd: '48.0'
        }
      ]
    })
    const result = extractUruguayWeeklyDressing(tables)
    expect(result).toHaveLength(1) // aggregated by month
    expect(result[0].head).toBe(3000) // 1000 + 1200 + 800
    // Average: (54.5+55.0+50.0) / 3 ≈ 53.17
    expect(result[0].yield4th).toBeCloseTo(53.17, 1)
  })

  it('should filter out zero head_count rows', () => {
    const tables = makeTables({
      inac_weekly_dressing_dcp3_bdd: [
        {
          year: 2024,
          month: 1,
          category: 'Novillos',
          head_count: '0',
          yield_4th: '54.5',
          yield_3rd: '52.0'
        }
      ]
    })
    const result = extractUruguayWeeklyDressing(tables)
    expect(result).toEqual([])
  })

  it('should skip invalid year/month', () => {
    const tables = makeTables({
      inac_weekly_dressing_dcp3_bdd: [
        {
          year: '0000',
          month: '00',
          category: 'Novillos',
          head_count: '1000',
          yield_4th: '54.5',
          yield_3rd: '52.0'
        }
      ]
    })
    const result = extractUruguayWeeklyDressing(tables)
    expect(result).toEqual([])
  })
})
