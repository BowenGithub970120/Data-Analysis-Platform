/**
 * useBalanceSheetData
 * ===================
 * Composable: 供需平衡表数据预处理与表格行构建。
 *
 * 从 BalanceSheetSection 中提取所有纯数据逻辑：
 *   - 年份列表、预测年份判断
 *   - 派生指标（自给率/进口依存度/出口占比/库存消费比）
 *   - YoY 同比
 *   - 恒等式校验
 *   - 牛肉 & 活牛大表行构建
 *   - 格式化 & YoY 颜色判断
 */
import { computed } from 'vue'
import type {
  BeefBalanceRecord,
  CattleBalanceRecord,
  CountryBalanceSheet
} from '@/types/cattle-global'
import {
  calcIndicators,
  calcYoy,
  validateBalance,
  yoyColor
} from '@/utils/cattle-global/balance-sheet-calculator'

// ━━━ 内部类型 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export interface TableRow {
  label: string
  isSeparator: boolean
  isYoy: boolean
  isValidation: boolean
  isSectionHeader: boolean
  isPercent: boolean
  hasSparkline: boolean
  indent?: boolean
  data: Record<number, number | string | null>
  sparklineData?: number[]
}

export type CommodityTab = 'beef' | 'cattle' | 'usda_market' | 'cost_benefit'

// ━━━ 辅助函数（不依赖响应式） ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 安全取值 */
function val(rec: BeefBalanceRecord | undefined, field: keyof BeefBalanceRecord): number {
  if (!rec) return 0
  const v = rec[field]
  return typeof v === 'number' ? v : 0
}

function makeSeparator(): TableRow {
  return {
    label: '',
    isSeparator: true,
    isYoy: false,
    isValidation: false,
    isSectionHeader: false,
    isPercent: false,
    hasSparkline: false,
    data: {}
  }
}

function makeCattleRow(
  label: string,
  sorted: CattleBalanceRecord[],
  field: keyof CattleBalanceRecord,
  years: number[],
  indent = false
): TableRow {
  return {
    label,
    indent,
    isSeparator: false,
    isYoy: false,
    isValidation: false,
    isSectionHeader: false,
    isPercent: false,
    hasSparkline: true,
    data: Object.fromEntries(
      years.map((y) => {
        const rec = sorted.find((r) => r.year === y)
        const v = rec?.[field]
        return [y, typeof v === 'number' ? v : null]
      })
    ),
    sparklineData: years.map((y) => {
      const rec = sorted.find((r) => r.year === y)
      const v = rec?.[field]
      return typeof v === 'number' ? v : 0
    })
  }
}

function makeCattleComputedRow(
  label: string,
  sorted: CattleBalanceRecord[],
  fn: (r: CattleBalanceRecord) => number,
  years: number[],
  indent = false
): TableRow {
  const data: Record<number, number> = {}
  const spark: number[] = []
  for (const r of sorted) {
    const v = fn(r)
    data[r.year] = v
    spark.push(v)
  }
  return {
    label,
    isSeparator: false,
    isYoy: false,
    isValidation: false,
    isSectionHeader: false,
    isPercent: false,
    hasSparkline: true,
    data,
    sparklineData: spark,
    indent
  }
}

// ━━━ 格式化 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 格式化单元格 */
export function formatCell(
  value: number | string | null | undefined,
  isPercent: boolean,
  isYoy: boolean
): string {
  if (value == null) return '—'

  // 校验符号（✓/✗）直接返回
  if (typeof value === 'string') return value

  if (isYoy) {
    const sign = value > 0 ? '+' : ''
    return `${sign}${value.toFixed(1)}`
  }

  if (isPercent) {
    return value.toFixed(1)
  }

  // 整数（千吨）: 千分位分隔
  return Math.round(value).toLocaleString('en-US')
}

// ━━━ YoY 颜色判断 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export function isYoyUp(value: number | string | null | undefined): boolean {
  if (value == null || typeof value === 'string') return false
  return yoyColor(value) === 'up'
}

export function isYoyDown(value: number | string | null | undefined): boolean {
  if (value == null || typeof value === 'string') return false
  return yoyColor(value) === 'down'
}

export function isYoyFlat(value: number | string | null | undefined): boolean {
  if (value == null || typeof value === 'string') return false
  return yoyColor(value) === 'flat'
}

// ━━━ Composable ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

export function useBalanceSheetData(
  props: () => {
    data: CountryBalanceSheet | null
    countryCode?: string
    filteredYears?: number[]
  },
  activeCommodity: () => CommodityTab
) {
  // ── 活牛数据 ──

  const cattleData = computed<CattleBalanceRecord[]>(() => props().data?.cattle ?? [])

  // ── 按年升序的牛肉数据 ──

  const sortedBeef = computed<BeefBalanceRecord[]>(() => {
    const d = props().data
    if (!d) return []
    const records = activeCommodity() === 'beef' ? d.beef : []
    return [...records].sort((a, b) => a.year - b.year)
  })

  // ── 年份列表 ──

  const years = computed<number[]>(() => {
    let baseYears: number[]
    if (activeCommodity() === 'cattle') {
      const sorted: CattleBalanceRecord[] = [...cattleData.value].sort((a, b) => a.year - b.year)
      baseYears = sorted.map((r) => r.year)
    } else {
      baseYears = sortedBeef.value.map((r) => r.year)
    }

    const fYears = props().filteredYears
    if (fYears && fYears.length > 0) {
      const filterSet = new Set(fYears)
      return baseYears.filter((y) => filterSet.has(y))
    }

    return baseYears
  })

  // ── 预测年份 ──

  const forecastYears = computed<Set<number>>(() => {
    const currentYear = new Date().getFullYear()
    const s = new Set<number>()
    for (const r of sortedBeef.value) {
      if (r.year >= currentYear) s.add(r.year)
    }
    for (const r of cattleData.value) {
      if (r.year >= currentYear) s.add(r.year)
    }
    return s
  })

  function isForecastYear(year: number): boolean {
    return forecastYears.value.has(year)
  }

  // ── 派生指标 / YoY / 校验 ──

  const indicators = computed(() => calcIndicators(sortedBeef.value))
  const yoyList = computed(() => calcYoy(sortedBeef.value))
  const validationList = computed(() => {
    if (!props().data) return []
    return validateBalance(props().data?.country?.code ?? '', sortedBeef.value)
  })

  // ── 映射辅助 ──

  function yearMap(getter: (rec: BeefBalanceRecord) => number): Record<number, number> {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = getter(rec)
    }
    return map
  }

  const totalSupplyMap = computed<Record<number, number>>(() => {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = val(rec, 'beginning_stocks') + val(rec, 'production') + val(rec, 'imports')
    }
    return map
  })

  const totalDemandMap = computed<Record<number, number>>(() => {
    const map: Record<number, number> = {}
    for (const rec of sortedBeef.value) {
      map[rec.year] = val(rec, 'domestic_consumption') + val(rec, 'exports')
    }
    return map
  })

  function yoyMap(yoyField: keyof ReturnType<typeof calcYoy>[0]): Record<number, number | null> {
    const map: Record<number, number | null> = {}
    for (const y of yoyList.value) {
      const v = y[yoyField]
      map[y.year] = typeof v === 'number' ? v : null
    }
    return map
  }

  function indicatorMap(field: keyof ReturnType<typeof calcIndicators>[0]): Record<number, number> {
    const map: Record<number, number> = {}
    for (const ind of indicators.value) {
      const v = ind[field]
      map[ind.year] = typeof v === 'number' ? v : 0
    }
    return map
  }

  const validationMap = computed<Record<number, boolean>>(() => {
    const map: Record<number, boolean> = {}
    for (const v of validationList.value) {
      map[v.year] = v.valid
    }
    return map
  })

  // ── 活牛大表行 ──

  const cattleRows = computed<TableRow[]>(() => {
    const rows: TableRow[] = []
    if (!cattleData.value.length) return rows

    const sorted: CattleBalanceRecord[] = [...cattleData.value].sort((a, b) => a.year - b.year)
    const yrList = sorted.map((r) => r.year)

    rows.push(makeCattleRow('期初库存', sorted, 'beginning_stocks', yrList))
    rows.push(makeCattleRow('　奶牛-母牛', sorted, 'animal_numbers', yrList, true))
    rows.push(makeCattleRow('　肉牛-母牛', sorted, 'beef_cows', yrList, true))
    rows.push(makeSeparator())

    rows.push(makeCattleRow('新生牛犊', sorted, 'production', yrList))
    rows.push(makeCattleRow('进口量', sorted, 'imports', yrList))
    rows.push(makeCattleRow('总供应量', sorted, 'total_supply', yrList))
    rows.push(makeSeparator())

    rows.push(makeCattleRow('出口量', sorted, 'exports', yrList))
    rows.push(makeCattleRow('屠宰量合计', sorted, 'slaughter_total', yrList))
    rows.push(makeCattleRow('　母牛屠宰', sorted, 'cow_slaughter', yrList, true))
    rows.push(makeCattleRow('　小牛屠宰', sorted, 'calf_slaughter', yrList, true))
    rows.push(
      makeCattleComputedRow(
        '　育肥公牛及其他',
        sorted,
        (r) => (r.slaughter_total || 0) - (r.cow_slaughter || 0) - (r.calf_slaughter || 0),
        yrList,
        true
      )
    )
    rows.push(makeCattleRow('损失量', sorted, 'losses', yrList))
    rows.push(makeSeparator())

    rows.push(makeCattleRow('期末库存', sorted, 'ending_stocks', yrList))
    rows.push(makeSeparator())

    // 恒等式校验
    rows.push({
      label: '恒等式校验',
      isSeparator: false,
      isYoy: false,
      isValidation: true,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: Object.fromEntries(
        yrList.map((y) => {
          const r = sorted.find((s) => s.year === y)
          if (!r) return [y, '—']
          const supply = (r.beginning_stocks || 0) + (r.production || 0) + (r.imports || 0)
          const demand =
            (r.exports || 0) + (r.slaughter_total || 0) + (r.losses || 0) + (r.ending_stocks || 0)
          return [y, Math.abs(supply - demand) < 1 ? '✓' : '✗']
        })
      )
    })

    return rows
  })

  // ── 牛肉大表行 ──

  const beefRows = computed<TableRow[]>(() => {
    const rows: TableRow[] = []

    // ── 供给侧 ──
    rows.push({
      label: '期初库存',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'beginning_stocks')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'beginning_stocks'))
    })

    rows.push({
      label: '产量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'production')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'production'))
    })
    rows.push({
      label: '产量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('production_yoy')
    })

    rows.push({
      label: '进口量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'imports')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'imports'))
    })
    rows.push({
      label: '进口量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('imports_yoy')
    })

    rows.push(makeSeparator())

    // 总供给
    rows.push({
      label: '总供给',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: { ...totalSupplyMap.value },
      sparklineData: Object.values(totalSupplyMap.value)
    })

    rows.push(makeSeparator())

    // ── 需求侧 ──
    rows.push({
      label: '国内消费',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'domestic_consumption')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'domestic_consumption'))
    })
    rows.push({
      label: '国内消费 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('domestic_consumption_yoy')
    })

    rows.push({
      label: '出口量',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'exports')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'exports'))
    })
    rows.push({
      label: '出口量 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('exports_yoy')
    })

    rows.push(makeSeparator())

    // 总需求
    rows.push({
      label: '总需求',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: { ...totalDemandMap.value },
      sparklineData: Object.values(totalDemandMap.value)
    })

    rows.push(makeSeparator())

    // ── 库存 ──
    rows.push({
      label: '期末库存',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: true,
      data: yearMap((r) => val(r, 'ending_stocks')),
      sparklineData: sortedBeef.value.map((r) => val(r, 'ending_stocks'))
    })
    rows.push({
      label: '期末库存 YoY%',
      isSeparator: false,
      isYoy: true,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: false,
      data: yoyMap('ending_stocks_yoy')
    })

    rows.push(makeSeparator())

    // ── 派生指标 ──
    rows.push({
      label: '自给率(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('self_sufficiency'),
      sparklineData: indicators.value.map((ind) => ind.self_sufficiency)
    })

    rows.push({
      label: '进口依存度(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('import_dependency'),
      sparklineData: indicators.value.map((ind) => ind.import_dependency)
    })

    rows.push({
      label: '出口占比(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('export_ratio'),
      sparklineData: indicators.value.map((ind) => ind.export_ratio)
    })

    rows.push({
      label: '库存消费比(%)',
      isSeparator: false,
      isYoy: false,
      isValidation: false,
      isSectionHeader: false,
      isPercent: true,
      hasSparkline: true,
      data: indicatorMap('stock_to_consumption'),
      sparklineData: indicators.value.map((ind) => ind.stock_to_consumption)
    })

    rows.push(makeSeparator())

    // ── 恒等式校验 ──
    rows.push({
      label: '恒等式校验',
      isSeparator: false,
      isYoy: false,
      isValidation: true,
      isSectionHeader: false,
      isPercent: false,
      hasSparkline: false,
      data: Object.fromEntries(years.value.map((y) => [y, validationMap.value[y] ? '✓' : '✗']))
    })

    return rows
  })

  // ── 最终表格行 ──

  const tableRows = computed<TableRow[]>(() => {
    if (activeCommodity() === 'cattle') return cattleRows.value
    return beefRows.value
  })

  return {
    // 原始数据
    sortedBeef,
    cattleData,
    // 年份 & 预测
    years,
    forecastYears,
    isForecastYear,
    // 派生 / YoY / 校验
    indicators,
    yoyList,
    validationList,
    // 表格行
    tableRows,
    beefRows,
    cattleRows,
    // 映射
    totalSupplyMap,
    totalDemandMap,
    validationMap
  }
}
