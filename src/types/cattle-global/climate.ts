import type { OHLCPoint, PricePoint } from './common'

// ── ENSO 相位枚举 ──

/** ENSO 相位枚举 */
export type EnsoPhaseType = 'El Niño' | 'Neutral' | 'La Niña'

/** IOD 相位枚举 */
export type IodPhaseType = 'Positive' | 'Neutral' | 'Negative'

/** 叠加态组合键：ENSO 相位 × IOD 相位的 9 种组合 */
export type SuperpositionKey = `${EnsoPhaseType}_${IodPhaseType}`

/** 气候效应等级 */
export type ClimateEffectLevel =
  | 'strong_enhance'
  | 'enhance'
  | 'neutral'
  | 'suppress'
  | 'strong_suppress'
  | 'mixed'

/** 气候叠加态效应 */
export interface ClimateEffect {
  level: ClimateEffectLevel
  description: string
}

/** 叠加态诊断结果 */
export interface SuperpositionDiagnosis {
  key: SuperpositionKey
  ensoPhase: EnsoPhaseType
  iodPhase: IodPhaseType
  oniValue: number
  dmiValue: number
  climateEffects: Record<string, ClimateEffect>
  summary: string
  historicalFrequency?: number | null
  lastOccurrence?: number | null
}

/** 遥相关信号 */
export interface TeleconnectionSignal {
  name: 'AO' | 'NAO' | 'EAWR' | 'PNA'
  phase: 'Positive' | 'Negative' | 'Neutral'
  value: number
  threshold: number
  climateEffect: string
}

/** 遥相关综合诊断 */
export interface TeleconnectionDiagnosis {
  signals: TeleconnectionSignal[]
  summary: string
}

/** 综合气候判断 */
export interface ClimateJudgment {
  mainText: string
  confidence: 'high' | 'medium' | 'low'
  keyDrivers: string[]
}

// ── ENSO 诊断 ──

/** ENSO 状态诊断结果（NOAA + BOM 标准交叉验证） */
export interface EnsoDiagnosis {
  phase: 'El Niño' | 'La Niña' | 'Neutral'
  strength: 'Weak' | 'Moderate' | 'Strong' | 'Very Strong' | 'Super' | ''
  oniValue: number // 最近一个季节的 ONI 值
  oniQuarters: number // 当前相位的连续季度数
  roniValue: number // 最近一个季节的 RONI 值（相对 ONI，已去趋势）
  roniQuarters: number // RONI 当前相位的连续季度数
  soiValue: number // 最近月度 SOI
  meiValue: number // 最近双月 MEI
  nino34Anom: number // 最近 Niño-3.4 异常值
  nino34Bom: number // 最近 Niño-3.4 SST 距平 (ERSSTv5, 1991-2020 基线; BOM 判定口径 ≥+0.8)
  bomPhase: 'El Niño' | 'La Niña' | 'Neutral' // BOM 标准判定
  verification: 'consistent' | 'divergent' | 'neutral' // NOAA vs BOM 一致性
  summary: string // 一句话中文诊断摘要
}

// ── 气候数据 ──

/** 单点时间序列 */
export interface ClimatePoint {
  date: string
  value: number
}

/** MJO RMM 日度相位诊断数据点 */
export interface MjoRmmPoint {
  date: string
  rmm1: number
  rmm2: number
  phase: number // 1-8 MJO相位, 0=弱MJO
  amplitude: number // sqrt(rmm1²+rmm2²)
}

/** 多指标时间序列（用于多折线图） */
export interface ClimateMultiPoint {
  date: string
  [key: string]: string | number
}

/** 热力图数据点（nino_weekly 等周度/日度多经度数据） */
export interface ClimateHeatmapCell {
  date: string
  /** 经度或类别键 */
  axis: string
  value: number
}

// ═══ 谷物期货 ═══
export interface GrainFuturesSeries {
  symbol: string // 'ZC'(玉米) | 'ZW'(小麦) | 'ZS'(大豆)
  symbolName: string // '玉米' | '小麦' | '大豆'
  ohlc: OHLCPoint[] // K 线数据
  closeLine: PricePoint[] // 收盘价折线
}

// ═══ QBO ═══
export interface QboPoint {
  date: string
  qbo30: number // 30hPa 层
  qbo50: number // 50hPa 层
}

// ═══ 牧区干旱 ═══
export interface PastureDroughtPoint {
  date: string
  region: string
  droughtScore: number
  precipAnomaly: number
  tempAnomaly: number
}

export interface PastureNdviPoint {
  date: string
  region: string
  soilMoisture: number
  evapotranspiration: number
  temp: number
}

export interface PastureSpeiPoint {
  date: string
  region: string
  spei: number
  pet: number
  waterBalance: number
}

// ═══ 牧区天气 ═══
export interface PastureWeatherDailyPoint {
  date: string
  region: string
  tempMean: number
  precipSum: number
  humidityMean: number
}

export interface PastureWeatherMonthlyPoint {
  date: string
  region: string
  tempMean: number
  precipSum: number
  humidityMean: number
  thiDaysGt72: number // 月内 THI > 72 的天数（热应激指标）
}

/** 125km 网格天气点 */
export interface PastureWeather125Point {
  date: string
  pointId: string
  region: string
  lat: number
  lon: number
  tempMean: number
  tempMax: number
  tempMin: number
  precipSum: number
  humidityMean: number
  windSpeed: number
  thi: number
  source: string
}

// ═══ PDSI 干旱指数 ═══
export interface PdsiStatePoint {
  date: string // YYYY-MM
  stateCode: string
  stateName: string
  pdsi: number
}

/** NASS 美国牧场状况评级（USDA 官方周度数据） */
export interface NassPastureConditionPoint {
  date: string // week_ending
  stateCode: string // state_code (e.g. 'TX', 'US')
  stateName: string // state_name (e.g. 'Texas')
  conditionClass: string // EXCELLENT | GOOD | FAIR | POOR | VERY_POOR
  value: number // 百分比
}

// ═══ ClimateData 聚合 ═══

export interface ClimateData {
  // A. ENSO主信号
  /** A1 ONI 海洋尼诺指数（季节） */
  oni: ClimatePoint[]
  /** A1b RONI 相对海洋尼诺指数（季节，距平已去趋势） */
  roni: ClimatePoint[]
  /** A2 SOI 南方涛动指数（月度） */
  soi: ClimatePoint[]
  /** A2b SOI 南方涛动指数（日频, Long Paddock QLD Gov） */
  soiDaily: ClimatePoint[]
  /** A2c SOI 南方涛动指数（月度, Long Paddock QLD Gov, 1887-1989 基准） */
  soiLpMonthly: ClimatePoint[]
  /** A3 MEI 多变量ENSO指数 */
  mei: ClimatePoint[]
  /** A4 Niño各区SST（异常值）多折线 */
  ninoSstAnom: { date: string; nino12: number; nino3: number; nino34: number; nino4: number }[]
  /** A5 Niño各区SST（周度） */
  ninoWeekly: { date: string; nino12: number; nino3: number; nino34: number; nino4: number }[]

  // B. 放大/衰减
  /** B1 PDO 太平洋年代际振荡 */
  pdo: ClimatePoint[]
  /** B2 太平洋暖池指数 */
  pacWarmpool: ClimatePoint[]
  /** B3 西半球暖池面积异常 */
  whwp: ClimatePoint[]

  // C. 区域冲击
  /** C1 IOD 印度洋偶极子（月度） */
  iod: ClimatePoint[]
  /** C1b IOD 印度洋偶极子（周度 BOM） */
  iodWeekly: ClimatePoint[]
  /** C2 AO/AAO */
  aoAao: { date: string; ao: number; aao: number }[]
  /** C3 NAO */
  nao: ClimatePoint[]
  /** C4 EA/WR */
  eaWr: ClimatePoint[]
  /** C5 遥相关 PNA/WP/EPNP */
  teleconn: { date: string; pna: number; wp: number; epnp: number }[]
  /** C6 大西洋SST（原始+异常） */
  atlSst: {
    date: string
    natl: number
    natlAnom: number
    satl: number
    satlAnom: number
    trop: number
    tropAnom: number
  }[]
  /** C7 TNA/TSA */
  tnaTsa: { date: string; tna: number; tsa: number }[]
  /** C8 TNI */
  tni: ClimatePoint[]

  // ── P0 新增: AMO / MJO RMM / BOM Niño-3.4 ──
  /** C9 AMO 大西洋多年代际振荡（月度） */
  amo: ClimatePoint[]
  /** C10 BOM Relative Niño-3.4（周度） */
  nino34Bom: ClimatePoint[]
  /** E3 MJO RMM 日度相位诊断 */
  mjoRmm: MjoRmmPoint[]

  // D. 背景趋势
  /** D1 NASA 温度异常 月度热力图（年×月） */
  gistempMonthly: { date: string; value: number }[]
  /** D2 NASA 温度异常 年均趋势（Jones + DN 双线） */
  gistempAnnual: { date: string; jones: number; dn: number }[]

  // E. 高频监测
  /** E1 MJO 200hPa 速度势 经度×时间（按月聚合） */
  mjoVp200: { date: string; axis: string; value: number }[]
  /** E2 OLR 射出长波辐射 */
  olr: ClimatePoint[]

  // F. 扩展数据（谷物期货 / QBO / 牧区干旱 / 牧区天气）
  /** F1 谷物期货（玉米/小麦/大豆） */
  grainFutures: GrainFuturesSeries[]
  /** F2 QBO 准两年振荡 */
  qbo: QboPoint[]
  /** F3 牧区干旱指数 */
  pastureDrought: PastureDroughtPoint[]
  /** F4 牧区 NDVI */
  pastureNdvi: PastureNdviPoint[]
  /** F5 牧区 SPEI */
  pastureSpei: PastureSpeiPoint[]
  /** F6 牧区日度天气 */
  pastureWeatherDaily: PastureWeatherDailyPoint[]
  /** F7 牧区月度天气 */
  pastureWeatherMonthly: PastureWeatherMonthlyPoint[]
  /** F8 125km 网格天气（日度，Brazil Cerrado/Pantanal + New Zealand） */
  pastureWeather125: PastureWeather125Point[]
  /** F9 NASS 美国牧场状况评级 */
  nassPastureCondition?: NassPastureConditionPoint[]
  /** F10 美国州级 PDSI 干旱指数 */
  pdsiState: PdsiStatePoint[]
}
