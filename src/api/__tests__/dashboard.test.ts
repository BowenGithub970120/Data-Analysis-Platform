/**
 * 仪表盘数据层回归测试
 * =====================
 *
 * 2026-11-02 新增（策略菜单审计的连带发现）
 * ------------------------------------------
 * 仪表盘「策略总数」原先读的是 ``API_PREFIX.STRATEGIES``（``/api/strategies``），
 * 而那条路由背后的仓储是 ``InMemoryStrategyRepository``（内存 dict，进程内恒为空）
 * → 策略总数**永远显示 0**，而真实库里躺着 131 条。
 *
 * 另有一个更隐蔽的坑：普通 ``createApi`` 的 ``parseResponse`` 会提取响应体里的
 * ``data`` 字段（后端返回 ``{"data": [...], "total": N}``），于是 ``total`` 被吃掉，
 * 即使路由改对了也拿不到总数 → 必须用 ``createRawApi``。
 *
 * 本文件把这两点都锁死，防止回退。
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'

const { rawGet, createRawApiMock } = vi.hoisted(() => {
  const rawGet = vi.fn()
  // 注意：createRawApi 在模块**加载期**就被调用（顶层 `createRawApi(BASE)`），
  // 所以返回值必须由工厂本身给出，不能等到 beforeEach 再 mockReturnValue。
  const createRawApiMock = vi.fn(() => ({ get: rawGet }))
  return { rawGet, createRawApiMock }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => ({
    get: vi.fn().mockResolvedValue({}),
    post: vi.fn().mockResolvedValue({})
  })),
  createRawApi: createRawApiMock
}))

// 监控类依赖让它们 reject —— Promise.allSettled 会走 fallback 分支，
// 不干扰本文件要断言的策略总数分支。
vi.mock('@/api/system/monitor', () => ({
  fetchServerMetrics: vi.fn().mockRejectedValue(new Error('mock'))
}))
vi.mock('@/api/monitor/prometheus', () => ({
  fetchDashboardMetrics: vi.fn().mockRejectedValue(new Error('mock'))
}))

import { fetchDashboardData } from '@/api/dashboard'

describe('dashboard 策略总数', () => {
  beforeEach(() => {
    // 只清 rawGet 的调用记录；createRawApiMock 的调用记录含**模块加载期**的那次
    // （正是要断言 '/api/strategy' 的那次），清掉就无从断言了。
    rawGet.mockClear()
    rawGet.mockResolvedValue({ data: [], total: 131 })
  })

  it('读真库路由 /api/strategy，而不是内存假路由 /api/strategies', async () => {
    await fetchDashboardData()

    expect(createRawApiMock).toHaveBeenCalledWith('/api/strategy')
    expect(createRawApiMock).not.toHaveBeenCalledWith('/api/strategies')
  })

  it('用 /list + scope=all 取数（否则只数得到自己的策略）', async () => {
    await fetchDashboardData()

    expect(rawGet).toHaveBeenCalledWith('/list', { scope: 'all', limit: 1 })
  })

  it('取后端给的 total，而不是数组长度', async () => {
    const data = await fetchDashboardData()

    expect(data.businessStats.strategyCount).toBe(131)
  })
})
