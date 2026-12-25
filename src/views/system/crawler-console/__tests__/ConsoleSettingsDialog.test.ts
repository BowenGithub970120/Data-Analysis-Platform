/* eslint-disable vue/one-component-per-file -- 测试桩按约定内联定义多个组件 */
/**
 * ConsoleSettingsDialog — 设置统一外壳契约单测
 *
 * 测试路径：mount + stub 外壳内 Element Plus 组件 / ConsoleSettingsBody，
 * 聚焦外壳自身的 drafts / dirty / 保存 / 窄域契约（方案 08 章 B4 修正清单）。
 * ConsoleSettingsBody 通过 vi.mock 替换为受控桩（可注入 saveDomain 失败），
 * 不触达真实 5 域表单与网络 API。
 *
 * 覆盖：
 * 1. drafts[domainKey] 归属外壳，切域零丢失；
 * 2. 跨域 dirty 仅 1 次 ElMessageBox.confirm 确认，确认后关闭且草稿保留；
 * 3. 保存失败（saveDomain reject）不关弹窗、dirty 保留、saveError 显示；
 * 4. 保存成功 emit('saved', domainKey) 且 emit update:modelValue=false；
 * 5. 440px 窄域（mooket-auth）isNarrow：隐藏左导航、渲染 Header ElSelect、宽度 min(440px, ...)。
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { defineComponent, h, onMounted, type ComponentPublicInstance } from 'vue'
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
      // 外壳经模板 ref 调用这些方法，必须显式 expose
      expose(api)
      return { api }
    },
    render() {
      return h('div', { class: 'settings-body-stub' })
    }
  }
}))

// ── Element Plus 组件桩（注册为全局组件，渲染插槽以便断言外壳 DOM） ─────────────
const ElDialogStub = defineComponent({
  name: 'ElDialog',
  props: {
    modelValue: { type: Boolean, default: false },
    title: { type: String, default: '' },
    width: { type: String, default: '' }
  },
  emits: ['update:modelValue', 'open', 'closed'],
  setup(props, { slots, emit }) {
    onMounted(() => emit('open'))
    return () =>
      props.modelValue
        ? h(
            'div',
            { class: 'el-dialog-stub', 'data-width': props.width, 'data-title': props.title },
            [slots.default?.(), slots.footer?.()]
          )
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

const ElAlertStub = defineComponent({
  name: 'ElAlert',
  props: {
    type: { type: String, default: 'info' },
    title: { type: String, default: '' },
    closable: { type: Boolean, default: true },
    showIcon: { type: Boolean, default: false }
  },
  setup(_, { slots }) {
    return () => h('div', { class: 'el-alert-stub' }, [slots.title?.(), slots.default?.()])
  }
})

const ElSelectStub = defineComponent({
  name: 'ElSelect',
  props: {
    modelValue: { type: [String, Number, Boolean], default: '' },
    size: { type: String, default: 'default' }
  },
  emits: ['change', 'update:modelValue'],
  setup(_, { slots }) {
    return () => h('div', { class: 'el-select-stub' }, slots.default?.())
  }
})

const ElOptionStub = defineComponent({
  name: 'ElOption',
  props: {
    label: { type: [String, Number], default: '' },
    value: { type: [String, Number, Boolean], default: '' }
  },
  setup() {
    return () => h('div', { class: 'el-option-stub' })
  }
})

const ElEmptyStub = defineComponent({
  name: 'ElEmpty',
  props: {
    imageSize: { type: Number, default: 60 },
    description: { type: String, default: '' }
  },
  setup(_, { slots }) {
    return () => h('div', { class: 'el-empty-stub' }, slots.description?.())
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
import ConsoleSettingsDialog from '../ConsoleSettingsDialog.vue'

/** 外壳 defineExpose 的公开契约 */
interface DialogExposed {
  drafts: Record<string, Record<string, unknown>>
  dirtyMap: Record<string, boolean>
  setDirty: (domainKey: string, dirty: boolean) => void
  switchDomain: (domainKey: string) => Promise<void>
}

interface BodyExposed {
  state: { failSave: boolean }
  saveDomain: (domainKey: string) => Promise<void>
  loadActiveDomain: (domainKey: string) => Promise<void>
}

function getBody(wrapper: VueWrapper): BodyExposed {
  const body = wrapper.findComponent({ name: 'ConsoleSettingsBody' })
  expect(body.exists()).toBe(true)
  return body.vm as ComponentPublicInstance as unknown as BodyExposed
}

function getVm(wrapper: VueWrapper): DialogExposed {
  return wrapper.vm as ComponentPublicInstance as unknown as DialogExposed
}

function mountDialog(initialDomain = 'article-schedule'): VueWrapper {
  return mount(ConsoleSettingsDialog, {
    props: {
      modelValue: true,
      initialDomain,
      sourceContext: null
    },
    global: {
      components: {
        ElDialog: ElDialogStub,
        ElButton: ElButtonStub,
        ElAlert: ElAlertStub,
        ElSelect: ElSelectStub,
        ElOption: ElOptionStub,
        ElEmpty: ElEmptyStub,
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

describe('ConsoleSettingsDialog — 外壳契约', () => {
  beforeEach(() => {
    confirmMock.mockReset()
    confirmMock.mockResolvedValue('confirm')
  })

  it('drafts[domainKey] 归属外壳，切域不清空', async () => {
    const wrapper = mountDialog()
    await flushPromises()
    const vm = getVm(wrapper)

    await vm.switchDomain('core-price')
    vm.drafts['core-price'] = { bySource: { roujiaosuo: { max_pages: 7 } } }

    await vm.switchDomain('article-schedule')
    await vm.switchDomain('core-price')

    expect(vm.drafts['core-price']).toEqual({ bySource: { roujiaosuo: { max_pages: 7 } } })
    // 切域会通知 body 重新加载对应域
    expect(getBody(wrapper).loadActiveDomain).toHaveBeenCalledWith('core-price')
    wrapper.unmount()
  })

  it('跨域 dirty 仅 1 次 confirm；确认后关闭且草稿保留', async () => {
    const wrapper = mountDialog()
    await flushPromises()
    const vm = getVm(wrapper)

    vm.setDirty('article-schedule', true)
    vm.setDirty('core-price', true)

    await clickButton(wrapper, '取消')

    expect(confirmMock).toHaveBeenCalledTimes(1)
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    // 草稿 / dirty 不因关闭而清空
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    expect(vm.dirtyMap['core-price']).toBe(true)
    wrapper.unmount()
  })

  it('无 dirty 时取消直接关闭，不弹确认', async () => {
    const wrapper = mountDialog()
    await flushPromises()

    await clickButton(wrapper, '取消')

    expect(confirmMock).not.toHaveBeenCalled()
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    wrapper.unmount()
  })

  it('保存失败：不关弹窗、dirty 保留、saveError 内联展示', async () => {
    const wrapper = mountDialog()
    await flushPromises()
    const vm = getVm(wrapper)
    const body = getBody(wrapper)
    body.state.failSave = true
    vm.setDirty('article-schedule', true)

    await clickButton(wrapper, '保存配置')

    // 绝不关弹窗
    expect(wrapper.emitted('update:modelValue') ?? []).not.toContainEqual([false])
    // dirty 保留
    expect(vm.dirtyMap['article-schedule']).toBe(true)
    // inline ElAlert 错误 + 重试入口
    expect(wrapper.text()).toContain('保存失败')
    expect(wrapper.text()).toContain('模拟保存失败')
    expect(wrapper.text()).toContain('重试')
    wrapper.unmount()
  })

  it('保存成功：emit saved(domainKey) 且 emit update:modelValue=false', async () => {
    const wrapper = mountDialog()
    await flushPromises()
    const vm = getVm(wrapper)
    vm.setDirty('article-schedule', true)

    await clickButton(wrapper, '保存配置')

    expect(wrapper.emitted('saved')).toContainEqual(['article-schedule'])
    expect(wrapper.emitted('update:modelValue')).toContainEqual([false])
    // 保存成功后该域 dirty 清除
    expect(vm.dirtyMap['article-schedule']).toBe(false)
    wrapper.unmount()
  })

  it('440px 窄域（mooket-auth）：isNarrow 隐藏左导航、渲染 Header ElSelect、宽度 min(440px, …)', async () => {
    const wrapper = mountDialog()
    await flushPromises()
    const vm = getVm(wrapper)

    // 宽域基线：左导航存在，宽度 720px
    expect(wrapper.find('.console-settings-dialog__nav').exists()).toBe(true)
    const dialogStub = wrapper.find('.el-dialog-stub')
    expect(dialogStub.attributes('data-width')).toBe('min(720px, calc(100vw - 32px))')

    await vm.switchDomain('mooket-auth')
    await flushPromises()

    expect(dialogStub.attributes('data-width')).toBe('min(440px, calc(100vw - 32px))')
    expect(wrapper.find('.console-settings-dialog__nav').exists()).toBe(false)
    expect(wrapper.find('.console-settings-dialog__select-row').exists()).toBe(true)
    wrapper.unmount()
  })
})
