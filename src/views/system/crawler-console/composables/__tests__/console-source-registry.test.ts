/**
 * console-source-registry / console-domain-catalog 单测
 *
 * 覆盖（方案 08 章 B1~B2 契约）：
 * 1. hydrateDomainDescriptor 6 项漏配降级（label/order/icon、discover、progressMode、
 *    statsAdapter/todayInKpi、actions/vAuth、settingsDomain/effect60s）；
 * 2. 稳定排序 (domain.order, descriptor.order, nativeKey.localeCompare('zh-CN'))；
 * 3. 未登记 key 归「其他数据源」聚合行（normalizeConsoleSource 契约）；
 * 4. D1 11 行口径：CG 多源聚合 1 行、小程序聚合 1 行；
 * 5. 缺失统计输出 null 不参与 KPI 求和；
 * 6. enabled=false 沿用后端（disabled 状态）。
 */

import { describe, it, expect, vi } from 'vitest'
import {
  CONSOLE_SETTINGS_REGISTRY,
  DEFAULT_DOMAIN_ICON,
  OTHER_DOMAIN_KEY,
  OTHER_DOMAIN_LABEL,
  hydrateDomainDescriptor,
  normalizeConsoleSource,
  type ConsoleDiscoveryContext,
  type ConsoleDomainDescriptor,
  type ConsoleRawSource,
  type ConsoleSourceRow
} from '../console-source-registry'
import {
  CONSOLE_DOMAINS,
  CRAWLER_SOURCE_REGISTRY,
  buildRegistryViewModel,
  sortConsoleSources
} from '../console-domain-catalog'

// catalog 顶层 import customsApi（beef-cattle），统一打桩避免触网
vi.mock('@/api/beef/beef-cattle', () => ({
  default: {
    getMonitorStatus: vi.fn().mockResolvedValue({ data: {} }),
    getMeatMonitorStatus: vi.fn().mockResolvedValue({ data: {} }),
    triggerMonitor: vi.fn(),
    triggerMeatMonitor: vi.fn(),
    cancelMonitor: vi.fn(),
    cancelMeatMonitor: vi.fn()
  }
}))

// ── 辅助：直接构造已归一化的 ConsoleSourceRow（绕过 controller 装配） ──────────
function makeRow(overrides: Partial<ConsoleSourceRow> & { nativeKey: string }): ConsoleSourceRow {
  return {
    name: overrides.name ?? overrides.nativeKey,
    domainKey: overrides.domainKey ?? OTHER_DOMAIN_KEY,
    group: overrides.group ?? '测试',
    tab: overrides.tab ?? '测试',
    order: overrides.order ?? 999,
    icon: overrides.icon ?? DEFAULT_DOMAIN_ICON,
    enabled: overrides.enabled ?? true,
    enabledKnown: overrides.enabledKnown ?? true,
    state: overrides.state ?? 'idle',
    errorReason: overrides.errorReason ?? null,
    progressMode: overrides.progressMode ?? 'status-only',
    statsAdapter:
      overrides.statsAdapter ?? (() => ({ today: null, total: null, lastUpdate: null })),
    todayInKpi: overrides.todayInKpi ?? false,
    actions: overrides.actions ?? [],
    vAuth: overrides.vAuth ?? {},
    settingsDomain: overrides.settingsDomain,
    effect60s: overrides.effect60s ?? false,
    payload: undefined,
    stats: overrides.stats ?? { today: null, total: null, lastUpdate: null },
    progress: overrides.progress ?? null,
    health: overrides.health ?? null,
    isNew: overrides.isNew ?? false,
    firstSeenAt: overrides.firstSeenAt ?? 0,
    ...overrides
  }
}

function emptyCtx(): ConsoleDiscoveryContext {
  return {
    aggregate: null,
    cgSources: null,
    shippingSources: null,
    health: null,
    miniPrograms: [],
    miniProgramStatus: {}
  }
}

describe('hydrateDomainDescriptor — 6 项漏配降级', () => {
  it('① 标识降级：tabLabel=domainKey / order=999 / 图标兜底 ri:database-2-line', () => {
    const domain = hydrateDomainDescriptor({ domainKey: 'mystery' })
    expect(domain.tabLabel).toBe('mystery')
    expect(domain.order).toBe(999)
    expect(domain.icon).toBe(DEFAULT_DOMAIN_ICON)
    expect(domain.icon).toBe('ri:database-2-line')
  })

  it('② discover 缺省为 async () => []；无源时归「其他数据源」聚合行', async () => {
    const domain = hydrateDomainDescriptor({ domainKey: 'mystery' })
    expect(domain.domainKey).toBe('mystery')
    await expect(domain.discover(emptyCtx())).resolves.toEqual([])

    const vm = buildRegistryViewModel([], { previousKeys: new Set() })
    const otherRow = vm.rows.find((row) => row.key === 'other_aggregate')
    expect(otherRow).toBeDefined()
    expect(otherRow?.domainKey).toBe(OTHER_DOMAIN_KEY)
    expect(otherRow?.isAggregate).toBe(true)
  })

  it('③④ progressMode 默认 status-only；progressOf 恒 null；statsAdapter 全 null；todayInKpi=false', () => {
    const domain = hydrateDomainDescriptor({ domainKey: 'mystery' })
    const raw: ConsoleRawSource = {
      nativeKey: 'x',
      name: 'X',
      stats: { today: 5, total: 100, lastUpdate: '2025-01-01' },
      progress: { mode: 'percent', percent: 50 }
    }
    expect(domain.progressMode).toBe('status-only')
    expect(domain.progressOf(raw)).toBeNull()
    expect(domain.statsAdapter(raw)).toEqual({ today: null, total: null, lastUpdate: null })
    expect(domain.todayInKpi).toBe(false)
  })

  it('⑤⑥ actions=[] / vAuth={}（只读）且 settingsDomain=undefined / effect60s=false', () => {
    const domain = hydrateDomainDescriptor({ domainKey: 'mystery' })
    expect(domain.actions).toEqual([])
    expect(domain.vAuth).toEqual({})
    expect(domain.settingsDomain).toBeUndefined()
    expect(domain.effect60s).toBe(false)
  })

  it('显式配置优先于降级默认值', async () => {
    const domain = hydrateDomainDescriptor({
      domainKey: 'known',
      tabLabel: '已知域',
      order: 10,
      icon: 'ri:star-line',
      todayInKpi: true,
      effect60s: true,
      settingsDomain: 'core-price',
      actions: ['start', 'stop']
    })
    expect(domain.tabLabel).toBe('已知域')
    expect(domain.order).toBe(10)
    expect(domain.icon).toBe('ri:star-line')
    expect(domain.todayInKpi).toBe(true)
    expect(domain.effect60s).toBe(true)
    expect(domain.settingsDomain).toBe('core-price')
    expect(domain.actions).toEqual(['start', 'stop'])
    void domain
  })

  it('CONSOLE_DOMAINS 全部经 hydrate（含 6 个设置域注册表）', () => {
    expect(CONSOLE_DOMAINS.length).toBeGreaterThanOrEqual(5)
    expect(CONSOLE_SETTINGS_REGISTRY.map((d) => d.domainKey)).toEqual([
      'article-schedule',
      'article-sources',
      'core-price',
      'mini-program',
      'filter-rules',
      'mooket-auth'
    ])
    // registry 宽度 / 生效策略与设置弹窗契约一致
    const filterRules = CONSOLE_SETTINGS_REGISTRY.find((d) => d.domainKey === 'filter-rules')
    expect(filterRules?.effect60s).toBe(true)
    const mooketAuth = CONSOLE_SETTINGS_REGISTRY.find((d) => d.domainKey === 'mooket-auth')
    expect(mooketAuth?.width).toBe(440)
  })
})

describe('normalizeConsoleSource — 未登记 key 归「其他数据源」', () => {
  const domain: ConsoleDomainDescriptor = hydrateDomainDescriptor({
    domainKey: 'article',
    tabLabel: '资讯采集'
  })

  it('未登记 key → OTHER_DOMAIN_KEY / OTHER_DOMAIN_LABEL / 兜底图标 / order 999', () => {
    const d = normalizeConsoleSource(
      { nativeKey: 'alien_source', name: '未登记源' },
      domain,
      CRAWLER_SOURCE_REGISTRY
    )
    expect(d.domainKey).toBe(OTHER_DOMAIN_KEY)
    expect(d.group).toBe(OTHER_DOMAIN_LABEL)
    expect(d.icon).toBe('ri:database-2-line')
    expect(d.order).toBe(999)
    expect(d.enabledKnown).toBe(false)
    expect(d.enabled).toBe(true)
  })

  it('已登记 key（roujiaosuo）沿用注册表元数据', () => {
    const d = normalizeConsoleSource(
      { nativeKey: 'roujiaosuo', name: '' },
      domain,
      CRAWLER_SOURCE_REGISTRY
    )
    expect(d.domainKey).toBe('market-price')
    expect(d.name).toBe('肉交所')
    expect(d.enabledKnown).toBe(false)
  })

  it('discover 显式声明 domainKey 的源归属其域（cg:xxx → cg-global），不入「其他数据源」', () => {
    const cgDomain = hydrateDomainDescriptor({
      domainKey: 'cg-global',
      tabLabel: 'Cattle Global',
      groupOf: () => 'core'
    })
    const d = normalizeConsoleSource(
      { nativeKey: 'cg:us_cattle', name: 'US Cattle', domainKey: 'cg-global' },
      cgDomain,
      CRAWLER_SOURCE_REGISTRY
    )
    expect(d.domainKey).toBe('cg-global')
    expect(d.group).toBe('core')
    expect(d.group).not.toBe(OTHER_DOMAIN_LABEL)
  })

  it('enabled=false 沿用后端：disabled 状态 + enabledKnown=true', () => {
    const d = normalizeConsoleSource(
      { nativeKey: 'roujiaosuo', name: '肉交所', enabled: false },
      domain,
      CRAWLER_SOURCE_REGISTRY
    )
    expect(d.enabled).toBe(false)
    expect(d.enabledKnown).toBe(true)
    expect(d.state).toBe('disabled')
  })

  it('raw.state 字符串归一化（error/starting/stopping/running）', () => {
    const cases: Array<[string, string]> = [
      ['error', 'error'],
      ['failed', 'error'],
      ['starting', 'starting'],
      ['stopping', 'stopping'],
      ['running', 'running']
    ]
    for (const [input, expected] of cases) {
      const d = normalizeConsoleSource(
        { nativeKey: 'a', name: 'a', state: input },
        domain,
        CRAWLER_SOURCE_REGISTRY
      )
      expect(d.state).toBe(expected)
    }
    // running=true 亦可推导
    const d = normalizeConsoleSource(
      { nativeKey: 'a', name: 'a', running: true },
      domain,
      CRAWLER_SOURCE_REGISTRY
    )
    expect(d.state).toBe('running')
  })
})

describe('sortConsoleSources — 稳定排序 (domain.order, descriptor.order, localeCompare zh-CN)', () => {
  it('按域 order 分桶，桶内按 descriptor.order，再按 nativeKey 中文排序', () => {
    const rows: ConsoleSourceRow[] = [
      makeRow({ nativeKey: 'cg:shipping', domainKey: 'cg-global', order: 100 }),
      makeRow({ nativeKey: 'mooket', domainKey: 'market-price', order: 40 }),
      makeRow({ nativeKey: 'article', domainKey: 'article', order: 10 }),
      makeRow({ nativeKey: 'customs_meat', domainKey: 'customs', order: 90 }),
      makeRow({ nativeKey: 'roujiaosuo', domainKey: 'market-price', order: 20 }),
      makeRow({ nativeKey: 'customs_cifer', domainKey: 'customs', order: 80 })
    ]
    const sorted = sortConsoleSources(rows)
    expect(sorted.map((r) => r.nativeKey)).toEqual([
      'article', // article 域 order 10
      'roujiaosuo', // market-price 域 order 20，descriptor order 20
      'mooket', // 同域，order 40
      'customs_cifer', // customs 域 order 30，descriptor order 80
      'customs_meat',
      'cg:shipping' // cg-global 域 order 50
    ])
  })

  it('同域同 order 时按 nativeKey localeCompare(zh-CN) 稳定排序', () => {
    const rows: ConsoleSourceRow[] = [
      makeRow({ nativeKey: 'b源', domainKey: 'article', order: 10 }),
      makeRow({ nativeKey: 'a源', domainKey: 'article', order: 10 })
    ]
    const sorted = sortConsoleSources(rows)
    const expected = [...rows.map((r) => r.nativeKey)].sort((a, b) => a.localeCompare(b, 'zh-CN'))
    expect(sorted.map((r) => r.nativeKey)).toEqual(expected)
  })
})

describe('buildRegistryViewModel — D1 11 行口径与 KPI', () => {
  it('11 行槽位：CG 多源聚合 1 行、小程序聚合 1 行', () => {
    const cgRows = Array.from({ length: 44 }, (_, i) =>
      makeRow({
        nativeKey: `cg:source_${i}`,
        name: `source_${i}`,
        domainKey: 'cg-global',
        order: 99,
        stats: { today: null, total: i, lastUpdate: null }
      })
    )
    const miniRows = ['cokuai', 'abagui'].map((id) =>
      makeRow({ nativeKey: `miniapp:${id}`, name: id, domainKey: 'mini-program', order: 10 })
    )
    const vm = buildRegistryViewModel(
      [
        makeRow({
          nativeKey: 'article',
          name: '资讯爬虫',
          domainKey: 'article',
          order: 10,
          todayInKpi: true,
          stats: { today: 3, total: 300, lastUpdate: '2025-01-02 08:00' }
        }),
        ...miniRows,
        makeRow({
          nativeKey: 'customs_cifer',
          name: '海关 CIFER',
          domainKey: 'customs',
          order: 80
        }),
        ...cgRows
      ],
      { previousKeys: new Set() }
    )

    expect(vm.rows).toHaveLength(11)
    const cgAgg = vm.rows.find((r) => r.key === 'cg_aggregate')
    expect(cgAgg?.isAggregate).toBe(true)
    expect(cgAgg?.aggregateCount).toBe(44)
    expect(cgAgg?.total).toBe((43 * 44) / 2) // 0+1+…+43
    const miniAgg = vm.rows.find((r) => r.key === 'miniapp_aggregate')
    expect(miniAgg?.aggregateCount).toBe(2)
  })

  it('缺失统计输出 null：不参与 KPI 求和，有值时正常累计', () => {
    const vm1 = buildRegistryViewModel(
      [
        makeRow({ nativeKey: 'article', domainKey: 'article', order: 10, todayInKpi: true }),
        makeRow({ nativeKey: 'mooket', domainKey: 'market-price', order: 40, todayInKpi: true })
      ],
      { previousKeys: new Set() }
    )
    expect(vm1.kpi.totalToday).toBeNull()
    expect(vm1.kpi.totalRecords).toBeNull()

    const vm2 = buildRegistryViewModel(
      [
        makeRow({
          nativeKey: 'article',
          domainKey: 'article',
          order: 10,
          todayInKpi: true,
          stats: { today: 5, total: 500, lastUpdate: '2025-01-01 10:00' }
        }),
        makeRow({
          nativeKey: 'mooket',
          domainKey: 'market-price',
          order: 40,
          todayInKpi: false,
          stats: { today: 999, total: null, lastUpdate: null }
        })
      ],
      { previousKeys: new Set() }
    )
    // today=999 的源 todayInKpi=false，不参与 KPI1
    expect(vm2.kpi.totalToday).toBe(5)
    expect(vm2.kpi.totalRecords).toBe(500)
    expect(vm2.kpi.latestUpdate).toBe('2025-01-01 10:00')
    expect(vm2.kpi.latestSource).toBe('article')
  })

  it('运行态 / 异常计入 activeCount / exceptionCount', () => {
    const vm = buildRegistryViewModel(
      [
        makeRow({ nativeKey: 'article', domainKey: 'article', order: 10, state: 'running' }),
        makeRow({ nativeKey: 'mooket', domainKey: 'market-price', order: 40, state: 'warn_auth' }),
        makeRow({ nativeKey: 'roujiaosuo', domainKey: 'market-price', order: 20, state: 'error' }),
        makeRow({ nativeKey: 'customs_cifer', domainKey: 'customs', order: 80, state: 'idle' })
      ],
      { previousKeys: new Set() }
    )
    expect(vm.kpi.activeCount).toBe(1)
    expect(vm.kpi.exceptionCount).toBe(2)
  })
})
