/* eslint-disable vue/one-component-per-file -- 测试桩按约定内联定义多个组件 */
/**
 * ConsoleSettingsDrawer — 设置中心抽屉壳契约单测
 *
 * mount + stub 外壳内 Element Plus 组件 / ConsoleSettingsBody（受控桩，可注入保存失败），
 * 聚焦外壳自身的 drafts / dirty / 保存 / 落点契约：
 * 1. drafts[domainKey] 归属外壳，切域零丢失（E4）；
 * 2. 跨域 dirty 切域仅 1 次确认，文案唯一「保留草稿并切换」，草稿与 dirty 双保留（E4）；
 * 3. 保存失败（saveDomain reject）不关抽屉、dirty 保留、内联错误 + 重试（§5.4）；
 * 4. 保存成功 emit('saved', domainKey) 且 emit update:modelValue=false；
 * 5. 落点契约：sourceContext ('core-price','牧集') 直接定位对应域 + 子源，不锁定牧集；
 *    6 域 nav 齐全，mooket-auth 仍在（SPEC §3.14 反向断言）。
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { defineComponent, h, onMounted, watch, type ComponentPublicInstance } from 'vue'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'

const { confirmMock } = vi.hoisted(() => ({
  confirmMock: vi.fn()
}))

vi.mock('element-plus', () => ({
  ElMessageBox: { confirm: confirmMock },
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() }
}))

// ── ConsoleSettingsBody 受控桩：暴露外壳依赖的全部方法，可注入保存失败 ──────────
vi.mock('../ConsoleSettingsBody.vue', () => ({
  default: {
    name: 'ConsoleSettingsBody',
    props: {
      activeDomain: { type: String, required: true },
      sourceContext: { type: Object, default: null }
    },
    emits: ['dirty-change', 'rules-saved'],
    setup(_props: unknown, { expose }: { expose: (api: unknown) => void }) {
      const state = { failSave: false }
      const api = {
        state,
        saveDomain: vi.fn(async (_domainKey: string) => {
          if (state.failSave) throw new Error('模拟保存失败')
          return undefined
        }),
        isDirty: vi.fn(() => true),
        hasAnyDirty: vi.fn(() => true),
        focusAnchor: vi.fn(async () => undefined),
        loadActiveDomain: vi.fn(async () => undefined)
      }
      expose(api)
      return { api }
    },
    render() {
      return h('div', { class: 'settings-body-stub' })
    }
  }
}))

// ── Element Plus 组件桩（渲染插槽以便断言外壳 DOM） ─────────────────────────────
const ElDrawerStub = defineComponent({
  name: 'ElDrawer',
  props: {
    modelValue: { type: Boolean, default: false },
    size: { type: String, default: '' }
  },
  emits: ['update:modelValue', 'open', 'closed'],
  setup(props, { slots, emit }) {
    onMounted(() => {
      if (props.modelValue) emit('open')
    })
    watch(
      () => props.modelValue,
      (value, old) => {
        if (!value && old) emit('closed')
      }
    )
    return () =>
      props.modelValue
        ? h('div', { class: 'el-drawer-stub', 'data-size': props.size }, [slots.default?.()])
        : null
  }
})

const ElButtonStub = defineComponent({
  name: 'ElButton',
  props: {
    type: { type: String, default: undefined },
    size: { type: String, default: undefined },
    disabled: { type: Boolean, default: false },
    loading: { type: Boolean, default: false },
    link: { type: Boolean, default: false },
    plain: { type: Boolean, default: false }
  },
  emits: ['click'],
  setup(_, { slots, emit, expose }) {
    expose({ focus: () => {} })
    return () =>
      h(
        'button',
        { class: 'el-button-stub', onClick: (e: MouseEvent) => emit('click', e) },
        slots.default?.()
      )
  }
})

const ArtSvgIconStub = defineComponent({
  name: 'ArtSvgIcon',
  props: { icon: { type: String, default: '' } },
  setup(props) {
    return () => h('i', { class: 'art-svg-icon-stub', 'data-icon': props.icon })
  }
})

// ── 被测组件（在所有 vi.mock 之后导入） ────────────────────────────────────────
import ConsoleSettingsDrawer from '../ConsoleSettingsDrawer.vue'

interface DrawerExposed {
  drafts: Record<string, Record<string, unknown>>
  dirtyMap: Record<string, boolean>
  setDirty: (domainKey: string, dirty: boolean) => void
  switchDomain: (domainKey: string) => Promise<void>
}

interface BodyExposed {
  state: { failSave: boolean }
  saveDomain: (domainKey: string) => Promise<void>
  loadActiveDomain: (domainKey: string) => Promise<void>
  activeDomain: string
  sourceContext: { domainKey?: string; sub?: string } | null
}

function getBody(wrapper: VueWrapper): BodyExposed {
  const body = wrapper.findComponent({ name: 'ConsoleSettingsBody' })
  expect(body.exists()).toBe(true)
  return body.vm as ComponentPublicInstance as unknown as BodyExposed
}

function getVm(wrapper: VueWrapper): DrawerExposed {
  return wrapper.vm as ComponentPublicInstance as unknown as DrawerExposed
}

function mountDrawer(
  initialDomain = 'article-schedule',
  sourceContext: Record<string, unknown> | null = null
): VueWrapper {
  return mount(ConsoleSettingsDrawer, {
    props: {
      modelValue: true,
      initialDomain,
      sourceContext
    },
    global: {
      components: {
        ElDrawer: ElDrawerStub,
        ElButton: ElButtonStub,
        ArtSvgIcon: ArtSvgIconStub
      },
      directives: { auth: {} }
    }
  })
}

function findButton(wrapper: VueWrapper, text: string): ReturnType<VueWrapper['find']> | null {
  const buttons = wrapper.findAll('button')
  const target = buttons.find((b) => b.text().trim() === text)
  return target ?? null
}

async function clickButton(wrapper: VueWrapper, text: string): Promise<void> {
  const btn = findButton(wrapper, text)
  expect(btn, `按钮「${text}」应存在`).not.toBeNull()
  await btn!.trigger('click')
  await flushPromises()
}

describe('ConsoleSettingsDrawer — 外壳契约', () => {
  beforeEach(() => {
    confirmMock.mockReset()
    confirmMock.mockResolvedValue('confirm')
  })

  it('drafts[domainKey] 归属外壳，切域不清空（E4）', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)

    await vm.switchDomain('core-price')
    vm.drafts['core-price'] = { bySource: { 牧集: { enabled: true } } }

    await vm.switchDomain('article-schedule')
    await vm.switchDomain('core-price')

    expect(vm.drafts['core-price']).toEqual({ bySource: { 牧集: { enabled: true } } })
    // 切域会通知 body 重新加载对应域
    expect(getBody(wrapper).loadActiveDomain).toHaveBeenCalledWith('core-price')
    wrapper.unmount()
  })

  it('跨域 dirty 切域：confirm 文案唯一「保留草稿并切换」，草稿与 dirty 双保留', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)

    vm.setDirty('article-schedule', true)
    vm.drafts['article-schedule'] = { translateConfig: { engine: 'baidu' } }

    await vm.switchDomain('core-price')
    await flushPromises()

    expect(confirmMock).toHaveBeenCalledTimes(1)
    const [message, title, options] = confirmMock.mock.calls[0] as [
      string,
      string,
      Record<string, string>
    ]
    // UX-SPEC §5.5 文案逐字
    expect(message).toBe(
      '「资讯调度与翻译」有未保存修改，切换后草稿会保留，可随时回到本域继续编辑。'
    )
    expect(title).toBe('存在未保存修改')
    expect(options.confirmButtonText).toBe('保留草稿并切换')
    expect(options.cancelButtonText).toBe('留在本域')

    // 切换成功 + 草稿/dirty 均保留
    expect(getBody(wrapper).loadActiveDomain).toHaveBeenCalledWith('core-price')
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    expect(vm.drafts['article-schedule']).toEqual({ translateConfig: { engine: 'baidu' } })
    wrapper.unmount()
  })

  it('跨域 dirty 切域被取消（留在本域）：不切域、不丢草稿', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)

    vm.setDirty('article-schedule', true)
    confirmMock.mockRejectedValueOnce('cancel')

    await vm.switchDomain('core-price')
    await flushPromises()

    expect(getBody(wrapper).loadActiveDomain).not.toHaveBeenCalledWith('core-price')
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    wrapper.unmount()
  })

  it('保存失败：不关抽屉、dirty 保留、内联错误 + 重试入口（§5.4）', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)
    const body = getBody(wrapper)
    body.state.failSave = true
    vm.setDirty('article-schedule', true)

    await clickButton(wrapper, '保存配置')

    // 绝不关抽屉
    expect(wrapper.emitted('update:modelValue') ?? []).not.toContainEqual([false])
    // dirty 保留
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    // 内联错误块 + 重试入口
    expect(wrapper.text()).toContain('保存失败')
    expect(wrapper.text()).toContain('模拟保存失败')
    expect(wrapper.text()).toContain('重试')
    wrapper.unmount()
  })

  it('保存失败后可重试：重试成功即关闭', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const body = getBody(wrapper)
    body.state.failSave = true

    await clickButton(wrapper, '保存配置')
    expect(wrapper.emitted('update:modelValue') ?? []).not.toContainEqual([false])

    body.state.failSave = false
    const retry = findButton(wrapper, '重试')
    expect(retry).not.toBeNull()
    await retry!.trigger('click')
    await flushPromises()

    expect(wrapper.emitted('saved')).toContainEqual(['article-schedule'])
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    wrapper.unmount()
  })

  it('保存成功：emit saved(domainKey) 且 emit update:modelValue=false，该域 dirty 清除', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)
    vm.setDirty('article-schedule', true)

    await clickButton(wrapper, '保存配置')

    expect(wrapper.emitted('saved')).toContainEqual(['article-schedule'])
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    expect(vm.dirtyMap['article-schedule']).toBe(false)
    wrapper.unmount()
  })

  it('跨域 dirty 时保存：零确认弹窗直接关闭，其它域草稿保留，切域守卫生效', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)
    vm.setDirty('article-schedule', true)
    vm.setDirty('core-price', true)
    vm.drafts['core-price'] = { bySource: { 牧集: { enabled: true } } }

    await clickButton(wrapper, '保存配置')

    expect(confirmMock).not.toHaveBeenCalled()
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    expect(vm.dirtyMap['article-schedule']).toBe(false)
    expect(vm.dirtyMap['core-price']).toBe(true)
    expect(vm.drafts['core-price']).toEqual({ bySource: { 牧集: { enabled: true } } })

    // 保存后关闭过渡中即便收到切域请求，也不得弹「存在未保存修改」
    await vm.switchDomain('core-price')
    expect(confirmMock).not.toHaveBeenCalled()
    wrapper.unmount()
  })

  it('无 dirty 时取消直接关闭，不弹确认', async () => {
    const wrapper = mountDrawer()
    await flushPromises()

    await clickButton(wrapper, '取消')

    expect(confirmMock).not.toHaveBeenCalled()
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    wrapper.unmount()
  })

  it('有 dirty 时关闭：仅 1 次 confirm，确认后关闭且草稿保留', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    const vm = getVm(wrapper)

    vm.setDirty('article-schedule', true)
    vm.setDirty('core-price', true)
    vm.drafts['core-price'] = { bySource: {} }

    await clickButton(wrapper, '取消')

    expect(confirmMock).toHaveBeenCalledTimes(1)
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    expect(vm.dirtyMap['core-price']).toBe(true)
    expect(vm.drafts['core-price']).toEqual({ bySource: {} })
    wrapper.unmount()
  })

  it('落点契约：sourceContext (core-price, 牧集) 直接定位对应域与子源', async () => {
    const wrapper = mountDrawer('article-schedule', {
      domainKey: 'core-price',
      nativeKey: 'mooket',
      sub: '牧集'
    })
    await flushPromises()

    const body = wrapper.findComponent({ name: 'ConsoleSettingsBody' })
    expect(body.props('activeDomain')).toBe('core-price')
    expect((body.props('sourceContext') as { sub?: string }).sub).toBe('牧集')
    // nav 上 core-price tab 为选中项
    const tab = wrapper.find('[data-tab="core-price"]')
    expect(tab.exists()).toBe(true)
    expect(tab.attributes('aria-selected')).toBe('true')
    wrapper.unmount()
  })

  it('6 域 nav 齐全：mooket-auth 与 article-sources 仍在（授权入口不被覆盖表污染，SPEC §3.14 反向断言）', async () => {
    const wrapper = mountDrawer()
    await flushPromises()

    const keys = [
      'article-schedule',
      'article-sources',
      'core-price',
      'mini-program',
      'filter-rules',
      'mooket-auth'
    ]
    for (const key of keys) {
      expect(wrapper.find(`[data-tab="${key}"]`).exists()).toBe(true)
    }
    expect(wrapper.find('[data-tab="mooket-auth"]').attributes('aria-selected')).toBe('false')
    wrapper.unmount()
  })

  it('抽屉宽度含 min(Npx, calc(100vw - 32px))（VISUAL-SPEC §12）', async () => {
    const wrapper = mountDrawer()
    await flushPromises()
    expect(wrapper.find('.el-drawer-stub').attributes('data-size')).toBe(
      'min(1120px, calc(100vw - 32px))'
    )
    wrapper.unmount()
  })
})
