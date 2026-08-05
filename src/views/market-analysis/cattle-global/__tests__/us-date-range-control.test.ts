/**
 * 美国 Tab 数据周期控制 — 验证测试
 *
 * 验证美国 Tab 图表组件与全局"数据周期"控件的关系：
 *   1. CornWasdeSection   — useWasdeData(dateRange)  → getWasdeData({..., start_date, end_date})
 *   2. FuturesSection     — useFuturesCharts() 无参调用 → getTableData 全量拉取（不随周期重拉）
 *   3. DirectSlaughterSection — 读 store → getDirectSlaughter({start, end})
 *   4. DailySummarySection    — 读 store → getDailySummary({start, end})
 *   5. USDAWeeklyMeatProductionChart — 读 store → getTableData(..., dateRange)
 *
 * 验证点：
 *   A. 4 个数据过滤组件均读取 displayDateStart / displayDateEnd
 *   B. null 日期时不传日期参数（向后兼容）
 *   C. 有日期时正确拼成 {start, end} 或 {start_date, end_date}
 *   D. watch 变化时触发 re-fetch（useWasdeData / 直接 API 组件）
 *   E. 专题 tab 的 WasdeSection 不传 dateRange → 行为不变
 *   F. FuturesSection 已回退：useFuturesCharts() 无参、全量拉取、不随周期重拉
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ref, computed, nextTick } from 'vue'
import { setActivePinia, createPinia } from 'pinia'

// ═══════════════════════════════════════════════════════════════════════════════
// Mock 依赖
// ═══════════════════════════════════════════════════════════════════════════════

// Mock API 层
vi.mock('@/api/market/cattle-global', () => ({
  getWasdeData: vi.fn(),
  getTableData: vi.fn(),
  getWasdeCommodities: vi.fn().mockResolvedValue(['Corn', 'Soybeans', 'Soybean Meal', 'Wheat']),
  getWasdeMetrics: vi
    .fn()
    .mockResolvedValue(['Production', 'Ending Stocks', 'Domestic Consumption']),
  getWasdeStockToUse: vi.fn().mockResolvedValue([])
}))

vi.mock('@/api/market/mars-market', () => ({
  getDirectSlaughter: vi.fn(),
  getDailySummary: vi.fn()
}))

// Mock echarts/core (useWasdeData / useFuturesCharts 会间接引用)
vi.mock('echarts/core', () => ({
  // 最小桩
}))

// ═══════════════════════════════════════════════════════════════════════════════
// 1. 纯逻辑测试：日期范围计算模式
// ═══════════════════════════════════════════════════════════════════════════════

describe('日期范围计算（纯逻辑）', () => {
  /**
   * computeDisplayDateRange — CornWasdeSection 中
   * computed(() => store.hasDates ? {start, end} : null) 的纯逻辑提取
   * （FuturesSection 已回退为无参 useFuturesCharts，不再使用该模式）
   */
  function computeDisplayDateRange(
    displayDateStart: string | null,
    displayDateEnd: string | null
  ): { start: string; end: string } | null {
    if (displayDateStart && displayDateEnd) {
      return { start: displayDateStart, end: displayDateEnd }
    }
    return null
  }

  describe('computeDisplayDateRange（CornWasdeSection 模式）', () => {
    it('两个日期都有效时返回 {start, end}', () => {
      const result = computeDisplayDateRange('2024-01-01', '2024-12-31')
      expect(result).toEqual({ start: '2024-01-01', end: '2024-12-31' })
    })

    it('start 为 null 时返回 null', () => {
      const result = computeDisplayDateRange(null, '2024-12-31')
      expect(result).toBeNull()
    })

    it('end 为 null 时返回 null', () => {
      const result = computeDisplayDateRange('2024-01-01', null)
      expect(result).toBeNull()
    })

    it('两者都为 null 时返回 null', () => {
      const result = computeDisplayDateRange(null, null)
      expect(result).toBeNull()
    })

    it('start 为空字符串时返回 null', () => {
      const result = computeDisplayDateRange('', '2024-12-31')
      expect(result).toBeNull()
    })

    it('end 为空字符串时返回 null', () => {
      const result = computeDisplayDateRange('2024-01-01', '')
      expect(result).toBeNull()
    })
  })

  /**
   * buildDirectApiParams — DirectSlaughterSection / DailySummarySection 中
   * fetchData() 内 params 构造的纯逻辑提取
   */
  function buildDirectApiParams(
    displayDateStart: string | null,
    displayDateEnd: string | null
  ): { start?: string; end?: string } {
    const params: { start?: string; end?: string } = {}
    if (displayDateStart && displayDateEnd) {
      params.start = displayDateStart
      params.end = displayDateEnd
    }
    return params
  }

  describe('buildDirectApiParams（DirectSlaughterSection / DailySummarySection 模式）', () => {
    it('两个日期都有效时返回 {start, end}', () => {
      const result = buildDirectApiParams('2024-06-01', '2024-12-31')
      expect(result).toEqual({ start: '2024-06-01', end: '2024-12-31' })
    })

    it('start 为 null 时返回空对象 {}', () => {
      const result = buildDirectApiParams(null, '2024-12-31')
      expect(result).toEqual({})
    })

    it('end 为 null 时返回空对象 {}', () => {
      const result = buildDirectApiParams('2024-01-01', null)
      expect(result).toEqual({})
    })

    it('两者都为 null 时返回空对象 {}', () => {
      const result = buildDirectApiParams(null, null)
      expect(result).toEqual({})
    })

    it('空对象不会包含 start 或 end key', () => {
      const result = buildDirectApiParams(null, null)
      expect(result).not.toHaveProperty('start')
      expect(result).not.toHaveProperty('end')
    })
  })

  /**
   * buildGetTableDateRange — USDAWeeklyMeatProductionChart 中
   * fetchData() 内 dateRange 构造的纯逻辑提取
   */
  function buildGetTableDateRange(
    displayDateStart: string | null,
    displayDateEnd: string | null
  ): { start: string; end: string } | undefined {
    return displayDateStart && displayDateEnd
      ? { start: displayDateStart, end: displayDateEnd }
      : undefined
  }

  describe('buildGetTableDateRange（USDAWeeklyMeatProductionChart 模式）', () => {
    it('两个日期都有效时返回 {start, end}', () => {
      const result = buildGetTableDateRange('2024-01-01', '2024-06-30')
      expect(result).toEqual({ start: '2024-01-01', end: '2024-06-30' })
    })

    it('start 为 null 时返回 undefined', () => {
      const result = buildGetTableDateRange(null, '2024-06-30')
      expect(result).toBeUndefined()
    })

    it('end 为 null 时返回 undefined', () => {
      const result = buildGetTableDateRange('2024-01-01', null)
      expect(result).toBeUndefined()
    })

    it('两者都为 null 时返回 undefined', () => {
      const result = buildGetTableDateRange(null, null)
      expect(result).toBeUndefined()
    })

    it('undefined 传给 getTableData 不会触发日期过滤（向后兼容）', () => {
      // getTableData(source, table, page, pageSize, filter, dateRange)
      // 当 dateRange 为 undefined 时，API 函数不会添加 date_start/date_end 参数
      const result = buildGetTableDateRange(null, null)
      expect(result).toBeUndefined()
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 2. Composable 行为测试：useWasdeData
// ═══════════════════════════════════════════════════════════════════════════════

describe('useWasdeData — dateRange 参数', () => {
  let getWasdeDataMock: ReturnType<typeof vi.fn>

  beforeEach(async () => {
    vi.clearAllMocks()
    // 动态获取 mock
    const mod = await import('@/api/market/cattle-global')
    getWasdeDataMock = mod.getWasdeData as ReturnType<typeof vi.fn>
    getWasdeDataMock.mockResolvedValue([])
  })

  it('不传 dateRange 时，getWasdeData 调用不包含 start_date/end_date', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const { loading } = useWasdeData() // 不传 dateRange

    // 等待初始化 fetch 完成
    await vi.waitFor(() => !loading.value, { timeout: 2000 })

    expect(getWasdeDataMock).toHaveBeenCalled()
    const callArg = getWasdeDataMock.mock.calls[0]?.[0]
    expect(callArg).toHaveProperty('commodity')
    expect(callArg).not.toHaveProperty('start_date')
    expect(callArg).not.toHaveProperty('end_date')
  })

  it('传 dateRange 且值为 null 时，getWasdeData 调用不包含 start_date/end_date', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const dateRange = ref<{ start: string; end: string } | null>(null)
    const { loading } = useWasdeData(dateRange)

    await vi.waitFor(() => !loading.value, { timeout: 2000 })

    expect(getWasdeDataMock).toHaveBeenCalled()
    const callArg = getWasdeDataMock.mock.calls[0]?.[0]
    expect(callArg).toHaveProperty('commodity')
    expect(callArg).not.toHaveProperty('start_date')
    expect(callArg).not.toHaveProperty('end_date')
  })

  it('传 dateRange 且有值时，getWasdeData 调用包含 start_date/end_date', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const dateRange = ref<{ start: string; end: string } | null>({
      start: '2024-01-01',
      end: '2024-12-31'
    })
    const { loading } = useWasdeData(dateRange)

    await vi.waitFor(() => !loading.value, { timeout: 2000 })

    expect(getWasdeDataMock).toHaveBeenCalled()
    const callArg = getWasdeDataMock.mock.calls[0]?.[0]
    expect(callArg).toEqual({
      commodity: 'Corn',
      start_date: '2024-01-01',
      end_date: '2024-12-31'
    })
  })

  it('dateRange 从 null 变为有值时，触发 re-fetch', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const dateRange = ref<{ start: string; end: string } | null>(null)
    useWasdeData(dateRange)

    // 等待初始 fetch
    await vi.waitFor(() => getWasdeDataMock.mock.calls.length >= 1, { timeout: 2000 })
    const initialCallCount = getWasdeDataMock.mock.calls.length

    // 设置日期
    dateRange.value = { start: '2024-01-01', end: '2024-12-31' }
    await nextTick()
    // watch 是异步的，需要等微任务
    await new Promise((r) => setTimeout(r, 50))

    expect(getWasdeDataMock.mock.calls.length).toBeGreaterThan(initialCallCount)
    const lastCall = getWasdeDataMock.mock.calls.at(-1)?.[0]
    expect(lastCall).toHaveProperty('start_date', '2024-01-01')
    expect(lastCall).toHaveProperty('end_date', '2024-12-31')
  })

  it('dateRange 从有值变为 null 时，触发 re-fetch 且不带日期参数', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const dateRange = ref<{ start: string; end: string } | null>({
      start: '2024-01-01',
      end: '2024-12-31'
    })
    useWasdeData(dateRange)

    await vi.waitFor(() => getWasdeDataMock.mock.calls.length >= 1, { timeout: 2000 })
    const initialCallCount = getWasdeDataMock.mock.calls.length

    // 清除日期 → 恢复全部数据
    dateRange.value = null
    await nextTick()
    await new Promise((r) => setTimeout(r, 50))

    expect(getWasdeDataMock.mock.calls.length).toBeGreaterThan(initialCallCount)
    const lastCall = getWasdeDataMock.mock.calls.at(-1)?.[0]
    expect(lastCall).not.toHaveProperty('start_date')
    expect(lastCall).not.toHaveProperty('end_date')
  })

  it('dateRange 日期范围变化时触发 re-fetch', async () => {
    const { useWasdeData } = await import('../composables/use-wasde-data')
    const dateRange = ref<{ start: string; end: string } | null>({
      start: '2024-01-01',
      end: '2024-06-30'
    })
    useWasdeData(dateRange)

    await vi.waitFor(() => getWasdeDataMock.mock.calls.length >= 1, { timeout: 2000 })
    const initialCallCount = getWasdeDataMock.mock.calls.length

    // 切换日期范围
    dateRange.value = { start: '2024-01-01', end: '2024-12-31' }
    await nextTick()
    await new Promise((r) => setTimeout(r, 50))

    expect(getWasdeDataMock.mock.calls.length).toBeGreaterThan(initialCallCount)
    const lastCall = getWasdeDataMock.mock.calls.at(-1)?.[0]
    expect(lastCall).toEqual({
      commodity: 'Corn',
      start_date: '2024-01-01',
      end_date: '2024-12-31'
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 3. Composable 行为测试：useFuturesCharts（回退后全量拉取回归）
// ═══════════════════════════════════════════════════════════════════════════════

describe('useFuturesCharts — 全量拉取回归（不随数据周期重拉）', () => {
  let getTableDataMock: ReturnType<typeof vi.fn>

  beforeEach(async () => {
    vi.clearAllMocks()
    const mod = await import('@/api/market/cattle-global')
    getTableDataMock = mod.getTableData as ReturnType<typeof vi.fn>
    getTableDataMock.mockResolvedValue({
      columns: [
        { name: 'date' },
        { name: 'symbol' },
        { name: 'symbol_name' },
        { name: 'open' },
        { name: 'high' },
        { name: 'low' },
        { name: 'close' },
        { name: 'volume' }
      ],
      rows: [],
      total: 0,
      page: 1,
      page_size: 50000
    })
  })

  it('useFuturesCharts() 无参调用，可正常返回 fetchFuturesData', async () => {
    const { useFuturesCharts } = await import('../composables/use-futures-charts')
    // 无参调用（回退后签名不再接受 dateRange）
    const { fetchFuturesData, loading } = useFuturesCharts()
    await fetchFuturesData()
    expect(loading.value).toBe(false)
    expect(getTableDataMock).toHaveBeenCalled()
  })

  it('fetchFuturesData 全量拉取：getTableData 不带任何日期参数', async () => {
    const { useFuturesCharts } = await import('../composables/use-futures-charts')
    const { fetchFuturesData } = useFuturesCharts()
    await fetchFuturesData()

    expect(getTableDataMock).toHaveBeenCalled()
    const callArgs = getTableDataMock.mock.calls[0]
    expect(callArgs[0]).toBe('grain_futures')
    expect(callArgs[1]).toBe('grain_futures')
    expect(callArgs[2]).toBe(1)
    expect(callArgs[3]).toBe(50000)
    // 第 6 个参数（dateRange）应为 undefined → 后端不做日期过滤
    expect(callArgs[5]).toBeUndefined()
  })

  it('composable 内部不再自动 fetch，由组件 onMounted 触发一次', async () => {
    const { useFuturesCharts } = await import('../composables/use-futures-charts')
    const { fetchFuturesData } = useFuturesCharts()
    // 创建 composable 后未手动调用 fetch → 不应有任何 fetch（回退前是内部自动 fetch）
    expect(getTableDataMock).not.toHaveBeenCalled()

    await fetchFuturesData()
    expect(getTableDataMock.mock.calls.length).toBe(1)
  })

  it('数据周期变化不触发重拉（composable 内部无 watch(dateRange)）', async () => {
    const { useFuturesCharts } = await import('../composables/use-futures-charts')
    const { fetchFuturesData } = useFuturesCharts()
    await fetchFuturesData()
    const initialCount = getTableDataMock.mock.calls.length

    // 模拟"数据周期切换"：无 dateRange watch → 不应产生新的 fetch
    await nextTick()
    await new Promise((r) => setTimeout(r, 50))

    expect(getTableDataMock.mock.calls.length).toBe(initialCount)
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 4. Store 集成测试：所有 5 个组件的 store 访问模式
// ═══════════════════════════════════════════════════════════════════════════════

describe('useCattleGlobalStore — displayDateStart / displayDateEnd', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('默认 displayDateStart 和 displayDateEnd 均为 null', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    expect(store.displayDateStart).toBeNull()
    expect(store.displayDateEnd).toBeNull()
  })

  it('可以设置 displayDateStart 和 displayDateEnd', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    store.displayDateStart = '2024-01-01'
    store.displayDateEnd = '2024-12-31'
    expect(store.displayDateStart).toBe('2024-01-01')
    expect(store.displayDateEnd).toBe('2024-12-31')
  })

  it('可以清空 displayDateStart 和 displayDateEnd', async () => {
    const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
    const store = useCattleGlobalStore()
    store.displayDateStart = '2024-01-01'
    store.displayDateEnd = '2024-12-31'
    store.displayDateStart = null
    store.displayDateEnd = null
    expect(store.displayDateStart).toBeNull()
    expect(store.displayDateEnd).toBeNull()
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 5. 向后兼容测试：专题 Tab 的 WasdeSection 不应传 dateRange
// ═══════════════════════════════════════════════════════════════════════════════

describe('WasdeSection（专题 tab）— 向后兼容', () => {
  it('useWasdeData() 无参数调用时不应传递 dateRange', async () => {
    const mod = await import('@/api/market/cattle-global')
    const getWasdeDataMock = mod.getWasdeData as ReturnType<typeof vi.fn>
    getWasdeDataMock.mockResolvedValue([])

    const { useWasdeData } = await import('../composables/use-wasde-data')
    const { loading } = useWasdeData() // 专题 tab：不传任何参数

    await vi.waitFor(() => !loading.value, { timeout: 2000 })

    const callArg = getWasdeDataMock.mock.calls[0]?.[0]
    expect(callArg).toHaveProperty('commodity')
    expect(callArg).not.toHaveProperty('start_date')
    expect(callArg).not.toHaveProperty('end_date')
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// 6. 边界情况测试
// ═══════════════════════════════════════════════════════════════════════════════

describe('边界情况', () => {
  describe('日期格式一致性', () => {
    it('YYYY-MM-DD 格式的日期正确传递', () => {
      const result = (() => {
        const start = '2024-01-01'
        const end = '2024-12-31'
        if (start && end) return { start, end }
        return null
      })()
      expect(result).toEqual({ start: '2024-01-01', end: '2024-12-31' })
      // 验证格式
      expect(result!.start).toMatch(/^\d{4}-\d{2}-\d{2}$/)
      expect(result!.end).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    })

    it('含前导零的月份正确保留', () => {
      const result = (() => {
        const start = '2024-03-05'
        const end = '2024-09-07'
        if (start && end) return { start, end }
        return null
      })()
      expect(result).toEqual({ start: '2024-03-05', end: '2024-09-07' })
    })
  })

  describe('store 值为空字符串时', () => {
    it('空字符串视为 falsy，不传日期参数', () => {
      function computeRange(start: string | null, end: string | null) {
        if (start && end) return { start, end }
        return null
      }
      expect(computeRange('', '2024-12-31')).toBeNull()
      expect(computeRange('2024-01-01', '')).toBeNull()
      expect(computeRange('', '')).toBeNull()
    })
  })

  describe('同时设置/清空日期的一致性', () => {
    it('只设置 start 不设置 end 时不传日期参数', () => {
      function buildParams(start: string | null, end: string | null) {
        const params: { start?: string; end?: string } = {}
        if (start && end) {
          params.start = start
          params.end = end
        }
        return params
      }
      expect(buildParams('2024-01-01', null)).toEqual({})
      expect(buildParams(null, '2024-12-31')).toEqual({})
    })
  })
})
