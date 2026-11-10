/**
 * A5 同 ID 复查 · 前端行为锁
 *
 * 覆盖：
 * - D2b: repo 兼容 createApi 抽包后的数组 / 旧 {list} 信封
 * - D3 : 资金曲线 number[] 与 {date,value}[] 双形态归一化
 *
 * 纯函数测试，不挂载页面组件、不伪造登录态。
 */
import { describe, it, expect, vi } from 'vitest'

vi.mock('@/api/quant/backtrader', () => ({
  backtraderApi: {
    getBacktestHistory: vi.fn(),
    saveBacktestRecord: vi.fn(),
    deleteBacktestRecord: vi.fn()
  }
}))

import { extractHistoryList } from '@/repositories/quant-backtest'
import { normalizeEquityCurve } from '../utils/equityCurve'

describe('A5 · D2b 回测历史列表解包', () => {
  const rows = [{ id: 'bt_a4_real_20261109230647_000001sz', strategyName: '双均线交叉策略' }]

  it('createApi 已抽成数组时原样返回', () => {
    expect(extractHistoryList(rows)).toEqual(rows)
  })

  it('旧 {list} 信封仍兼容', () => {
    expect(extractHistoryList({ list: rows, total: 1 })).toEqual(rows)
  })

  it('空响应 / null / 非数组一律返回空数组，不抛错', () => {
    expect(extractHistoryList(null)).toEqual([])
    expect(extractHistoryList(undefined)).toEqual([])
    expect(extractHistoryList({})).toEqual([])
    expect(extractHistoryList({ list: 'bad' })).toEqual([])
  })
})

describe('A5 · D3 资金曲线归一化', () => {
  it('后端 number[] 资金序列：数值不丢失，横轴用序号且不臆造日期', () => {
    const points = normalizeEquityCurve([100000.0, 96486.78, 95269.66])
    expect(points).toEqual([
      { date: '1', value: 100000.0 },
      { date: '2', value: 96486.78 },
      { date: '3', value: 95269.66 }
    ])
  })

  it('历史 {date,value}[] 结构：保留真实日期与数值', () => {
    const points = normalizeEquityCurve([
      { date: '2023-02-07', value: 1.0 },
      { date: '2023-02-08', value: 1.02 }
    ])
    expect(points).toEqual([
      { date: '2023-02-07', value: 1.0 },
      { date: '2023-02-08', value: 1.02 }
    ])
  })

  it('707 点真实曲线长度不变且无 undefined', () => {
    const curve = Array.from({ length: 707 }, (_, i) => 100000 + i)
    const points = normalizeEquityCurve(curve)
    expect(points).toHaveLength(707)
    expect(points.every((p) => Number.isFinite(p.value))).toBe(true)
    expect(points[706].value).toBe(100706)
  })

  it('非数组 / 异常元素安全降级，不抛错也不伪装成实测值', () => {
    expect(normalizeEquityCurve(undefined)).toEqual([])
    expect(normalizeEquityCurve(null)).toEqual([])
    expect(normalizeEquityCurve('bad')).toEqual([])
    expect(normalizeEquityCurve([null, 'x', Number.NaN])).toEqual([
      { date: '1', value: 0 },
      { date: '2', value: 0 },
      { date: '3', value: 0 }
    ])
  })
})
