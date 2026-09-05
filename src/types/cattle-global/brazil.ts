import type { PricePoint, PriceSeries, OHLCPoint } from './common'

// ── B3 期货连续合约组（BrazilDashboard 用） ──

export interface B3ContractPoint {
  date: string
  symbol: string
}

export interface B3ContractGroup {
  /** 合约标识 (e.g. "BGIK25") */
  monthCode: string
  /** 用户可读标签 (e.g. "5月2025") */
  label: string
  /** K线 OHLC 序列 */
  ohlc: OHLCPoint[]
  /** 成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: B3ContractPoint[]
}

/** B3 同月连续合约：把同月所有年份合约拼接为一条跨年序列 */
export interface B3ContinuousByMonth {
  /** 月份代码 (e.g. "F"=1月) */
  monthCode: string
  /** 中文月份标签 (e.g. "1月") */
  label: string
  /** 月份序号 (1-12) */
  monthNum: number
  /** 拼接后的 K线 OHLC 序列（按日期排序） */
  ohlc: OHLCPoint[]
  /** 拼接后的成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: B3ContractPoint[]
}

// ── 巴西聚合数据（BrazilDashboard 用） ──

export interface BrazilAggregatedData {
  /** 告警信息（截断/失败等） */
  warnings: string[]
  // ── 上游：国际基准与贸易 ──
  faoPriceUsd: PriceSeries[]
  faoPricePpi: PriceSeries[]
  /** Comtrade 巴西牛肉相关品类进出口金额（出口+进口合并，不区分流向，series 名只用品类名） */
  comtradeBeefCategory: PriceSeries[]
  comtradeBeefNetTrade: PriceSeries[]
  /** Comtrade 巴西品类数据缺失/过旧时的空态提示（正常为 null） */
  comtradeDataNote?: string | null
  // ── SECEX 月度贸易数据 ──
  /** SECEX 按 HS6 分类的月度出口额 */
  secexExport: PriceSeries[]
  /** SECEX 按 HS6 分类的月度进口额 */
  secexImport: PriceSeries[]
  /** SECEX 月度净出口（出口-进口），HS6 编码聚合 */
  secexNetExport: PriceSeries[]
  /** SECEX 按 NCM 8位编码分类的月度出口额 */
  secexExportHs8: PriceSeries[]
  /** SECEX 按 NCM 8位编码分类的月度进口额 */
  secexImportHs8: PriceSeries[]
  /** SECEX 月度净出口（出口-进口），HS8 编码聚合 */
  secexNetExportHs8: PriceSeries[]
  /** SECEX 月度进出口合并数据（HS6）：同一编码的出口和进口线在同一张图上 */
  secexCombined: PriceSeries[]
  /** SECEX 月度进出口合并数据（HS8/NCM）：同一编码的出口和进口线在同一张图上 */
  secexCombinedHs8: PriceSeries[]
  /** SECEX 按运输方式×流向聚合的月度贸易额（堆积折线图） */
  secexTransportByFlow: PriceSeries[]
  /** SECEX 按海关口岸聚合的月度贸易额 Top 10 + Other（堆积折线图） */
  secexCustomsTop: PriceSeries[]
  /** SECEX 运费 & 保险费月度趋势（堆积折线图） */
  secexFreightTrend: PriceSeries[]
  /** GAP1：巴西牛肉出口量(吨) 按 HS6 分组（名称带 -出口/-进口 后缀） */
  secexVolumeByHs: PriceSeries[]
  /** GAP1：巴西牛肉出口量(吨) 按 HS8(NCM) 分组 */
  secexVolumeByHs8: PriceSeries[]
  // ── 上游：饲草与饲料 ──
  /** FAO 饲料原料价格（玉米/大豆/小麦等，USD/tonne） */
  foragePriceUsd: PriceSeries[]
  /** FAO 饲料原料价格指数（PPI） */
  foragePricePpi: PriceSeries[]
  /** CEPEA 饲料谷物价格（玉米/大豆，BRL/arroba，日度）— 巴西 S1 饲料段专用 */
  cepeaFeedBrl: PriceSeries[]
  /** CEPEA 饲料谷物价格（玉米/大豆，USD/arroba，日度）— 巴西 S1 饲料段专用 */
  cepeaFeedUsd: PriceSeries[]
  // ── 中游：屠宰与生产 ──
  stateSlaughterQuantity: PriceSeries[]
  stateSlaughterQuantityShare: PriceSeries[]
  stateSlaughterQuantityHalfYear: PriceSeries[]
  stateSlaughterQuantityHalfYearShare: PriceSeries[]
  stateSlaughterQuantityYear: PriceSeries[]
  stateSlaughterQuantityYearShare: PriceSeries[]
  stateSlaughterWeight: PriceSeries[]
  stateSlaughterWeightShare: PriceSeries[]
  stateSlaughterWeightHalfYear: PriceSeries[]
  stateSlaughterWeightHalfYearShare: PriceSeries[]
  stateSlaughterWeightYear: PriceSeries[]
  stateSlaughterWeightYearShare: PriceSeries[]
  stateSlaughterUnits: PriceSeries[]
  stateSlaughterUnitsShare: PriceSeries[]
  stateSlaughterUnitsHalfYear: PriceSeries[]
  stateSlaughterUnitsHalfYearShare: PriceSeries[]
  stateSlaughterUnitsYear: PriceSeries[]
  stateSlaughterUnitsYearShare: PriceSeries[]
  categoryQuantity: PriceSeries[]
  categoryWeight: PriceSeries[]
  categoryAvgWeight: PriceSeries[]
  // ── 下游：价格与期货 ──
  cepeaIpeaDual: { cepea: PricePoint[]; ipea: PricePoint[] }
  cepeaMultiPriceBrl: PriceSeries[]
  cepeaMultiPriceUsd: PriceSeries[]
  cepeaBezerroPeso: PricePoint[]
  /** CEPEA Boi Gordo 现货（育肥牛，BRL/arroba，日度）— 期现结构图叠加现货基准线 */
  cepeaBoiGordo: PriceSeries[]
  beefCattleRatio: PriceSeries[]
  b3Futures: OHLCPoint[]
  b3ContractGroups: B3ContractGroup[]
  /** 同月连续合约：按月份代码（F/G/H/J/K/M/N/Q/U/V/X/Z）聚合同月跨年合约，拼接为一条 K 线 */
  b3ContinuousByMonth: B3ContinuousByMonth[]
  b3AvailableMonths: B3ContractGroup[]
  /** IBGE slaughter_monthly 全国屠宰总量（季度） */
  nationalSlaughterQuantity: PriceSeries[]
  /** IBGE slaughter_monthly 全国胴体总重量（季度） */
  nationalSlaughterWeight: PriceSeries[]
  /** IBGE 1088 牛生皮收购量（季度，用于鞣制，Unidades） */
  cattleHides: PriceSeries[]
  /** IBGE 1088 牛生皮收购量申报企业数（季度，Unidades） */
  cattleHidesInformants: PriceSeries[]
}
