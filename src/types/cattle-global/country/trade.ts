/**
 * 贸易维度与跨国数据源类型（GAP3 维度 / Comtrade / FAO 供需 / USDA PSD 平衡表）
 *
 * 从 types/cattle-global/country.ts（1074 行单体）按国别/主题拆分而来。
 * 原文件退化为 barrel（export *），对外类型 API 完全不变。
 */

import type { PriceSeries } from '../common'

// ── GAP3 贸易维度（destination / origin / product） ──

/** 贸易维度键（实测仅有 destination/origin/product 三列） */
export type TradeDimension = 'destination' | 'origin' | 'product'

/**
 * GAP3：某维度的贸易额/量堆叠序列（供堆叠面积图）。
 * byValue 为本地币种百万口径，byVolume 为吨。
 */
export interface TradeByDimensionSeries {
  /** 维度键（destination / origin / product） */
  dimension: TradeDimension
  /** 贸易额堆叠：每个维度值一条 PriceSeries（本地币种，单位已在 meta 标注） */
  byValue: PriceSeries[]
  /** 贸易量堆叠：每个维度值一条 PriceSeries（吨） */
  byVolume: PriceSeries[]
}
export interface ComtradeFlowPoint {
  reporter: string
  partner: string
  commodity: string
  flow: 'export' | 'import'
  value_usd: number
  netweight_kg: number
  year: number
  month: number
}

/** FAO 供需平衡数据点（分组柱状图用） */
export interface FaoSupplyDemandPoint {
  country: string
  year: number
  production_tonnes: number
  imports_tonnes: number
  exports_tonnes: number
  domestic_supply_tonnes: number
  stock_variation_tonnes: number
  per_capita_kg: number
  /**
   * 牛肉生产者价格（USD/吨）。
   * 后端 fao_router.py 将 Producer Price (USD/tonne) 填充进 production_tonnes，
   * global-aggregator 归一化为本字段，供 FaoSection 只画价格序列。
   */
  price_usd_per_tonne?: number
}

/** D4 全球贸易数据记录（6 国通用） */
export interface CountryTradeRecord {
  id?: number
  report_date: string
  partner_country?: string
  commodity?: string
  value?: number
  quantity_kg?: number
  currency?: string
  flow?: string
}

// ── EU Tab 补全：后端有但前端没做图 ──

/** USDA PSD 供需平衡表数据 */
export interface UsdaPsdBalanceSheetData {
  years: number[]
  beef: Array<{
    year: number
    production: number
    domesticConsumption: number
    exports: number
    imports: number
    is_forecast: boolean
  }>
  cattle: Array<{
    year: number
    beginningStocks: number
    production: number
    imports: number
    totalSupply: number
    exports: number
    totalConsumption: number
    endingStocks: number
    is_forecast: boolean
  }>
  source: string
}

/** Eurostat Comext 食品大类贸易明细（SITC 食品/饮料/烟草，非 HS6 牛肉） */
