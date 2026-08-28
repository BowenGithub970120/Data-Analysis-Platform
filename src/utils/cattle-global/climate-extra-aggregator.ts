/**
 * 气候扩展数据聚合（7 个 extractor）
 * ===================
 * 从 climate-aggregator.ts 拆分而来。
 * 处理 7 张新表：grain_futures / qbo / pasture_drought_index / pasture_soil_moisture /
 * pasture_spei / pasture_weather_daily / pasture_weather_monthly
 */

import type {
  GrainFuturesSeries,
  QboPoint,
  PastureDroughtPoint,
  PastureNdviPoint,
  PastureSpeiPoint,
  PastureWeatherDailyPoint,
  PastureWeatherMonthlyPoint,
  PastureWeather125Point,
  NassPastureConditionPoint,
  PdsiStatePoint
} from '@/types/cattle-global'

/**
 * 从 grain_futures 表构建 GrainFuturesSeries[]
 * 表字段: id, date, symbol, symbol_name, open, high, low, close, volume
 */
export function extractGrainFutures(rows: Record<string, unknown>[]): GrainFuturesSeries[] {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const groups = new Map<string, { symbolName: string; ohlc: any[]; closeLine: any[] }>()

  for (const row of rows) {
    const symbol = row.symbol as string
    const symbolName = row.symbol_name as string
    const date = row.date as string

    if (!groups.has(symbol)) {
      groups.set(symbol, { symbolName, ohlc: [], closeLine: [] })
    }

    const g = groups.get(symbol)!
    g.ohlc.push({
      date,
      open: Number(row.open),
      high: Number(row.high),
      low: Number(row.low),
      close: Number(row.close)
    })
    g.closeLine.push({
      date,
      value: Number(row.close)
    })
  }

  return Array.from(groups.entries()).map(([symbol, g]) => ({
    symbol,
    symbolName: g.symbolName,
    ohlc: g.ohlc,
    closeLine: g.closeLine
  }))
}

/**
 * 从 qbo 表构建 QboPoint[]
 * 表字段: id, year, month, qbo_30, qbo_50
 */
export function extractQbo(rows: Record<string, unknown>[]): QboPoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      qbo30: Number(row.qbo_30),
      qbo50: Number(row.qbo_50)
    }))
    .sort((a, b) => a.date.localeCompare(b.date))
}

/**
 * 从 pasture_drought_index 表构建 PastureDroughtPoint[]
 * 表字段: id, region, year, month, precip_anomaly, temp_anomaly, drought_score
 */
export function extractPastureDrought(rows: Record<string, unknown>[]): PastureDroughtPoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      region: row.region as string,
      droughtScore: Number(row.drought_score),
      precipAnomaly: Number(row.precip_anomaly),
      tempAnomaly: Number(row.temp_anomaly)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}

/**
 * 从 pasture_soil_moisture 表构建 PastureNdviPoint[]
 * 表字段: id, region, year, month, soil_moisture, evapotranspiration, temp
 */
export function extractPastureNdvi(rows: Record<string, unknown>[]): PastureNdviPoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      region: row.region as string,
      soilMoisture: Number(row.soil_moisture),
      evapotranspiration: Number(row.evapotranspiration),
      temp: Number(row.temp)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}

/**
 * 从 pasture_spei 表构建 PastureSpeiPoint[]
 * 表字段: id, region, year, month, spei, pet, water_balance
 */
export function extractPastureSpei(rows: Record<string, unknown>[]): PastureSpeiPoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      region: row.region as string,
      spei: Number(row.spei),
      pet: Number(row.pet),
      waterBalance: Number(row.water_balance)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}

/**
 * 从 pasture_weather_daily 表构建 PastureWeatherDailyPoint[]
 * 表字段: id, region, date, temp_mean, precip_sum, humidity_mean
 */
export function extractPastureWeatherDaily(
  rows: Record<string, unknown>[]
): PastureWeatherDailyPoint[] {
  return rows
    .map((row) => ({
      date: row.date as string,
      region: row.region as string,
      tempMean: Number(row.temp_mean),
      precipSum: Number(row.precip_sum),
      humidityMean: Number(row.humidity_mean)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}

/**
 * 从 pasture_weather_monthly 表构建 PastureWeatherMonthlyPoint[]
 * 表字段: id, region, year, month, temp_mean, precip_sum, humidity_mean, thi_days_gt72
 */
export function extractPastureWeatherMonthly(
  rows: Record<string, unknown>[]
): PastureWeatherMonthlyPoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      region: row.region as string,
      tempMean: Number(row.temp_mean),
      precipSum: Number(row.precip_sum),
      humidityMean: Number(row.humidity_mean),
      thiDaysGt72: Number(row.thi_days_gt72)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}

/**
 * 从 nass_pasture_condition 表构建 NassPastureConditionPoint[]
 * 表字段: id, state_code, state_name, year, week_ending, condition_class, condition_pct
 * 注意: condition_class 原始值为 "PCT EXCELLENT" 格式，此处归一化为 "EXCELLENT"（去 PCT 前缀 + 空格转下划线）
 */
export function extractNassPastureCondition(
  rows: Record<string, unknown>[]
): NassPastureConditionPoint[] {
  return rows
    .map((row) => ({
      date: row.week_ending as string,
      stateCode: row.state_code as string,
      stateName: (row.state_name as string) || '',
      conditionClass: ((row.condition_class as string) || '')
        .replace(/^PCT\s+/, '')
        .replace(/\s+/g, '_')
        .toUpperCase(),
      value: Number(row.condition_pct)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.stateCode.localeCompare(b.stateCode))
}

/**
 * 从 us_pdsi_state 表构建 PdsiStatePoint[]
 * 表字段: id, state_code, state_name, year, month, pdsi
 */
export function extractUsPdsiState(rows: Record<string, unknown>[]): PdsiStatePoint[] {
  return rows
    .map((row) => ({
      date: `${row.year}-${String(row.month).padStart(2, '0')}`,
      stateCode: row.state_code as string,
      stateName: (row.state_name as string) || '',
      pdsi: Number(row.pdsi)
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.stateCode.localeCompare(b.stateCode))
}

/**
 * 从 pasture_weather_125 表构建 PastureWeather125Point[]
 * 表字段: id, point_id, region, lat, lon, date,
 *         temp_mean, temp_max, temp_min, precip_sum,
 *         humidity_mean, wind_speed, thi, source
 */
export function extractPastureWeather125(
  rows: Record<string, unknown>[]
): PastureWeather125Point[] {
  return rows
    .map((row) => ({
      date: row.date as string,
      pointId: row.point_id as string,
      region: row.region as string,
      lat: Number(row.lat),
      lon: Number(row.lon),
      tempMean: Number(row.temp_mean),
      tempMax: Number(row.temp_max),
      tempMin: Number(row.temp_min),
      precipSum: Number(row.precip_sum),
      humidityMean: Number(row.humidity_mean),
      windSpeed: Number(row.wind_speed),
      thi: Number(row.thi),
      source: row.source as string
    }))
    .sort((a, b) => a.date.localeCompare(b.date) || a.region.localeCompare(b.region))
}
