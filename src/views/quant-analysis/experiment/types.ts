/**
 * 实验数据类型定义
 * 替换 Record<string, unknown>，提供完整的类型安全
 */

/** 实验状态枚举 */
export type ExperimentStatus =
  | 'pending'
  | 'queued'
  | 'running'
  | 'analyzing'
  | 'completed'
  | 'failed'

/** Element Plus ElTag type 别名（Element Plus 标准 type 联合） */
export type ElTagType = 'primary' | 'success' | 'info' | 'warning' | 'danger'

/** 实验主体 */
export interface Experiment {
  id: string
  name: string
  strategy_id: string
  strategy_name?: string
  status: ExperimentStatus
  mode?: 'normal' | 'ai_pipeline' | 'evolution'
  started_at?: string
  completed_at?: string
  created_at: string
  updated_at?: string
  /** 参数空间 JSON */
  parameterSpace?: Record<string, unknown>
  parameters?: Record<string, unknown>
  /** 实验结果列表 */
  results?: ExperimentResult[]
  /** 运行进度 (0~100) */
  progress?: number
  /** 当前运行阶段描述 */
  progressStage?: string
  /** 收益曲线数据 */
  equity_curve?: EquityCurvePoint[]
}

/** 实验结果（单次策略评分） */
export interface ExperimentResult {
  strategy_id: string
  strategy_name?: string
  total_return: number
  sharpe_ratio: number
  max_drawdown: number
  score: number
  /** 收益曲线 */
  equity_curve?: EquityCurvePoint[]
  /** 其他指标 */
  [key: string]: unknown
}

/** 收益曲线数据点 */
export interface EquityCurvePoint {
  date: string
  equity: number
  benchmark?: number
}

/** 创建实验表单 */
export interface CreateExperimentPayload {
  name: string
  strategy_id: string
  start_date: string
  end_date: string
  parameterSpace?: Record<string, unknown>
}

/** AI Pipeline 请求参数 */
export interface AiPipelinePayload {
  strategy_id: string
  objective: string
  max_rounds: number
  mode: 'ai_pipeline' | 'evolution'
  population_size?: number
  mutation_rate?: number
  generations?: number
  parameterSpace?: Record<string, unknown>
}

/** SSE 进度事件 */
export interface ExperimentProgressEvent {
  experiment_id: string
  status: ExperimentStatus
  progress: number
  stage: string
  message?: string
}

/** 运行进度状态 */
export interface RunProgress {
  experimentId: string
  status: ExperimentStatus
  progress: number
  stage: string
  message: string
}
