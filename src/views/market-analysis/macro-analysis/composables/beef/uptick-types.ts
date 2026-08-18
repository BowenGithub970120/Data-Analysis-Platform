/**
 * 进口牛肉「每日涨跌统计」视图专用类型定义
 *
 * 这些类型在 `useUptickAnalysis`（聚合算法）与 `useUptickAnalysisChartOptions`
 * （图表配置）之间共享，是视图数据流的单一事实来源。
 */

/**
 * 每个厂号、每日的均价（已转 元/公斤，不前向填充）。
 *
 * 由 `useUptickAnalysis.aggregateDailyAverage` 在 `filteredRecords` 内
 * 按 (factoryCode, date) 分组求均值得到。
 */
export interface FactoryDailyPrice {
  factoryCode: string
  date: string
  /** 平均价（元/公斤，已 price/1000） */
  avgPrice: number
}

/**
 * 每日涨跌聚合（核心中间结构，也是汇总表的数据源）
 */
export interface DailyUptickSummary {
  /** 日期 YYYY-MM-DD */
  date: string
  /** 上涨厂号数 */
  upCount: number
  /** 下跌厂号数 */
  downCount: number
  /** 持平厂号数（含极小变动，见 epsilon） */
  flatCount: number
  /** 参与统计厂号数（当日有价且存在对照日） */
  totalCount: number
  /** 上涨比例（0~1 分数，upCount/totalCount） */
  upRatio: number
  /** 下跌比例（0~1 分数） */
  downRatio: number
  /** 持平比例（0~1 分数） */
  flatRatio: number
  /** 净涨跌强度（upCount - downCount，可正可负） */
  netCount: number
  /** 涨幅最大厂号 */
  maxUpFactory: string
  /** 对应绝对金额（元/公斤，正值） */
  maxUpAmount: number
  /** 对应涨幅 %（必填，决策 6） */
  maxUpPct: number
  /** 跌幅最大厂号 */
  maxDownFactory: string
  /** 对应绝对金额（元/公斤，负值） */
  maxDownAmount: number
  /** 对应跌幅 %（必填，决策 6） */
  maxDownPct: number
  /** 上涨厂号平均涨额（元/公斤） */
  avgUpAmount?: number
  /** 下跌厂号平均跌额（元/公斤，负值） */
  avgDownAmount?: number
}

/**
 * 图表数据源（由 dailySummaries 派生，喂给 chart-options）
 */
export interface UptickChartSource {
  /** 横轴日期（YYYY-MM-DD） */
  dates: string[]
  /** 堆叠柱 - 涨（厂号数） */
  upSeries: number[]
  /** 堆叠柱 - 跌（厂号数） */
  downSeries: number[]
  /** 堆叠柱 - 平（厂号数） */
  flatSeries: number[]
  /** 折线 - 上涨比例(%)，次坐标轴 */
  upRatioSeries: number[]
}
