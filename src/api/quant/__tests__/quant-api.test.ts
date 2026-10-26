/**
 * src/api/quant 模块 API 测试
 *
 * 覆盖：backtrader, strategy, quant-monitor, comparison, experiment, performance,
 *      risk-manager, workflow, advanced, dashboard, data-center, exchange, factor,
 *      notification, paper-trade, quant-analysis, regime, scoring, strategy-templates
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock 辅助工具（normalizeQuantDataSource / normalizeAssetClass / createSSEStream）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const { mockClient, mockAuthFetch } = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  const mockAuthFetch = vi.fn()
  return { mockClient, mockAuthFetch }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
}))

// ── mock authFetch ─────────────────────────────────────────────────────────────
function makeResponse(body: unknown, init: { ok?: boolean; status?: number } = {}) {
  const ok = init.ok ?? true
  const status = init.status ?? 200
  return {
    ok,
    status,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null)
    },
    json: async () => body,
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
    blob: async () => new Blob([JSON.stringify(body)])
  } as unknown as Response
}

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── mock 辅助工具 ─────────────────────────────────────────────────────────────
vi.mock('@/utils/quant-data-source', () => ({
  normalizeQuantDataSource: vi.fn((s: string) => s || 'auto')
}))

vi.mock('@/utils/quant/asset-class', () => ({
  normalizeAssetClass: vi.fn((s: string) => s || 'stock'),
  denormalizeAssetClass: vi.fn((s: string) => s || 'stock')
}))

vi.mock('@/utils/sse-stream', () => ({
  createSSEStream: vi.fn(() => ({
    cancel: vi.fn(),
    settled: Promise.resolve()
  }))
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import { backtraderApi } from '../backtrader'
import { strategyApi } from '../strategy'
import { quantMonitorApi } from '../quant-monitor'
import { comparisonApi } from '../comparison'
import {
  runExperiment,
  runAiPipeline,
  listExperiments,
  getExperiment,
  deleteExperiment
} from '../experiment'
import { performanceApi } from '../performance'
import { riskManagerApi } from '../risk-manager'
import {
  createWorkflow,
  listWorkflows,
  getWorkflow,
  updateWorkflow,
  deleteWorkflow,
  runWorkflow
} from '../workflow'
import { runWalkForward, runMonteCarlo, listDeployments, getQueueStats } from '../advanced'
import { dashboardApi } from '../dashboard'
import { dataCenterApi } from '../data-center'
import { createAccount, listAccounts, deleteAccount, placeOrder } from '../exchange'
import { factorApi } from '../factor'
import {
  createConfig,
  listConfigs,
  updateConfig,
  deleteConfig,
  bindNotification
} from '../notification'
import { paperTradeApi } from '../paper-trade'
import { easyxtApi } from '../quant-analysis'
import { analyzeRegime, detectRegime, getRegimeHistory } from '../regime'
import { evaluateStrategy, scoreStrategy, rankStrategies } from '../scoring'
import { strategyTemplateApi } from '../strategy-templates'

describe('api/quant 模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockClient.get.mockResolvedValue({})
    mockClient.post.mockResolvedValue({})
    mockClient.put.mockResolvedValue({})
    mockClient.del.mockResolvedValue(undefined)
    mockClient.req.mockResolvedValue({})
    mockAuthFetch.mockResolvedValue(makeResponse({}))
  })

  // ── backtrader.ts ─────────────────────────────────────────────────────────
  describe('backtrader', () => {
    it('getStrategies 调用 /strategies', async () => {
      mockClient.get.mockResolvedValueOnce([{ id: 's1', name: 'MA' }])
      const res = await backtraderApi.getStrategies()
      expect(mockClient.get).toHaveBeenCalledWith('/strategies')
      expect(res).toHaveLength(1)
    })

    it('getIndicators 调用 /indicators', async () => {
      await backtraderApi.getIndicators()
      expect(mockClient.get).toHaveBeenCalledWith('/indicators')
    })

    it('runBacktest 走 postNormalized /run', async () => {
      mockClient.req.mockResolvedValueOnce({ summary: {} })
      await backtraderApi.runBacktest({
        symbol: '000001.SZ',
        strategy: 'MA',
        start_date: '2024-01-01',
        end_date: '2024-06-01'
      })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/run',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('batchRunBacktest 走 /batch-run', async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await backtraderApi.batchRunBacktest({ symbol_list: ['a', 'b'], base_request: {} as any })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/batch-run',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('optimizeBacktest 走 POST /optimize', async () => {
      mockClient.post.mockResolvedValueOnce({ objective: 'sharpe', items: [] })
      await backtraderApi.optimizeBacktest({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        base_request: {} as any,
        param_grid: { fast: [5, 10] }
      })
      expect(mockClient.post).toHaveBeenCalledWith('/optimize', expect.any(Object))
    })

    it('getBacktestHistory 拼接 query string', async () => {
      mockClient.get.mockResolvedValueOnce({ list: [], total: 0, limit: 10, offset: 0 })
      await backtraderApi.getBacktestHistory({ strategyId: 's1', limit: 10, offset: 0 })
      // offset=0 是 falsy，不会被 URLSearchParams 设置
      expect(mockClient.get).toHaveBeenCalledWith('/history?strategy_id=s1&limit=10')
    })

    it('deleteBacktestRecord 走 DELETE /history/:id', async () => {
      await backtraderApi.deleteBacktestRecord('r1')
      expect(mockClient.req).toHaveBeenCalledWith('/history/r1', { method: 'DELETE' })
    })

    it('getLibraryStrategies 拼接 category/keyword 参数', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await backtraderApi.getLibraryStrategies({ category: 'trend', keyword: 'ma' })
      expect(mockClient.get).toHaveBeenCalledWith('/library-strategies?category=trend&keyword=ma')
    })

    it('getLibraryStrategyCode 调用 /library-strategies/:id/code', async () => {
      await backtraderApi.getLibraryStrategyCode('s1')
      expect(mockClient.get).toHaveBeenCalledWith('/library-strategies/s1/code')
    })

    it('getXtquantConnectionStatus 使用 authFetch 并行请求', async () => {
      mockAuthFetch
        .mockResolvedValueOnce(
          makeResponse({
            data: { xtquant_runtime: { xtquant_available: true }, trade_connected: true }
          })
        )
        .mockResolvedValueOnce(makeResponse({ data: { xtquant_data_dir: '/qmt' } }))
      const res = await backtraderApi.getXtquantConnectionStatus()
      expect(mockAuthFetch).toHaveBeenCalledTimes(2)
      expect(res.available).toBe(true)
      expect(res.connected).toBe(true)
    })
  })

  // ── strategy.ts ───────────────────────────────────────────────────────────
  describe('strategy', () => {
    it('list 调用 /list 并组装返回结构', async () => {
      mockClient.req.mockResolvedValueOnce([{ id: 's1', name: 'MA', asset_class: 'stock' }])
      const res = await strategyApi.list({ status: 'ready' })
      expect(mockClient.req).toHaveBeenCalledWith('/list?status=ready', { method: 'GET' })
      expect(res.data).toHaveLength(1)
      expect(res.total).toBe(1)
    })

    it('list 兼容 { data, total } 返回格式', async () => {
      mockClient.req.mockResolvedValueOnce({
        data: [{ id: 's1', asset_class: 'futures' }],
        total: 5
      })
      const res = await strategyApi.list()
      expect(res.data).toHaveLength(1)
      // list() 始终用 raw.length 作为 total，不透传后端的 total 字段
      expect(res.total).toBe(1)
    })

    it('get 调用 /:id', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 's1', asset_class: 'stock' })
      await strategyApi.get('s1')
      expect(mockClient.req).toHaveBeenCalledWith('/s1')
    })

    it('create 走 POST 空 path', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 's1', asset_class: 'stock' })
      await strategyApi.create({ name: 'MA', asset_class: 'stock' })
      expect(mockClient.req).toHaveBeenCalledWith('', expect.objectContaining({ method: 'POST' }))
    })

    it('update 走 PUT /:id', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 's1', asset_class: 'stock' })
      await strategyApi.update('s1', { status: 'ready' })
      expect(mockClient.req).toHaveBeenCalledWith('/s1', expect.objectContaining({ method: 'PUT' }))
    })

    it('remove 走 DELETE /:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true, id: 's1' })
      await strategyApi.remove('s1')
      expect(mockClient.req).toHaveBeenCalledWith('/s1', { method: 'DELETE' })
    })

    it('listVersions 拼接 limit 参数', async () => {
      mockClient.req.mockResolvedValueOnce([])
      await strategyApi.listVersions('s1', 30)
      expect(mockClient.req).toHaveBeenCalledWith('/s1/versions?limit=30', { method: 'GET' })
    })

    it('saveVersion 走 POST /:id/versions', async () => {
      await strategyApi.saveVersion('s1', { version_name: 'v1', code: 'x' })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/s1/versions',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('rollback 走 POST /:id/rollback', async () => {
      await strategyApi.rollback('s1', 'v1')
      expect(mockClient.req).toHaveBeenCalledWith(
        '/s1/rollback',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('promote 走 POST /:id/promote', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 's1', asset_class: 'stock' })
      await strategyApi.promote('s1', 'ready')
      expect(mockClient.req).toHaveBeenCalledWith(
        '/s1/promote',
        expect.objectContaining({ method: 'POST' })
      )
    })
  })

  // ── quant-monitor.ts ──────────────────────────────────────────────────────
  describe('quant-monitor', () => {
    it('summary 调用 /quant-summary', async () => {
      mockClient.get.mockResolvedValueOnce({
        system: {},
        gateway: { total: 0, healthy: 0, items: [] }
      })
      await quantMonitorApi.summary()
      expect(mockClient.get).toHaveBeenCalledWith('/quant-summary')
    })

    it('history 拼接 metric/hours 参数', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [], metric: 'cpu', hours: 6, total: 0 })
      await quantMonitorApi.history('cpu', 12)
      expect(mockClient.get).toHaveBeenCalledWith('/history?metric=cpu&hours=12')
    })

    it('circuitBreakers 调用 /circuit-breaker', async () => {
      mockClient.get.mockResolvedValueOnce({ breakers: [], total: 0, open_count: 0 })
      await quantMonitorApi.circuitBreakers()
      expect(mockClient.get).toHaveBeenCalledWith('/circuit-breaker')
    })
  })

  // ── comparison.ts ─────────────────────────────────────────────────────────
  describe('comparison', () => {
    it('create 走 POST /', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 'c1' })
      await comparisonApi.create({ name: 'cmp1' })
      expect(mockClient.req).toHaveBeenCalledWith('/', expect.objectContaining({ method: 'POST' }))
    })

    it('list 拼接 limit/offset 参数', async () => {
      mockClient.req.mockResolvedValueOnce({ total: 0, items: [] })
      await comparisonApi.list({ limit: 10, offset: 5 })
      expect(mockClient.req).toHaveBeenCalledWith('/?limit=10&offset=5')
    })

    it('get 调用 /:id', async () => {
      await comparisonApi.get('c1')
      expect(mockClient.req).toHaveBeenCalledWith('/c1')
    })

    it('update 走 PUT /:id', async () => {
      await comparisonApi.update('c1', { name: 'new' })
      expect(mockClient.req).toHaveBeenCalledWith('/c1', expect.objectContaining({ method: 'PUT' }))
    })

    it('delete 走 DELETE /:id', async () => {
      await comparisonApi.delete('c1')
      expect(mockClient.req).toHaveBeenCalledWith('/c1', { method: 'DELETE' })
    })

    it('toggleFavorite 走 POST /:id/toggle-favorite', async () => {
      await comparisonApi.toggleFavorite('c1')
      expect(mockClient.req).toHaveBeenCalledWith('/c1/toggle-favorite', { method: 'POST' })
    })

    it('getMetrics 调用 /:id/metrics', async () => {
      await comparisonApi.getMetrics('c1')
      expect(mockClient.req).toHaveBeenCalledWith('/c1/metrics')
    })
  })

  // ── experiment.ts ─────────────────────────────────────────────────────────
  describe('experiment', () => {
    it('runExperiment 走 POST /run', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'e1', status: 'pending' })
      await runExperiment({ strategy_id: 's1' })
      expect(mockClient.post).toHaveBeenCalledWith('/run', { strategy_id: 's1' })
    })

    it('runAiPipeline 走 POST /ai-pipeline', async () => {
      await runAiPipeline({ mode: 'ai_pipeline', strategy_id: 's1' })
      expect(mockClient.post).toHaveBeenCalledWith('/ai-pipeline', {
        mode: 'ai_pipeline',
        strategy_id: 's1'
      })
    })

    it('listExperiments 调用 /list', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [], total: 0 })
      await listExperiments({ limit: 10 })
      expect(mockClient.get).toHaveBeenCalledWith('/list', { limit: 10 })
    })

    it('getExperiment 调用 /:id', async () => {
      await getExperiment('e1')
      expect(mockClient.get).toHaveBeenCalledWith('/e1')
    })

    it('deleteExperiment 走 DELETE /:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true, id: 'e1' })
      await deleteExperiment('e1')
      expect(mockClient.req).toHaveBeenCalledWith('/e1', { method: 'DELETE' })
    })
  })

  // ── performance.ts ────────────────────────────────────────────────────────
  describe('performance', () => {
    it('report 走 POST /report 并归一化数据', async () => {
      mockClient.post.mockResolvedValueOnce({ metrics: {}, tearsheets: {} })
      await performanceApi.report(
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        { equity_curve: [{ date: '2024-01', value: 100 }], trades: [] } as any,
        { initialCapital: 50000 }
      )
      expect(mockClient.post).toHaveBeenCalledWith(
        '/report',
        expect.objectContaining({ initial_capital: 50000 })
      )
    })

    it('metrics 从 report 提取 .metrics', async () => {
      mockClient.post.mockResolvedValueOnce({ metrics: { sharpe_ratio: 1.5 }, tearsheets: {} })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const res = await performanceApi.metrics({ equity_curve: [] } as any)
      expect(res.sharpe_ratio).toBe(1.5)
    })

    it('getPerformanceSummary 调用 /summary', async () => {
      mockClient.get.mockResolvedValueOnce({ total_return: 0.1 })
      await performanceApi.getPerformanceSummary('bt1')
      expect(mockClient.get).toHaveBeenCalledWith('/summary', { backtest_id: 'bt1' })
    })

    it('compareBacktests 走 POST /compare', async () => {
      mockClient.post.mockResolvedValueOnce([])
      await performanceApi.compareBacktests(['bt1', 'bt2'])
      expect(mockClient.post).toHaveBeenCalledWith('/compare', { backtest_ids: ['bt1', 'bt2'] })
    })
  })

  // ── risk-manager.ts ───────────────────────────────────────────────────────
  describe('risk-manager', () => {
    it('getOverview 调用 /overview', async () => {
      mockClient.get.mockResolvedValueOnce({
        total_rules: 0,
        active_rules: 0,
        triggered_rules: 0,
        rules: []
      })
      await riskManagerApi.getOverview()
      expect(mockClient.get).toHaveBeenCalledWith('/overview')
    })

    it('getRules 调用 /rules', async () => {
      await riskManagerApi.getRules()
      expect(mockClient.get).toHaveBeenCalledWith('/rules')
    })

    it('createRule 走 POST /rules', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'r1' })
      await riskManagerApi.createRule({
        name: 'rule1',
        rule_type: 'max_drawdown',
        threshold_value: 0.1
      })
      expect(mockClient.post).toHaveBeenCalledWith('/rules', expect.any(Object))
    })

    it('updateRule 走 PUT /rules/:id', async () => {
      await riskManagerApi.updateRule('r1', { status: 'paused' })
      expect(mockClient.put).toHaveBeenCalledWith('/rules/r1', { status: 'paused' })
    })

    it('deleteRule 走 DELETE /rules/:id', async () => {
      await riskManagerApi.deleteRule('r1')
      expect(mockClient.del).toHaveBeenCalledWith('/rules/r1')
    })

    it('resetRule 走 POST /rules/:id/reset', async () => {
      await riskManagerApi.resetRule('r1')
      expect(mockClient.post).toHaveBeenCalledWith('/rules/r1/reset')
    })
  })

  // ── workflow.ts ───────────────────────────────────────────────────────────
  describe('workflow', () => {
    it('createWorkflow 走 POST /', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'w1' })
      await createWorkflow({ name: 'wf1' })
      expect(mockClient.post).toHaveBeenCalledWith('/', { name: 'wf1' })
    })

    it('listWorkflows 调用 /list', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await listWorkflows({ limit: 10 })
      expect(mockClient.get).toHaveBeenCalledWith('/list', { limit: 10 })
    })

    it('getWorkflow 调用 /:id', async () => {
      await getWorkflow('w1')
      expect(mockClient.get).toHaveBeenCalledWith('/w1')
    })

    it('updateWorkflow 走 PUT /:id', async () => {
      await updateWorkflow('w1', { name: 'new' })
      expect(mockClient.req).toHaveBeenCalledWith('/w1', expect.objectContaining({ method: 'PUT' }))
    })

    it('deleteWorkflow 走 DELETE /:id', async () => {
      await deleteWorkflow('w1')
      expect(mockClient.req).toHaveBeenCalledWith('/w1', { method: 'DELETE' })
    })

    it('runWorkflow 走 POST /:id/run', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'run1' })
      await runWorkflow('w1')
      expect(mockClient.post).toHaveBeenCalledWith('/w1/run')
    })
  })

  // ── advanced.ts ───────────────────────────────────────────────────────────
  describe('advanced', () => {
    it('runWalkForward 走 POST /walk-forward', async () => {
      mockClient.post.mockResolvedValueOnce({ windows: [], n_windows: 0 })
      await runWalkForward({ train_size: 100, test_size: 30, returns: [0.01, 0.02] })
      expect(mockClient.post).toHaveBeenCalledWith('/walk-forward', expect.any(Object))
    })

    it('runMonteCarlo 走 POST /monte-carlo', async () => {
      await runMonteCarlo({ n_simulations: 100, returns: [0.01] })
      expect(mockClient.post).toHaveBeenCalledWith('/monte-carlo', expect.any(Object))
    })

    it('listDeployments 调用 /deployments', async () => {
      mockClient.get.mockResolvedValueOnce({ deployments: [] })
      await listDeployments()
      expect(mockClient.get).toHaveBeenCalledWith('/deployments')
    })

    it('getQueueStats 调用 /queue/stats', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 0, queue_size: 0, running: 0 })
      await getQueueStats()
      expect(mockClient.get).toHaveBeenCalledWith('/queue/stats')
    })
  })

  // ── dashboard.ts ──────────────────────────────────────────────────────────
  describe('dashboard', () => {
    it('overview 调用 /overview', async () => {
      mockClient.req.mockResolvedValueOnce({ strategies: { total: 0 } })
      await dashboardApi.overview()
      expect(mockClient.req).toHaveBeenCalledWith('/overview', { method: 'GET' })
    })
  })

  // ── data-center.ts ────────────────────────────────────────────────────────
  describe('data-center', () => {
    it('getSources 调用 /sources', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenterApi.getSources()
      expect(mockClient.get).toHaveBeenCalledWith('/sources')
    })

    it('getSourceTables 调用 /sources/:id/tables', async () => {
      mockClient.get.mockResolvedValueOnce(['t1', 't2'])
      await dataCenterApi.getSourceTables('src1')
      expect(mockClient.get).toHaveBeenCalledWith('/sources/src1/tables')
    })

    it('previewData 走 POST /preview', async () => {
      mockClient.post.mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      await dataCenterApi.previewData({ source_id: 's1', table_name: 't1' })
      expect(mockClient.post).toHaveBeenCalledWith('/preview', expect.any(Object))
    })
  })

  // ── exchange.ts ───────────────────────────────────────────────────────────
  describe('exchange', () => {
    it('createAccount 走 POST /accounts', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'a1' })
      // ADR-056：字段名与后端 wire format 一致（exchange_id / secret / is_testnet）
      await createAccount({ exchange_id: 'binance', api_key: 'k', secret: 's', is_testnet: true })
      expect(mockClient.post).toHaveBeenCalledWith('/accounts', expect.any(Object))
    })

    it('listAccounts 调用 /accounts', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await listAccounts()
      expect(mockClient.get).toHaveBeenCalledWith('/accounts')
    })

    it('deleteAccount 走 DELETE /accounts/:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true })
      await deleteAccount('a1')
      expect(mockClient.req).toHaveBeenCalledWith('/accounts/a1', { method: 'DELETE' })
    })

    it('placeOrder 走 POST /order', async () => {
      mockClient.post.mockResolvedValueOnce({})
      // ADR-056：signal_type / amount / biz_req_no（幂等键必填）/ live_ack（实盘确认）
      await placeOrder({
        account_id: 'a1',
        symbol: 'BTCUSDT',
        signal_type: 'open_long',
        amount: 1,
        market_type: 'swap',
        biz_req_no: 'b-1'
      })
      expect(mockClient.post).toHaveBeenCalledWith('/order', expect.any(Object))
    })
  })

  // ── factor.ts ─────────────────────────────────────────────────────────────
  describe('factor', () => {
    it('getCatalog 调用 /catalog', async () => {
      mockClient.get.mockResolvedValueOnce({ items: [], total: 0, implemented: 0 })
      await factorApi.getCatalog()
      expect(mockClient.get).toHaveBeenCalledWith('/catalog')
    })

    it('analyzeSingle 走 POST /single', async () => {
      mockClient.post.mockResolvedValueOnce({ symbol: '000001.SZ', factor_name: 'MA' })
      await factorApi.analyzeSingle({ symbol: '000001.SZ', factor_name: 'MA' })
      expect(mockClient.post).toHaveBeenCalledWith('/single', expect.any(Object))
    })

    it('checkStatus 调用 /status', async () => {
      mockClient.get.mockResolvedValueOnce({ available: true })
      await factorApi.checkStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/status')
    })

    it('getDemoData 传 n_assets/n_dates 参数', async () => {
      mockClient.get.mockResolvedValueOnce({ prices: [], factors: [] })
      await factorApi.getDemoData(30, 500)
      expect(mockClient.get).toHaveBeenCalledWith('/demo', { n_assets: 30, n_dates: 500 })
    })
  })

  // ── notification.ts ───────────────────────────────────────────────────────
  describe('notification', () => {
    it('createConfig 走 POST /configs', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 'n1' })
      await createConfig({ name: 'webhook1', channel: 'webhook', config: {} })
      expect(mockClient.post).toHaveBeenCalledWith('/configs', expect.any(Object))
    })

    it('listConfigs 调用 /configs', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await listConfigs()
      expect(mockClient.get).toHaveBeenCalledWith('/configs')
    })

    it('updateConfig 走 PUT /configs/:id', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 'n1' })
      await updateConfig('n1', { enabled: false })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/configs/n1',
        expect.objectContaining({ method: 'PUT' })
      )
    })

    it('deleteConfig 走 DELETE /configs/:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true })
      await deleteConfig('n1')
      expect(mockClient.req).toHaveBeenCalledWith('/configs/n1', { method: 'DELETE' })
    })

    it('bindNotification 走 POST /bind', async () => {
      mockClient.post.mockResolvedValueOnce({ bound: true })
      await bindNotification({ strategy_id: 's1', config_id: 'n1' })
      expect(mockClient.post).toHaveBeenCalledWith('/bind', { strategy_id: 's1', config_id: 'n1' })
    })
  })

  // ── paper-trade.ts ────────────────────────────────────────────────────────
  describe('paper-trade', () => {
    it('listAccounts 调用 /accounts', async () => {
      mockClient.req.mockResolvedValueOnce([])
      await paperTradeApi.listAccounts()
      expect(mockClient.req).toHaveBeenCalledWith('/accounts')
    })

    it('createAccount 走 POST /accounts', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 'a1' })
      await paperTradeApi.createAccount({ name: 'acc1', initial_cash: 100000 })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/accounts',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('deleteAccount 走 DELETE /accounts/:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true, id: 'a1' })
      await paperTradeApi.deleteAccount('a1')
      expect(mockClient.req).toHaveBeenCalledWith('/accounts/a1', { method: 'DELETE' })
    })

    it('submitOrder 走 POST /orders', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 'o1' })
      await paperTradeApi.submitOrder({
        account_id: 'a1',
        symbol: 'BTC',
        side: 'buy',
        order_type: 'market',
        quantity: 1
      })
      expect(mockClient.req).toHaveBeenCalledWith(
        '/orders',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('getPositions 拼接 account_id 参数', async () => {
      mockClient.req.mockResolvedValueOnce([])
      await paperTradeApi.getPositions('a1')
      expect(mockClient.req).toHaveBeenCalledWith('/positions?account_id=a1')
    })
  })

  // ── quant-analysis.ts ─────────────────────────────────────────────────────
  describe('quant-analysis (easyxtApi)', () => {
    it('checkStatus 调用 /status', async () => {
      mockClient.get.mockResolvedValueOnce({ available: true })
      await easyxtApi.checkStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/status')
    })

    it('getQuote 调用 /market/quote', async () => {
      mockClient.get.mockResolvedValueOnce({})
      await easyxtApi.getQuote('000001.SZ')
      expect(mockClient.get).toHaveBeenCalledWith(
        '/market/quote',
        expect.objectContaining({ symbol: '000001.SZ' })
      )
    })

    it('getKline 调用 /market/kline', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await easyxtApi.getKline('000001.SZ', '1d', 100)
      expect(mockClient.get).toHaveBeenCalledWith(
        '/market/kline',
        expect.objectContaining({ symbol: '000001.SZ', period: '1d', count: 100 })
      )
    })

    it('connectQMT 走 POST /trade/connect', async () => {
      mockClient.post.mockResolvedValueOnce({ connected: true })
      await easyxtApi.connectQMT('/qmt/path', 'simulated')
      expect(mockClient.post).toHaveBeenCalledWith(
        '/trade/connect',
        expect.objectContaining({ path: '/qmt/path' })
      )
    })
  })

  // ── regime.ts ─────────────────────────────────────────────────────────────
  describe('regime', () => {
    it('analyzeRegime 走 POST /analyze', async () => {
      mockClient.post.mockResolvedValueOnce({})
      await analyzeRegime({ symbol: '000001.SZ', start_date: '2024-01-01', end_date: '2024-06-01' })
      expect(mockClient.post).toHaveBeenCalledWith('/analyze', expect.any(Object))
    })

    it('detectRegime 走 POST /detect', async () => {
      await detectRegime({ symbol: '000001.SZ' })
      expect(mockClient.post).toHaveBeenCalledWith('/detect', { symbol: '000001.SZ' })
    })

    it('getRegimeHistory 调用 /history', async () => {
      mockClient.get.mockResolvedValueOnce({})
      await getRegimeHistory({ symbol: '000001.SZ' })
      expect(mockClient.get).toHaveBeenCalledWith('/history', { symbol: '000001.SZ' })
    })
  })

  // ── scoring.ts ────────────────────────────────────────────────────────────
  describe('scoring', () => {
    it('evaluateStrategy 走 POST /evaluate', async () => {
      mockClient.post.mockResolvedValueOnce({})
      await evaluateStrategy({ backtest_result: { sharpe: 1.5 } })
      expect(mockClient.post).toHaveBeenCalledWith('/evaluate', expect.any(Object))
    })

    it('scoreStrategy 走 POST /score', async () => {
      await scoreStrategy({ strategy_id: 's1', backtest_result: {} })
      expect(mockClient.post).toHaveBeenCalledWith('/score', expect.any(Object))
    })

    it('rankStrategies 走 POST /rank', async () => {
      await rankStrategies({ strategy_ids: ['s1', 's2'], backtest_results: [{}, {}] })
      expect(mockClient.post).toHaveBeenCalledWith('/rank', expect.any(Object))
    })
  })

  // ── strategy-templates.ts ─────────────────────────────────────────────────
  describe('strategy-templates', () => {
    it('getTemplates 调用空 path + 筛选参数', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await strategyTemplateApi.getTemplates({ category: 'trend', difficulty: 'easy' })
      expect(mockClient.get).toHaveBeenCalledWith('', { category: 'trend', difficulty: 'easy' })
    })

    it('getTemplateDetail 调用 /:id', async () => {
      mockClient.get.mockResolvedValueOnce({ id: 't1' })
      await strategyTemplateApi.getTemplateDetail('t1')
      expect(mockClient.get).toHaveBeenCalledWith('/t1')
    })

    it('cloneTemplate 走 POST /:id/clone', async () => {
      mockClient.post.mockResolvedValueOnce({ new_strategy_id: 's1' })
      await strategyTemplateApi.cloneTemplate('t1', 'my-strategy')
      expect(mockClient.post).toHaveBeenCalledWith('/t1/clone', {
        template_id: 't1',
        new_strategy_name: 'my-strategy'
      })
    })
  })
})
