/**
 * quant-analysis 模块视图 & 工具函数测试
 *
 * 覆盖：
 * - backtestNormalizers.ts: 任务状态标签、交易记录归一化、指标解析等纯函数
 * - dashboard/index.vue: 量化总览页面渲染冒烟测试
 *
 * 注：backtest-hub/index.vue 和 strategy/index.vue 因依赖过多 store/composable，
 *     此处以工具函数测试代替完整挂载测试。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import type * as VueRouterModule from 'vue-router'
import { setActivePinia, createPinia } from 'pinia'
import { ref, reactive, computed, watch, onMounted, nextTick } from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('storeToRefs', () => ({}))

// ── Mock composables/useDashboard ─────────────────────────────────────────────
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
const mockOverview = ref<any>(null)
const mockLoading = ref(false)
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
const mockError = ref<any>(null)
const mockFetchOverview = vi.fn()

vi.mock('@/views/quant-analysis/dashboard/composables/useDashboard', () => ({
  useDashboard: () => ({
    overview: mockOverview,
    loading: mockLoading,
    error: mockError,
    fetchOverview: mockFetchOverview
  })
}))

// ── Mock vue-router ───────────────────────────────────────────────────────────
// 部分 mock：保留 createRouter / createWebHistory 等真实导出。
// dashboard 挂载链会牵连 store → storage → @/router，若整包替换 vue-router，
// router/index.ts 在模块初始化阶段就会因缺少 createRouter 而抛错。
vi.mock('vue-router', async (importOriginal) => {
  const actual = (await importOriginal()) as typeof VueRouterModule
  return {
    ...actual,
    useRouter: () => ({
      push: vi.fn(),
      replace: vi.fn(),
      currentRoute: { value: { path: '/quant-analysis/dashboard' } }
    }),
    useRoute: () => ({ path: '/quant-analysis/dashboard', params: {}, query: {} })
  }
})

// ── Import after mocks ────────────────────────────────────────────────────────
import {
  formatTaskStatusLabel,
  formatStreamStepLabel,
  normalizeTaskMessage,
  normalizeTaskErrorMessage,
  parseMetricNumber,
  buildReturnsFromEquityCurve,
  normalizeTradeRow,
  extractTradesFromResult,
  mapStrategyAsset
} from '../backtest-hub/utils/backtestNormalizers'
import DashboardView from '@/views/quant-analysis/dashboard/index.vue'

// ═══════════════════════════════════════════════════════════════════════════════
// 1. backtestNormalizers 纯函数测试
// ═══════════════════════════════════════════════════════════════════════════════
describe('backtestNormalizers', () => {
  describe('formatTaskStatusLabel', () => {
    it('success 映射为 已完成', () => {
      expect(formatTaskStatusLabel('success')).toBe('已完成')
    })

    it('failed 映射为 失败', () => {
      expect(formatTaskStatusLabel('failed')).toBe('失败')
    })

    it('cancelled 映射为 已取消', () => {
      expect(formatTaskStatusLabel('cancelled')).toBe('已取消')
    })

    it('running 映射为 执行中', () => {
      expect(formatTaskStatusLabel('running')).toBe('执行中')
    })

    it('queued 映射为 排队中', () => {
      expect(formatTaskStatusLabel('queued')).toBe('排队中')
    })

    it('大小写不敏感', () => {
      expect(formatTaskStatusLabel('SUCCESS')).toBe('已完成')
      expect(formatTaskStatusLabel('Running')).toBe('执行中')
    })

    it('null/undefined 返回 未知状态', () => {
      expect(formatTaskStatusLabel(null)).toBe('未知状态')
      expect(formatTaskStatusLabel(undefined)).toBe('未知状态')
      expect(formatTaskStatusLabel('')).toBe('未知状态')
    })

    it('未知状态返回原值', () => {
      expect(formatTaskStatusLabel('custom_status')).toBe('custom_status')
    })
  })

  describe('formatStreamStepLabel', () => {
    it('done 映射为 完成', () => {
      expect(formatStreamStepLabel('done')).toBe('完成')
    })

    it('running 映射为 执行中', () => {
      expect(formatStreamStepLabel('running')).toBe('执行中')
    })

    it('batch-prepare 映射为 批量准备', () => {
      expect(formatStreamStepLabel('batch-prepare')).toBe('批量准备')
    })

    it('partial-failed 映射为 部分失败', () => {
      expect(formatStreamStepLabel('partial-failed')).toBe('部分失败')
    })

    it('null/undefined 返回 执行中', () => {
      expect(formatStreamStepLabel(null)).toBe('执行中')
      expect(formatStreamStepLabel(undefined)).toBe('执行中')
    })
  })

  describe('normalizeTaskMessage', () => {
    it('空消息返回空字符串', () => {
      expect(normalizeTaskMessage('')).toBe('')
      expect(normalizeTaskMessage(null)).toBe('')
      expect(normalizeTaskMessage(undefined)).toBe('')
    })

    it('回测流式任务已结束 映射为 结果整理中', () => {
      expect(normalizeTaskMessage('回测流式任务已结束')).toBe('结果整理中')
    })

    it('回测完成 映射为 结果整理中', () => {
      expect(normalizeTaskMessage('回测完成')).toBe('结果整理中')
    })

    it('其他消息保留原值', () => {
      expect(normalizeTaskMessage('执行中...')).toBe('执行中...')
    })
  })

  describe('normalizeTaskErrorMessage', () => {
    it('空消息返回空字符串', () => {
      expect(normalizeTaskErrorMessage('')).toBe('')
      expect(normalizeTaskErrorMessage(null)).toBe('')
    })

    it('回测流式任务已结束 映射为空字符串', () => {
      expect(normalizeTaskErrorMessage('回测流式任务已结束')).toBe('')
    })

    it('其他错误消息保留原值', () => {
      expect(normalizeTaskErrorMessage('连接超时')).toBe('连接超时')
    })
  })

  describe('parseMetricNumber', () => {
    it('数字直接返回', () => {
      expect(parseMetricNumber(123.45)).toBe(123.45)
    })

    it('字符串数字解析', () => {
      expect(parseMetricNumber('123.45')).toBe(123.45)
    })

    it('带符号的字符串解析', () => {
      expect(parseMetricNumber('¥1,234.56')).toBe(1234.56)
      expect(parseMetricNumber('12,345')).toBe(12345)
    })

    it('百分比模式：绝对值>1 时除以 100', () => {
      expect(parseMetricNumber(50, true)).toBe(0.5)
      expect(parseMetricNumber('50', true)).toBe(0.5)
    })

    it('百分比模式：绝对值<=1 时保留原值', () => {
      expect(parseMetricNumber(0.5, true)).toBe(0.5)
    })

    it('无效值返回 0', () => {
      expect(parseMetricNumber('abc')).toBe(0)
      expect(parseMetricNumber(null)).toBe(0)
      expect(parseMetricNumber(undefined)).toBe(0)
      expect(parseMetricNumber(NaN)).toBe(0)
    })
  })

  describe('buildReturnsFromEquityCurve', () => {
    it('从资金曲线构建收益率数组', () => {
      const equity = [100, 110, 105, 115]
      const returns = buildReturnsFromEquityCurve(equity)
      expect(returns).toHaveLength(4)
      expect(returns[0]).toBe(0) // 第一个为 0
      expect(returns[1]).toBeCloseTo(0.1, 5) // (110-100)/100 = 0.1
      expect(returns[2]).toBeCloseTo(-0.0454, 3) // (105-110)/110 ≈ -0.0454
      expect(returns[3]).toBeCloseTo(0.0952, 3) // (115-105)/105 ≈ 0.0952
    })

    it('空数组返回空数组', () => {
      expect(buildReturnsFromEquityCurve([])).toEqual([])
    })

    it('单元素返回 [0]', () => {
      expect(buildReturnsFromEquityCurve([100])).toEqual([0])
    })

    it('前值为 0 时返回 0', () => {
      expect(buildReturnsFromEquityCurve([0, 100])).toEqual([0, 0])
    })
  })

  describe('normalizeTradeRow', () => {
    it('标准化买入交易', () => {
      const trade = {
        date: '2024-01-15 10:30:00',
        side: 'buy',
        price: 10.5,
        volume: 100,
        amount: 1050,
        commission: 5,
        pnl: 0,
        pnl_rate: 0
      }
      const result = normalizeTradeRow(trade)
      expect(result.date).toBe('2024-01-15')
      expect(result.side).toBe('buy')
      expect(result.price).toBe(10.5)
      expect(result.volume).toBe(100)
    })

    it('标准化卖出交易（含平仓标识）', () => {
      const trade = {
        date: '2024-01-16',
        direction: '平仓',
        price: 11.0,
        size: 100,
        profit: 50
      }
      const result = normalizeTradeRow(trade)
      expect(result.side).toBe('sell')
      expect(result.price).toBe(11.0)
      expect(result.volume).toBe(100)
      expect(result.pnl).toBe(50)
    })

    it('pnl_rate 绝对值>1 时乘以 100', () => {
      const trade = { pnl_rate: 0.05 }
      const result = normalizeTradeRow(trade)
      expect(result.pnl_rate).toBe(5)
    })

    it('pnl_rate 绝对值<=1 时保留原值', () => {
      const trade = { pnl_rate: 5 }
      const result = normalizeTradeRow(trade)
      expect(result.pnl_rate).toBe(5)
    })

    it('holding_days 为 0 或负数时归零', () => {
      const trade = { holding_days: -5 }
      const result = normalizeTradeRow(trade)
      expect(result.holding_days).toBe(0)
    })
  })

  describe('extractTradesFromResult', () => {
    it('null 返回空数组', () => {
      expect(extractTradesFromResult(null)).toEqual([])
    })

    it('undefined 返回空数组', () => {
      expect(extractTradesFromResult(undefined)).toEqual([])
    })

    it('从 trades 字段提取', () => {
      const result = {
        trades: [{ date: '2024-01-01', side: 'buy', price: 10, volume: 100 }]
      }
      const trades = extractTradesFromResult(result)
      expect(trades).toHaveLength(1)
      expect(trades[0].side).toBe('buy')
    })

    it('从 summary.trades 提取', () => {
      const result = {
        summary: { trades: [{ date: '2024-01-01', side: 'sell', price: 11, volume: 50 }] }
      }
      const trades = extractTradesFromResult(result)
      expect(trades).toHaveLength(1)
      expect(trades[0].side).toBe('sell')
    })

    it('无交易数据返回空数组', () => {
      expect(extractTradesFromResult({})).toEqual([])
      expect(extractTradesFromResult({ trades: [] })).toEqual([])
    })
  })

  describe('mapStrategyAsset', () => {
    it('futures 映射为 futures', () => {
      expect(mapStrategyAsset('futures')).toBe('futures')
    })

    it('options 映射为 options', () => {
      expect(mapStrategyAsset('options')).toBe('options')
    })

    it('其他值映射为 stock', () => {
      expect(mapStrategyAsset('stock')).toBe('stock')
      expect(mapStrategyAsset('')).toBe('stock')
      expect(mapStrategyAsset(undefined)).toBe('stock')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 2. Dashboard 视图渲染测试
// ═══════════════════════════════════════════════════════════════════════════════
describe('QuantDashboard 视图', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    // 重置 mock 状态
    mockOverview.value = null
    mockLoading.value = false
    mockError.value = null
  })

  const globalStubs = {
    PageHeader: { template: '<div class="page-header"><slot name="actions" /></div>' },
    QuantEmptyState: {
      template: '<div class="quant-empty"><slot /></div>',
      props: ['type', 'title', 'description', 'icon', 'primaryAction']
    },
    StatCard: {
      template: '<div class="stat-card"></div>',
      props: ['icon', 'label', 'value', 'sub', 'tone', 'trend']
    },
    StrategyTable: { template: '<div class="strategy-table"></div>', props: ['strategies'] },
    AlertList: { template: '<div class="alert-list"></div>', props: ['alerts'] },
    'el-button': { template: '<button><slot /></button>', props: ['size', 'loading', 'type'] }
  }

  it('加载状态显示 loading 空状态', () => {
    mockLoading.value = true
    mockOverview.value = null
    const wrapper = mount(DashboardView, {
      global: { stubs: globalStubs }
    })
    expect(wrapper.find('.quant-empty').exists()).toBe(true)
  })

  it('错误状态显示 error 空状态', () => {
    mockError.value = '网络错误'
    mockLoading.value = false
    mockOverview.value = null
    const wrapper = mount(DashboardView, {
      global: { stubs: globalStubs }
    })
    expect(wrapper.find('.quant-empty').exists()).toBe(true)
  })

  it('有数据时渲染统计卡片和内容', () => {
    mockOverview.value = {
      strategies: { total: 10, active: 3, items: [] },
      paper_trading: { account_count: 5, active_accounts: 2, total_pnl_percent: 0.15 },
      backtest: { total_runs: 50, avg_sharpe: 1.2 },
      alerts: { enabled_rules: 3, total_rules: 5, today_alerts: 1 },
      recent_alerts: []
    }
    const wrapper = mount(DashboardView, {
      global: { stubs: globalStubs }
    })
    expect(wrapper.find('.dash-page').exists()).toBe(true)
    expect(wrapper.findAll('.stat-card')).toHaveLength(4)
    expect(wrapper.find('.strategy-table').exists()).toBe(true)
    expect(wrapper.find('.alert-list').exists()).toBe(true)
  })

  it('包含快捷操作栏', () => {
    mockOverview.value = {
      strategies: { total: 0, active: 0, items: [] },
      paper_trading: { account_count: 0, active_accounts: 0, total_pnl_percent: 0 },
      backtest: { total_runs: 0, avg_sharpe: 0 },
      alerts: { enabled_rules: 0, total_rules: 0, today_alerts: 0 },
      recent_alerts: []
    }
    const wrapper = mount(DashboardView, {
      global: { stubs: globalStubs }
    })
    expect(wrapper.find('.dash-actions-bar').exists()).toBe(true)
    expect(wrapper.html()).toContain('策略研究')
    expect(wrapper.html()).toContain('回测验证')
  })
})
