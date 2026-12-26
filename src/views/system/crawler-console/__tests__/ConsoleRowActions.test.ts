/**
 * ConsoleRowActions — 行内 7 动作的 12 条边界（表驱动）
 *
 * 覆盖 UX-SPEC §3.3 B1~B12：
 * - B1  整源禁用（!enabledKnown || !enabled）
 * - B2  warn_auth 禁 start / retry
 * - B3  !row.vAuth[action] 禁该动作
 * - B4  stop && !supportsIndividualStop 禁
 * - B5  config && !row.settingsDomain 禁
 * - B6  idle | disabled 追加 start
 * - B7  running | starting 追加 stop
 * - B8  warn_auth 追加 auth
 * - B9  error 追加 retry
 * - B10 动作必须落在 row.actions 白名单内
 * - B11 牧集源追加 auth 入口
 * - B12 config 目标域由呈现层覆盖表决定
 *
 * 外加 SPEC 3.14 覆盖表断言：
 * - 第 1 条 牧集行 config → ('core-price', '牧集')
 * - 第 2 条 牧集行 auth → 'mooket-auth'，不得被覆盖表污染
 */

import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import ConsoleRowActions from '../ConsoleRowActions.vue'
import {
  actionTooltip,
  isActionDisabled,
  resolveActionTarget,
  visibleActions
} from '../console-row-actions'
import { PRICE_SUB_OF, PRICE_SUB_SOURCES, resolveConfigTarget } from '../console-price-sub'
import type { ConsoleActionKey, ConsoleTableRow } from '../composables/console-source-registry'

const ALL_ACTIONS: ConsoleActionKey[] = [
  'start',
  'stop',
  'auth',
  'retry',
  'locate',
  'log',
  'config'
]

const ALL_VAUTH: Record<ConsoleActionKey, string> = {
  start: 'system:crawler-console:start',
  stop: 'system:crawler-console:stop',
  auth: 'system:crawler-console:auth',
  retry: 'system:crawler-console:start',
  locate: 'system:crawler-console:operation',
  log: 'system:crawler-console:operation',
  config: 'system:crawler-console:config'
}

function makeRow(overrides: Partial<ConsoleTableRow> = {}): ConsoleTableRow {
  return {
    key: 'mooket',
    name: '牧集',
    icon: 'ri:key-2-line',
    domainKey: 'market-price',
    tab: '采集任务',
    group: '市场价格',
    state: 'idle',
    healthStatus: null,
    today: 0,
    total: 0,
    lastUpdate: null,
    progress: null,
    actions: [...ALL_ACTIONS],
    vAuth: { ...ALL_VAUTH },
    settingsDomain: 'core-price',
    effect60s: false,
    enabled: true,
    enabledKnown: true,
    errorReason: null,
    isNew: false,
    isAggregate: false,
    aggregateCount: 1,
    nativeKey: 'mooket',
    ...overrides
  }
}

interface BoundaryCase {
  id: string
  desc: string
  row: ConsoleTableRow
  action: ConsoleActionKey
  disabled: boolean
  tooltip: string
}

const BOUNDARY_CASES: BoundaryCase[] = [
  {
    id: 'B1-1',
    desc: 'enabledKnown=false → 全动作禁用 + 禁用原因',
    row: makeRow({ enabledKnown: false }),
    action: 'locate',
    disabled: true,
    tooltip: '该数据源已禁用，请在设置中启用'
  },
  {
    id: 'B1-2',
    desc: 'enabled=false → 全动作禁用 + 禁用原因',
    row: makeRow({ enabled: false }),
    action: 'log',
    disabled: true,
    tooltip: '该数据源已禁用，请在设置中启用'
  },
  {
    id: 'B2-1',
    desc: 'warn_auth 禁 start',
    row: makeRow({ state: 'warn_auth' }),
    action: 'start',
    disabled: true,
    tooltip: '需先完成授权'
  },
  {
    id: 'B2-2',
    desc: 'warn_auth 禁 retry',
    row: makeRow({ state: 'warn_auth' }),
    action: 'retry',
    disabled: true,
    tooltip: '需先完成授权'
  },
  {
    id: 'B3',
    desc: '源未声明该动作权限 → 禁用 + 暂无操作权限',
    row: makeRow({ vAuth: {} }),
    action: 'start',
    disabled: true,
    tooltip: '暂无操作权限'
  },
  {
    id: 'B4',
    desc: '不支持单独停止的源 → 禁 stop',
    row: makeRow({
      key: 'shipping',
      nativeKey: 'shipping',
      name: '海运',
      domainKey: 'cg-global',
      group: 'shipping',
      state: 'running'
    }),
    action: 'stop',
    disabled: true,
    tooltip: '该数据源不支持单独停止'
  },
  {
    id: 'B5',
    desc: '无 settingsDomain → 禁 config',
    row: makeRow({ settingsDomain: undefined }),
    action: 'config',
    disabled: true,
    tooltip: '该数据源暂不支持可视化配置'
  }
]

describe('console-row-actions · 12 条边界（表驱动）', () => {
  it.each(BOUNDARY_CASES)('$id $desc', ({ row, action, disabled, tooltip }) => {
    expect(isActionDisabled(row, action)).toBe(disabled)
    expect(actionTooltip(row, action)).toBe(tooltip)
  })

  it('B1 整源禁用优先于单动作判定（先 B1 再 B2/B3/B4/B5）', () => {
    const row = makeRow({ enabled: false, state: 'warn_auth', vAuth: {} })
    expect(actionTooltip(row, 'start')).toBe('该数据源已禁用，请在设置中启用')
    expect(isActionDisabled(row, 'start')).toBe(true)
  })

  it('B6 idle | disabled 追加 start', () => {
    expect(visibleActions(makeRow({ state: 'idle' }))).toContain('start')
    expect(visibleActions(makeRow({ state: 'disabled' }))).toContain('start')
  })

  it('B7 running | starting 追加 stop', () => {
    expect(visibleActions(makeRow({ state: 'running' }))).toContain('stop')
    expect(visibleActions(makeRow({ state: 'starting' }))).toContain('stop')
  })

  it('B8 warn_auth 追加 auth', () => {
    expect(visibleActions(makeRow({ state: 'warn_auth' }))).toContain('auth')
  })

  it('B9 error 追加 retry', () => {
    expect(visibleActions(makeRow({ state: 'error' }))).toContain('retry')
  })

  it('B10 动作必须落在 row.actions 白名单内（交集过滤）', () => {
    const row = makeRow({ actions: ['locate', 'log'] })
    const visible = visibleActions(row)
    expect(visible).toEqual(['locate', 'log'])
    expect(visible).not.toContain('config')
  })

  it('B11 牧集源追加 auth 入口（授权与配置分离）', () => {
    const visible = visibleActions(makeRow({ nativeKey: 'mooket', key: 'mooket', state: 'idle' }))
    expect(visible).toContain('auth')
    expect(visible).toContain('config')
  })

  it('非牧集源不被追加 auth（idle 态只有 start）', () => {
    const visible = visibleActions(
      makeRow({ nativeKey: 'beeftochina', key: 'beeftochina', name: '必孚' })
    )
    expect(visible).toEqual(['locate', 'log', 'config', 'start'])
  })

  it('展示顺序固定为 定位 → 日志 → 配置 → 主操作 → 授权', () => {
    const visible = visibleActions(makeRow({ state: 'error' }))
    expect(visible).toEqual(['locate', 'log', 'config', 'retry', 'auth'])
  })
})

describe('console-price-sub · 覆盖表（SPEC 3.14 第 1 / 2 条）', () => {
  it("第 1 条：牧集行 config → ('core-price', '牧集')", () => {
    const row = makeRow({ nativeKey: 'mooket', key: 'mooket', settingsDomain: 'mooket-auth' })
    const target = resolveActionTarget(row, 'config')
    expect(target).toEqual({ domainKey: 'core-price', sub: '牧集' })
  })

  it('第 2 条：牧集行 auth → mooket-auth 域，不得被覆盖表污染', () => {
    const row = makeRow({ nativeKey: 'mooket', key: 'mooket', settingsDomain: 'mooket-auth' })
    const target = resolveActionTarget(row, 'auth')
    expect(target).toEqual({ domainKey: 'mooket-auth', sub: null })
    expect(target?.domainKey).not.toBe('core-price')
  })

  it('PRICE_SUB_OF 覆盖 5 个核心源，且映射到 6 子源集合内', () => {
    expect(Object.keys(PRICE_SUB_OF)).toEqual([
      'roujiaosuo',
      'beeftochina',
      'mooket',
      'wechat_price',
      'niuxiaohao'
    ])
    Object.values(PRICE_SUB_OF).forEach((sub) => {
      expect(PRICE_SUB_SOURCES).toContain(sub)
    })
    expect(PRICE_SUB_OF.mooket).toBe('牧集')
    expect(PRICE_SUB_OF.roujiaosuo).toBe('肉交所')
    expect(PRICE_SUB_OF.beeftochina).toBe('必孚')
    expect(PRICE_SUB_OF.wechat_price).toBe('公众号价格')
    expect(PRICE_SUB_OF.niuxiaohao).toBe('牛小号')
  })

  it('未覆盖的源回落到自身 settingsDomain', () => {
    expect(resolveConfigTarget('wechat_miniapp', 'mini-program')).toEqual({
      domainKey: 'mini-program',
      sub: null
    })
    expect(resolveConfigTarget('unknown', undefined)).toBeNull()
  })
})

describe('ConsoleRowActions · 组件渲染', () => {
  const mountOptions = {
    global: {
      directives: { auth: {} },
      stubs: { transition: false }
    }
  }

  it('桌面态：动作全部平铺，点击派发 action + target', async () => {
    const row = makeRow({ nativeKey: 'mooket', key: 'mooket', state: 'idle' })
    const wrapper = mount(ConsoleRowActions, { props: { row }, ...mountOptions })
    const labels = wrapper.findAll('button').map((btn) => btn.text())
    expect(labels).toContain('定位')
    expect(labels).toContain('日志')
    expect(labels).toContain('配置')
    expect(labels).toContain('启动')
    expect(labels).toContain('授权')
    expect(wrapper.find('.cc-row-actions__more').exists()).toBe(false)

    await wrapper
      .findAll('button')
      .find((btn) => btn.text() === '配置')!
      .trigger('click')
    const emitted = wrapper.emitted('action')
    expect(emitted).toBeTruthy()
    const payload = emitted![0][0] as { action: string; target: unknown }
    expect(payload.action).toBe('config')
    expect(payload.target).toEqual({ domainKey: 'core-price', sub: '牧集' })
  })

  it('禁用动作：aria-disabled + title + aria-describedby，且点击不派发', async () => {
    const row = makeRow({ vAuth: {} })
    const wrapper = mount(ConsoleRowActions, { props: { row }, ...mountOptions })
    const start = wrapper.findAll('button').find((btn) => btn.text() === '启动')
    expect(start).toBeTruthy()
    expect(start!.attributes('aria-disabled')).toBe('true')
    expect(start!.attributes('title')).toBe('暂无操作权限')
    expect(start!.attributes('aria-describedby')).toBeTruthy()

    await start!.trigger('click')
    expect(wrapper.emitted('action')).toBeFalsy()
  })

  it('compact 态：只常显 2 个高频动作，其余收进「更多 ▾」', async () => {
    const row = makeRow({ state: 'idle' })
    const wrapper = mount(ConsoleRowActions, { props: { row, compact: true }, ...mountOptions })
    const visibleLabels = wrapper
      .findAll('.cc-row-actions > .cc-row-actions__cell button')
      .map((btn) => btn.text())
    expect(visibleLabels).toEqual(['定位', '日志'])

    const more = wrapper.find('.cc-row-actions__more')
    expect(more.exists()).toBe(true)
    expect(more.attributes('aria-expanded')).toBe('false')
    expect(more.attributes('aria-controls')).toBeTruthy()

    await more.trigger('click')
    expect(wrapper.find('.cc-row-actions__more').attributes('aria-expanded')).toBe('true')
    const menuLabels = wrapper.findAll('.cc-row-actions__menu button').map((btn) => btn.text())
    expect(menuLabels).toEqual(['配置', '启动', '授权'])
  })
})
