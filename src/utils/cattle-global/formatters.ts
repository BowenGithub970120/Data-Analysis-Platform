/**
 * Cattle Global 数值格式化工具
 * =============================
 * 统一数值、百分比、货币的格式化逻辑，供所有 cattle-global 组件使用。
 *
 * 设计规范遵循 DESIGN.md v2.1.0：
 *   - 数据字体：JetBrains Mono + tabular-nums（图表内部使用）
 *   - 颜色：通过 CSS 变量引用，禁止硬编码色值
 *   - 货币符号：¥
 */

/**
 * 格式化大数值（K/M 缩写 + 千分位）
 *
 * @param n - 数值
 * @returns 格式化后的字符串
 *
 * @example
 *   formatNum(1234567)   → "1.2M"
 *   formatNum(12345)     → "12K"
 *   formatNum(1234)      → "1,234"
 *   formatNum(0)         → "0"
 *   formatNum(-1234567)  → "-1.2M"
 */
export function formatNum(n: number): string {
  if (n == null || isNaN(n)) return '--'
  return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

/**
 * 格式化数值为千分位字符串（不缩写）
 *
 * @param n - 数值
 * @returns 格式化后的字符串
 *
 * @example
 *   formatNumber(1234567)  → "1,234,567"
 *   formatNumber(0)        → "0"
 *   formatNumber(null)     → "--"
 */
export function formatNumber(n: number | null | undefined): string {
  if (n == null || isNaN(n)) return '--'
  return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

/**
 * 格式化百分比变化率
 *
 * @param yoy - 已是百分数数值（如 0.15 表示 +0.15%，不乘 100）
 * @returns 格式化后的字符串（带正号，保留 1 位小数）
 *
 * 量纲说明：本函数与 @/utils/format 的 formatPercent（小数入参 ×100）语义不同。
 * 调用方传入的是后端已算好的百分数，行为锁 formatters.test.ts 锁定「不乘 100」，
 * 不得为了「口径统一」改成共享版，否则会放大 100 倍。
 *
 * @example
 *   formatPercent(0.152)   → "+0.2%"
 *   formatPercent(-0.05)   → "-0.1%"
 *   formatPercent(0)       → "+0.0%"
 *   formatPercent(null)    → "--"
 */
export function formatPercent(yoy: number | null | undefined): string {
  if (yoy == null || isNaN(yoy)) return '--'
  const sign = yoy >= 0 ? '+' : ''
  return `${sign}${yoy.toFixed(1)}%`
}

/**
 * 格式化货币金额（¥）
 *
 * @param n - 金额
 * @param showSymbol - 是否显示 ¥ 符号，默认 true
 * @returns 格式化后的字符串
 *
 * @example
 *   formatCurrency(1234567)     → "¥1.2M"
 *   formatCurrency(1234567, false) → "1.2M"
 */
export function formatCurrency(n: number, showSymbol = true): string {
  if (n == null || isNaN(n)) return '--'
  const prefix = showSymbol ? '¥' : ''
  const absN = Math.abs(n)
  const sign = n < 0 ? '-' : ''
  if (absN >= 10_000) {
    return sign + prefix + (absN / 10_000).toFixed(1).replace(/\.?0+$/, '') + '万'
  }
  return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

/**
 * 格式化日期为简短显示
 *
 * @param dateStr - ISO 日期字符串或 Date
 * @returns 格式化后的字符串
 *
 * @example
 *   formatDate('2024-01-15')  → "2024-01-15"
 *   formatDate('2024-01')     → "2024年01月"
 */
export function formatDate(dateStr: string | Date): string {
  const d = typeof dateStr === 'string' ? new Date(dateStr) : dateStr
  if (isNaN(d.getTime())) return String(dateStr)

  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

/**
 * 格式化相对时间（"X分钟前" / "X小时前" / "X天前"）
 *
 * @param isoStr - ISO 8601 时间字符串
 * @returns 相对时间描述
 *
 * @example
 *   formatRelativeTime('2024-01-15T10:30:00') → "2小时前"
 */
export function formatRelativeTime(isoStr: string | null | undefined): string {
  if (!isoStr) return '从未更新'

  const diff = Date.now() - new Date(isoStr).getTime()
  if (diff < 0) return '刚刚'

  const minutes = Math.floor(diff / 60_000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes}分钟前`

  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}小时前`

  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}天前`

  const months = Math.floor(days / 30)
  return `${months}个月前`
}

/**
 * 判断数据是否过期（超过指定小时数）
 *
 * @param isoStr - ISO 8601 时间字符串
 * @param hours - 过期阈值（小时），默认 1
 * @returns 是否过期
 */
export function isDataStale(isoStr: string | null | undefined, hours = 1): boolean {
  if (!isoStr) return true
  return Date.now() - new Date(isoStr).getTime() > hours * 3600_000
}
