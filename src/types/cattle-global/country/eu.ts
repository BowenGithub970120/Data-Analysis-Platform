/**
 * 欧盟专属图表数据类型（肉产 / 牛奶 / 肉品平衡 / Comext / 牛肉贸易 / 价格指数）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

export interface EuroMeatProdItem {
  date: string
  meat: string
  value: number
  /** 原生单位（来自 DB unit 列）：'KG_HD' 公斤/头 / 'THS_T' 千吨 等 */
  unit?: string
}

/** 欧盟牛奶多指标 —— year × dairyprod_zh */
export interface EuroMilkItem {
  date: string
  product: string
  value: number
  /** 原生单位（来自 DB unit 列）：'PC' 蛋白 % / 'T' 吨 等 */
  unit?: string
}

/** 乌拉圭 weekly dressing（仅 UY 30K 行，其他国家 null） */
// ── 6 国补全：新增类型 ──

/** EU 牛肉屠宰量（euro_meat_balance，B1000×SLAUGHT 分成员国）可视化类型 */
export interface EuroMeatBalanceResult {
  has: boolean
  latestYear: number | null
  /** EU27 总屠宰量趋势（千头） */
  eu27Trend: { date: string; value: number }[]
  /** EU27 总屠宰量趋势（千吨） */
  eu27TrendTonne: { date: string; value: number }[]
  /** 最新年各成员国屠宰量 Top15（千头） */
  topStates: { geo: string; value: number }[]
}

/** KR 韩牛等级价格序列 */
export interface ComextFoodTradeItem {
  product: string
  productName: string
  flow: 'import' | 'export'
  time: string
  value: number
  unit: string
}

/** Eurostat COMEXT 真实牛肉贸易明细（DS-045409 CN8 0201/0202/0206/1502） */
export interface EuroBeefTradeItem {
  product: string
  productName: string
  flow: 'import' | 'export'
  time: string
  value: number
  unit: string
}

/** Eurostat 价格指数 */
export interface PriceIndexItem {
  year: number
  month: number
  period: string
  item: string
  value: number
  unit: string
}
