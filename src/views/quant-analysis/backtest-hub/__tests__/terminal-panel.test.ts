/**
 * V3 量化终端风结果区回归测试
 * 目标：新面板接真实结构数据时无运行时错误、区块齐全、缺样本如实 N/A。
 */
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { effectScope, ref } from 'vue'
import type { Trade } from '@/api/quant/backtrader'
import type { BacktestResult } from '@/types/quant-analysis'
import type * as PerformanceModule from '@/api/quant/performance'
import { useTerminalMetrics } from '../composables/useTerminalMetrics'
import TerminalKpiBand from '../components/terminal/TerminalKpiBand.vue'
import TerminalStatusStrip from '../components/terminal/TerminalStatusStrip.vue'
import TerminalOverview from '../components/terminal/TerminalOverview.vue'
import TerminalRisk from '../components/terminal/TerminalRisk.vue'

vi.mock('@/plugins/echarts', () => ({
  echarts: {
    init: () => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }),
    getInstanceByDom: () => null
  }
}))

vi.mock('@/api/quant/performance', async (importOriginal) => {
  const actual = await importOriginal<typeof PerformanceModule>()
  return {
    ...actual,
    performanceApi: {
      ...actual.performanceApi,
      metrics: vi.fn().mockResolvedValue(null),
      attribution: vi.fn().mockResolvedValue(null),
      factorExposure: vi.fn().mockResolvedValue(null),
      roundTrip: vi.fn().mockResolvedValue(null),
      capacity: vi.fn().mockResolvedValue(null),
      rolling: vi.fn().mockResolvedValue(null)
    }
  }
})

const returns = Array.from({ length: 120 }, (_, i) => Math.sin(i / 7) * 0.009 + 0.0004)
const equityCurve = [100000]
for (const r of returns) equityCurve.push(equityCurve[equityCurve.length - 1] * (1 + r))
const timestamps = returns.map(
  (_, i) => `2025-${String(Math.floor(i / 30) + 1).padStart(2, '0')}-15`
)
const trades: Trade[] = Array.from({ length: 12 }, (_, i) => ({
  date: `2025-01-${String(i + 1).padStart(2, '0')}`,
  side: i % 2 === 0 ? 'buy' : 'sell',
  price: 10 + i * 0.1,
  volume: 100,
  amount: 1000 + i,
  commission: 5,
  pnl: i % 2 === 0 ? 0 : i % 4 === 1 ? 320 : -140,
  pnl_rate: i % 2 === 0 ? 0 : i % 4 === 1 ? 0.03 : -0.012,
  holding_days: i % 2 === 0 ? undefined : 6
}))

const result: BacktestResult = {
  id: 'bt_1',
  strategyName: '双均线',
  strategyType: 'ma',
  assetType: 'stock',
  stockCode: '600519',
  stockName: '贵州茅台',
  startDate: '2025-01-01',
  endDate: '2025-04-30',
  totalReturn: 0.12,
  annualReturn: 0.48,
  maxDrawdown: -0.08,
  sharpeRatio: 1.42,
  winRate: 0.5,
  profitLossRatio: 2.28,
  calmarRatio: 6,
  returns,
  equityCurve,
  timestamps,
  createdAt: '2025-05-01T00:00:00Z',
  trades,
  benchmarkReturns: returns.map((r) => r * 0.6),
  relativeReturn: 0.05,
  alpha: 0.03,
  beta: 0.8,
  volatility: 0.16
}

const kpis = [
  {
    key: 'totalReturn',
    label: '总收益率',
    value: '+12.00%',
    tone: 'up' as const,
    hint: '年化 +48.00%',
    admission: null
  },
  {
    key: 'maxDrawdown',
    label: '最大回撤',
    value: '8.00%',
    tone: '' as const,
    hint: '红线 20%',
    admission: true
  },
  {
    key: 'sharpeRatio',
    label: '夏普比率',
    value: '1.42',
    tone: '' as const,
    hint: '红线 1.0',
    admission: true
  },
  {
    key: 'winRate',
    label: '交易胜率',
    value: '+50.0%',
    tone: '' as const,
    hint: '红线 40%',
    admission: true
  }
]

describe('V3 终端风结果区', () => {
  it('4 个主 KPI 与达标标记来自 useBacktestGate 的真实结构', () => {
    const wrapper = mount(TerminalKpiBand, { props: { kpis } })
    expect(wrapper.findAll('.tm-kpi')).toHaveLength(4)
    expect(wrapper.text()).toContain('+12.00%')
    expect(wrapper.findAll('.tm-kpi__label .is-ok')).toHaveLength(3)
  })

  it('状态条展示 3 条红线检查与来源口径', () => {
    const wrapper = mount(TerminalStatusStrip, {
      props: {
        verdict: {
          status: 'pass',
          code: 'PASS',
          cls: 'pass',
          headline: '通过实盘准入',
          details: [],
          showCode: true
        },
        checks: [
          { key: 'sharpe', label: '夏普比率', threshold: '> 1.0', value: '1.42', ok: true },
          { key: 'maxDrawdown', label: '最大回撤', threshold: '< 20%', value: '8.00%', ok: true },
          { key: 'winRate', label: '交易胜率', threshold: '> 40%', value: '+50.0%', ok: true }
        ],
        sourceText: '本地回测',
        sourceLabel: '回落口径',
        resultMeta: {
          strategyName: '双均线',
          stockCode: '600519',
          startDate: '2025-01-01',
          endDate: '2025-04-30'
        }
      },
      slots: { actions: '<button>导出</button>' }
    })
    expect(wrapper.findAll('.tm-status__check')).toHaveLength(3)
    expect(wrapper.text()).toContain('PASS')
    expect(wrapper.text()).toContain('回落口径')
    expect(wrapper.text()).toContain('导出')
  })

  it('总览：4 张族卡 + 净值主图 + 月度热力，无样本不编造', () => {
    const scope = effectScope()
    const metrics = scope.run(() => useTerminalMetrics(ref(result), ref(100000), ref(trades)))!
    const wrapper = mount(TerminalOverview, {
      props: {
        families: metrics.families.value,
        dates: timestamps,
        equityCurve,
        benchmarkCurve: equityCurve.map((v) => v * 0.98),
        monthColumns: [{ key: 'm01', label: '1月' }],
        monthlyReturnRows: [{ year: '2025', m01: 0.012, annual: 0.012 }],
        formatPercentCell: (v: unknown) => `${Number(v) * 100}%`,
        lastRunSummary: null,
        latestTaskFailureList: [],
        latestFailureHint: ''
      },
      global: { stubs: { TerminalChart: true } }
    })
    expect(wrapper.findAll('.tm-fam')).toHaveLength(4)
    expect(wrapper.text()).toContain('净值与回撤')
    expect(wrapper.text()).toContain('月度收益热力')
    scope.stop()
  })

  it('风险与交易：6 项交易条 + 三张分布图 + 成交明细', () => {
    const wrapper = mount(TerminalRisk, {
      props: {
        returns,
        trades,
        drawdownPeriods: [
          {
            rank: 1,
            start: '2025-01-01',
            valley: '2025-01-10',
            recovery: '2025-01-20',
            drawdown: -0.05,
            duration: 9
          }
        ],
        formatPercent: (v: number) => `${(v * 100).toFixed(2)}%`,
        visualizationSeries: {},
        tradeSignalKline: [],
        tradeSignalTrades: []
      },
      global: { stubs: { TerminalChart: true, TradeSignalChart: true } }
    })
    expect(wrapper.findAll('.tm-kpi-band--6 .tm-kpi')).toHaveLength(6)
    expect(wrapper.text()).toContain('回撤区间 Top 5')
    expect(wrapper.text()).toContain('日收益分布')
    expect(wrapper.text()).toContain('交易明细')
    expect(wrapper.findAll('.tm-tbl tbody tr').length).toBeGreaterThan(0)
  })

  it('指标真源：5 组指标、族卡不重复 4 个主 KPI、无样本显示 N/A', () => {
    const scope = effectScope()
    const metrics = scope.run(() => useTerminalMetrics(ref(null), ref(100000), ref([])))!
    expect(metrics.groups.value).toHaveLength(0)
    expect(metrics.families.value.every((f) => f.rows.every((r) => r.value === 'N/A'))).toBe(true)
    scope.stop()

    const scope2 = effectScope()
    const m2 = scope2.run(() => useTerminalMetrics(ref(result), ref(100000), ref(trades)))!
    expect(m2.groups.value.map((g) => g.name)).toEqual(['收益', '风险', '风险调整', '分布', '交易'])
    expect(m2.totalMetrics.value).toBe(32)
    // 交易胜率留在交易组，日胜率改名「上涨日占比」进分布组
    expect(m2.groups.value[3].metrics.some((m) => m.label === '上涨日占比')).toBe(true)
    expect(m2.groups.value[4].metrics.some((m) => m.label === '交易胜率')).toBe(true)
    // 族卡不含 4 个主 KPI
    const famLabels = m2.families.value.flatMap((f) => f.rows.map((r) => r.label))
    expect(famLabels).not.toContain('总收益率')
    expect(famLabels).not.toContain('夏普比率')
    scope2.stop()
  })
})
