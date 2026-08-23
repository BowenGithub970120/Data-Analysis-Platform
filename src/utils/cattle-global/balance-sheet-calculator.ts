// ── 平衡表实时计算工具 (2026-07-11) ──
//
// 设计: 后端只返回原始数据(USDA PS&D 5 指标 + 滚动推算的 beginning_stocks),
//       所有派生指标(自给率/进口依存/出口占比/库存消费比)+ YoY 同比 + 恒等式校验
//       全部由前端实时计算,可在用户切换筛选条件时立即重算。
//
// 公式定义(千吨 CWE, 数据集单位):
//   self_sufficiency       = production / domestic_consumption        (自给率, %)
//   import_dependency      = imports / (domestic_consumption + exports) (进口依存度, %)
//   export_ratio           = exports / production                     (出口占比, %)
//   stock_to_consumption   = ending_stocks / domestic_consumption      (库存消费比, %)
//
//   supply_diff = (production + beginning_stocks + imports) - (domestic_consumption + exports + ending_stocks)
//   valid       = |supply_diff| <= 0.5  (允许 0.5 千吨误差)
//
// YoY 同比: (thisYear - lastYear) / lastYear * 100, lastYear 无值 → null

import type {
  BalanceSheetIndicators,
  BalanceSheetValidation,
  BalanceSheetYoy,
  BeefBalanceRecord
} from '@/types/cattle-global'

// ━━━ 派生指标(自给率/进口依存/出口占比/库存消费比) ━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 单年派生指标计算 */
export function calcIndicatorsSingle(rec: BeefBalanceRecord): BalanceSheetIndicators {
  const consumption = safeNum(rec.domestic_consumption)
  const _supply = safeNum(rec.production) + safeNum(rec.beginning_stocks) + safeNum(rec.imports)
  const demand = safeNum(rec.domestic_consumption) + safeNum(rec.exports)

  return {
    year: rec.year,
    self_sufficiency: pct(safeNum(rec.production), consumption),
    import_dependency: pct(safeNum(rec.imports), demand),
    export_ratio: pct(safeNum(rec.exports), safeNum(rec.production)),
    stock_to_consumption: pct(safeNum(rec.ending_stocks), consumption),
    is_forecast: rec.is_forecast ?? false
  }
}

/** 多年派生指标(按年升序) */
export function calcIndicators(records: BeefBalanceRecord[]): BalanceSheetIndicators[] {
  return [...records].sort((a, b) => a.year - b.year).map(calcIndicatorsSingle)
}

// ━━━ YoY 同比 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 单年 YoY(需要上一年的 record 来对比)。
 * @param rec 当前年
 * @param prevRec 上一年(无则全 null)
 */
export function calcYoySingle(
  rec: BeefBalanceRecord,
  prevRec: BeefBalanceRecord | null
): BalanceSheetYoy {
  return {
    year: rec.year,
    production_yoy: yoy(safeNum(rec.production), prevRec ? safeNum(prevRec.production) : null),
    imports_yoy: yoy(safeNum(rec.imports), prevRec ? safeNum(prevRec.imports) : null),
    beginning_stocks_yoy: yoy(
      safeNum(rec.beginning_stocks),
      prevRec ? safeNum(prevRec.beginning_stocks) : null
    ),
    total_supply_yoy: yoy(
      safeNum(rec.production) + safeNum(rec.beginning_stocks) + safeNum(rec.imports),
      prevRec
        ? safeNum(prevRec.production) + safeNum(prevRec.beginning_stocks) + safeNum(prevRec.imports)
        : null
    ),
    domestic_consumption_yoy: yoy(
      safeNum(rec.domestic_consumption),
      prevRec ? safeNum(prevRec.domestic_consumption) : null
    ),
    exports_yoy: yoy(safeNum(rec.exports), prevRec ? safeNum(prevRec.exports) : null),
    total_demand_yoy: yoy(
      safeNum(rec.domestic_consumption) + safeNum(rec.exports),
      prevRec ? safeNum(prevRec.domestic_consumption) + safeNum(prevRec.exports) : null
    ),
    ending_stocks_yoy: yoy(
      safeNum(rec.ending_stocks),
      prevRec ? safeNum(prevRec.ending_stocks) : null
    )
  }
}

/** 多年 YoY(records 按年升序,首年全 null) */
export function calcYoy(records: BeefBalanceRecord[]): BalanceSheetYoy[] {
  const sorted = [...records].sort((a, b) => a.year - b.year)
  return sorted.map((rec, i) => calcYoySingle(rec, i > 0 ? sorted[i - 1] : null))
}

// ━━━ 恒等式校验 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 恒等式误差容忍度(千吨,与后端一致) */
export const VALIDATION_TOLERANCE = 0.5

/**
 * 恒等式校验:
 *   production + beginning_stocks + imports = domestic_consumption + exports + ending_stocks
 * @returns {valid, supply_diff, demand_diff, stock_diff}
 *   - supply_diff: 供给侧 (production+beginning+imports) - 需求侧总和
 *   - demand_diff: (consumption+exports) - 需求侧(无库存)
 *   - stock_diff: ending_stocks - (supply - consumption - exports)
 */
export function validateSingle(country: string, rec: BeefBalanceRecord): BalanceSheetValidation {
  const supply = safeNum(rec.production) + safeNum(rec.beginning_stocks) + safeNum(rec.imports)
  const demand = safeNum(rec.domestic_consumption) + safeNum(rec.exports)
  const stockDiff = safeNum(rec.ending_stocks) - (supply - demand)
  return {
    country,
    year: rec.year,
    valid: Math.abs(stockDiff) <= VALIDATION_TOLERANCE,
    supply_diff: round1(supply - demand - safeNum(rec.ending_stocks)),
    demand_diff: round1(
      supply - safeNum(rec.domestic_consumption) - safeNum(rec.exports) - safeNum(rec.ending_stocks)
    ),
    stock_diff: round1(stockDiff)
  }
}

/** 多年校验 */
export function validateBalance(
  country: string,
  records: BeefBalanceRecord[]
): BalanceSheetValidation[] {
  return [...records].sort((a, b) => a.year - b.year).map((r) => validateSingle(country, r))
}

// ━━━ 内部辅助 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** 安全转数字(null/undefined/NaN → 0) */
function safeNum(v: number | null | undefined): number {
  if (v === null || v === undefined) return 0
  const n = Number(v)
  return Number.isFinite(n) ? n : 0
}

/** 百分比计算,分母为 0 → 0(不返回 NaN) */
function pct(numerator: number, denominator: number): number {
  if (!denominator) return 0
  return round1((numerator / denominator) * 100)
}

/** YoY 计算,任一为 0/null → null(避免爆炸) */
function yoy(thisYear: number, lastYear: number | null): number | null {
  if (lastYear === null || !lastYear) return null
  return round1(((thisYear - lastYear) / lastYear) * 100)
}

/** 保留 1 位小数 */
function round1(v: number): number {
  return Math.round(v * 10) / 10
}

// ━━━ UI 辅助 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/** YoY 着色(涨绿/跌红/平灰) */
export function yoyColor(v: number | null): 'up' | 'down' | 'flat' {
  if (v === null) return 'flat'
  if (v > 0.5) return 'up'
  if (v < -0.5) return 'down'
  return 'flat'
}

/** 校验状态着色 */
export function validationColor(v: BalanceSheetValidation): 'ok' | 'warn' {
  return v.valid ? 'ok' : 'warn'
}
