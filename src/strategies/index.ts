import type { ResearchStrategy } from './types'

export * from './types'
export * from './lifecycle'
export * from './param-consistency'

/**
 * 前端预置研究策略已全量下线，策略统一以后端 library/ 目录为唯一来源。
 * 新增策略请在后端 `backtrader_engine/strategies/library/<NNN_name>/` 下建目录，
 * 前端通过 library API 动态加载，此处保持为空数组。
 */
export const defaultResearchStrategies: ResearchStrategy[] = []
