/**
 * ConsoleMooketPanel — 全品类单按钮（牛→猪→禽 顺序串行）
 *
 * 断言核心：空闲态仅一个「爬取肉类（牛→猪→禽）」按钮，点击时不传 product_category；
 * 运行中切「停止」出口；停止中禁用 + tooltip 逐字「正在停止中，请稍候」。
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
    macro: ref(false),
    startSpy: vi.fn(async () => true),
    stopSpy: vi.fn(async () => undefined)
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
      handleMooketStart: state.startSpy,
      handleMooketStop: state.stopSpy,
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
      startSpy: ReturnType<typeof vi.fn>
      stopSpy: ReturnType<typeof vi.fn>
    }
  }
).__state

const START_LABEL = '爬取肉类（牛→猪→禽）'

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

describe('ConsoleMooketPanel · 全品类单按钮', () => {
  beforeEach(() => {
    state.running.value = false
    state.runningCategory.value = ''
    state.stopping.value = false
    state.macro.value = false
    state.startSpy.mockClear()
    state.stopSpy.mockClear()
  })

  it('空闲态：仅一个可点的全品类按钮，无旧三分类按钮与兜底停止按钮', async () => {
    const wrapper = mountPanel()
    const start = findButton(wrapper, START_LABEL)
    expect(start).toBeTruthy()
    expect(start!.attributes('disabled')).toBeUndefined()
    expect(start!.attributes('title')).toBeUndefined()
    expect(findButton(wrapper, '爬取牛肉')).toBeUndefined()
    expect(findButton(wrapper, '爬取猪肉')).toBeUndefined()
    expect(findButton(wrapper, '爬取禽肉')).toBeUndefined()
    expect(findButton(wrapper, '停止爬取')).toBeUndefined()

    await start!.trigger('click')
    expect(state.startSpy).toHaveBeenCalledWith()
  })

  it.each(['牛', '猪', '禽', 'all'])(
    '运行中（current_category=%s）：同一按钮切「停止」，无启动文案',
    async (category) => {
      state.running.value = true
      state.runningCategory.value = category
      const wrapper = mountPanel()
      await nextTick()

      const stop = findButton(wrapper, '停止')
      expect(stop).toBeTruthy()
      expect(stop!.attributes('disabled')).toBeUndefined()
      expect(findButton(wrapper, START_LABEL)).toBeUndefined()
      await stop!.trigger('click')
      expect(state.stopSpy).toHaveBeenCalledWith()
    }
  )

  it('停止中：启动按钮禁用且 tooltip 逐字「正在停止中，请稍候」', async () => {
    state.running.value = false
    state.runningCategory.value = 'all'
    state.stopping.value = true
    const wrapper = mountPanel()
    await nextTick()

    const start = findButton(wrapper, START_LABEL)
    expect(start).toBeTruthy()
    expect(start!.attributes('disabled')).toBeDefined()
    expect(start!.attributes('title')).toBe('正在停止中，请稍候')
  })

  it('运行中且停止中：停止按钮禁用且 tooltip 逐字「正在停止中，请稍候」，文案「停止中…」', async () => {
    state.running.value = true
    state.runningCategory.value = 'all'
    state.stopping.value = true
    const wrapper = mountPanel()
    await nextTick()

    const stop = findButton(wrapper, '停止中…')
    expect(stop).toBeTruthy()
    expect(stop!.attributes('disabled')).toBeDefined()
    expect(stop!.attributes('title')).toBe('正在停止中，请稍候')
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
