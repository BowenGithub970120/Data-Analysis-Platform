/**
 * 核心 extractors 聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 2195 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按职责拆分为 6 个模块：
 *   kpi / prices / supply / trade / breakdown / uk
 *
 * 这里只做再导出，**对外 API 完全不变**——7 个下游文件无需改动即可继续
 * `import { xxx } from './extractors-core'`。后续如需收窄依赖，可以直接改
 * 指向具体模块，那时删掉本 barrel 即可。
 *
 * @see ./extractors-core/ — 拆分后的 6 个模块
 * @see ./extractors-extended.ts — CP5/CP6 补全与国别专属 extractor
 */

export * from './extractors-core/kpi'
export * from './extractors-core/prices'
export * from './extractors-core/supply'
export * from './extractors-core/trade'
export * from './extractors-core/breakdown'
export * from './extractors-core/uk'
