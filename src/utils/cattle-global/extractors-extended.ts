/**
 * Extended extractors 聚合入口（兼容层）。
 *
 * 历史背景：本文件曾是一个 1941 行的单体，超出前端架构门禁的单文件 1000 行上限。
 * 2026-09-24 按「国别 + 主题」拆分为 7 个模块：
 *   uruguay / uruguay-prices / usa / forage / canada / oceania / eu
 *
 * 拆分依据：先 strip 注释再统计符号间调用，得到一张极稀疏的真实依赖图——
 * 仅 6 条边（FORAGE_ITEMS、COUNTRY_AREA_MAP → 两个 FAO 饲料价格函数；
 * BEEF_CN8_NAMES → extractEuroBeefTrade；MILKITEM_ZH → extractEuroFatprot；
 * EU_COUNTRY_ZH → extractEuroMilkPrice / extractEuroCropPrice），
 * 且每条边的两端都落在同一语义分组内，因此 7 个模块彼此零依赖、无环。
 *
 * 这里只做再导出，**对外 API 完全不变**——下游文件无需改动即可继续
 * `import { xxx } from './extractors-extended'`。
 *
 * @see ./extractors-extended/ — 拆分后的 7 个模块
 * @see ./extractors-core.ts — 8 国核心图表（KPI / 价格 / 屠宰 / 存栏 / 贸易）
 */

export * from './extractors-extended/uruguay'
export * from './extractors-extended/uruguay-prices'
export * from './extractors-extended/usa'
export * from './extractors-extended/forage'
export * from './extractors-extended/canada'
export * from './extractors-extended/oceania'
export * from './extractors-extended/eu'
