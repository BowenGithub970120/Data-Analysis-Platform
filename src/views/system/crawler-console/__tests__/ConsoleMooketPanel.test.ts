/**
 * ConsoleMooketPanel — 缺陷① UI 层（B13，SPEC §3.14 第 5 条②）
 *
 * 断言核心：另一分类在跑 → 对应按钮 `disabled === true` 且 tooltip **逐字**为
 * 「已有{牛/猪}任务运行中，请先停止」；停止中 → 牛/猪两按钮均 `disabled === true`
 * 且 tooltip 逐字为「正在停止中，请稍候」；按钮文案不变（「爬取牛肉」/「爬取猪肉」）。
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick, ref } from 'vue'

vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), warning: vi.fn(), error: vi.fn(), info: vi.fn() }
}))

vi.mock('@/api/system/crawler-manage', () => ({
  startCrawler: vi.fn(async () => ({ success: true })),
  stopCrawler: vi.fn(async () => ({ success: true })),
  getAllCrawlerStatus: vi.fn(async () => ({})),
  getCrawlerConfig: vi.fn(async () => ({})),
  getMooketAuthStatus: vi.fn(async () => ({
    has_auth: false,
    captured_at: null,
    has_local_storage: false,
    has_cookies: false
  })),
  deleteMooketAuth: vi.fn(),
  getMooketQrcodeStatus: vi.fn(),
  startMooketQrcodeLogin: vi.fn(),
  startMooketManualLogin: vi.fn(),
  confirmMooketQrcodeLogin: vi.fn()
}))

// 用受控 ref 替换互斥三态（组件 setup 时解构消费）
vi.mock('../useMooketAuth', async () => {
  const actual = (await import('../useMooketAuth')) as Record<string, unknown>
  const state = {
    running: ref(false),
    runningCategory: ref(''),
    stopping: ref(false),
    macro: ref(false)
  }
  return {
    ...actual,
    __state: state,
    useMooketAuth: () => ({
      mooketPendingCategory: ref(''),
      mooketRunningCategory: state.runningCategory,
      mooketStopping: state.stopping,
      mooketRunning: state.running,
      macroRunning: state.macro,
      guardMessage: (cat?: string) =>
        (
          actual.mooketStartGuard as (
            runningCategory: string,
            stopping: boolean,
            cat?: string
          ) => string | null
        )(state.runningCategory.value, state.stopping.value, cat),
      handleMooketStart: vi.fn(async () => true),
      handleMooketStop: vi.fn(async () => undefined),
      handleToggleMacroSync: vi.fn(async () => undefined),
      refreshRuntime: vi.fn(async () => undefined),
      syncFromTick: vi.fn()
    })
  }
})

import ConsoleMooketPanel from '../ConsoleMooketPanel.vue'
import * as mooketAuthModule from '../useMooketAuth'

const state = (
  mooketAuthModule as unknown as {
    __state: {
      running: ReturnType<typeof ref<boolean>>
      runningCategory: ReturnType<typeof ref<string>>
      stopping: ReturnType<typeof ref<boolean>>
      macro: ReturnType<typeof ref<boolean>>
    }
  }
).__state

function mountPanel() {
  return mount(ConsoleMooketPanel, {
    global: {
      directives: { auth: {} },
      stubs: {
        ArtSvgIcon: true,
        ElPopconfirm: { template: '<span><slot name="reference" /></span>' }
      }
    }
  })
}

function findButton(wrapper: ReturnType<typeof mountPanel>, label: string) {
  return wrapper.findAll('button').find((btn) => btn.text().trim() === label)
}

describe('ConsoleMooketPanel · B13 UI 层互斥（disabled + tooltip 逐字）', () => {
  beforeEach(() => {
    state.running.value = false
    state.runningCategory.value = ''
    state.stopping.value = false
    state.macro.value = false
  })

  it('空闲态：牛/猪均为可点的「爬取牛肉」/「爬取猪肉」，文案不变', () => {
    const wrapper = mountPanel()
    const cow = findButton(wrapper, '爬取牛肉')
    const pig = findButton(wrapper, '爬取猪肉')
    expect(cow).toBeTruthy()
    expect(pig).toBeTruthy()
    expect(cow!.attributes('disabled')).toBeUndefined()
    expect(pig!.attributes('disabled')).toBeUndefined()
    expect(cow!.attributes('title')).toBeUndefined()
  })

  it('B14：牛肉运行中 → 猪肉按钮 disabled 且 tooltip 逐字「已有牛肉任务运行中，请先停止」', async () => {
    state.running.value = true
    state.runningCategory.value = '牛'
    const wrapper = mountPanel()
    await nextTick()

    // 牛双态切「停止」；猪仍是「爬取猪肉」文案 + 禁用
    expect(findButton(wrapper, '停止')).toBeTruthy()
    const pig = findButton(wrapper, '爬取猪肉')
    expect(pig).toBeTruthy()
    expect(pig!.text()).toBe('爬取猪肉')
    expect(pig!.attributes('disabled')).toBeDefined()
    expect(pig!.attributes('title')).toBe('已有牛肉任务运行中，请先停止')

    // 牛的启动分支不存在（已切停止态）
    expect(findButton(wrapper, '爬取牛肉')).toBeUndefined()
  })

  it('B14 对称：猪肉运行中 → 牛肉按钮 disabled 且 tooltip 逐字「已有猪肉任务运行中，请先停止」', async () => {
    state.running.value = true
    state.runningCategory.value = '猪'
    const wrapper = mountPanel()
    await nextTick()
    const cow = findButton(wrapper, '爬取牛肉')
    expect(cow).toBeTruthy()
    expect(cow!.attributes('disabled')).toBeDefined()
    expect(cow!.attributes('title')).toBe('已有猪肉任务运行中，请先停止')
  })

  it('B15：停止中 → 牛/猪均 disabled 且 tooltip 逐字「正在停止中，请稍候」', async () => {
    state.running.value = false
    state.runningCategory.value = '牛'
    state.stopping.value = true
    const wrapper = mountPanel()
    await nextTick()

    const cow = findButton(wrapper, '爬取牛肉')
    const pig = findButton(wrapper, '爬取猪肉')
    expect(cow).toBeTruthy()
    expect(pig).toBeTruthy()
    expect(cow!.attributes('disabled')).toBeDefined()
    expect(pig!.attributes('disabled')).toBeDefined()
    expect(cow!.attributes('title')).toBe('正在停止中，请稍候')
    expect(pig!.attributes('title')).toBe('正在停止中，请稍候')
  })

  it("B16：全品类（'all'）在跑 → 牛/猪均 disabled + 兜底「停止爬取」出口", async () => {
    state.running.value = true
    state.runningCategory.value = 'all'
    const wrapper = mountPanel()
    await nextTick()

    const cow = findButton(wrapper, '爬取牛肉')
    const pig = findButton(wrapper, '爬取猪肉')
    expect(cow!.attributes('disabled')).toBeDefined()
    expect(pig!.attributes('disabled')).toBeDefined()
    expect(cow!.attributes('title')).toBe('已有全品类任务运行中，请先停止')
    // 'all' 无牛/猪停止出口 → 兜底停止按钮出现，杜绝 UI 层「停不掉」
    expect(findButton(wrapper, '停止爬取')).toBeTruthy()
  })

  it('宏观双态：同一按钮位置在「爬取宏观」/「停止宏观」间切换，不新增按钮', async () => {
    const wrapper = mountPanel()
    expect(findButton(wrapper, '爬取宏观')).toBeTruthy()
    expect(findButton(wrapper, '停止宏观')).toBeUndefined()

    state.macro.value = true
    await nextTick()
    expect(findButton(wrapper, '停止宏观')).toBeTruthy()
    expect(findButton(wrapper, '爬取宏观')).toBeUndefined()
  })

  it('C3：域面板「采集项配置」打开 price 域默认子源（sub 为空，不锁定牧集）', async () => {
    const wrapper = mountPanel()
    await findButton(wrapper, '采集项配置')!.trigger('click')
    const emitted = wrapper.emitted('open-settings')
    expect(emitted).toBeTruthy()
    expect(emitted![0][0]).toBe('core-price')
    expect(emitted![0][1]).toBeUndefined()
  })
})
