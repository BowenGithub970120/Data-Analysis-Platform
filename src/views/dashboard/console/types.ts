/**
 * Console 大屏专用类型定义
 */

/** 单个 KPI 指标项 */
export interface KpiItem {
  value: number | null
  unit: string
  yoy_pct: number | null
  yoy_direction: 'up' | 'down' | null
  direction?: 'up' | 'down' | null
  source: string
  year?: string | null
  note?: string
}

/** 地图气泡数据项 */
export interface MapBubbleData {
  country: string
  country_id: string
  country_cn: string
  iso_code: string
  production: number | null
  production_unit: string
  price_trend_pct: number | null
  price_trend_direction: 'up' | 'down' | null
  lat: number
  lng: number
}

/** Console 摘要 API 响应结构 */
export interface ConsoleSummary {
  kpi: {
    global_production: KpiItem
    global_trade: KpiItem
    china_import: KpiItem
    cpi_forecast: KpiItem
    live_cattle_index: KpiItem
  }
  map_data: MapBubbleData[]
}

/** 空值 KPI（用于降级显示） */
export function nullKpi(source: string): KpiItem {
  return {
    value: null,
    unit: '',
    yoy_pct: null,
    yoy_direction: null,
    source,
  }
}

/** 空摘要（API 完全失败时的降级） */
export function emptySummary(): ConsoleSummary {
  return {
    kpi: {
      global_production: nullKpi('USDA WASDE'),
      global_trade: nullKpi('USDA FAS'),
      china_import: nullKpi('海关数据'),
      cpi_forecast: nullKpi('SARIMAX'),
      live_cattle_index: nullKpi('牧集'),
    },
    map_data: [],
  }
}
