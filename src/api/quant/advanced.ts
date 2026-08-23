/**
 * 高级回测 API
 * =================
 * 对接后端 backtrader_engine.advanced 模块：
 * - Walk-Forward Analysis
 * - Monte Carlo Simulation
 * - Vectorized Backtest
 * - Genetic Factor Mining
 * - Tick Data
 * - Strategy Deployment
 * - Task Queue
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post, get } = createApi(API_PREFIX.BACKTRADER)

// ── 类型定义 ──────────────────────────────────────────────

export interface WalkForwardWindow {
  window_id: number
  train_period: string
  test_period: string
  best_params: Record<string, number | string | boolean>
  oos_metrics: {
    sharpe: number
    max_drawdown: number
    total_return: number
    annualized_return: number
  }
}

export interface WalkForwardResult {
  windows: Array<{
    window_id: number
    train_start: string
    train_end: string
    test_start: string
    test_end: string
    best_params: Record<string, number | string | boolean>
    oos_metrics: {
      sharpe: number
      max_drawdown: number
      total_return: number
      annualized_return: number
    }
  }>
  oos_equity_curve: number[] | null
  aggregated_metrics: {
    sharpe: number
    max_drawdown: number
    total_return: number
    annualized_return: number
  }
  n_windows: number
  summary(): { n_windows: number; aggregated_metrics: object; windows: WalkForwardWindow[] }
}

export interface MonteCarloResult {
  n_simulations: number
  final_values: number[]
  max_drawdowns: number[]
  sharpe_ratios: number[]
  var_95: number
  cvar_95: number
  probability_of_loss: number
  confidence_intervals: Record<string, { low: number; high: number }>
  final_value_stats: { mean: number; median: number; std: number; min: number; max: number }
  max_drawdown_stats: { mean: number; median: number; worst: number }
  summary(): Record<string, number | string | boolean>
}

export interface VectorBTResult {
  equity_curve: number[]
  positions: number[]
  returns: number[]
  trades: Array<{
    timestamp: string
    price: number
    position_before: number
    position_after: number
    cost: number
  }>
  metrics: {
    total_return: number
    annualized_return: number
    sharpe: number
    max_drawdown: number
    win_rate: number
    n_trades: number
  }
  n_trades: number
  summary(): Record<string, number | string | boolean>
}

export interface GeneticFactorResult {
  n_generations: number
  n_total_evaluated: number
  best_individuals: Array<{
    expression: string
    fitness: number
    generation: number
  }>
  history: Array<{
    generation: number
    best_fitness: number
    best_expression: string
    avg_fitness: number
  }>
  summary(): Record<string, number | string | boolean>
}

export interface TickDataResult {
  n_ticks: number
  n_bars: number
  freq: string
  first_price: number
  last_price: number
  price_range: number
  mean_volume: number
  total_volume: number
  first_timestamp: string
  last_timestamp: string
  summary(): Record<string, number | string | boolean>
}

export interface DeploymentRecord {
  strategy_id: string
  stage: string
  created_at: string
  history: Array<{ stage: string; timestamp: string; metrics?: Record<string, number> }>
  metrics: Record<string, number>
}

export interface DeploymentListResult {
  deployments: DeploymentRecord[]
}

export interface TaskQueueStats {
  total: number
  queue_size: number
  running: number
  max_concurrent: number
  by_status: Record<string, number>
}

// ── API 调用 ──────────────────────────────────────────────

export const runWalkForward = (params: {
  train_size: number
  test_size: number
  step_size?: number
  returns: number[]
  timestamps?: string[]
}) => post<WalkForwardResult>('/walk-forward', params)

export const runMonteCarlo = (params: {
  n_simulations: number
  seed?: number
  returns: number[]
}) => post<MonteCarloResult>('/monte-carlo', params)

export const vectorBacktest = (params: {
  initial_capital: number
  commission_rate: number
  slippage_rate: number
  returns: number[]
  timestamps?: string[]
}) => post<VectorBTResult>('/vector-backtest', params)

export const runGeneticFactor = (params: {
  population_size: number
  n_generations: number
  mutation_rate: number
  crossover_rate: number
  seed: number
}) => post<GeneticFactorResult>('/genetic-factor', params)

export const aggregateTicks = (params: { n_ticks: number; freq: string; seed: number }) =>
  post<TickDataResult>('/tick-aggregate', params)

export const listDeployments = () => get<DeploymentListResult>('/deployments')

export const createDeployment = (params: {
  strategy_id: string
  backtest_metrics?: Record<string, number> | null
}) => post<DeploymentRecord>('/deployments', params)

export const promoteDeployment = (params: { strategy_id: string; target_stage: string }) =>
  post<DeploymentRecord>(`/deployments/${encodeURIComponent(params.strategy_id)}/promote`, {
    target_stage: params.target_stage
  })

export const getQueueStats = () => get<TaskQueueStats>('/queue/stats')

export const registerTestHandler = (params: { name: string }) =>
  post<{ registered: string[] }>('/queue/register-test', params)

/** T3: 派发真实任务到队列（替代 registerTestHandler） */
export const dispatchTask = (params: {
  name: string
  params?: Record<string, unknown>
  priority?: number
}) => post<{ task_id: string; name: string; priority: number }>('/queue/dispatch', params)
