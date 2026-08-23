// 审计#9批次8: 类型错误已修复
/**
 * Backtrader 回测 API
 */

import { createApi } from '@/utils/http/api-base'
import { normalizeQuantDataSource } from '@/utils/quant-data-source'
import { authFetch } from '@/utils/http/auth-fetch'
import { createSSEStream, type SSEStreamController } from '@/utils/sse-stream'
import { API_PREFIX } from '@/config/app.config'
import type { Trade } from '@/types/quant-trade'

export interface Strategy {
  id: string
  name: string
  description: string
  params: StrategyParam[]
  indicators: string[]
}

export interface StrategyParam {
  name: string
  label: string
  type: string
  default: number
  min?: number
  max?: number
}

export interface LibraryStrategy {
  id: string
  name: string
  description: string
  params: StrategyParam[]
  category: string
  indicators: string[]
  readme: string
  runtime_type?: 'standard' | 'signal_adapter' | 'demo_strategy' | 'single_feed_multi_period'
  asset_scope?: 'general' | 'stock' | 'bond' | 'futures' | 'crypto'
  requires_special_data?: boolean
  data_profile?: string
  required_columns?: string[]
  source: 'library'
}

export interface CommissionTemplateConfig {
  template?: 'stock_a_share' | 'futures_value' | 'futures_fixed' | 'custom'
  rate?: number
  stampDuty?: number
  minCommission?: number
  futuresFeeMode?: 'value' | 'fixed'
  futuresFeePerLot?: number
}

export interface BacktestExecutionOptions {
  slippage_mode?: 'none' | 'percent' | 'fixed'
  slippage_value?: number
  slip_open?: boolean
  slip_match?: boolean
  slip_out?: boolean
  slip_limit?: boolean
  liquidity_limit_mode?: 'none' | 'fixed_size' | 'bar_percent' | 'bar_point_percent'
  liquidity_limit_value?: number
  liquidity_minmov?: number
  execution_mode?: 'default' | 'cheat_on_open' | 'cheat_on_close'
}

/**
 * 回测请求基础参数（通用，与策略无关）
 */
export interface BaseBacktestRequest extends BacktestExecutionOptions, CommissionTemplateConfig {
  symbol: string
  strategy: string
  benchmark_symbol?: string
  /** 策略代码：将自定义 Python/Backtrader 代码直接传入回测引擎 */
  strategy_code?: string
  start_date: string
  end_date: string
  initial_capital?: number
  commission?: number
  period?: string
  reference_period?: string
  data_source?: 'auto' | 'xtquant' | 'akshare' | 'tushare' | 'csv'
  csv_path?: string
  data_profile?: string
  required_columns?: string[]
}

/**
 * 策略特定参数（按策略类型使用 discriminated union）
 * 使用 [key: string] 保留灵活性，但推荐使用具体的策略参数类型
 */
export interface StrategySpecificParams {
  /** 双均线策略参数 */
  sma1?: number
  sma2?: number
  fast_period?: number
  slow_period?: number
  fast_window?: number
  slow_window?: number

  /** RUMI 策略参数 */
  rumi_window?: number

  /** 突破/反转策略参数 */
  observe_percent?: number
  reverse_percent?: number
  break_percent?: number
  obs_window?: number
  noon_obs_window?: number

  /** 布林带策略参数 */
  period_value?: number
  devfactor?: number

  /** RSI/超买超卖策略参数 */
  oversold?: number
  overbought?: number
  threshold?: number

  /** ATR 止损策略参数 */
  atr_period?: number
  atr_mult?: number
  atr_window?: number
  atr_mult_stoploss?: number
  atr_mult_takeprofit?: number
  period_atr?: number

  /** 通用策略参数 */
  hold_bars?: number
  entry_period?: number
  exit_period?: number
  exitbars?: number
  risk_pct?: number
  max_pyramids?: number
  trailing_percent?: number
  capital?: number
  period_ma?: number
  maperiod?: number
  rev?: boolean
  use_stop?: boolean
  risk_appetite?: number
  contract_size?: number
  max_holding_window?: number
  printlog?: boolean
  open_twice?: boolean
  use_multi_timeframe?: boolean

  /** 交易时段参数 */
  trade_start_time?: string
  force_close_time?: string
  morning_begin?: string
  morning_end?: string
  afternoon_begin?: string
  afternoon_end?: string

  /** 滑点参数（已通过 BacktestExecutionOptions 继承，此处保留兼容） */
  slippage_mode?: 'none' | 'percent' | 'fixed'
  slippage_value?: number
  slip_open?: boolean
  slip_match?: boolean
  slip_out?: boolean
  slip_limit?: boolean

  /** 流动性限制 */
  liquidity_limit_mode?: 'none' | 'fixed_size' | 'bar_percent' | 'bar_point_percent'
  liquidity_limit_value?: number
  liquidity_minmov?: number

  /** 执行模式 */
  execution_mode?: 'default' | 'cheat_on_open' | 'cheat_on_close'

  /** 手续费模板相关数值参数（el-input-number v-model 需要显式 number 类型） */
  stamp_duty?: number
  min_commission?: number
  futures_fee_mode?: 'value' | 'fixed'
  futures_fee_per_lot?: number
  commission_template?: 'stock_a_share' | 'futures_value' | 'futures_fixed' | 'custom'

  /** 期货/期权参数 */
  margin_ratio?: number
  contract_multiplier?: number
  option_type?: 'call' | 'put'
  expiry_date?: string
  strike_price?: number
  risk_free_rate?: number

  /** 允许额外参数传递 */
  [key: string]:
    | string
    | number
    | boolean
    | string[]
    | Record<string, string | number | boolean>
    | undefined
}

/**
 * 完整回测请求（基础参数 + 策略特定参数）
 * 重构：将原来的 80+ 字段扁平接口拆分为 BaseBacktestRequest + StrategySpecificParams
 */
export interface BacktestRequest extends BaseBacktestRequest, StrategySpecificParams {
  /** 策略参数（参数优化 / 回测透传，供优化端点使用） */
  params?: Record<string, string | number | boolean>
}

export interface BacktestResult {
  symbol?: string
  summary: {
    total_return: string
    annual_return: string
    sharpe_ratio: string
    max_drawdown: string
    max_drawdown_duration: number
    win_rate: string
    profit_loss_ratio: string
    total_trades: number
    profit_trades: number
    loss_trades: number
    avg_holding_days: string
    final_value: string
    initial_capital: string
  }
  equity_curve: Array<{ date: string; value: number }>
  drawdown_curve: Array<{ date: string; drawdown: number }>
  trades: Trade[]
  kline: Array<{
    date: string
    open: number
    high: number
    low: number
    close: number
    volume: number
  }>
  meta?: Record<string, string | number | boolean | undefined>
  indicators: Record<string, Array<number | string | null | undefined>> & {
    dates: string[]
    close: number[]
    volume: number[]
  }
}

// Trade 类型统一导出来自 @/types/quant-trade，此处 re-export 保持向后兼容
export type { Trade }

export interface UploadedCsvInfo {
  path: string
  filename: string
  columns: string[]
  preview: Record<string, string | number>[]
  row_count: number
}

export interface SpecialDataUploadInfo extends UploadedCsvInfo {
  profile_id?: string
  required_columns?: string[]
}

export interface BacktestStreamEvent {
  type: string
  step?: string
  message?: string
  progress?: number
  done?: boolean
  payload?: Record<string, unknown>
  result?: BacktestResult
  error?: string
  task_id?: string
  symbol?: string
  index?: number
  total?: number
}

export interface BacktestStreamController {
  cancel: () => Promise<void>
  /** 流完成/失败的 Promise，可以 await 它来等待流结束 */
  settled: Promise<void>
}

export interface BatchBacktestResultItem {
  symbol: string
  summary: Record<string, unknown>
  score?: number | null
  result: BacktestResult
  error?: string | null
}

export interface BatchBacktestResult {
  items: BatchBacktestResultItem[]
  count: number
  best_symbol?: string | null
  objective: string
  failed?: number
  failures?: Array<{ symbol: string; error: string }>
}

export interface OptimizeExecutionConfig {
  mode?: 'auto' | 'serial' | 'process_pool'
  max_workers?: number
  early_stop?: boolean
}

export interface OptimizeConstraint {
  type: string
  left?: string
  right?: string
  if?: string
  equals?: string | number | boolean
  requires?: string
}

export interface OptimizeBacktestResultItem {
  params: Record<string, string | number | boolean>
  objective?: number | null
  summary: Record<string, unknown>
  metrics?: Record<string, number | null>
  result: BacktestResult
}

export interface OptimizeBacktestResult {
  objective: string
  tested: number
  raw_combinations?: number
  filtered_combinations?: number
  filtered_out?: number
  failed?: number
  failures?: Array<{ params: Record<string, unknown>; error: string }>
  top_k: number
  best_params?: Record<string, unknown> | null
  best_objective?: number | null
  execution?: {
    mode?: string
    max_workers?: number
    constraints?: OptimizeConstraint[]
  }
  items: OptimizeBacktestResultItem[]
}

export interface OptimizeStreamEvent extends Record<string, unknown> {
  type: string
  step?: string
  message?: string
  progress?: number
  done?: boolean
  payload?: Record<string, unknown>
  result?: OptimizeBacktestResult
  error?: string
  task_id?: string
  index?: number
  total?: number
}

export interface OptimizeStreamController {
  cancel: () => Promise<void>
}

export interface XtquantConnectionStatus {
  available: boolean
  connected: boolean
  runtimeAvailable: boolean
  runtimeDataDir?: string | null
  tradeConnected: boolean
  qmtConfigured: boolean
  message: string
}

const { get, post, req } = createApi(API_PREFIX.BACKTRADER)

/** 自定义解析：保留原有 backtrader 特有的 data:null + error 检查逻辑 */
async function _parseResponse<T>(res: Response): Promise<T> {
  const result = await res.json().catch(() => null)
  if (!res.ok) {
    const message = (result && (result.message || result.error)) || `HTTP ${res.status}`
    throw new Error(message)
  }
  // 修复：如果后端返回 data: null 且有 error，抛出错误
  if (result && typeof result === 'object') {
    if ('error' in result && result.error) {
      throw new Error(String(result.error))
    }
    if ('data' in result && result.data === null && result.message !== 'success') {
      throw new Error(result.error || result.message || '后端返回空数据')
    }
    if ('data' in result) {
      return result.data as T
    }
  }
  return result as T
}

/** 带数据源归一化的 POST（Backtrader 特有） */
async function postNormalized<T>(path: string, body: unknown): Promise<T> {
  const normalizedBody =
    body &&
    typeof body === 'object' &&
    !Array.isArray(body) &&
    'data_source' in (body as Record<string, unknown>)
      ? {
          ...(body as Record<string, unknown>),
          data_source: normalizeQuantDataSource(
            String((body as Record<string, unknown>).data_source || '')
          )
        }
      : body

  return req<T>(path, {
    method: 'POST',
    body: normalizedBody as Record<string, unknown>
  })
}

export interface LibraryStrategyCodeResponse {
  id: string
  name: string
  code: string
  readme: string
}

export const backtraderApi = {
  async getXtquantConnectionStatus(): Promise<XtquantConnectionStatus> {
    const [easyxtRes, qmtDetectRes] = await Promise.all([
      authFetch(`${API_PREFIX.EASYXT}/status`),
      authFetch(`${API_PREFIX.EASYXT}/qmt/detect`)
    ])

    const easyxtJson = await easyxtRes.json().catch(() => null)
    const qmtJson = await qmtDetectRes.json().catch(() => null)

    const easyxtData = (
      easyxtJson && typeof easyxtJson === 'object' ? easyxtJson.data : null
    ) as Record<string, unknown> | null
    const runtime = (
      easyxtData && typeof easyxtData.xtquant_runtime === 'object' ? easyxtData.xtquant_runtime : {}
    ) as Record<string, unknown>
    const qmtData = (qmtJson && typeof qmtJson === 'object' ? qmtJson.data : null) as Record<
      string,
      unknown
    > | null

    const tradeConnected = Boolean(easyxtData?.trade_connected)
    const runtimeAvailable = Boolean(runtime?.xtquant_available)
    const runtimeDataDir = typeof runtime?.data_dir === 'string' ? runtime.data_dir : null
    const qmtConfigured =
      Boolean(runtimeDataDir) ||
      Boolean(qmtData?.xtquant_data_dir) ||
      Boolean((qmtData?.qmt_paths as unknown[] | undefined)?.length)
    const dataConnected = Boolean(easyxtData?.data_connected)

    const connected = runtimeAvailable && (tradeConnected || dataConnected)
    const available = easyxtRes.ok && runtimeAvailable

    let message = 'xtquant 未检测'
    if (!runtimeAvailable) {
      message = '未安装 xtquant 运行环境'
    } else if (!qmtConfigured) {
      message = '未检测到 QMT 环境'
    } else if (tradeConnected) {
      message = 'xtquant 已建立交易连接'
    } else if (dataConnected) {
      message = 'xtquant 已连接行情环境'
    } else {
      message = 'xtquant 运行环境可用，但尚未建立连接'
    }

    return {
      available,
      connected,
      runtimeAvailable,
      runtimeDataDir,
      tradeConnected,
      qmtConfigured,
      message
    }
  },

  /** 获取各数据源可用性状态及降级链 */
  async getDataSourcesStatus(): Promise<{
    sources: Array<{ name: string; available: boolean; label: string }>
    chain: string[]
    defaultChain: string[]
  }> {
    const res = await authFetch(`${API_PREFIX.EASYXT}/sources/status`)
    const json = await res.json().catch(() => null)
    const data = (json && typeof json === 'object' ? json.data : null) as Record<
      string,
      unknown
    > | null
    return {
      sources:
        (data?.sources as { name: string; available: boolean; label: string }[] | undefined) ?? [],
      chain: (data?.chain as string[] | undefined) ?? [],
      defaultChain: (data?.default_chain as string[] | undefined) ?? []
    }
  },

  getStrategies() {
    return get<Strategy[]>('/strategies')
  },

  getIndicators() {
    return get<unknown[]>('/indicators')
  },

  runBacktest(params: BacktestRequest) {
    return postNormalized<BacktestResult>('/run', params)
  },

  batchRunBacktest(payload: { symbol_list: string[]; base_request: BacktestRequest }) {
    return postNormalized<BatchBacktestResult>('/batch-run', payload)
  },

  async optimizeBacktestStream(
    payload: {
      base_request: BacktestRequest
      param_grid: Record<string, Array<string | number | boolean>>
      objective?: string
      top_k?: number
      constraints?: OptimizeConstraint[]
      execution?: OptimizeExecutionConfig
    },
    handlers: {
      onMessage?: (event: OptimizeStreamEvent) => void
      onResult?: (result: OptimizeBacktestResult) => void
      onError?: (error: Error) => void
      onDone?: () => void
    } = {}
  ): Promise<SSEStreamController> {
    return createSSEStream<OptimizeStreamEvent, OptimizeBacktestResult>(
      `${API_PREFIX.BACKTRADER}/optimize-stream`,
      payload,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      handlers as any,
      { errorMessagePrefix: '参数优化流式请求失败' }
    )
  },

  /** 参数优化（同步版本，阻塞直到完成） */
  optimizeBacktest(payload: {
    base_request: BacktestRequest
    param_grid: Record<string, Array<string | number | boolean>>
    objective?: string
    top_k?: number
    constraints?: OptimizeConstraint[]
    execution?: OptimizeExecutionConfig
  }) {
    return post<OptimizeBacktestResult>('/optimize', payload)
  },

  async runBacktestStream(
    params: BacktestRequest,
    handlers: {
      onMessage?: (event: BacktestStreamEvent) => void
      onResult?: (result: BacktestResult) => void
      onError?: (error: Error) => void
      onDone?: () => void
    } = {}
  ): Promise<BacktestStreamController> {
    const abortController = new AbortController()
    let activeTaskId: string | null = null
    let doneNotified = false
    let cancellationRequested = false

    const notifyDoneOnce = () => {
      if (doneNotified) return
      doneNotified = true
      handlers.onDone?.()
    }

    const cancel = async () => {
      cancellationRequested = true
      if (activeTaskId) {
        try {
          await authFetch(`${API_PREFIX.BACKTRADER}/cancel/${encodeURIComponent(activeTaskId)}`, {
            method: 'POST',
            headers: { Accept: 'application/json' }
          })
        } finally {
          abortController.abort()
          notifyDoneOnce()
        }
        return
      }
      abortController.abort()
      notifyDoneOnce()
    }

    const streamPromise = (async () => {
      try {
        const res = await authFetch(`${API_PREFIX.BACKTRADER}/run-stream`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Accept: 'text/event-stream'
          },
          body: JSON.stringify({
            ...params,
            data_source: normalizeQuantDataSource(String(params.data_source || ''))
          }),
          signal: abortController.signal
        })

        if (!res.ok || !res.body) {
          throw new Error(`HTTP ${res.status}`)
        }

        const reader = res.body.getReader()
        const decoder = new TextDecoder('utf-8')
        let buffer = ''

        const emitParsedEvent = (chunk: string) => {
          const lines = chunk.split(/\r?\n/)
          let eventType = 'message'
          const dataLines: string[] = []

          lines.forEach((line) => {
            if (line.startsWith('event:')) {
              eventType = line.slice(6).trim() || 'message'
              return
            }
            if (line.startsWith('data:')) {
              dataLines.push(line.slice(5).trim())
            }
          })

          if (!dataLines.length) return

          const raw = dataLines.join('\n')
          let parsed: BacktestStreamEvent
          try {
            const json = JSON.parse(raw) as Record<string, unknown>
            const payload =
              typeof json.payload === 'object' && json.payload && !Array.isArray(json.payload)
                ? (json.payload as Record<string, unknown>)
                : undefined
            const result =
              typeof json.result === 'object' && json.result && !Array.isArray(json.result)
                ? (json.result as BacktestResult)
                : undefined

            parsed = {
              type: typeof json.type === 'string' ? json.type : eventType,
              step: typeof json.step === 'string' ? json.step : undefined,
              message: typeof json.message === 'string' ? json.message : undefined,
              progress: typeof json.progress === 'number' ? json.progress : undefined,
              done: json.done === true,
              payload,
              result,
              error: typeof json.error === 'string' ? json.error : undefined,
              task_id: typeof json.task_id === 'string' ? json.task_id : undefined,
              symbol: typeof json.symbol === 'string' ? json.symbol : undefined,
              index: typeof json.index === 'number' ? json.index : undefined,
              total: typeof json.total === 'number' ? json.total : undefined
            }
          } catch (error) {
            console.error('[backtrader->result] request failed:', error)
            parsed = { type: eventType, message: raw }
          }

          if (parsed.task_id) activeTaskId = parsed.task_id

          handlers.onMessage?.(parsed)

          if (parsed.type === 'error' || parsed.error) {
            const errorMessage = parsed.error || parsed.message || '回测流式请求失败'
            const streamError = new Error(errorMessage)
            handlers.onError?.(streamError)
            throw streamError
          }
          if (parsed.result && typeof parsed.result === 'object') {
            handlers.onResult?.(parsed.result)
          }
          if (parsed.done || parsed.type === 'done' || parsed.type === 'cancelled') notifyDoneOnce()
        }

        while (true) {
          const { done, value } = await reader.read()
          buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
          const segments = buffer.split(/\r?\n\r?\n/)
          buffer = segments.pop() || ''
          segments.forEach(emitParsedEvent)
          if (done) break
        }

        if (buffer.trim()) emitParsedEvent(buffer)
        notifyDoneOnce()
      } catch (error) {
        console.error('[SSE] 流异常:', error)
        // AbortError 或主动取消：正常退出，不触发 onError
        const isAbort =
          cancellationRequested ||
          (error instanceof DOMException && error.name === 'AbortError') ||
          (error instanceof Error && error.name === 'AbortError')
        if (isAbort) {
          notifyDoneOnce()
          return
        }
        const errObj = error instanceof Error ? error : new Error('回测流式请求失败')
        handlers.onError?.(errObj)
        throw errObj
      }
    })()

    void streamPromise.catch((err) => {
      console.error('[SSE] streamPromise未捕获异常:', err)
    })
    // settled: resolve 表示流正常结束，reject 表示流出错（同 streamPromise）
    return { cancel, settled: streamPromise }
  },

  async uploadCsv(file: File) {
    const formData = new FormData()
    formData.append('file', file)
    return req<UploadedCsvInfo>('/upload-csv', {
      method: 'POST',
      headers: {},
      body: formData as unknown as Record<string, unknown>
    })
  },

  // P5: 回测历史持久化 API（后端 /api/backtrader/history）
  // 后端需实现：POST /api/backtrader/history（保存记录）、GET /api/backtrader/history（查询列表）、DELETE /api/backtrader/history/:id（删除记录）
  saveBacktestRecord(record: {
    id: string
    strategyId?: string
    strategyVersion?: string
    strategyName: string
    strategyType: string
    assetType: string
    stockCode: string
    stockName: string
    startDate: string
    endDate: string
    totalReturn: number
    annualReturn: number
    maxDrawdown: number
    sharpeRatio: number
    winRate: number
    profitLossRatio: number
    calmarRatio: number
    returns: number[]
    equityCurve: number[]
    timestamps: string[]
    trades: Trade[]
    summary?: Record<string, unknown>
    alpha?: number
    beta?: number
    volatility?: number
    benchmarkSymbol?: string
    benchmarkReturns?: number[]
    relativeReturn?: number
    note?: string
  }) {
    return postNormalized<{ id: string; createdAt: string }>('/history', record)
  },

  async getBacktestHistory(params?: {
    strategyId?: string
    stockCode?: string
    limit?: number
    offset?: number
  }) {
    const query = new URLSearchParams()
    if (params?.strategyId) query.set('strategy_id', params.strategyId)
    if (params?.stockCode) query.set('stock_code', params.stockCode)
    if (params?.limit) query.set('limit', String(params.limit))
    if (params?.offset) query.set('offset', String(params.offset))
    const qs = query.toString() ? `?${query.toString()}` : ''
    return get<{
      list: Array<Record<string, unknown>>
      total: number
      limit: number
      offset: number
    }>('/history' + qs)
  },

  async deleteBacktestRecord(id: string) {
    return req<{ success: boolean }>(`/history/${encodeURIComponent(id)}`, { method: 'DELETE' })
  },

  /** 获取策略库（backtrader_web 119 个策略）列表 */
  getLibraryStrategies(params?: { category?: string; keyword?: string }) {
    const query = new URLSearchParams()
    if (params?.category) query.set('category', params.category)
    if (params?.keyword) query.set('keyword', params.keyword)
    const qs = query.toString() ? `?${query.toString()}` : ''
    return get<LibraryStrategy[]>('/library-strategies' + qs)
  },

  /** 获取策略库中单个策略的完整源码 */
  getLibraryStrategyCode(strategyId: string) {
    return get<LibraryStrategyCodeResponse>(
      `/library-strategies/${encodeURIComponent(strategyId)}/code`
    )
  }
}
