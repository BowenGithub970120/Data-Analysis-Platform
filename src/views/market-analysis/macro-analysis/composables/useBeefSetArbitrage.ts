import { ref, shallowRef, computed, onMounted, watch, effectScope, type EffectScope } from 'vue'
import dayjs from 'dayjs'
import { useMarketPricesStore } from '@/store/modules/market-prices/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { type MarketPriceRecord } from '@/api/market/market-price'
import { normalizePartName, extractOptions } from './usePartNameMap'
import { extractDate } from './beef/merged-record'
import { BEEF_ALLOWED_DATA_SOURCES } from './beef/data-sources'

export interface SetPartConfig {
  part: string
  factoryCodes: string[]
  weight: number // 0-100
}

export interface SetConfig {
  id: string
  name: string
  matchKeywords: string[]
  parts: SetPartConfig[]
}

export const DEFAULT_SET_CONFIGS: SetConfig[] = [
  {
    id: '8',
    name: '八件套',
    matchKeywords: ['牛前八件套'],
    parts: [
      { part: '保乐肩', factoryCodes: [], weight: 5.94 },
      { part: '上脑心', factoryCodes: [], weight: 10.96 },
      { part: '脖肉', factoryCodes: [], weight: 19.56 },
      { part: '嫩肩肉', factoryCodes: [], weight: 16.13 },
      { part: '胸部肋条', factoryCodes: [], weight: 24.88 },
      { part: '前腱', factoryCodes: [], weight: 7.63 },
      { part: '板腱', factoryCodes: [], weight: 11.08 },
      { part: '胸肉', factoryCodes: [], weight: 3.82 }
    ]
  },
  {
    id: '7',
    name: '七件套',
    matchKeywords: ['牛前七件套'],
    parts: [
      { part: '嫩肩肉', factoryCodes: [], weight: 4.16 },
      { part: '板腱', factoryCodes: [], weight: 18.66 },
      { part: '肩胛', factoryCodes: [], weight: 21.29 },
      { part: '胸肉', factoryCodes: [], weight: 31.55 },
      { part: '保乐肩', factoryCodes: [], weight: 3.32 },
      { part: '前腱', factoryCodes: [], weight: 11.89 },
      { part: '脖肉', factoryCodes: [], weight: 9.13 }
    ]
  },
  {
    id: '6',
    name: '六件套',
    matchKeywords: ['牛前六件套'],
    parts: [
      { part: '肩胛', factoryCodes: [], weight: 8.15 },
      { part: '胸肉', factoryCodes: [], weight: 16.01 },
      { part: '保乐肩', factoryCodes: [], weight: 21.36 },
      { part: '前腱', factoryCodes: [], weight: 34.71 },
      { part: '脖肉', factoryCodes: [], weight: 10.7 },
      { part: '嫩肩肉', factoryCodes: [], weight: 9.07 }
    ]
  },
  {
    id: '5',
    name: '五件套',
    matchKeywords: ['牛前五件套'],
    parts: [
      { part: '肩胛', factoryCodes: [], weight: 31.19 },
      { part: '胸肉', factoryCodes: [], weight: 10.39 },
      { part: '保乐肩', factoryCodes: [], weight: 18.37 },
      { part: '前腱', factoryCodes: [], weight: 25.93 },
      { part: '脖肉', factoryCodes: [], weight: 14.12 }
    ]
  }
]

export interface ArbitrageChartData {
  date: string
  setPrice: number | null
  synthPrice: number | null
  spread: number | null
  isSetFilled: boolean
  isSynthFilled: boolean
}

/**
 * 单条牛肉行情记录（件套成品 / 散件共用）
 * —— 对应 fetchAllRecords 归一化后的记录结构
 */
export interface BeefSetRecord {
  dataSource: string
  origin: string
  /** 已通过 normalizePartName 归一化的部位名 */
  part: string
  factoryCode: string
  price: number
  /** YYYY-MM-DD */
  date: string
}

/**
 * 单日件套价值构成行
 * —— chartData 的「超集」：额外携带逐部位加权贡献与未 toFixed 的原始精度值。
 * ⚠️ 严禁把本结构整体塞进 chartData：BeefSetArbitrageChart.vue:497-505 对 chartData
 *    做了 { deep: true } watch，字段越多开销越大，且会污染表格 / CSV 导出。
 */
export interface DailyContributionRow {
  date: string
  setPrice: number | null
  synthPrice: number | null
  spread: number | null
  isSetFilled: boolean
  isSynthFilled: boolean
  /**
   * 逐部位加权贡献，元/公斤，原始精度（未 toFixed）；当日不可算（部位缺失）时为 null
   *
   * ⚠️ 下游（价值构成图）算占比时，分母统一用 ΣpartContribs，不要用 synthTotalRaw：
   *    默认四套配置权重各自精确合计 100.00，两者数学等价；但用户可在配置弹窗里改权重，
   *    用 ΣpartContribs 做归一化是零成本的防御写法。
   * ⚠️ 堆叠图渲染顺序请用 activeConfig.parts 的顺序，不要用 Object.keys(partContribs)。
   */
  partContribs: Record<string, number> | null
  /** 件套成品均价，元/公斤，原始精度（未 toFixed） */
  setPriceRaw: number | null
  /** 散件合成总价，元/公斤，原始精度（未 toFixed） */
  synthTotalRaw: number | null
  /** = setPriceRaw / synthTotalRaw，两者均有效且 > 0 时才有值 */
  k: number | null
  /** 当日靠前向填充补齐的部位名 */
  filledParts: string[]
}

/** buildDailySeries 的入参（全部为普通值，保证纯函数无响应式副作用） */
export interface BuildDailySeriesParams {
  /** 件套成品记录（已应用 数据来源/产地/厂号/部位 四级筛选） */
  setRecords: BeefSetRecord[]
  /** 散件记录（仅应用 数据来源/产地 筛选，厂号由每个部位自己的 factoryCodes 控制） */
  synthRecords: BeefSetRecord[]
  /** 当前件套配置的匹配关键词（已归一化） */
  matchKeywords: string[]
  /** 当前件套配置的部位与权重（weight 为百分数 0-100） */
  parts: SetPartConfig[]
  /** 件套成品厂号筛选，空数组表示不限 */
  setFactoryCodes: string[]
  /** 件套成品部位筛选，空数组表示不限 */
  setParts: string[]
}

/**
 * 构建「单日件套套利 / 价值构成」序列（模块级纯函数）。
 *
 * 逻辑与 useBeefSetArbitrage() 内 chartData 的历史实现逐字等价：
 *  - 按日期分组；件套成品取当日均价 /1000；散件每部位取当日均价（缺失用 lastKnownPartPrices 前向填充）
 *  - currentSynthSum += partAvgPrice * (weight/100)；synthPrice = currentSynthSum / 1000
 *  - spread = synthPrice - setPrice；缺任一部位则 allPartsAvailable=false 并 break，当日 synthPrice 为 null
 * 额外输出：partContribs / setPriceRaw / synthTotalRaw / k / filledParts
 *
 * @param params 件套 / 散件记录与当前件套配置，见 BuildDailySeriesParams
 * @returns 按日期升序排列的单日构成行
 */
export function buildDailySeries(params: BuildDailySeriesParams): DailyContributionRow[] {
  const { setRecords, synthRecords, matchKeywords, parts, setFactoryCodes, setParts } = params

  if (!setRecords.length && !synthRecords.length) return []
  if (!parts.length && !matchKeywords.length) return []

  // 预处理配置，避免在循环中重复执行低效操作
  const partsConfig = parts.map((p: SetPartConfig) => ({
    part: p.part,
    weight: p.weight,
    factoryCodes: p.factoryCodes && p.factoryCodes.length > 0 ? new Set(p.factoryCodes) : null
  }))
  const sfCodes = setFactoryCodes.length > 0 ? new Set(setFactoryCodes) : null
  const spCodes = setParts.length > 0 ? new Set(setParts) : null

  // 按日期分组
  const dateMap = new Map<string, { setPrices: number[]; partPrices: Record<string, number[]> }>()

  // 第一遍：处理件套成品价格（受 setParts/setFactoryCodes 筛选）
  for (const r of setRecords) {
    if (!dateMap.has(r.date)) {
      dateMap.set(r.date, { setPrices: [], partPrices: {} })
    }
    const dayData = dateMap.get(r.date)!

    // 检查是否是件套成品
    let isSet = false
    for (let i = 0; i < matchKeywords.length; i++) {
      if (r.part === matchKeywords[i]) {
        isSet = true
        break
      }
    }

    if (isSet) {
      const matchFactory = !sfCodes || sfCodes.has(r.factoryCode)
      const matchPart = !spCodes || spCodes.has(r.part)
      if (matchFactory && matchPart) {
        dayData.setPrices.push(r.price)
      }
    }
  }

  // 第二遍：处理散件合成价格（不受 setParts/setFactoryCodes 筛选）
  for (const r of synthRecords) {
    if (!dateMap.has(r.date)) {
      dateMap.set(r.date, { setPrices: [], partPrices: {} })
    }
    const dayData = dateMap.get(r.date)!

    // 检查是否是散件
    for (let i = 0; i < partsConfig.length; i++) {
      const pConfig = partsConfig[i]
      if (r.part === pConfig.part) {
        const matchFactory = !pConfig.factoryCodes || pConfig.factoryCodes.has(r.factoryCode)
        if (matchFactory) {
          if (!dayData.partPrices[pConfig.part]) {
            dayData.partPrices[pConfig.part] = []
          }
          dayData.partPrices[pConfig.part].push(r.price)
        }
      }
    }
  }

  const sortedDates = Array.from(dateMap.keys()).sort()
  const result: DailyContributionRow[] = []

  // 用于前向填充散件价格
  const lastKnownPartPrices: Record<string, number> = {}
  let lastKnownSetPrice: number | null = null

  for (const date of sortedDates) {
    const dayData = dateMap.get(date)!

    // 计算件套成品均价
    let setPrice: number | null = null
    let setPriceRaw: number | null = null
    let isSetFilled = false
    if (dayData.setPrices.length > 0) {
      const sum = dayData.setPrices.reduce((a: number, b: number) => a + b, 0)
      setPriceRaw = sum / dayData.setPrices.length / 1000 // 转换为元/公斤（原始精度）
      setPrice = Number(setPriceRaw.toFixed(2))
      lastKnownSetPrice = setPrice
    } else if (lastKnownSetPrice !== null) {
      setPrice = lastKnownSetPrice
      setPriceRaw = lastKnownSetPrice
      isSetFilled = true
    }

    // 计算散件合成价格
    let synthPrice: number | null = null
    let synthTotalRaw: number | null = null
    let allPartsAvailable = true
    let currentSynthSum = 0
    let isSynthFilled = false
    const partContribs: Record<string, number> = {}
    const filledParts: string[] = []

    for (const pConfig of partsConfig) {
      const prices = dayData.partPrices[pConfig.part]
      let partAvgPrice: number | null = null

      if (prices && prices.length > 0) {
        const sum = prices.reduce((a: number, b: number) => a + b, 0)
        partAvgPrice = sum / prices.length
        lastKnownPartPrices[pConfig.part] = partAvgPrice // 更新最新已知价格
      } else if (lastKnownPartPrices[pConfig.part] !== undefined) {
        partAvgPrice = lastKnownPartPrices[pConfig.part] // 使用前向填充
        isSynthFilled = true
        filledParts.push(pConfig.part)
      } else {
        allPartsAvailable = false // 缺失某个部位且没有历史数据
        break
      }

      if (partAvgPrice !== null) {
        const weighted = partAvgPrice * (pConfig.weight / 100)
        currentSynthSum += weighted
        // 逐部位加权贡献，元/公斤，原始精度（未 toFixed）
        partContribs[pConfig.part] = (partContribs[pConfig.part] ?? 0) + weighted / 1000
      }
    }

    if (allPartsAvailable && partsConfig.length > 0) {
      synthTotalRaw = currentSynthSum / 1000 // 元/公斤（原始精度）
      synthPrice = Number(synthTotalRaw.toFixed(2))
    }

    let spread: number | null = null
    if (setPrice !== null && synthPrice !== null) {
      spread = Number((synthPrice - setPrice).toFixed(2))
    }

    const k =
      setPriceRaw !== null && synthTotalRaw !== null && setPriceRaw > 0 && synthTotalRaw > 0
        ? setPriceRaw / synthTotalRaw
        : null

    // 只有当至少有一个价格存在时才加入图表
    if (setPrice !== null || synthPrice !== null) {
      result.push({
        date,
        setPrice,
        synthPrice,
        spread,
        isSetFilled,
        isSynthFilled,
        // 当日不可算（部位缺失）时不输出半成品贡献，避免下游误用
        partContribs: synthPrice !== null ? partContribs : null,
        setPriceRaw,
        synthTotalRaw,
        k,
        filledParts
      })
    }
  }

  return result
}

// ==================== 模块级单例状态 ====================

/**
 * 模块级共享状态（范式见 useBeefMarketAnalysis.ts 顶部的 _shared）。
 *
 * 目的：「件套套利图」与「件套价值构成图」各自调用 useBeefSetArbitrage() 时，
 * 拿到同一份筛选状态、同一份已加载数据、以及同一份计算结果（派生 computed 也在模块层），
 * 既保证两图联动一致，也避免二次全量聚合。
 */
const _shared = {
  /** 初始化守卫：localStorage 读取 + 状态 ref 创建只执行一次（持久化 watch 见 _persistScope） */
  _inited: false,
  loading: ref(false),
  error: ref<string | null>(null),
  // 使用 shallowRef 避免 Vue 对大量数据进行深度代理，极大提升性能

  // prettier-ignore
  allRecords: shallowRef<any[]>([]), // eslint-disable-line @typescript-eslint/no-explicit-any
  // 数据来源已固定为牧集数据、必孚数据
  dataSources: ref<string[]>([...BEEF_ALLOWED_DATA_SOURCES]),
  origins: ref<string[]>([]),
  setFactoryCodes: ref<string[]>([]),
  setParts: ref<string[]>([]),
  setConfigs: ref<SetConfig[]>([]),
  activeSetId: ref<string>('8'),
  // 所有可选值（由已加载数据推导，供筛选下拉与配置弹窗使用）
  allDataSources: ref<string[]>([]),
  allOrigins: ref<string[]>([]),
  allFactoryCodes: ref<string[]>([]),
  allParts: ref<string[]>([]),
  /** 在途请求：并发调用直接 piggyback，只发一次真实请求 */
  _fetchPromise: null as Promise<void> | null,
  /** 已加载数据的日期范围缓存（空串表示未限定）；语义对齐 store/modules/market-prices/main.ts */
  _cachedStart: '' as string,
  _cachedEnd: '' as string
}

/**
 * 模块级「持久化写回」effectScope（detached）。
 *
 * 生命周期关键点：initShared() 在首个调用组件的 setup 内执行。若持久化 watch 直接注册在
 * setup 上下文（或挂到该组件的非 detached scope），组件一卸载（切走 tab / 路由离开）watch
 * 即被销毁；而 _inited 守卫恒为 true，之后任何组件重挂都不会补注册 —— 结果路由往返一次后
 * 改产地/厂号/权重/件套规格不再写 localStorage，整页刷新回退到旧筛选值（QA 回归证据）。
 *
 * 因此这里必须用 effectScope(true) 显式 detached：scope 不挂到任何组件实例的父级 scope，
 * 只随模块存活，任何消费者卸载都不影响持久化链路。该 scope 永不手动 stop（模块单例生命周期）。
 */
let _persistScope: EffectScope | null = null

/**
 * 惰性初始化（全局只执行一次）：
 * 1. 从 localStorage 恢复筛选状态与件套配置（含品名归一化与旧版 factoryCodes 迁移）
 * 2. 注册持久化 watch —— 放在模块级 detached effectScope 中，全局只注册一次；
 *    若每个消费者实例各注册一遍，两个消费者会重复写同一批 key 并互相覆盖。
 */
function initShared(): void {
  if (_shared._inited) return
  _shared._inited = true

  const savedOrigins = localStorage.getItem('beefSetArbitrageOrigins')
  if (savedOrigins) _shared.origins.value = JSON.parse(savedOrigins)

  const savedSetFactoryCodes = localStorage.getItem('beefSetArbitrageSetFactoryCodes')
  if (savedSetFactoryCodes) _shared.setFactoryCodes.value = JSON.parse(savedSetFactoryCodes)

  const savedSetParts = localStorage.getItem('beefSetArbitrageSetParts')
  if (savedSetParts) _shared.setParts.value = JSON.parse(savedSetParts)

  // 件套配置的写入方是 BeefSetArbitrageChart.vue 的配置弹窗（保存时直接 setItem），
  // 这里只负责读取 + 归一化，不注册写回 watch，避免与组件重复写入同一 key。
  const savedConfigs = localStorage.getItem('beefSetArbitrageConfigs')
  const rawConfigs: SetConfig[] = savedConfigs
    ? JSON.parse(savedConfigs)
    : JSON.parse(JSON.stringify(DEFAULT_SET_CONFIGS))
  // 所有配置（默认或 localStorage）统一归一化 matchKeywords + parts.part
  // 同时迁移旧版硬编码 factoryCodes: ['SIF42'] → []（匹配所有厂号）
  _shared.setConfigs.value = rawConfigs.map((c: SetConfig) => ({
    ...c,
    matchKeywords: c.matchKeywords.map((k: string) => normalizePartName(k)),
    parts: c.parts.map((p) => ({
      ...p,
      part: normalizePartName(p.part),
      factoryCodes:
        p.factoryCodes.length === 1 && p.factoryCodes[0] === 'SIF42' ? [] : p.factoryCodes
    }))
  }))

  const savedActiveSetId = localStorage.getItem('beefSetArbitrageActiveSetId')
  if (savedActiveSetId) _shared.activeSetId.value = savedActiveSetId

  // 监听筛选条件变化并持久化 —— 只在 detached 模块 scope 注册一次，
  // 保证无论首个调用组件何时卸载，watch 都随模块存活且不会重复注册。
  if (!_persistScope) {
    _persistScope = effectScope(true)
    _persistScope.run(() => {
      watch(
        _shared.dataSources,
        (val) => localStorage.setItem('beefSetArbitrageDataSources', JSON.stringify(val)),
        { deep: true }
      )
      watch(
        _shared.origins,
        (val) => localStorage.setItem('beefSetArbitrageOrigins', JSON.stringify(val)),
        { deep: true }
      )
      watch(
        _shared.setFactoryCodes,
        (val) => localStorage.setItem('beefSetArbitrageSetFactoryCodes', JSON.stringify(val)),
        { deep: true }
      )
      watch(
        _shared.setParts,
        (val) => localStorage.setItem('beefSetArbitrageSetParts', JSON.stringify(val)),
        { deep: true }
      )
      watch(_shared.activeSetId, (val) => localStorage.setItem('beefSetArbitrageActiveSetId', val))
    })
  }
}

// ==================== 派生计算（模块级，所有实例共享同一份结果） ====================

/**
 * 按当前数据来源过滤后的记录
 * —— 产地 / 部位 / 厂号 三个下拉的级联源头
 */

// prettier-ignore
const recordsByDataSource = computed<any[]>(() => { // eslint-disable-line @typescript-eslint/no-explicit-any
  if (!_shared.dataSources.value.length) return _shared.allRecords.value
  return _shared.allRecords.value.filter((r) => _shared.dataSources.value.includes(r.dataSource))
})

/** 产地下拉：按数据来源过滤 */
const availableOrigins = computed(() => extractOptions(recordsByDataSource.value, 'origin'))

/**
 * 按数据来源 + 产地过滤后的记录
 * —— 厂号下拉的源头
 */

// prettier-ignore
const recordsByDataSourceAndOrigin = computed<any[]>(() => { // eslint-disable-line @typescript-eslint/no-explicit-any
  const ds = recordsByDataSource.value
  if (!_shared.origins.value.length) return ds
  return ds.filter((r) => _shared.origins.value.includes(r.origin))
})

/** 厂号下拉：按数据来源 + 产地过滤（厂号影响部位） */
const availableSetFactoryCodes = computed(() =>
  extractOptions(recordsByDataSourceAndOrigin.value, 'factoryCode')
)

/**
 * 按数据来源 + 产地 + 厂号过滤后的记录
 * —— 部位下拉的源头
 */

// prettier-ignore
const recordsByDataSourceOriginAndFactory = computed<any[]>(() => { // eslint-disable-line @typescript-eslint/no-explicit-any
  const dso = recordsByDataSourceAndOrigin.value
  if (!_shared.setFactoryCodes.value.length) return dso
  return dso.filter((r) => _shared.setFactoryCodes.value.includes(r.factoryCode))
})

/** 部位下拉：按数据来源 + 产地 + 厂号过滤 */
const availableSetParts = computed(() =>
  extractOptions(recordsByDataSourceOriginAndFactory.value, 'part')
)

/**
 * 共用筛选后剩余的记录（应用数据来源、产地、厂号、部位四级）
 * —— dailySeries / chartData 的源头
 */

// prettier-ignore
const sharedFilteredRecords = computed<any[]>(() => { // eslint-disable-line @typescript-eslint/no-explicit-any
  const base = recordsByDataSourceOriginAndFactory.value
  if (!_shared.setParts.value.length) return base
  return base.filter((r) => _shared.setParts.value.includes(r.part))
})

/**
 * 单日「件套套利 + 价值构成」序列
 * —— 数据层唯一真源：chartData 与 contributionData 均从它派生
 */
const dailySeries = computed<DailyContributionRow[]>(() => {
  const activeConfig = _shared.setConfigs.value.find((c) => c.id === _shared.activeSetId.value)
  if (!activeConfig) return []

  return buildDailySeries({
    // 件套成品：受 setParts + setFactoryCodes 筛选控制
    setRecords: sharedFilteredRecords.value,
    // 散件合成：仅受 dataSource + origin 筛选，不受 setParts/setFactoryCodes 影响
    // 散件的厂号由配置中每个部位自己的 factoryCodes 控制
    synthRecords: recordsByDataSourceAndOrigin.value,
    matchKeywords: activeConfig.matchKeywords,
    parts: activeConfig.parts,
    setFactoryCodes: _shared.setFactoryCodes.value,
    setParts: _shared.setParts.value
  })
})

/**
 * 图表/表格/CSV 消费的数据
 * ⚠️ 每行只允许这 6 个字段：BeefSetArbitrageChart.vue:497-505 对 chartData 做了
 *    { deep: true } watch，新增字段会放大开销并污染表格与 CSV 导出。
 *    需要构成明细请使用 contributionData。
 */
const chartData = computed<ArbitrageChartData[]>(() =>
  dailySeries.value.map((row: DailyContributionRow) => ({
    date: row.date,
    setPrice: row.setPrice,
    synthPrice: row.synthPrice,
    spread: row.spread,
    isSetFilled: row.isSetFilled,
    isSynthFilled: row.isSynthFilled
  }))
)

/** 件套价值构成明细（含逐部位加权贡献 / 原始精度 / 折价系数 k） */
const contributionData = computed<DailyContributionRow[]>(() => dailySeries.value)

const latestSpread = computed(() => {
  if (!chartData.value.length) return 0
  // 从后往前找，直到找到一个 spread 不为 null 的数据点
  for (let i = chartData.value.length - 1; i >= 0; i--) {
    const item = chartData.value[i]
    if (item.spread !== null) {
      return item.spread
    }
  }
  return 0
})

const avgSpread = computed(() => {
  const validData = chartData.value.filter((d) => d.spread !== null)
  if (!validData.length) return 0
  const sum = validData.reduce((acc, d) => acc + d.spread!, 0)
  return sum / validData.length
})

const avgSpreadRate = computed(() => {
  const validData = chartData.value.filter(
    (d) => d.setPrice !== null && d.synthPrice !== null && d.setPrice > 0
  )
  if (!validData.length) return 0
  const sum = validData.reduce((acc, d) => acc + (d.synthPrice! - d.setPrice!) / d.setPrice!, 0)
  return (sum / validData.length) * 100
})

const spreadQuantile = computed(() => {
  const validSpreads = chartData.value.map((d) => d.spread).filter((s) => s !== null) as number[]
  if (validSpreads.length === 0) return 0
  const latest = latestSpread.value
  const lowerCount = validSpreads.filter((s) => s < latest).length
  return (lowerCount / validSpreads.length) * 100
})

// ==================== 加载（防重复 + 日期范围缓存） ====================

/**
 * 判断目标日期范围是否已被缓存数据覆盖。
 * 语义与 store/modules/market-prices/main.ts 的 _isCacheHit 保持一致：
 * 在途请求视为命中（piggyback），缓存范围覆盖目标范围时视为命中。
 */
function _isCacheHit(startDate?: string, endDate?: string): boolean {
  if (_shared._fetchPromise) return true // 有进行中的请求 → piggyback
  if (!_shared.allRecords.value.length) return false // 无缓存
  if (!startDate && !_shared._cachedStart) return true // 都无日期 → 命中
  if (!startDate || !_shared._cachedStart || !_shared._cachedEnd) return false
  if (!endDate) return false
  return _shared._cachedStart <= startDate && _shared._cachedEnd >= endDate
}

/**
 * 拉取全量牛产品现货行情并做前端归一化。
 *
 * 优化（对齐 store/modules/market-prices/main.ts:36-43,54-59）：
 * - 在途请求 piggyback：两个消费者并发挂载只发一次真实请求
 * - 日期范围缓存：目标范围被已缓存范围完全覆盖时直接跳过（含昂贵的全量前端变换）
 *
 * 注：日期范围只决定「拉多少数据」，chartData 不做日期裁剪；store 层早已是
 * 「缓存范围覆盖即不重拉」语义，故本层缓存不会改变既有渲染结果。
 */
async function fetchAllRecords(startDate?: string, endDate?: string): Promise<void> {
  // 缓存命中（含在途 piggyback）→ 跳过
  if (_isCacheHit(startDate, endDate)) return _shared._fetchPromise ?? undefined

  _shared.loading.value = true
  _shared.error.value = null

  _shared._fetchPromise = (async () => {
    try {
      const store = useMarketPricesStore()
      await store.fetchAll(startDate, endDate)

      const rawData: MarketPriceRecord[] = store.allRecords
      const records = rawData
        .filter((r: MarketPriceRecord) => {
          const cat = String(r.product_category ?? '')
          const supply = String(r.supply_type ?? '')
          return cat === '牛产品' && supply === '现货'
        })
        .map((r: MarketPriceRecord) => ({
          dataSource: String(r.data_source ?? ''),
          origin: String(r.origin ?? ''),
          // 品名归一化：使用统一映射表（见 ./usePartNameMap.ts）
          part: normalizePartName(String(r.product_name ?? '')),
          factoryCode: String(r.factory_code ?? ''),
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price && r.price > 0)

      _shared.allRecords.value = records

      // 提取可选项 —— 仅基于已过滤的牛产品 records
      _shared.allDataSources.value = extractOptions(records, 'dataSource').filter((s) =>
        BEEF_ALLOWED_DATA_SOURCES.includes(s)
      )
      _shared.allOrigins.value = extractOptions(records, 'origin')
      _shared.allFactoryCodes.value = extractOptions(records, 'factoryCode')
      _shared.allParts.value = extractOptions(records, 'part')

      if (
        !_shared.origins.value.length ||
        !_shared.origins.value.every((o) => _shared.allOrigins.value.includes(o))
      ) {
        const defaultOrigin = _shared.allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) _shared.origins.value = [defaultOrigin]
      }

      if (!_shared.setParts.value.every((p) => _shared.allParts.value.includes(p))) {
        _shared.setParts.value = []
      }
      if (!_shared.setFactoryCodes.value.every((f) => _shared.allFactoryCodes.value.includes(f))) {
        _shared.setFactoryCodes.value = []
      }

      _shared._cachedStart = startDate || ''
      _shared._cachedEnd = endDate || ''
    } catch (e: unknown) {
      _shared.error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      _shared.loading.value = false
      _shared._fetchPromise = null
    }
  })()

  return _shared._fetchPromise
}

// ==================== Composable ====================

export function useBeefSetArbitrage() {
  // 首次调用时完成 localStorage 恢复 + 持久化 watch 注册（全局一次）
  initShared()

  const cpiStore = useMacroAnalysisStore()

  // 状态与派生计算均为模块级单例，此处只做别名透出：
  // 任意实例对 ref 的写入（含 BeefSetArbitrageChart.vue 的 setParts.value = x）对所有消费者生效
  const loading = _shared.loading
  const error = _shared.error
  const dataSources = _shared.dataSources
  const origins = _shared.origins
  const setFactoryCodes = _shared.setFactoryCodes
  const setParts = _shared.setParts
  const setConfigs = _shared.setConfigs
  const activeSetId = _shared.activeSetId
  const allDataSources = _shared.allDataSources
  const allFactoryCodes = _shared.allFactoryCodes
  const allParts = _shared.allParts

  // 加载由组件挂载驱动（不用一次性 flag 跳过，否则路由离开再回来会漏加载）；
  // 重复调用由 fetchAllRecords 的 piggyback + 范围缓存收敛成一次
  onMounted(() => {
    const start = cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    fetchAllRecords(start, end)
  })

  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end) fetchAllRecords(start, end)
    }
  )

  return {
    loading,
    error,
    allDataSources,
    availableOrigins,
    allFactoryCodes,
    allParts,
    dataSources,
    origins,
    setFactoryCodes,
    setParts,
    availableSetFactoryCodes,
    availableSetParts,
    recordsByDataSourceAndOrigin,
    sharedFilteredRecords,
    setConfigs,
    activeSetId,
    chartData,
    dailySeries,
    contributionData,
    latestSpread,
    avgSpread,
    avgSpreadRate,
    spreadQuantile,
    fetchAllRecords
  }
}
