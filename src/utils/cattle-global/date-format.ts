/**
 * 日期格式化工具 — 用于手写 ECharts 图表的 xAxis / tooltip
 *
 * 规则：
 *  年度 (纯数字年份如 2021)         → xAxis: YYYY,   tooltip: YYYY年
 *  季度 (YYYY-QN 如 2021-Q3)       → xAxis: YYYY-QN, tooltip: YYYY年第N季度
 *  月度 (YYYY-MM 如 2021-03)       → xAxis: YYYY-MM, tooltip: YYYY年MM月
 *  日度 (YYYY-MM-DD 如 2021-01-15) → xAxis: 同年→MM-DD, 跨年→YYYY-MM-DD, tooltip: YYYY年MM月DD日
 *  周度 (YYYY-MM-DD 周截止日期)     → 同日度
 */

/** 判断一组日期字符串是否跨了多年 */
function isMultiYear(dates: string[]): boolean {
  const years = new Set<string>()
  for (const d of dates) {
    const y = String(d).slice(0, 4)
    if (/^\d{4}$/.test(y)) years.add(y)
  }
  return years.size > 1
}

/**
 * xAxis axisLabel formatter
 * 根据值格式自动判断类型并格式化
 */
export function formatXAxisDate(value: string, allDates: string[]): string {
  if (!value) return ''
  const s = String(value).trim()

  // 纯数字年份 (2021)
  if (/^\d{4}$/.test(s)) return s

  // YYYY-QN
  if (/^\d{4}-Q[1-4]$/.test(s)) return s

  // YYYY-MM
  if (/^\d{4}-\d{2}$/.test(s)) return s

  // YYYY-MM-DD → 同年则 MM-DD，跨年则 YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
    if (allDates.length > 0 && !isMultiYear(allDates)) {
      return s.slice(5, 10) // MM-DD
    }
    return s.slice(0, 10) // YYYY-MM-DD
  }

  return s
}

/**
 * tooltip 日期 formatter
 * 根据值格式自动判断类型并格式化为中文
 */
export function formatTooltipDate(value: string): string {
  if (!value) return ''
  const s = String(value).trim()

  // 纯数字年份 (2021) → 2021年
  if (/^\d{4}$/.test(s)) return `${s}年`

  // YYYY-QN → 2021年第1季度
  const qm = s.match(/^(\d{4})-Q([1-4])$/)
  if (qm) {
    const qCn = ['一', '二', '三', '四'][parseInt(qm[2]) - 1]
    return `${qm[1]}年第${qCn}季度`
  }

  // YYYY-MM → 2021年03月
  const mm = s.match(/^(\d{4})-(\d{2})$/)
  if (mm) return `${mm[1]}年${mm[2]}月`

  // YYYY-MM-DD → 2021年01月15日
  const dd = s.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (dd) return `${dd[1]}年${dd[2]}月${dd[3]}日`

  return s
}

/**
 * 构建 ECharts tooltip formatter 函数
 * 用于 `tooltip.formatter` 或 `tooltip.valueFormatter`
 *
 * 使用方式：
 *   tooltip: {
 *     trigger: 'axis',
 *     formatter: makeTooltipFormatter(allDates)
 *   }
 */
export function makeTooltipFormatter(allDates: string[]): (params: any) => string {
  return (params: any) => {
    const items = Array.isArray(params) ? params : [params]
    if (items.length === 0) return ''

    const dateLabel = formatTooltipDate(items[0].axisValue)
    let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`

    for (const p of items) {
      const marker = p.marker || ''
      const name = p.seriesName || ''
      const val = p.value != null ? p.value : p.data != null ? p.data : ''
      // 数字格式化
      const displayVal =
        typeof val === 'number'
          ? val >= 1000
            ? val.toLocaleString('en-US', { maximumFractionDigits: 1 })
            : val.toFixed(1)
          : val
      html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
    }

    return html
  }
}
