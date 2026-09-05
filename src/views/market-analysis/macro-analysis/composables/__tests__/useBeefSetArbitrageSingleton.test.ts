/**
 * useBeefSetArbitrage — 模块级单例（_shared）单元测试
 *
 * 验证：
 * 1. 两次调用返回同一批 ref / computed 实例（状态共享，不重复计算）
 * 2. 通过一个实例改 activeSetId，另一个实例立即读到新值且派生结果随之变化
 * 3. 两个组件实例并发挂载：真实请求只发一次（piggyback）
 * 4. 日期范围缓存：相同范围不重拉，范围变宽才重拉
 * 5. 持久化 watch 只注册一次：两个实例不会重复写同一批 localStorage key
 *
 * 注：模块级单例状态在文件内跨用例存活，故每个用例先 vi.resetModules() 重新求值模块，
 *     拿到全新的 _shared（mocked.* 定义在 vi.hoisted 中，不受影响）。
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createApp, defineComponent, nextTick } from 'vue'
import { DEFAULT_SET_CONFIGS, type SetPartConfig } from '../useBeefSetArbitrage'

// ── store mock（vi.hoisted 保证在 vi.mock 工厂求值前就绪） ───────────
interface RawRecordLike {
  data_source: string
  origin: string
  product_name: string
  factory_code: string
  price: number
  date: string
  product_category: string
  supply_type: string
}

const mocked = vi.hoisted(() => ({
  raw: [] as RawRecordLike[],
  fetchAll: vi.fn(async () => {})
}))

vi.mock('@/store/modules/market-prices/main', () => ({
  useMarketPricesStore: () => ({
    get allRecords() {
      return mocked.raw
    },
    fetchAll: mocked.fetchAll
  })
}))

vi.mock('@/store/modules/macro-analysis/main', () => ({
  useMacroAnalysisStore: () => ({
    displayDateStart: '2024-01-01',
    displayDateEnd: '2024-01-03'
  })
}))

// ── 工具 ────────────────────────────────────────────────
const SET_KEYWORD = '牛前八件套'
const SEVEN_ONLY_PART = '肩胛' // 七/六/五件套有、八件套无的部位

/** 重置模块注册表后重新求值 —— 保证用例拿到全新的模块级 _shared */
async function freshModule() {
  vi.resetModules()
  return await import('../useBeefSetArbitrage')
}

function makeRawRecord(date: string, productName: string, price: number): RawRecordLike {
  return {
    data_source: '牧集数据',
    origin: '巴西',
    product_name: productName,
    factory_code: 'SIF42',
    price,
    date,
    product_category: '牛产品',
    supply_type: '现货'
  }
}

/** 八件套 8 部位 + 肩胛（七件套需要）+ 件套成品，同一天报价 40000 元/吨 */
function makeFullDay(date: string): RawRecordLike[] {
  const partNames = DEFAULT_SET_CONFIGS[0].parts.map((p: SetPartConfig) => p.part)
  const withExtra = Array.from(new Set([...partNames, SEVEN_ONLY_PART]))
  return [
    makeRawRecord(date, SET_KEYWORD, 45000),
    ...withExtra.map((n: string) => makeRawRecord(date, n, 40000))
  ]
}

/** 等待所有 pending 微任务（fetchAllRecords 内部 await store.fetchAll） */
function flushPromises(): Promise<void> {
  return new Promise<void>((resolve) => {
    setTimeout(resolve, 0)
  })
}

/** 在真实组件实例中运行 composable，使 onMounted / watch 正常挂载；返回卸载句柄（用于模拟首个调用方卸载） */
function withSetupHandle<T>(fn: () => T): { result: T; unmount: () => void } {
  let result: T | undefined
  const Comp = defineComponent({
    setup() {
      result = fn()
      return () => null
    }
  })
  const el = document.createElement('div')
  document.body.appendChild(el)
  const app = createApp(Comp)
  app.mount(el)
  return {
    result: result as T,
    unmount: () => {
      app.unmount()
      el.remove()
    }
  }
}

/** 仅挂载并返回 composable 结果（历史用例使用；不卸载，模拟常驻消费者） */
function withSetup<T>(fn: () => T): T {
  return withSetupHandle(fn).result
}

// ── 1. 同批 ref / computed 实例 ─────────────────────────
describe('useBeefSetArbitrage — 模块级单例', () => {
  beforeEach(() => {
    localStorage.clear()
    mocked.raw = []
    mocked.fetchAll.mockClear()
  })

  it('两次调用返回同一批 ref 与 computed 实例', async () => {
    const { useBeefSetArbitrage } = await freshModule()

    const a = withSetup(() => useBeefSetArbitrage())
    const b = withSetup(() => useBeefSetArbitrage())

    // 状态 ref 共享
    expect(a.setParts).toBe(b.setParts)
    expect(a.origins).toBe(b.origins)
    expect(a.setFactoryCodes).toBe(b.setFactoryCodes)
    expect(a.setConfigs).toBe(b.setConfigs)
    expect(a.activeSetId).toBe(b.activeSetId)
    expect(a.dataSources).toBe(b.dataSources)
    expect(a.loading).toBe(b.loading)
    expect(a.error).toBe(b.error)

    // 派生计算共享（不重复全量聚合）
    expect(a.dailySeries).toBe(b.dailySeries)
    expect(a.chartData).toBe(b.chartData)
    expect(a.contributionData).toBe(b.contributionData)
    expect(a.recordsByDataSourceAndOrigin).toBe(b.recordsByDataSourceAndOrigin)
    expect(a.sharedFilteredRecords).toBe(b.sharedFilteredRecords)
  })

  it('通过一个实例改 activeSetId，另一个实例读到新值且派生结果随之变化', async () => {
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()

    const a = withSetup(() => useBeefSetArbitrage())
    const b = withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    a.activeSetId.value = '8'
    expect(b.activeSetId.value).toBe('8')
    expect(Object.keys(a.contributionData.value[0].partContribs ?? {}).length).toBe(8)

    a.activeSetId.value = '7'
    expect(b.activeSetId.value).toBe('7')
    // 同一个 computed 实例，两个消费者读到一致的重算结果
    expect(Object.keys(a.contributionData.value[0].partContribs ?? {}).length).toBe(7)
    expect(a.contributionData.value).toBe(b.contributionData.value)
    expect(a.chartData.value).toBe(b.chartData.value)
  })

  it('dailySeries / contributionData 是多实例共享的同一个 computed', async () => {
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()

    const a = withSetup(() => useBeefSetArbitrage())
    const b = withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    // 求值后返回同一个数组引用 → 证明只算一次
    expect(a.contributionData.value).toBe(b.contributionData.value)
    expect(a.dailySeries.value).toBe(b.dailySeries.value)
    expect(a.dailySeries.value).toBe(a.contributionData.value)
  })
})

// ── 3/4. 加载去重 + 日期范围缓存 ────────────────────────
describe('useBeefSetArbitrage — 加载去重与范围缓存', () => {
  beforeEach(() => {
    localStorage.clear()
    mocked.raw = []
    mocked.fetchAll.mockClear()
  })

  it('两个实例并发挂载只发一次真实请求（piggyback）', async () => {
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()

    withSetup(() => useBeefSetArbitrage())
    withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    // 两次 onMounted 各调一次 fetchAllRecords，但真实请求被 piggyback 成一次
    expect(mocked.fetchAll).toHaveBeenCalledTimes(1)
  })

  it('在途请求被后续调用复用（返回同一个 Promise）', async () => {
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()
    const api = withSetup(() => useBeefSetArbitrage())
    await flushPromises()
    mocked.fetchAll.mockClear()

    // 挂起这一次请求，制造「在途」状态
    let release: () => void = () => {}
    mocked.fetchAll.mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          release = resolve
        })
    )

    // 1900-2999 必定宽于已缓存范围 → 缓存未命中，进入真实请求
    const p1 = api.fetchAllRecords('1900-01-01', '2999-12-31')
    const p2 = api.fetchAllRecords('1900-01-01', '2999-12-31')

    // 注：fetchAllRecords 是 async 函数，返回值会被包成新的 Promise，
    // 故不能断言 p1 === p2；piggyback 的证据是「真实请求只发一次」且两次调用都 resolve。
    expect(mocked.fetchAll).toHaveBeenCalledTimes(1)
    expect(p1).toBeInstanceOf(Promise)
    expect(p2).toBeInstanceOf(Promise)

    release()
    await Promise.all([p1, p2])
    await flushPromises()
    expect(mocked.fetchAll).toHaveBeenCalledTimes(1)
  })

  it('相同日期范围不重拉，范围变宽才重拉', async () => {
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()
    const api = withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    // 先确保缓存已覆盖 1900-01-01 ~ 2999-12-31，再清零计数
    await api.fetchAllRecords('1900-01-01', '2999-12-31')
    mocked.fetchAll.mockClear()

    // 缓存范围内的窄范围 → 命中，跳过（含昂贵的全量前端变换）
    await api.fetchAllRecords('2024-01-01', '2024-01-03')
    expect(mocked.fetchAll).toHaveBeenCalledTimes(0)

    // 起点更早 → 缓存未覆盖，重新拉取
    await api.fetchAllRecords('1800-01-01', '2999-12-31')
    expect(mocked.fetchAll).toHaveBeenCalledTimes(1)
  })
})

// ── 5. 持久化 watch 只注册一次 ──────────────────────────
describe('useBeefSetArbitrage — 持久化 watch 单次注册', () => {
  beforeEach(() => {
    localStorage.clear()
    mocked.raw = []
    mocked.fetchAll.mockClear()
  })

  it('多个实例不会重复写同一批 localStorage key', async () => {
    // 数据里包含「巴西」「脖肉」，避免加载后的筛选值校验把它们重置（那会产生额外写入）
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()

    const a = withSetup(() => useBeefSetArbitrage())
    withSetup(() => useBeefSetArbitrage())
    // 先让首次加载与筛选值校验跑完，再开始统计写入
    await flushPromises()

    const setItemSpy = vi.spyOn(Storage.prototype, 'setItem')
    try {
      a.origins.value = ['巴西']
      a.setParts.value = ['脖肉']
      a.activeSetId.value = '6'
      await nextTick()
      await flushPromises()

      const keys = setItemSpy.mock.calls.map((call: unknown[]) => String(call[0]))
      expect(keys).toContain('beefSetArbitrageOrigins')
      expect(keys).toContain('beefSetArbitrageSetParts')
      expect(keys).toContain('beefSetArbitrageActiveSetId')

      // 每个 key 只被写一次 —— 若每个实例各注册一遍 watch，这里会出现重复
      const countOf = (key: string): number => keys.filter((k: string) => k === key).length
      expect(countOf('beefSetArbitrageOrigins')).toBe(1)
      expect(countOf('beefSetArbitrageSetParts')).toBe(1)
      expect(countOf('beefSetArbitrageActiveSetId')).toBe(1)
    } finally {
      setItemSpy.mockRestore()
    }
  })

  it('首个调用方组件卸载后，持久化 watch 仍存活（路由往返场景回归）', async () => {
    // 回归依据：initShared() 在首个组件的 setup 内执行，若持久化 watch 注册在组件
    // effectScope 中，卸载后 _inited 仍为 true → 之后重挂不再补注册 → 筛选改动不再落盘。
    // 修复后 watch 放进模块级 detached effectScope，卸载首个消费者不得影响持久化链路。
    mocked.raw = makeFullDay('2024-01-02')
    const { useBeefSetArbitrage } = await freshModule()

    // ① 首个消费者挂载：localStorage 读取 + 持久化 watch 注册（detached scope）
    const first = withSetupHandle(() => useBeefSetArbitrage())
    // 让首次加载与默认产地校验跑完（此时写入发生在 spy 之前，不影响断言）
    await flushPromises()

    const setItemSpy = vi.spyOn(Storage.prototype, 'setItem')
    try {
      // ② 模拟路由离开：首个消费者卸载 → 组件级 effectScope 被 stop
      first.unmount()

      // ③ 模拟再次进入：新消费者挂载（此时 _inited 已为 true，不会重新读/注册）
      const second = withSetupHandle(() => useBeefSetArbitrage())
      await flushPromises()

      // ④ 卸载后修改筛选值 → 持久化 watch 必须仍能写 localStorage
      second.result.origins.value = ['巴西', '乌拉圭']
      await nextTick()
      await flushPromises()

      const keys = setItemSpy.mock.calls.map((call: unknown[]) => String(call[0]))
      expect(keys).toContain('beefSetArbitrageOrigins')
      // 且只写一次（卸载后重挂不得重复注册）
      const countOf = (key: string): number => keys.filter((k: string) => k === key).length
      expect(countOf('beefSetArbitrageOrigins')).toBe(1)
      const written = setItemSpy.mock.calls.find(
        (call: unknown[]) => String(call[0]) === 'beefSetArbitrageOrigins'
      )
      expect(JSON.parse(String(written?.[1]))).toEqual(['巴西', '乌拉圭'])

      second.unmount()
    } finally {
      setItemSpy.mockRestore()
    }
  })
})
