/**
 * console-domain-catalog — 爬虫控制台已知源元数据、域描述符与视图模型建造
 *
 * 单向依赖 console-source-registry.ts（类型 / 常量 / 纯函数），主文件不重导出本模块，
 * 保证零循环依赖。新增一类爬虫只需在 CONSOLE_DOMAINS 追加一条描述。
 */

import type { CGDDDSourceStatus, SourcesHealthData } from '@/api/system/cattle-global-ddd'
import customsApi from '@/api/beef/beef-cattle'
import {
  CONSOLE_SOURCE_GROUP_OVERRIDE,
  CONSOLE_SETTINGS_REGISTRY,
  DEFAULT_ACTIONS,
  DEFAULT_AUTH,
  DEFAULT_DOMAIN_ICON,
  OTHER_DOMAIN_KEY,
  OTHER_DOMAIN_LABEL,
  OTHER_TAB_LABEL,
  defaultStatsAdapter,
  hydrateDomainDescriptor,
  normalizeConsoleSource,
  toNullableNumber,
  toNullableString,
  type ConsoleDiscoveryContext,
  type ConsoleDomainDescriptor,
  type ConsoleRawSource,
  type ConsoleRegistryViewModel,
  type ConsoleSourceDescriptor,
  type ConsoleSourceRow,
  type ConsoleSourceState,
  type ConsoleTableRow
} from './console-source-registry'

export const CRAWLER_SOURCE_REGISTRY: Record<string, Partial<ConsoleSourceDescriptor>> = {
  article: {
    name: '资讯爬虫',
    domainKey: 'article',
    group: '资讯采集',
    tab: '资讯采集',
    order: 10,
    icon: 'ri:newspaper-line',
    progressMode: 'percent',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'article-schedule',
    effect60s: true
  },
  roujiaosuo: {
    name: '肉交所',
    domainKey: 'market-price',
    group: '市场价格',
    tab: '采集任务',
    order: 20,
    icon: 'ri:store-2-line',
    progressMode: 'status-only',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'core-price',
    effect60s: false
  },
  beeftochina: {
    name: '必孚',
    domainKey: 'market-price',
    group: '市场价格',
    tab: '采集任务',
    order: 30,
    icon: 'ri:globe-2-line',
    progressMode: 'status-only',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'core-price',
    effect60s: false
  },
  mooket: {
    name: '牧集',
    domainKey: 'market-price',
    group: '市场价格',
    tab: '采集任务',
    order: 40,
    icon: 'ri:key-2-line',
    progressMode: 'status-only',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'mooket-auth',
    effect60s: false
  },
  wechat_price: {
    name: '公众号价格',
    domainKey: 'market-price',
    group: '市场价格',
    tab: '采集任务',
    order: 50,
    icon: 'ri:chat-3-line',
    progressMode: 'status-only',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'core-price',
    effect60s: false
  },
  niuxiaohao: {
    name: '牛小号',
    domainKey: 'market-price',
    group: '市场价格',
    tab: '采集任务',
    order: 60,
    icon: 'ri:price-tag-3-line',
    progressMode: 'status-only',
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'core-price',
    effect60s: false
  },
  wechat_miniapp: {
    name: '小程序',
    domainKey: 'mini-program',
    group: '小程序',
    tab: '小程序',
    order: 70,
    icon: 'ri:smartphone-line',
    progressMode: 'status-only',
    todayInKpi: false,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'mini-program',
    effect60s: false
  },
  customs_cifer: {
    name: '海关 CIFER',
    domainKey: 'customs',
    group: '海关数据',
    tab: '海关数据',
    order: 80,
    icon: 'ri:file-search-line',
    progressMode: 'page',
    todayInKpi: false,
    actions: ['start', 'stop', 'retry', 'locate', 'config'],
    vAuth: DEFAULT_AUTH,
    settingsDomain: undefined,
    effect60s: false
  },
  customs_meat: {
    name: '输华肉类名单',
    domainKey: 'customs',
    group: '海关数据',
    tab: '海关数据',
    order: 90,
    icon: 'ri:shield-check-line',
    progressMode: 'page',
    todayInKpi: false,
    actions: ['start', 'stop', 'retry', 'locate', 'config'],
    vAuth: DEFAULT_AUTH,
    settingsDomain: undefined,
    effect60s: false
  },
  cg_ddd: {
    name: 'Cattle Global（聚合）',
    domainKey: 'cg-global',
    group: 'Cattle Global',
    tab: 'Cattle Global',
    order: 100,
    icon: 'ri:earth-line',
    progressMode: 'batch',
    todayInKpi: false,
    actions: ['start', 'retry', 'locate', 'config'],
    vAuth: DEFAULT_AUTH,
    settingsDomain: undefined,
    effect60s: false
  }
}

// ─── 域描述符列表（新增一类爬虫仅需追加 1 条） ───────────────────────────────

/** 注入静态注册表的归一化，保持主文件零反向依赖。 */
function normalizeWithRegistry(
  raw: ConsoleRawSource,
  domain: ConsoleDomainDescriptor
): ConsoleSourceDescriptor {
  return normalizeConsoleSource(raw, domain, CRAWLER_SOURCE_REGISTRY)
}

export const emptyDiscover = async (): Promise<ConsoleRawSource[]> => []

/** 海关域由唯一调度器 tick 发现，面板不再自启 2s 轮询 */
interface CustomsStatusShape {
  running?: boolean
  progress?: number
  current_page?: number
  total_pages?: number
  last_run?: string | null
}

function customsRawSource(
  nativeKey: 'customs_cifer' | 'customs_meat',
  name: string,
  order: number,
  data: CustomsStatusShape
): ConsoleRawSource {
  return {
    nativeKey,
    name,
    group: '海关数据',
    tab: '海关数据',
    domainKey: 'customs',
    order,
    enabled: true,
    state: data.running ? 'running' : 'idle',
    progress: {
      mode: 'page',
      percent: toNullableNumber(data.progress),
      current: toNullableNumber(data.current_page),
      total: toNullableNumber(data.total_pages)
    },
    stats: { lastUpdate: toNullableString(data.last_run) },
    payload: data
  }
}

async function discoverCustomsSources(): Promise<ConsoleRawSource[]> {
  try {
    const [ciferRes, meatRes] = await Promise.all([
      customsApi.getMonitorStatus(),
      customsApi.getMeatMonitorStatus()
    ])
    const cifer = (ciferRes.data?.cifer ?? ciferRes.data ?? {}) as CustomsStatusShape
    const meat = (meatRes.data ?? {}) as CustomsStatusShape
    return [
      customsRawSource('customs_cifer', '海关 CIFER', 80, cifer),
      customsRawSource('customs_meat', '输华肉类名单', 90, meat)
    ]
  } catch {
    return []
  }
}

function discoverAggregateSources(ctx: ConsoleDiscoveryContext): ConsoleRawSource[] {
  if (!ctx.aggregate) return []
  return ctx.aggregate.sources.map((item) => ({
    nativeKey: item.key,
    name: item.name,
    order: CRAWLER_SOURCE_REGISTRY[item.key]?.order ?? 999,
    enabled: true,
    state: item.running ? 'running' : 'idle',
    stats: {
      today: toNullableNumber(item.today),
      total: toNullableNumber(item.total),
      lastUpdate: toNullableString(item.last_update)
    }
  }))
}

function discoverCGSources(ctx: ConsoleDiscoveryContext): ConsoleRawSource[] {
  const combined: CGDDDSourceStatus[] = [
    ...(ctx.cgSources?.data ?? []),
    ...(ctx.shippingSources?.data ?? [])
  ]
  return combined.map((src) => {
    const health = ctx.health?.sources.find((item) => item.name === src.source) ?? null
    const group =
      CONSOLE_SOURCE_GROUP_OVERRIDE[src.source] ?? (src.source === 'shipping' ? 'shipping' : 'core')
    return {
      nativeKey: `cg:${src.source}`,
      name: src.source,
      group,
      tab: 'Cattle Global',
      domainKey: 'cg-global',
      order: group === 'core' ? 99 : 100,
      enabled: src.enabled,
      state: !src.enabled
        ? 'disabled'
        : health?.status === 'failed' || health?.status === 'degraded' || src.status === 'error'
          ? 'error'
          : 'idle',
      startError: src.error ?? health?.errors?.[0] ?? null,
      stats: {
        today: null,
        total: toNullableNumber(src.totalRows),
        lastUpdate: toNullableString(src.lastFetched ?? health?.last_collect_at)
      },
      health,
      payload: src
    }
  })
}

function discoverMiniProgramSources(ctx: ConsoleDiscoveryContext): ConsoleRawSource[] {
  return ctx.miniPrograms.map((mp) => {
    const statusKey = `wechat_miniapp:${mp.id}`
    const status = ctx.miniProgramStatus[statusKey]
    return {
      nativeKey: `miniapp:${mp.id}`,
      name: mp.name,
      group: '小程序',
      tab: '小程序',
      domainKey: 'mini-program',
      enabled: mp.enabled,
      state: mp.enabled === false ? 'disabled' : status?.running === true ? 'running' : 'idle',
      stats: { today: null, total: null, lastUpdate: toNullableString(status?.last_run) },
      payload: mp
    }
  })
}

export const CONSOLE_DOMAINS: ConsoleDomainDescriptor[] = [
  hydrateDomainDescriptor({
    domainKey: 'article',
    tabLabel: '资讯采集',
    icon: 'ri:newspaper-line',
    order: 10,
    normalize: normalizeWithRegistry,
    discover: async (ctx) => discoverAggregateSources(ctx).filter((s) => s.nativeKey === 'article'),
    groupOf: () => '资讯采集',
    tableRowPolicy: 'expand',
    progressMode: 'percent',
    progressOf: (raw) => raw.progress ?? null,
    statsAdapter: defaultStatsAdapter,
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'article-schedule',
    effect60s: true
  }),
  hydrateDomainDescriptor({
    domainKey: 'market-price',
    tabLabel: '采集任务',
    icon: 'ri:price-tag-3-line',
    order: 20,
    normalize: normalizeWithRegistry,
    discover: async (ctx) =>
      discoverAggregateSources(ctx).filter(
        (s) => s.nativeKey !== 'article' && s.nativeKey !== 'wechat_miniapp'
      ),
    groupOf: () => '市场价格',
    tableRowPolicy: 'expand',
    progressMode: 'status-only',
    progressOf: () => null,
    statsAdapter: defaultStatsAdapter,
    todayInKpi: true,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'core-price'
  }),
  hydrateDomainDescriptor({
    domainKey: 'customs',
    tabLabel: '海关数据',
    icon: 'ri:file-search-line',
    order: 30,
    normalize: normalizeWithRegistry,
    discover: discoverCustomsSources,
    groupOf: () => '海关数据',
    tableRowPolicy: 'expand',
    progressMode: 'page',
    progressOf: (raw) => raw.progress ?? null,
    statsAdapter: defaultStatsAdapter,
    todayInKpi: false,
    actions: ['start', 'stop', 'retry', 'locate', 'config'],
    vAuth: DEFAULT_AUTH
  }),
  hydrateDomainDescriptor({
    domainKey: 'mini-program',
    tabLabel: '小程序',
    icon: 'ri:smartphone-line',
    order: 40,
    normalize: normalizeWithRegistry,
    discover: async (ctx) => [
      ...discoverAggregateSources(ctx).filter((s) => s.nativeKey === 'wechat_miniapp'),
      ...discoverMiniProgramSources(ctx)
    ],
    groupOf: () => '小程序',
    tableRowPolicy: 'aggregate',
    progressMode: 'status-only',
    statsAdapter: defaultStatsAdapter,
    todayInKpi: false,
    actions: DEFAULT_ACTIONS,
    vAuth: DEFAULT_AUTH,
    settingsDomain: 'mini-program'
  }),
  hydrateDomainDescriptor({
    domainKey: 'cg-global',
    tabLabel: 'Cattle Global',
    icon: 'ri:earth-line',
    order: 50,
    normalize: normalizeWithRegistry,
    discover: async (ctx) => discoverCGSources(ctx),
    groupOf: (raw) => CONSOLE_SOURCE_GROUP_OVERRIDE[raw.name] ?? 'core',
    tableRowPolicy: 'aggregate',
    progressMode: 'batch',
    progressOf: () => null,
    statsAdapter: defaultStatsAdapter,
    todayInKpi: false,
    actions: ['start', 'retry', 'locate', 'config'],
    vAuth: DEFAULT_AUTH
  })
]

// ─── 排序与视图模型 ──────────────────────────────────────────────────────────

/** 稳定排序 (domain.order, descriptor.order, nativeKey.localeCompare('zh-CN')) */
export function sortConsoleSources(rows: ConsoleSourceRow[]): ConsoleSourceRow[] {
  const domainOrder = new Map(CONSOLE_DOMAINS.map((d) => [d.domainKey, d.order]))
  return [...rows].sort((a, b) => {
    const d = (domainOrder.get(a.domainKey) ?? 999) - (domainOrder.get(b.domainKey) ?? 999)
    if (d !== 0) return d
    if (a.order !== b.order) return a.order - b.order
    return a.nativeKey.localeCompare(b.nativeKey, 'zh-CN')
  })
}

function statePriority(state: ConsoleSourceState): number {
  switch (state) {
    case 'error':
      return 0
    case 'warn_auth':
      return 1
    case 'starting':
      return 2
    case 'running':
      return 3
    case 'stopping':
      return 4
    case 'idle':
      return 5
    case 'disabled':
      return 6
    default:
      return 7
  }
}

/** D1 11 行槽位表：CG 44+ 源聚合为 1 行，小程序聚合，未登记 key 归「其他数据源」。 */
const TABLE_SLOTS: Array<{
  key: string
  name: string
  icon: string
  domainKey: string
  tab: string
}> = [
  {
    key: 'article',
    name: '资讯爬虫',
    icon: 'ri:newspaper-line',
    domainKey: 'article',
    tab: '资讯采集'
  },
  {
    key: 'roujiaosuo',
    name: '肉交所',
    icon: 'ri:store-2-line',
    domainKey: 'market-price',
    tab: '采集任务'
  },
  {
    key: 'beeftochina',
    name: '必孚',
    icon: 'ri:globe-2-line',
    domainKey: 'market-price',
    tab: '采集任务'
  },
  {
    key: 'mooket',
    name: '牧集',
    icon: 'ri:key-2-line',
    domainKey: 'market-price',
    tab: '采集任务'
  },
  {
    key: 'wechat_price',
    name: '公众号价格',
    icon: 'ri:chat-3-line',
    domainKey: 'market-price',
    tab: '采集任务'
  },
  {
    key: 'niuxiaohao',
    name: '牛小号',
    icon: 'ri:price-tag-3-line',
    domainKey: 'market-price',
    tab: '采集任务'
  },
  {
    key: 'miniapp_aggregate',
    name: '小程序',
    icon: 'ri:smartphone-line',
    domainKey: 'mini-program',
    tab: '小程序'
  },
  {
    key: 'customs_cifer',
    name: '海关 CIFER',
    icon: 'ri:file-search-line',
    domainKey: 'customs',
    tab: '海关数据'
  },
  {
    key: 'customs_meat',
    name: '输华肉类名单',
    icon: 'ri:shield-check-line',
    domainKey: 'customs',
    tab: '海关数据'
  },
  {
    key: 'cg_aggregate',
    name: 'Cattle Global（聚合）',
    icon: 'ri:earth-line',
    domainKey: 'cg-global',
    tab: 'Cattle Global'
  },
  {
    key: 'other_aggregate',
    name: OTHER_DOMAIN_LABEL,
    icon: DEFAULT_DOMAIN_ICON,
    domainKey: OTHER_DOMAIN_KEY,
    tab: OTHER_TAB_LABEL
  }
]

function aggregateErrorReason(rows: ConsoleSourceRow[]): string | null {
  for (const row of rows) {
    if (row.errorReason) return row.errorReason
    if (row.health?.errors?.length) return row.health.errors[0] ?? null
  }
  return null
}

function latestOf(rows: ConsoleSourceRow[]): string | null {
  const values = rows
    .map((r) => r.stats.lastUpdate)
    .filter((v): v is string => Boolean(v))
    .sort((a, b) => b.localeCompare(a))
  return values[0] ?? null
}

/**
 * 单次遍历构造 ConsoleRegistryViewModel。
 * - 仅 todayInKpi === true 的源参与 KPI1 求和
 * - 缺失统计输出 null，绝不填 0
 * - health.failed / degraded 计入异常待处理
 */
export function buildRegistryViewModel(
  rawSources: ConsoleSourceRow[],
  options: {
    previousKeys?: Set<string>
    seenKeys?: Set<string>
    health?: SourcesHealthData | null
  } = {}
): ConsoleRegistryViewModel {
  const sources = sortConsoleSources(rawSources)
  const previousKeys = options.previousKeys ?? new Set<string>()
  const healthItems = options.health?.sources ?? []
  const healthByName = new Map(healthItems.map((h) => [h.name, h]))

  let totalToday = 0
  let hasToday = false
  let totalRecords = 0
  let hasTotal = false
  let activeCount = 0
  let sourceCount = 0
  let exceptionCount = 0
  let latestUpdate: string | null = null
  let latestSource: string | null = null
  const newKeys: string[] = []

  for (const row of sources) {
    if (row.stats.today !== null) {
      if (row.todayInKpi) {
        totalToday += row.stats.today
        hasToday = true
      }
    }
    if (row.stats.total !== null) {
      totalRecords += row.stats.total
      hasTotal = true
    }
    if (row.state === 'running' || row.state === 'starting' || row.state === 'stopping') {
      activeCount += 1
    }
    sourceCount += 1
    if (row.state === 'error' || row.state === 'warn_auth') exceptionCount += 1
    if (row.stats.lastUpdate && (!latestUpdate || row.stats.lastUpdate > latestUpdate)) {
      latestUpdate = row.stats.lastUpdate
      latestSource = row.name
    }
    if (!previousKeys.has(row.nativeKey) && row.isNew) newKeys.push(row.nativeKey)
  }

  const rowNames = new Set(sources.map((s) => s.name))
  for (const item of healthItems) {
    if (!rowNames.has(item.name) && (item.status === 'failed' || item.status === 'degraded')) {
      exceptionCount += 1
    }
  }

  const rows: ConsoleTableRow[] = TABLE_SLOTS.map((slot) => {
    if (slot.key === 'cg_aggregate') {
      const bucket = sources.filter((s) => s.domainKey === 'cg-global')
      const failedCount = bucket.filter(
        (s) => s.state === 'error' || (healthByName.get(s.name)?.status ?? '') === 'failed'
      ).length
      const state: ConsoleSourceState =
        failedCount > 0 ? 'error' : bucket.some((s) => s.state === 'running') ? 'running' : 'idle'
      return {
        key: slot.key,
        name: slot.name,
        icon: slot.icon,
        domainKey: slot.domainKey,
        tab: slot.tab,
        group: 'Cattle Global',
        state,
        healthStatus:
          failedCount > 0
            ? 'failed'
            : (options.health?.summary.failed ?? 0) > 0
              ? 'degraded'
              : 'healthy',
        today: null,
        total: bucket.reduce((sum, s) => sum + (s.stats.total ?? 0), 0) || null,
        lastUpdate: latestOf(bucket),
        progress: null,
        actions: CRAWLER_SOURCE_REGISTRY.cg_ddd?.actions ?? [],
        vAuth: CRAWLER_SOURCE_REGISTRY.cg_ddd?.vAuth ?? {},
        settingsDomain: undefined,
        effect60s: false,
        enabled: true,
        enabledKnown: true,
        errorReason: aggregateErrorReason(bucket),
        isNew: bucket.some((s) => s.isNew),
        isAggregate: true,
        aggregateCount: bucket.length
      }
    }
    if (slot.key === 'miniapp_aggregate') {
      const bucket = sources.filter(
        (s) => s.domainKey === 'mini-program' && s.nativeKey !== 'wechat_miniapp'
      )
      const enabledCount = bucket.filter((s) => s.enabled).length
      return {
        key: slot.key,
        name: slot.name,
        icon: slot.icon,
        domainKey: slot.domainKey,
        tab: slot.tab,
        group: '小程序',
        state: bucket.some((s) => s.state === 'running')
          ? 'running'
          : bucket.length > 0 && enabledCount === 0
            ? 'disabled'
            : 'idle',
        healthStatus: null,
        today: null,
        total: null,
        lastUpdate: latestOf(bucket),
        progress: null,
        actions: DEFAULT_ACTIONS,
        vAuth: DEFAULT_AUTH,
        settingsDomain: 'mini-program',
        effect60s: false,
        enabled: true,
        enabledKnown: true,
        errorReason: aggregateErrorReason(bucket),
        isNew: bucket.some((s) => s.isNew),
        isAggregate: true,
        aggregateCount: bucket.length
      }
    }
    if (slot.key === 'other_aggregate') {
      const bucket = sources.filter((s) => s.domainKey === OTHER_DOMAIN_KEY)
      return {
        key: slot.key,
        name: OTHER_DOMAIN_LABEL,
        icon: DEFAULT_DOMAIN_ICON,
        domainKey: OTHER_DOMAIN_KEY,
        tab: OTHER_TAB_LABEL,
        group: OTHER_DOMAIN_LABEL,
        state: bucket.some((s) => s.state === 'error')
          ? 'error'
          : bucket.some((s) => s.state === 'running')
            ? 'running'
            : 'idle',
        healthStatus: null,
        today: null,
        total: null,
        lastUpdate: latestOf(bucket),
        progress: null,
        actions: [],
        vAuth: {},
        settingsDomain: undefined,
        effect60s: false,
        enabled: true,
        enabledKnown: true,
        errorReason: aggregateErrorReason(bucket),
        isNew: bucket.some((s) => s.isNew),
        isAggregate: true,
        aggregateCount: bucket.length
      }
    }
    const match = sources.find((s) => s.nativeKey === slot.key)
    if (!match) {
      return {
        key: slot.key,
        name: slot.name,
        icon: slot.icon,
        domainKey: slot.domainKey,
        tab: slot.tab,
        group: slot.name,
        state: 'idle',
        healthStatus: null,
        today: null,
        total: null,
        lastUpdate: null,
        progress: null,
        actions: [],
        vAuth: {},
        settingsDomain: undefined,
        effect60s: false,
        enabled: true,
        enabledKnown: false,
        errorReason: null,
        isNew: false,
        isAggregate: false,
        aggregateCount: 0,
        nativeKey: slot.key
      }
    }
    const health = healthByName.get(match.name) ?? match.health
    return {
      key: slot.key,
      name: match.name,
      icon: match.icon,
      domainKey: match.domainKey,
      tab: match.tab,
      group: match.group,
      state:
        statePriority(health?.status === 'failed' ? 'error' : match.state) === 0
          ? 'error'
          : match.state,
      healthStatus: health?.status ?? null,
      today: match.stats.today,
      total: match.stats.total,
      lastUpdate: match.stats.lastUpdate,
      progress: match.progressMode === 'status-only' ? null : match.progress,
      actions: match.actions,
      vAuth: match.vAuth,
      settingsDomain: match.settingsDomain,
      effect60s: match.effect60s,
      enabled: match.enabled,
      enabledKnown: match.enabledKnown,
      errorReason: match.errorReason ?? health?.errors?.[0] ?? null,
      isNew: match.isNew,
      isAggregate: false,
      aggregateCount: 1,
      nativeKey: match.nativeKey
    }
  })

  return {
    sources,
    rows,
    domains: CONSOLE_DOMAINS,
    settingsDomains: CONSOLE_SETTINGS_REGISTRY,
    kpi: {
      totalToday: hasToday ? totalToday : null,
      activeCount: sourceCount > 0 ? activeCount : null,
      sourceCount: sourceCount > 0 ? sourceCount : null,
      exceptionCount: sources.length > 0 || healthItems.length > 0 ? exceptionCount : null,
      latestUpdate,
      totalRecords: hasTotal ? totalRecords : null,
      latestSource
    },
    newKeys
  }
}
