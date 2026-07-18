/**
 * futuresFormatter — 期货数据格式化工具
 *
 * 负责：
 * - OHLC → ECharts candlestick 格式
 * - 价差计算
 * - 品种名称映射
 */

/** 期货品种原始行 */
export interface FuturesRawRow {
  date: string
  symbol: string
  symbol_name?: string
  open: number | null
  high: number | null
  low: number | null
  close: number | null
  volume: number | null
}

/** 期货品种名称映射 */
export const SYMBOL_NAMES: Record<string, string> = {
  'ZC=F': 'CBOT玉米',
  'ZS=F': 'CBOT大豆',
  'ZM=F': 'CBOT豆粕',
  'ZL=F': 'CBOT豆油',
  'ZW=F': 'CBOT小麦',
  'KE=F': 'KC硬红冬麦',
  'ZO=F': 'CBOT燕麦',
  'LE=F': 'CME活牛',
  'GF=F': 'CME育肥牛',
  'HE=F': 'CME瘦肉猪',
  'DC=F': 'CME三级牛奶',
}

/** 品种分组 */
export const SYMBOL_GROUPS: Record<string, { label: string; symbols: string[] }> = {
  grains: { label: '饲料谷物', symbols: ['ZC=F', 'ZS=F', 'ZM=F', 'ZL=F', 'ZW=F', 'KE=F', 'ZO=F'] },
  livestock: { label: '活畜期货', symbols: ['LE=F', 'GF=F', 'HE=F', 'DC=F'] },
}

/** 默认选择的品种 */
export const DEFAULT_SYMBOL = 'LE=F'

/** ECharts candlestick 数据点: [open, close, low, high] */
type CandlePoint = [number, number, number, number]

/**
 * 将原始行按品种过滤并转换为 ECharts candlestick 格式
 *
 * @param rows - 原始数据行
 * @param symbol - 品种代码（如 "LE=F"）
 * @returns [日期列表, OHLC 数据数组]
 */
export function formatOhlcData(
  rows: FuturesRawRow[],
  symbol: string,
): { dates: string[]; ohlc: CandlePoint[]; volumes: number[] } {
  const filtered = rows
    .filter((r) => r.symbol === symbol && r.date)
    .sort((a, b) => a.date.localeCompare(b.date))

  const dates: string[] = []
  const ohlc: CandlePoint[] = []
  const volumes: number[] = []

  for (const r of filtered) {
    dates.push(r.date)
    ohlc.push([
      r.open ?? 0,
      r.close ?? 0,
      r.low ?? 0,
      r.high ?? 0,
    ])
    volumes.push(r.volume ?? 0)
  }

  return { dates, ohlc, volumes }
}

/**
 * 计算两个品种的价差序列
 *
 * @param rows1 - 品种1 数据
 * @param rows2 - 品种2 数据
 * @returns 按日期对齐的价差序列
 */
export function calcSpread(
  rows1: FuturesRawRow[],
  rows2: FuturesRawRow[],
): { dates: string[]; spread: number[]; price1: number[]; price2: number[] } {
  const map1 = new Map<string, number>()
  const map2 = new Map<string, number>()

  for (const r of rows1) {
    if (r.close != null) map1.set(r.date, r.close)
  }
  for (const r of rows2) {
    if (r.close != null) map2.set(r.date, r.close)
  }

  const commonDates = [...new Set([...map1.keys(), ...map2.keys()])].sort()

  const dates: string[] = []
  const spread: number[] = []
  const price1: number[] = []
  const price2: number[] = []

  for (const d of commonDates) {
    const p1 = map1.get(d)
    const p2 = map2.get(d)
    if (p1 != null && p2 != null) {
      dates.push(d)
      price1.push(p1)
      price2.push(p2)
      spread.push(p1 - p2)
    }
  }

  return { dates, spread, price1, price2 }
}

/**
 * 获取品种显示名称
 */
export function getSymbolName(symbol: string): string {
  return SYMBOL_NAMES[symbol] ?? symbol
}

/**
 * 格式化期货价格（保留2位小数）
 */
export function formatFuturesPrice(value: number | null): string {
  if (value == null) return '-'
  return value.toFixed(2)
}
