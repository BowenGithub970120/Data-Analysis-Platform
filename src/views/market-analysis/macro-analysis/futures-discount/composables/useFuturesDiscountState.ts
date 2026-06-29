/** 默认参数 */
export const DEFAULT_PARAMS = {
  futuresPercentile: 50,
  spotPercentile: 50,
  tariffRate: 12,
  vatRate: 9,
  annualFundingCostRate: 5,
  firstPaymentRatio: 30,
  firstPaymentDays: 30,
  secondPaymentRatio: 60,
  secondPaymentDays: 60,
  finalPaymentRatio: 10,
  finalPaymentDays: 90,
  miscFees: 0
}

/** 百分位选项 */
export const PERCENTILE_OPTIONS = [
  { label: '25%', value: 25 },
  { label: '中位数 (50%)', value: 50 },
  { label: '75%', value: 75 },
  { label: '90%', value: 90 }
]

/** 时间范围选项 */
export const TIME_RANGE_OPTIONS = [
  { label: '跟随全局日期', value: -2 },
  { label: '最近30天', value: 30 },
  { label: '最近90天', value: 90 },
  { label: '最近180天', value: 180 },
  { label: '最近365天', value: 365 },
  { label: '最近2年', value: 730 },
  { label: '自定义', value: -1 }
]
