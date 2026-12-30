/**
 * console-source-registry — 爬虫控制台注册表与视图模型
 *
 * 扩展性单一真相来源：
 * - ConsoleDomainDescriptor 描述一类爬虫的 6 项元数据（导航/发现归类/进度/统计/动作权限/设置域）
 * - hydrateDomainDescriptor 保证任一项漏配都有可预期降级，绝不白屏或抛错
 * - 已知源元数据、域描述符列表与 buildRegistryViewModel 见 console-domain-catalog.ts
 *
 * 本模块只承载类型、常量与纯函数，由 catalog 单向 import，禁止反向依赖以杜绝循环。
 */

import type { AggregateCrawlerStats } from '@/api/system/crawler-manage'
import type {
  CGDDDAllStatus,
  SourceHealthItem,
  SourcesHealthData
} from '@/api/system/cattle-global-ddd'
import type { MiniProgramCrawlerStatus, MiniProgramInfo } from '@/api/system/crawler-miniapp'

// ─── 基础类型 ────────────────────────────────────────────────────────────────

export type ConsoleActionKey = 'start' | 'stop' | 'auth' | 'retry' | 'locate' | 'log' | 'config'

export type ConsoleProgressMode = 'percent' | 'page' | 'batch' | 'status-only'

export type ConsoleSourceState =
  | 'idle'
  | 'starting'
  | 'running'
  | 'stopping'
  | 'error'
  | 'warn_auth'
  | 'disabled'

export interface ConsoleProgressInfo {
  mode: ConsoleProgressMode
  percent: number | null
  current?: number | null
  total?: number | null
  label?: string
}

export interface ConsoleSourceStats {
  today: number | null
  total: number | null
  lastUpdate: string | null
}

export interface ConsoleRawSource {
  nativeKey: string
  name: string
  domainKey?: string
  group?: string
  tab?: string
  order?: number
  icon?: string
  enabled?: boolean
  state?: string
  running?: boolean
  startError?: string | null
  message?: string | null
  stats?: Partial<ConsoleSourceStats>
  progress?: ConsoleProgressInfo | null
  health?: SourceHealthItem | null
  actions?: ConsoleActionKey[]
  vAuth?: Partial<Record<ConsoleActionKey, string>>
  settingsDomain?: string
  effect60s?: boolean
  payload?: unknown
}

export interface ConsoleDiscoveryContext {
  aggregate: AggregateCrawlerStats | null
  cgSources: CGDDDAllStatus | null
  shippingSources: CGDDDAllStatus | null
  health: SourcesHealthData | null
  miniPrograms: MiniProgramInfo[]
  miniProgramStatus: Record<string, MiniProgramCrawlerStatus>
}

export interface ConsoleDomainDescriptor {
  /** ① 标识与导航 */
  domainKey: string
  tabLabel: string
  icon: string
  order: number
  /** ② 源发现与归类 */
  discover: (ctx: ConsoleDiscoveryContext) => Promise<ConsoleRawSource[]>
  normalize: (raw: ConsoleRawSource, domain: ConsoleDomainDescriptor) => ConsoleSourceDescriptor
  groupOf: (raw: ConsoleRawSource) => string
  tableRowPolicy: 'expand' | 'aggregate'
  /** ③ 进度模式 */
  progressMode: ConsoleProgressMode
  progressOf: (raw: ConsoleRawSource) => ConsoleProgressInfo | null
  /** ④ 统计适配与口径 */
  statsAdapter: (raw: ConsoleRawSource) => ConsoleSourceStats
  todayInKpi: boolean
  /** ⑤ 动作与权限 */
  actions: ConsoleActionKey[]
  vAuth: Partial<Record<ConsoleActionKey, string>>
  /** ⑥ 设置域与生效策略 */
  settingsDomain?: string
  effect60s: boolean
}

export interface ConsoleSourceDescriptor {
  nativeKey: string
  name: string
  domainKey: string
  group: string
  tab: string
  order: number
  icon: string
  enabled: boolean
  enabledKnown: boolean
  state: ConsoleSourceState
  errorReason: string | null
  progressMode: ConsoleProgressMode
  statsAdapter: (raw: ConsoleRawSource) => ConsoleSourceStats
  todayInKpi: boolean
  actions: ConsoleActionKey[]
  vAuth: Partial<Record<ConsoleActionKey, string>>
  settingsDomain?: string
  effect60s: boolean
  payload?: unknown
}

export interface ConsoleSourceRow extends ConsoleSourceDescriptor {
  stats: ConsoleSourceStats
  progress: ConsoleProgressInfo | null
  health: SourceHealthItem | null
  isNew: boolean
  firstSeenAt: number
}

export interface ConsoleTableRow {
  key: string
  name: string
  icon: string
  domainKey: string
  tab: string
  group: string
  state: ConsoleSourceState
  healthStatus: string | null
  today: number | null
  total: number | null
  lastUpdate: string | null
  progress: ConsoleProgressInfo | null
  actions: ConsoleActionKey[]
  vAuth: Partial<Record<ConsoleActionKey, string>>
  settingsDomain?: string
  effect60s: boolean
  enabled: boolean
  enabledKnown: boolean
  errorReason: string | null
  isNew: boolean
  isAggregate: boolean
  aggregateCount: number
  nativeKey?: string
}

export interface ConsoleKpiSummary {
  totalToday: number | null
  activeCount: number | null
  sourceCount: number | null
  exceptionCount: number | null
  latestUpdate: string | null
  totalRecords: number | null
  latestSource: string | null
}

export interface ConsoleSettingsDescriptor {
  domainKey: string
  title: string
  icon: string
  width: number
  effect60s: boolean
}

export interface ConsoleRegistryViewModel {
  sources: ConsoleSourceRow[]
  rows: ConsoleTableRow[]
  domains: ConsoleDomainDescriptor[]
  settingsDomains: ConsoleSettingsDescriptor[]
  kpi: ConsoleKpiSummary
  newKeys: string[]
}

// ─── 常量与降级默认值 ────────────────────────────────────────────────────────

export const DEFAULT_DOMAIN_ICON = 'ri:database-2-line'
export const OTHER_DOMAIN_KEY = 'other'
export const OTHER_DOMAIN_LABEL = '其他数据源'
export const OTHER_TAB_LABEL = '更多分组'
export const CONSOLE_SOURCE_GROUP_OVERRIDE: Record<string, string> = {
  climate: 'climate',
  grain_futures: 'climate',
  grace: 'climate',
  us_drought: 'climate',
  pasture_weather: 'climate',
  pasture_pdsi: 'climate',
  pasture_spei: 'climate',
  pasture_soil_moisture: 'climate',
  pasture_weather_125: 'climate',
  comtrade: 'trade',
  fao: 'trade',
  wasde: 'trade',
  fas_gats: 'trade',
  fas_psd: 'trade',
  wb_pink_sheet: 'trade',
  imf_weo: 'trade',
  ers_feed_grains: 'trade',
  ers_livestock_outlook: 'trade',
  shipping: 'shipping'
}

export const CONSOLE_SETTINGS_REGISTRY: ConsoleSettingsDescriptor[] = [
  {
    domainKey: 'article-schedule',
    title: '资讯调度与翻译',
    icon: 'ri:calendar-schedule-line',
    width: 720,
    effect60s: false
  },
  {
    domainKey: 'article-sources',
    title: '资讯数据源明细',
    icon: 'ri:database-2-line',
    width: 720,
    effect60s: false
  },
  {
    domainKey: 'core-price',
    title: '核心价格源',
    icon: 'ri:price-tag-3-line',
    width: 880,
    effect60s: false
  },
  {
    domainKey: 'mini-program',
    title: '小程序配置',
    icon: 'ri:smartphone-line',
    width: 720,
    effect60s: false
  },
  {
    domainKey: 'filter-rules',
    title: '过滤规则',
    icon: 'ri:filter-line',
    width: 880,
    effect60s: true
  },
  {
    domainKey: 'mooket-auth',
    title: '牧集授权',
    icon: 'ri:key-2-line',
    width: 440,
    effect60s: false
  }
]

export const DEFAULT_ACTIONS: ConsoleActionKey[] = [
  'start',
  'stop',
  'auth',
  'retry',
  'locate',
  'log',
  'config'
]

export const DEFAULT_AUTH: Partial<Record<ConsoleActionKey, string>> = {
  start: 'system:crawler-console:start',
  stop: 'system:crawler-console:stop',
  auth: 'system:crawler-console:auth',
  retry: 'system:crawler-console:start',
  locate: 'system:crawler-console:operation',
  log: 'system:crawler-console:operation',
  config: 'system:crawler-console:config'
}

// ─── 工具函数 ────────────────────────────────────────────────────────────────

/** 缺失值输出 null 而非 0，避免污染统计口径。 */
export function toNullableNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  return Number.isFinite(num) ? num : null
}

/** 缺失时间输出 null。 */
export function toNullableString(value: unknown): string | null {
  if (value === null || value === undefined) return null
  const text = String(value).trim()
  return text.length > 0 ? text : null
}

export function normalizeState(raw: ConsoleRawSource): ConsoleSourceState {
  if (raw.enabled === false) return 'disabled'
  const state = (raw.state ?? '').toLowerCase()
  if (state === 'warn_auth' || state === 'warn_auth' || state === '待授权') return 'warn_auth'
  if (state === 'error' || state === 'failed' || state === '异常') return 'error'
  if (state === 'starting' || state === '进行中') return 'starting'
  if (state === 'stopping') return 'stopping'
  if (state === 'running' || raw.running === true) return 'running'
  return 'idle'
}

export function defaultStatsAdapter(raw: ConsoleRawSource): ConsoleSourceStats {
  return {
    today: toNullableNumber(raw.stats?.today),
    total: toNullableNumber(raw.stats?.total),
    lastUpdate: toNullableString(raw.stats?.lastUpdate)
  }
}

/** 默认归一化：优先取静态注册表展示元数据，未知 key 归「其他数据源」。 */
export function normalizeConsoleSource(
  raw: ConsoleRawSource,
  domain: ConsoleDomainDescriptor,
  sourceRegistry: Readonly<Record<string, Partial<ConsoleSourceDescriptor>>> = {}
): ConsoleSourceDescriptor {
  const meta = sourceRegistry[raw.nativeKey]
  /** 已登记静态元数据、或 discover 已显式声明 domainKey 的源，均归属其域聚合桶 */
  const knownDomain = Boolean(meta) || raw.domainKey !== undefined
  const resolvedDomainKey = knownDomain
    ? (raw.domainKey ?? meta?.domainKey ?? domain.domainKey)
    : OTHER_DOMAIN_KEY
  const resolvedGroup =
    raw.group ?? CONSOLE_SOURCE_GROUP_OVERRIDE[raw.nativeKey] ?? domain.groupOf(raw)
  const enabledKnown = raw.enabled !== undefined
  return {
    nativeKey: raw.nativeKey,
    name: raw.name || meta?.name || raw.nativeKey,
    domainKey: resolvedDomainKey,
    group: knownDomain ? resolvedGroup : OTHER_DOMAIN_LABEL,
    tab: raw.tab ?? meta?.tab ?? domain.tabLabel,
    order: raw.order ?? meta?.order ?? 999,
    icon: raw.icon ?? meta?.icon ?? DEFAULT_DOMAIN_ICON,
    enabled: enabledKnown ? Boolean(raw.enabled) : true,
    enabledKnown,
    state: normalizeState(raw),
    errorReason: toNullableString(raw.startError ?? raw.message),
    progressMode: (knownDomain ? meta?.progressMode : undefined) ?? domain.progressMode,
    statsAdapter: (knownDomain ? meta?.statsAdapter : undefined) ?? domain.statsAdapter,
    todayInKpi: (knownDomain ? meta?.todayInKpi : undefined) ?? domain.todayInKpi,
    actions: (knownDomain ? meta?.actions : undefined) ?? domain.actions,
    vAuth: { ...DEFAULT_AUTH, ...domain.vAuth, ...(knownDomain ? meta?.vAuth : {}), ...raw.vAuth },
    settingsDomain: raw.settingsDomain ?? meta?.settingsDomain ?? domain.settingsDomain,
    effect60s: raw.effect60s ?? meta?.effect60s ?? domain.effect60s,
    payload: raw.payload
  }
}

/**
 * 6 项元数据漏配降级（编译期 satisfies + 注册期 hydrate 双落地）：
 * ① icon → ri:database-2-line，order → 999，tabLabel → domainKey
 * ② discover → async()=>[]，归「其他数据源」聚合行
 * ③ progressMode → status-only（即便后端返回百分比也不画空条）
 * ④ statsAdapter → 全 null，todayInKpi → false
 * ⑤ actions → []，vAuth → {}（只读 + tooltip）
 * ⑥ settingsDomain → undefined，effect60s → false
 */
export function hydrateDomainDescriptor(
  input: Partial<ConsoleDomainDescriptor> & Pick<ConsoleDomainDescriptor, 'domainKey'>
): ConsoleDomainDescriptor {
  const domainKey = input.domainKey
  return {
    domainKey,
    tabLabel: input.tabLabel ?? domainKey,
    icon: input.icon ?? DEFAULT_DOMAIN_ICON,
    order: typeof input.order === 'number' && Number.isFinite(input.order) ? input.order : 999,
    discover: input.discover ?? (async () => []),
    normalize: input.normalize ?? normalizeConsoleSource,
    groupOf: input.groupOf ?? (() => OTHER_DOMAIN_LABEL),
    tableRowPolicy: input.tableRowPolicy ?? 'aggregate',
    progressMode: input.progressMode ?? 'status-only',
    progressOf: input.progressOf ?? (() => null),
    statsAdapter: input.statsAdapter ?? (() => ({ today: null, total: null, lastUpdate: null })),
    todayInKpi: input.todayInKpi === true,
    actions: input.actions ?? [],
    vAuth: input.vAuth ?? {},
    settingsDomain: input.settingsDomain,
    effect60s: input.effect60s === true
  }
}

// ─── 已知核心源展示元数据 ────────────────────────────────────────────────────
