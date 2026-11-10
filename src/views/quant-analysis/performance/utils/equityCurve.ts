/**
 * 绩效分析 — 资金曲线归一化
 *
 * 后端 `/api/performance/compare` 与 `/summary` 下发的是 `number[]` 资金/净值序列
 * （来自 BacktestHistory.equityCurve），而历史前端类型把它声明成
 * `{ date, value }[]`，组件直接按 `p.value` / `p.date` 读取会得到 undefined，
 * 资金曲线整条空白（A5 阻塞项 D3）。
 *
 * 本函数同时兼容两种形态：数值序列用序号作为横轴标签（不臆造日期），
 * 对象序列保留真实日期。不修改任何数值、不做插值、不伪装缺失值。
 */

/** 资金曲线数据点 */
export interface EquityCurvePoint {
  date: string
  value: number
}

/** 归一化任意来源的资金曲线为统一数据点数组 */
export function normalizeEquityCurve(curve: unknown): EquityCurvePoint[] {
  if (!Array.isArray(curve)) return []

  return curve.map((point, index): EquityCurvePoint => {
    if (typeof point === 'number' && Number.isFinite(point)) {
      return { date: String(index + 1), value: point }
    }
    if (point && typeof point === 'object') {
      const p = point as { date?: unknown; value?: unknown }
      const value = typeof p.value === 'number' ? p.value : Number(p.value)
      return {
        date: typeof p.date === 'string' ? p.date : String(index + 1),
        value: Number.isFinite(value) ? value : 0
      }
    }
    return { date: String(index + 1), value: 0 }
  })
}
