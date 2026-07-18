/**
 * 气候数据聚合（cattle_climate.db 20 张表）
 * ===================
 * Barrel re-export — 原 1897 行已拆分为 climate/ 目录。
 *
 * - climate-base.ts    基础/工具：CLIMATE_META, NINO_REGIONS, aggregateClimateData, calcMjoPhase
 * - climate-signals.ts 气候信号诊断：ENSO/IOD/PDO/AMO/MJO/叠加态/综合判断/遥相关/历史对比
 */

export * from './climate/climate-base'
export * from './climate/climate-signals'
