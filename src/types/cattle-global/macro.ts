/**
 * 宏观经济数据类型定义 (Cattle Global Dashboard — Global Tab)
 *
 * 数据源: cattle_global.db 的 3 张表:
 *   - wb_pink_sheet    世界银行大宗商品价格
 *   - imf_weo          IMF 世界经济展望
 *   - fas_gats_beef_trade  FAS 牛肉贸易流
 *
 * oecd_meat_consumption 已由 OecdMeatConsumptionChart.vue 独立渲染，不在此聚合。
 */

// ── WB Pink Sheet 大宗商品价格 ──

export interface MacroCommodityRecord {
  id: number
  date: string
  commodity_code: string
  commodity_name: string
  value: number
  unit: string
  inserted_at: string
}

export interface MacroCommoditySeries {
  code: string
  name: string
  unit: string
  data: { date: string; value: number }[]
}

// ── IMF WEO 经济展望 ──

export interface MacroImfRecord {
  id: number
  year: number
  country_code: string
  country_name: string
  indicator_code: string
  indicator_name: string
  value: number
  inserted_at: string
}

export interface MacroImfCountryData {
  country_code: string
  country_name: string
  data: { year: number; value: number }[]
}

export interface MacroImfSeries {
  indicator_code: string
  indicator_name: string
  countries: MacroImfCountryData[]
}

// ── FAS GATS 牛肉贸易流 ──

export interface MacroFasGatsRecord {
  id: number
  date: string
  year?: number
  reporter_code: string
  reporter_name?: string
  partner_code: string
  partner_name?: string
  hs_code: string
  hs_desc: string
  value_usd: number
  quantity_kg: number
  quantity_unit?: string
  flow?: string
  inserted_at: string
}

export interface MacroFasGatsItem {
  year: number
  reporter_name: string
  partner_name: string
  hs_desc: string
  value_usd: number
  quantity_kg: number
}

// ── 聚合输出 ──

export interface MacroData {
  wbPinkSheet: MacroCommoditySeries[]
  imfWeo: MacroImfSeries[]
  fasGatsBeefTrade: MacroFasGatsItem[]
  lastUpdate: string
}
