/**
 * 工作流模块 TypeScript 类型定义
 * ==============================
 * 替代 store / API / composable 中泛滥的 Record<string, unknown>
 */

/** 工作流运行状态枚举 */
export type WorkflowRunStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'queued'

/** 工作流实体 */
export interface Workflow {
  id: string
  name: string
  status?: WorkflowRunStatus
  nodes: WorkflowNode[]
  edges: WorkflowEdge[]
  created_at: string
  updated_at: string
  description?: string
}

/** 工作流节点（简化版，对应 VueFlow Node） */
export interface WorkflowNode {
  id: string
  type?: string
  position: { x: number; y: number }
  data: WorkflowNodeData
  label?: string
}

/** 工作流节点数据 */
export interface WorkflowNodeData {
  label: string
  nodeType: string
  [key: string]: unknown
}

/** 工作流连线 */
export interface WorkflowEdge {
  id: string
  source: string
  target: string
  sourceHandle?: string | null
  targetHandle?: string | null
  type?: string
  animated?: boolean
}

/** 工作流运行记录 */
export interface WorkflowRun {
  id: string
  workflow_id: string
  status: WorkflowRunStatus
  started_at: string
  finished_at?: string | null
  error_msg?: string | null
  node_output?: Record<string, NodeOutputEntry> | NodeOutputEntry[]
}

/** 节点输出条目 */
export interface NodeOutputEntry {
  name?: string
  node_name?: string
  node_type?: string
  type?: string
  status?: string
  output?: unknown
  result?: unknown
  error_msg?: string | null
}

/** 运行日志条目 */
export interface WorkflowLog {
  id?: string
  timestamp?: string
  created_at?: string
  level: string
  message?: string
  msg?: string
}

/** 校验结果 */
export interface ValidateResult {
  valid: boolean
  errors: string[]
  warnings: string[]
}

/** 工作流模板 */
export interface WorkflowTemplate {
  id: string
  name: string
  description?: string
  created_at: string
  nodes?: WorkflowNode[]
  edges?: WorkflowEdge[]
}

/** 节点类型定义（后端返回） */
export interface NodeTypeDefinition {
  type: string
  label?: string
  name?: string
  icon?: string
  category?: string
}

/** 执行队列用户配额 */
export interface QueueUserQuota {
  running: number
  queued: number
  max_concurrent: number
}

/** 执行队列状态 */
export interface QueueStatus {
  user: QueueUserQuota
  global_running: number
}

/** API 通用分页响应 */
export interface PaginatedResponse<T> {
  items: T[]
  total?: number
}

/** 节点输出指标 */
export interface NodeMetric {
  label: string
  value: string
  type?: 'profit' | 'loss' | 'neutral'
}

/** 结构化的节点输出展示项 */
export interface NodeOutputItem {
  name: string
  nodeType: string
  status: string
  output: unknown
  chartData?: Record<string, unknown>
  metrics?: NodeMetric[]
}

/** El-Tag 类型（Element Plus tag type） */
export type ElTagType = '' | 'success' | 'warning' | 'danger' | 'info' | 'primary'

/** 节点参数定义 */
export interface ParamDef {
  label: string
  type: 'string' | 'number' | 'select'
  placeholder?: string
  step?: number
  options?: string[]
  default?: unknown
}
