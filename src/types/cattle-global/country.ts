/**
 * 国家维度图表数据类型聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1074 行的单体、75 个类型导出，超出前端架构门禁的
 * 单文件 1000 行上限。2026-09-24 按「国别 + 主题」拆分为 7 个模块：
 *   uruguay / usa / eu / oceania / canada / trade / aggregated
 *
 * 拆分依据：先 strip 注释再统计类型间引用，得到真实依赖图（未 strip 会因「下一段
 * 标题注释里写着下一个类型名」而得到每个类型都引用下一个的假图）。真实依赖是
 * **单向无环**的：
 *   aggregated → {uruguay, usa, eu, oceania, canada, trade}   （CountryAggregatedData
 *     逐字段引用各业务模块的类型，是唯一的汇合点）
 *   trade      → 自身（TradeByDimensionSeries 引用 TradeDimension）
 *   usa        → 自身（USAExtendedData 引用 Phase 1 各 Point 类型）
 * 其余模块彼此零依赖。
 *
 * 这里只做再导出，**对外类型 API 完全不变**——下游文件无需改动即可继续
 * `import type { xxx } from '@/types/cattle-global/country'`。
 *
 * @see ./country/ — 拆分后的 7 个模块
 */

export * from './country/uruguay'
export * from './country/usa'
export * from './country/eu'
export * from './country/oceania'
export * from './country/canada'
export * from './country/trade'
export * from './country/aggregated'
