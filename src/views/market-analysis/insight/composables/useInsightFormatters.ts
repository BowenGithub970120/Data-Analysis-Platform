/**
 * useInsightFormatters
 * 行情分析页：纯格式化 / 月份工具函数（无副作用，可单独测试）
 */

export function useInsightFormatters() {
  const formatDecimal = (value?: number | null) => {
    if (value === undefined || value === null || Number.isNaN(value)) return '—'
    return Number(value).toLocaleString('zh-CN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    })
  }

  const formatTon = (value?: number | null) => {
    if (value === undefined || value === null || Number.isNaN(value)) return '—'
    return `${formatDecimal(value)} 吨`
  }

  const formatDecimalWithUnit = (value?: number | null, unit = '吨') => {
    if (value === undefined || value === null || Number.isNaN(value)) return '—'
    return `${formatDecimal(value)} ${unit}`
  }

  const formatPercent = (value?: number | null) => {
    if (value === undefined || value === null || Number.isNaN(value)) return '—'
    return `${Number(value).toFixed(2)}%`
  }

  const formatInteger = (value?: number | null) => {
    if (value === undefined || value === null || Number.isNaN(value)) return '—'
    return Math.round(Number(value)).toLocaleString('zh-CN')
  }

  const formatMonthAxis = (month?: string | null) => month || ''

  const parseMonthText = (value?: string | null) => {
    if (!value) return null
    const match = String(value).match(/^(\d{4})-(\d{2})$/)
    if (!match) return null
    return { year: Number(match[1]), month: Number(match[2]) }
  }

  const buildMonthRange = (start?: string | null, end?: string | null) => {
    const startMonth = parseMonthText(start)
    const endMonth = parseMonthText(end)
    if (!startMonth || !endMonth) return [] as string[]

    const months: string[] = []
    let year = startMonth.year
    let month = startMonth.month
    while (year < endMonth.year || (year === endMonth.year && month <= endMonth.month)) {
      months.push(`${year}-${String(month).padStart(2, '0')}`)
      month += 1
      if (month > 12) {
        month = 1
        year += 1
      }
    }
    return months
  }

  const buildMonthRangeFromList = (values: string[]) => {
    const sorted = Array.from(
      new Set(
        values.filter(
          (item): item is string => typeof item === 'string' && /^\d{4}-\d{2}$/.test(item)
        )
      )
    ).sort()
    if (!sorted.length) return [] as string[]
    return buildMonthRange(sorted[0], sorted[sorted.length - 1])
  }

  const normalizeMonthText = (value?: string | null) => {
    if (!value) return null
    const match = String(value).match(/^(\d{4})-(\d{2})/)
    if (!match) return null
    return `${match[1]}-${match[2]}`
  }

  return {
    formatDecimal,
    formatTon,
    formatDecimalWithUnit,
    formatPercent,
    formatInteger,
    formatMonthAxis,
    parseMonthText,
    buildMonthRange,
    buildMonthRangeFromList,
    normalizeMonthText
  }
}
