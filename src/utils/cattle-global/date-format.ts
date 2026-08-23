/**
 * 日期格式化工具 — 用于手写 ECharts 图表的 xAxis / tooltip
 *
 * 规则：
 *  年度 (纯数字年份如 2021)         → xAxis: YYYY,   tooltip: YYYY
 *  季度 (YYYY-MM 季度末月)          → xAxis: YYYY-MM, tooltip: YYYY-MM
 *  月度 (YYYY-MM 如 2021-03)       → xAxis: YYYY-MM, tooltip: YYYY-MM
 *  日度 (YYYY-MM-DD 如 2021-01-15) → xAxis: 同年→MM-DD, 跨年→YYYY-MM-DD, tooltip: YYYY-MM-DD
 *  周度 (YYYY-MM-DD 周截止日期)     → 同日度
 */

import { detectFrequency } from './helpers'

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
 * 根据数据频率自动判断类型并格式化
 *
 * @param value   当前 xAxis 标签值（原始日期字符串）
 * @param allDates 该图表所有日期数组，用于频率检测
 */
export function formatXAxisDate(value: string, allDates: string[]): string {
  if (!value) return ''
  const s = String(value).trim()

  // 利用 allDates 做频率检测，确保季度数据正确显示为 yyyy-mm
  const freq = detectFrequency(allDates)

  if (freq === 'year') {
    const m = s.match(/^(\d{4})/)
    return m ? m[1] : s
  }

  if (freq === 'quarter' || freq === 'month') {
    const m = s.match(/^(\d{4})-(\d{2})/)
    return m ? `${m[1]}-${m[2]}` : s
  }

  // 日度：同年 → MM-DD，跨年 → YYYY-MM-DD
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) {
    if (allDates.length > 0 && !isMultiYear(allDates)) {
      return s.slice(5, 10) // MM-DD
    }
    return s.slice(0, 10) // YYYY-MM-DD
  }

  // 兜底：已是 yyyy-mm 或 yyyy 格式则原样返回
  return s
}

/**
 * tooltip 日期 formatter
 * 返回纯日期格式（不含年/月/日中文字符，不含数据频率标签）
 *
 * @param value    当前 tooltip 日期值（原始日期字符串）
 * @param allDates 可选，该图表所有日期数组。传入时启用频率检测，
 *                 确保季度数据按 yyyy-mm 显示。
 */
export function formatTooltipDate(value: string, allDates?: string[]): string {
  if (!value) return ''
  const s = String(value).trim()

  // 若提供了 allDates，使用频率检测进行格式化
  if (allDates && allDates.length > 0) {
    const freq = detectFrequency(allDates)

    if (freq === 'year') {
      const m = s.match(/^(\d{4})/)
      return m ? m[1] : s
    }

    if (freq === 'quarter' || freq === 'month') {
      const m = s.match(/^(\d{4})-(\d{2})/)
      return m ? `${m[1]}-${m[2]}` : s
    }
  }

  // 纯数字年份 (2021)
  if (/^\d{4}$/.test(s)) return s

  // YYYY-MM
  const mm = s.match(/^(\d{4})-(\d{2})$/)
  if (mm) return `${mm[1]}-${mm[2]}`

  // YYYY-MM-DD → tooltip 始终显示完整日期
  const dd = s.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (dd) return `${dd[1]}-${dd[2]}-${dd[3]}`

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
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
export function makeTooltipFormatter(allDates: string[]): (params: any) => string {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
  return (params: any) => {
    const items = Array.isArray(params) ? params : [params]
    if (items.length === 0) return ''

    const dateLabel = formatTooltipDate(items[0].axisValue, allDates)
    let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`

    for (const p of items) {
      const marker = p.marker || ''
      const name = p.seriesName || ''
      const val = p.value != null ? p.value : p.data != null ? p.data : ''
      // 数字格式化
      const displayVal =
        typeof val === 'number'
          ? val >= 1000
            ? val.toLocaleString('zh-CN', { maximumFractionDigits: 1 })
            : val.toFixed(1)
          : val
      html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
    }

    return html
  }
}
