/**
 * Cattle Global 数据查询 API 聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1044 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按数据域拆分为 8 个模块：
 *   core（客户端/路径常量/共享类型）
 *   catalog（数据源与表查询）climate（气候·干旱·GRACE）
 *   usda-ers-nass（ERS/NASS 年报）usda-ams（AMS LMR 价格）
 *   supply-demand（FAO + WASDE）secex（巴西贸易）sampling（大表采样）
 *
 * 这里只做再导出，**对外 API 完全不变**——所有下游文件无需改动即可继续
 * `import { xxx } from '@/api/market/cattle-global'`。
 *
 * @see ./cattle-global/ — 拆分后的 8 个模块
 */

export * from './cattle-global/core'
export * from './cattle-global/catalog'
export * from './cattle-global/climate'
export * from './cattle-global/usda-ers-nass'
export * from './cattle-global/usda-ams'
export * from './cattle-global/supply-demand'
export * from './cattle-global/secex'
export * from './cattle-global/sampling'
