/**
 * EmptyState 4 类文案常量（Cattle Global 6 国 Tab 重构 · 架构 §8.3 / §8.6 Q6）
 *   - 单一来源：所有 section 组件不得硬编码中文。
 *   - 4 类 variant 对应 PRD §6.3 缺漏场景，后续 i18n 仅替换本文件。
 */

export const DB_MISSING = {
  title: '指标待补',
  description: '数据采集未完成，请联系数据团队补录该指标',
  iconClass: 'mac-empty--db-missing'
} as const

export const SOURCE_UNCOVERED = {
  title: '数据源未覆盖',
  description: '当前国家/指标未在采集清单中',
  iconClass: 'mac-empty--source-uncovered'
} as const

export const INSUFFICIENT_DATA = {
  title: '数据量不足',
  description: '历史样本少于 10 行，无法形成有效可视化',
  iconClass: 'mac-empty--insufficient-data'
} as const

export const CROSS_SOURCE = {
  title: '数据源跨库验证中',
  description: '多源数据正在对齐，暂未展示',
  iconClass: 'mac-empty--cross-source'
} as const

/** 第 5 类：设计上无采集计划（区别于 source-uncovered） */
export const NO_PLAN = {
  title: '设计上未规划采集',
  description: '当前国家该指标设计上无独立采集计划',
  iconClass: 'mac-empty--no-plan'
} as const

/** 5 类 variant 的字面量联合类型 */
export type EmptyStateVariant =
  | 'db-missing'
  | 'source-uncovered'
  | 'insufficient-data'
  | 'cross-source'
  | 'no-plan'

/** variant 字符串 → 文案常量的映射（供 CountryEmptyState 查询） */
export const EMPTY_STATE_VARIANTS: Record<
  EmptyStateVariant,
  {
    title: string
    description: string
    iconClass: string
  }
> = {
  'db-missing': DB_MISSING,
  'source-uncovered': SOURCE_UNCOVERED,
  'insufficient-data': INSUFFICIENT_DATA,
  'cross-source': CROSS_SOURCE,
  'no-plan': NO_PLAN
}
