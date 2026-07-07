/**
 * 策略模板库 — TypeScript 类型定义
 *
 * 定义策略模板、克隆请求等数据结构的类型。
 * T04 P1-3
 */

/** 模板分类 */
export type TemplateCategory = 'trend' | 'mean-reversion' | 'arbitrage' | 'ml' | 'custom'

/** 模板难度 */
export type TemplateDifficulty = 'beginner' | 'intermediate' | 'advanced'

/** 策略模板实体 */
export interface StrategyTemplate {
  /** 模板唯一标识 */
  id: string
  /** 模板名称 */
  name: string
  /** 模板分类 */
  category: TemplateCategory
  /** 模板描述 */
  description: string
  /** 标签列表 */
  tags: string[]
  /** 难度级别 */
  difficulty: TemplateDifficulty
  /** 策略代码（Python/Backtrader） */
  code: string
  /** 默认参数 */
  defaultParams: Record<string, unknown>
  /** 使用次数 */
  usageCount: number
  /** 创建时间（ISO 8601） */
  createdAt: string
}

/** 模板克隆请求体 */
export interface TemplateCloneRequest {
  /** 源模板 ID */
  templateId: string
  /** 新策略名称 */
  newStrategyName: string
}

/** 模板克隆响应体 */
export interface TemplateCloneResponse {
  /** 新策略 ID */
  newStrategyId: string
}

/** API 通用响应包装 */
export interface ApiResponse<T> {
  code: number
  data: T
  message: string
}

/** 分类筛选选项 */
export interface CategoryOption {
  label: string
  value: TemplateCategory | ''
}

/** 难度筛选选项 */
export interface DifficultyOption {
  label: string
  value: TemplateDifficulty | ''
}
