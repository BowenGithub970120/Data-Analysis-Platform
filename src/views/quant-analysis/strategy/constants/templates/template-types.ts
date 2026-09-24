/**
 * 策略模板库 — 模板类型定义
 */
export interface StrategyCodeTemplate {
  /** 唯一标识 */
  id: string
  /** 模板名称 */
  name: string
  /** 简短描述 */
  description: string
  /** 分类 */
  category: 'trend' | 'mean-reversion' | 'arbitrage' | 'multi-factor'
  /** 难度 */
  difficulty: 'beginner' | 'intermediate' | 'advanced'
  /** 标签 */
  tags: string[]
  /** 适用场景 */
  suitableFor: string
  /** 策略逻辑说明 */
  logic: string
  /** 风险提示 */
  riskNote: string
  /** 策略代码框架 */
  code: string
}
