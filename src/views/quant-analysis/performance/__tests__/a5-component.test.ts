/**
 * A5 同 ID 复查 · 组件层行为锁
 *
 * 验证「绩效页 / 对比页」在只有 1 条真实回测记录时：
 * - 深链传入 initialIds 会预选到选择器
 * - 「对比」按钮不再因「必须选 2 个」而禁用
 * - 点击后按该 ID emit compare
 * - 单条结果能进入表格容器（不再显示空态）
 *
 * 用真实记录 ID 与指标值作为 props（来源：
 * ART-backups-2026-11-09/a5-endtoend/a5-real-payloads.json，生产库一致副本真实 HTTP 响应）。
 * 不挂载路由 / store / 登录态，不伪造任何鉴权。
 */
import { describe, it, expect, vi, beforeAll } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('echarts', () => ({
  init: vi.fn(() => ({ setOption: vi.fn(), resize: vi.fn(), dispose: vi.fn() }))
}))

import BacktestCompareSelector from '../components/ComparisonPanel.vue'
import type { ComparisonItem } from '../types'

const RECORD_ID = 'bt_a4_real_20261109230647_000001sz'

const realComparison: ComparisonItem = {
  id: RECORD_ID,
  name: '双均线交叉策略',
  strategyName: '双均线交叉策略',
  symbol: '000001.SZ',
  startDate: '2023-01-03',
  endDate: '2025-12-31',
  metrics: {
    totalReturn: -0.05764523459999997,
    annualReturn: -0.020940445853218637,
    sharpeRatio: -0.26312610479962245,
    maxDrawdown: 0.2496725523999997,
    winRate: 0.3181818181818182,
    profitLossRatio: 1.9353815944633266,
    totalTrades: 45
  },
  // 后端真实下发的 number[] 资金序列
  equityCurve: [100000.0, 100000.0, 96486.78, 95269.66]
}

const available = [realComparison]

function factory(
  props: Partial<{
    comparisons: ComparisonItem[]
    loading: boolean
    availableBacktests: ComparisonItem[]
    initialIds: string[]
  }> = {}
) {
  return mount(BacktestCompareSelector, {
    props: {
      comparisons: [],
      loading: false,
      availableBacktests: available,
      ...props
    },
    global: {
      stubs: {
        'el-select': true,
        'el-option': true,
        'el-table': true,
        'el-table-column': true
      }
    }
  })
}

beforeAll(() => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    }
  )
})

describe('A5 · 对比面板单 ID 复查', () => {
  it('深链 initialIds 预选后「对比」按钮可用，且按该 ID emit compare', async () => {
    const wrapper = factory({
      comparisons: [realComparison],
      initialIds: [RECORD_ID]
    })
    await wrapper.vm.$nextTick()

    const btn = wrapper.find('button.quant-btn-primary')
    expect(btn.exists()).toBe(true)
    expect(btn.attributes('disabled')).toBeUndefined()

    await btn.trigger('click')
    const emitted = wrapper.emitted('compare')
    expect(emitted).toBeTruthy()
    expect(emitted?.[0]?.[0]).toEqual([RECORD_ID])
  })

  it('只有 1 条记录时也进入表格容器，不再显示「选 2 个」空态', () => {
    const wrapper = factory({ comparisons: [realComparison], initialIds: [RECORD_ID] })
    expect(wrapper.find('.pf-compare-panel__table-wrap').exists()).toBe(true)
    expect(wrapper.text()).not.toContain('选择 2 个以上')
  })

  it('无结果时展示单 ID 可用的空态文案', () => {
    const wrapper = factory({ comparisons: [] })
    expect(wrapper.text()).toContain('选择 1 个及以上')
    expect(wrapper.find('button.quant-btn-primary').attributes('disabled')).toBeDefined()
  })

  it('number[] 资金曲线不会让组件渲染报错', async () => {
    const wrapper = factory({ comparisons: [realComparison], initialIds: [RECORD_ID] })
    await wrapper.vm.$nextTick()
    expect(wrapper.find('.pf-compare-panel').exists()).toBe(true)
  })
})
