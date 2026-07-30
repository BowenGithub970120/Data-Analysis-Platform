/**
 * 六国贸易维度共享元数据
 * ===================
 * 供 extractTradeByDimension（GAP3）与各 Section 组件使用。
 *
 * 实测：各国贸易明细表只有 destination / origin / product 三列
 * （无 PRD 提到的 state/province/partner 列），维度键收敛为 TradeDimension。
 *
 * 币种不统一（USD / JPY / ZAR），堆叠图按国别 meta 标注单位，不强行折算。
 */

import type { CountryId, TradeDimension } from '@/types/cattle-global'

/** 维度中文标签 */
export const DIMENSION_LABELS: Record<TradeDimension, string> = {
  destination: '目的国',
  origin: '来源国',
  product: '产品'
}

/** 各国贸易明细源表 / 流向 / 币种 / 单位 / 可用维度列 */
export interface CountryTradeDimensionMeta {
  /** 本国采集表名（已落库的真实表；e-Stat 原表不存在时直接指向 MAFF 回退表） */
  table: string
  /** 明细表流向语义：export=出口明细，import=进口明细 */
  flow: 'export' | 'import'
  /** 维度列映射：维度键 → 明细表实际列名（仅列出该国有数据的列） */
  dimensionColumns: Partial<Record<TradeDimension, string>>
  /** 币种（决定额列名 value_${currency.toLowerCase()}） */
  currency: 'USD' | 'JPY' | 'ZAR'
  /** 堆叠图额单位标签（百万口径：value / 1_000_000） */
  unitLabel: string
  /** 数据来源说明 */
  source: string
  /** 回退表（e-Stat 原表不存在时使用），可选 */
  fallbackTable?: string
}

/**
 * 各国贸易维度元数据。
 * 注意：japan 原设计表 japan_estat_trade 在当前 DB 中不存在，
 * 实测回退到 japan_imports（列 origin / product），故 table 直接指向 japan_imports。
 */
export const PER_COUNTRY_TRADE_META: Partial<Record<CountryId, CountryTradeDimensionMeta>> = {
  mexico: {
    table: 'mexico_exports',
    flow: 'export',
    dimensionColumns: { destination: 'destination', product: 'product' },
    currency: 'USD',
    unitLabel: 'USD 百万',
    source: 'SENASICA'
  },
  paraguay: {
    table: 'paraguay_exports',
    flow: 'export',
    dimensionColumns: { destination: 'destination', product: 'product' },
    currency: 'USD',
    unitLabel: 'USD 百万',
    source: 'SENACSA'
  },
  korea: {
    table: 'korea_imports',
    flow: 'import',
    dimensionColumns: { origin: 'origin', product: 'product' },
    currency: 'USD',
    unitLabel: 'USD 百万',
    source: 'KATI'
  },
  japan: {
    table: 'japan_imports',
    flow: 'import',
    dimensionColumns: { origin: 'origin', product: 'product' },
    currency: 'JPY',
    unitLabel: 'JPY 百万',
    source: 'MAFF',
    fallbackTable: 'japan_imports'
  },
  south_africa: {
    table: 'south_africa_exports',
    flow: 'export',
    dimensionColumns: { destination: 'destination', product: 'product' },
    currency: 'ZAR',
    unitLabel: 'ZAR 百万',
    source: 'DAFF'
  }
}
