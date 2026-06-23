/**
 * 量化工具 API 客户端
 *
 * 统一承载 行情 / 因子 / 风险 / 交易相关接口。
 * 回测能力已收敛到 `src/api/backtrader.ts`，避免多入口并存。
 *
 * Vite 代理链路：
 *   /api/v1/easyxt/* → 透传 → http://127.0.0.1:8002/api/v1/easyxt/*
 */
import { createApi } from '@/utils/http/api-base'
import { authFetch } from '@/utils/http/auth-fetch'
import { normalizeQuantDataSource } from '@/utils/quant-data-source'
import { API_PREFIX } from '@/config/app.config'

const BASE = API_PREFIX.EASYXT // /api/v1/easyxt — Vite /api/v1 透传规则自动转发

// ── 公共 HTTP 封装 ──────────────────────────────────────────────

const { post: apiPost, get: apiGet } = createApi(BASE)

const withNormalizedSource = <T extends Record<string, unknown>>(payload: T): T => {
  if ('source' in payload) {
    const source = payload.source
    return {
      ...payload,
      source: source == null || source === '' ? source : normalizeQuantDataSource(String(source))
    }
  }
  if ('data_source' in payload) {
    const source = payload.data_source
    return {
      ...payload,
      data_source:
        source == null || source === '' ? source : normalizeQuantDataSource(String(source))
    }
  }
  return payload
}

// ── 服务状态 ────────────────────────────────────────────────────

export const easyxtApi = {
  // 状态检测
  checkStatus() {
    return apiGet<Record<string, unknown>>('/status')
  },

  getRuntime() {
    return apiGet<Record<string, unknown>>('/runtime')
  },

  // QMT 检测
  detectQMT() {
    return apiGet<Record<string, unknown>>('/qmt/detect')
  },

  // ── 行情 ──────────────────────────────────────────────────────
  getQuote(symbol: string, source?: string) {
    return apiGet<unknown>('/market/quote', {
      symbol,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getKline(symbol: string, period = '1d', count = 250, source?: string) {
    return apiGet<unknown[]>('/market/kline', {
      symbol,
      period,
      count,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getStockList(market = 'all', source?: string) {
    return apiGet<unknown[]>('/market/stock-list', {
      market,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getDragonTiger(date?: string, source?: string) {
    return apiGet<unknown[]>('/market/dragon-tiger', {
      date,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getMoneyFlow(symbol: string, source?: string) {
    return apiGet<unknown>('/market/money-flow', {
      symbol,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getMarketMoneyFlow() {
    return apiGet<unknown>('/market/money-flow/market')
  },
  getMainForceRank(topN = 10) {
    return apiGet<unknown>('/market/money-flow/main-force-rank', { top_n: topN })
  },
  getAllSectors(sectorType = 'all') {
    return apiGet<unknown>('/market/sectors', { sector_type: sectorType })
  },

  // ── 期货 ──────────────────────────────────────────────────────
  getFuturesList(exchange: string, source?: string) {
    return apiGet<unknown[]>('/futures/list', {
      exchange,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getFuturesQuote(symbols: string, source?: string) {
    return apiGet<Record<string, unknown>>('/futures/quote', {
      symbols,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getFuturesKline(symbol: string, period = '1d', count = 50, source?: string) {
    return apiGet<unknown[]>('/futures/kline', {
      symbol,
      period,
      count,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },

  // ── 期权 ──────────────────────────────────────────────────────
  getOptionsList(underlying: string, optType: string, source?: string) {
    return apiGet<unknown[]>('/options/list', {
      underlying,
      opt_type: optType,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },
  getOptionsQuote(symbols: string, source?: string) {
    return apiGet<Record<string, unknown>>('/options/quote', {
      symbols,
      source: source == null ? source : normalizeQuantDataSource(source)
    })
  },

  // ── 因子分析 ──────────────────────────────────────────────────
  computeFactor(req: {
    symbol: string
    period?: string
    count?: number
    forward_days?: number
    factor_name?: string
    source?: string
    csv_path?: string
  }) {
    return apiPost<{
      kline?: unknown[]
      factor_values?: unknown[]
      ic_stats?: unknown
      factor_stats?: unknown
      all_factors?: unknown[]
    }>('/factor/compute', withNormalizedSource(req))
  },

  // ── 风险分析 ──────────────────────────────────────────────────
  riskAnalysis(req: {
    symbol: string
    position?: number
    cost?: number
    confidence?: number
    days?: number
    source?: string
  }) {
    return apiPost<{
      var?: number
      var_99?: number
      volatility?: number
      max_drawdown?: number
      beta?: number
      alpha?: number
      sharpe?: number
      sortino?: number
      info_ratio?: number
      calmar?: number
      history?: unknown[]
    }>('/risk/analysis', withNormalizedSource(req))
  },

  // ── 交易 ──────────────────────────────────────────────────────
  connectQMT(path: string, accountId?: string) {
    return apiPost<{ connected: boolean }>('/trade/connect', {
      path,
      account_id: accountId || 'simulated'
    })
  },
  useSimulation() {
    return apiPost<{ connected: boolean }>('/trade/simulation', {})
  },
  disconnectQMT() {
    return apiPost<unknown>('/trade/disconnect', {})
  },
  getAccount() {
    return apiGet<unknown>('/trade/account')
  },
  getPositions() {
    return apiGet<unknown[]>('/trade/positions')
  },
  buy(order: {
    symbol: string
    price: number
    volume: number
    side: 'buy' | 'sell'
    priceType?: string
  }) {
    return apiPost<{ order_id?: string }>('/trade/buy', order)
  },
  sell(order: {
    symbol: string
    price: number
    volume: number
    side: 'buy' | 'sell'
    priceType?: string
  }) {
    return apiPost<{ order_id?: string }>('/trade/sell', order)
  },
  cancelOrder(orderId: number) {
    return apiPost<unknown>(`/trade/cancel/${orderId}`, {})
  },

  // ── 期货交易 ──────────────────────────────────────────────────
  getFuturesPositions() {
    return apiGet<unknown[]>('/futures/positions')
  },
  futuresBuy(order: { symbol: string; price: number; volume: number; side: 'buy' | 'sell' }) {
    return apiPost<{ order_id?: string }>('/trade/buy', order)
  },
  futuresSell(order: { symbol: string; price: number; volume: number; side: 'buy' | 'sell' }) {
    return apiPost<{ order_id?: string }>('/trade/sell', order)
  },

  // ── 期权交易 ──────────────────────────────────────────────────
  getOptionPositions() {
    return apiGet<unknown[]>('/options/positions')
  },
  optionBuy(order: { symbol: string; price: number; volume: number; side: 'buy' | 'sell' }) {
    return apiPost<{ order_id?: string }>('/trade/buy', order)
  },
  optionSell(order: { symbol: string; price: number; volume: number; side: 'buy' | 'sell' }) {
    return apiPost<{ order_id?: string }>('/trade/sell', order)
  },

  // ── 条件单 ───────────────────────────────────────────────────
  getConditionOrders(symbol?: string) {
    return apiGet<unknown[]>('/advanced/condition-orders', { symbol })
  },
  addConditionOrder(form: Record<string, unknown>) {
    return apiPost<unknown>('/advanced/condition-order', form)
  },
  deleteConditionOrder(id: number) {
    return apiPost<unknown>(`/advanced/condition-order/${id}`, {})
  },
  // ── 兼容桥接：历史调用仍走正式 Backtrader API ─────────────────────
  async getBacktestStrategies() {
    const res = await authFetch('/api/v1/backtrader/strategies', { withAuth: false })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ message: `HTTP ${res.status}` }))
      throw new Error(err.message || `HTTP ${res.status}`)
    }
    const result = await res.json()
    const list = Array.isArray(result?.data) ? result.data : []
    return list.map(
      (s: {
        id?: string
        name?: string
        params?: Array<{ name: string; label: string; default: unknown }>
      }) => ({
        name: s.id || s.name,
        display: s.name || s.id,
        params: Array.isArray(s.params)
          ? s.params.map((p) => ({
              key: p.name,
              label: p.label,
              default: p.default
            }))
          : []
      })
    ) as { name: string; display: string; params?: unknown }[]
  },
  async runBacktest(req: {
    strategy: string
    symbol?: string
    startDate?: string
    endDate?: string
    strategy_params?: Record<string, unknown>
    [key: string]: unknown
  }) {
    const legacyToBacktrader: Record<string, string> = {
      MACrossStrategy: 'MACross',
      BollingerBandStrategy: 'BollingerBand',
      RSIStrategy: 'RSI',
      MomentumStrategy: 'Momentum',
      GridStrategy: 'Grid'
    }

    const payload = withNormalizedSource({
      symbol: (req.symbol as string) || '000001.SZ',
      strategy: legacyToBacktrader[req.strategy] || req.strategy,
      start_date: (req.startDate as string) || (req.start_date as string),
      end_date: (req.endDate as string) || (req.end_date as string),
      initial_capital: (req.initial_capital as number) || 100000,
      commission: (req.commission as number) || 0.001,
      data_source: req.data_source,
      params: req.strategy_params || {}
    })

    const res = await authFetch('/api/v1/backtrader/run', {
      withAuth: false,
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({ message: `HTTP ${res.status}` }))
      throw new Error(err.message || `HTTP ${res.status}`)
    }
    const result = await res.json()
    if (result?.error) throw new Error(result.message || '请求失败')

    const bt = result?.data || {}
    const summary = bt.summary || {}
    const toNumber = (v: unknown) =>
      Number(
        String(v ?? '')
          .replace('%', '')
          .replace(/[¥,]/g, '')
      ) || 0

    return {
      metrics: {
        total_return: toNumber(summary.total_return),
        annual_return: toNumber(summary.annual_return),
        max_drawdown: toNumber(summary.max_drawdown),
        sharpe_ratio: Number(summary.sharpe_ratio) || 0,
        win_rate: toNumber(summary.win_rate),
        total_trades: Number(summary.total_trades) || 0
      },
      equity_curve: Array.isArray(bt.equity_curve)
        ? bt.equity_curve.map((x: { value?: number; [key: string]: unknown }) => ({
            ...x,
            equity: x.value
          }))
        : [],
      trades: Array.isArray(bt.trades) ? bt.trades : []
    }
  },

  // ══════════════════════════════════════════════════════════════════
  // easy_xt 扩展接口
  // ══════════════════════════════════════════════════════════════════

  /** 获取财务数据（资产负债表/利润表/现金流量表） */
  getFinancialData(
    codes: string[],
    tables?: string[],
    start?: string,
    end?: string,
    reportType = 'report_time'
  ) {
    return apiPost('/market/financial', {
      codes,
      tables,
      start,
      end,
      report_type: reportType
    })
  },

  /** 获取交易日列表 */
  getTradingDates(market = 'SH', start?: string, end?: string, count?: number) {
    return apiGet('/market/trading-dates', { market, start, end, count })
  },

  /** 批量下载历史数据到本地 */
  downloadHistory(codes: string[], period = '1d', start?: string, end?: string) {
    return apiPost('/market/download', { codes, period, start, end })
  },

  /** 计算 EasyFactor 因子值（支持 50+ 因子类型） */
  computeEasyFactor(codes: string[], factors: string[], startDate?: string, endDate?: string) {
    return apiPost('/factor/easy-factor', {
      codes,
      factors,
      start_date: startDate,
      end_date: endDate
    })
  }
}

export default easyxtApi
