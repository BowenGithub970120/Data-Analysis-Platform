/**
 * SettingItem.vue - R_USER 水印开关 disabled 绑定测试
 *
 * 验证：
 * 1. disabled 回调存在时 ElSwitch 的 disabled 属性正确绑定
 * 2. disabled 回调返回 true 时 ElSwitch 为 disabled
 * 3. disabled 回调返回 false 时 ElSwitch 为 enabled
 * 4. 没有 disabled 回调时 ElSwitch 为 enabled（默认行为）
 * 5. 空值防御（?? false）
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import {
  ref,
  reactive,
  computed,
  watch,
  watchEffect,
  nextTick,
  onBeforeMount,
  onBeforeUnmount,
  onMounted,
  onUnmounted,
  toRefs,
  unref,
  isRef,
  shallowRef,
  markRaw,
  defineComponent,
  getCurrentInstance,
  inject,
  provide,
  h,
  resolveComponent,
  useTemplateRef,
  useAttrs,
  Fragment
} from 'vue'

// ── Stub auto-imported Vue globals ────────────────────────────────────────────
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('watchEffect', watchEffect)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('onBeforeMount', onBeforeMount)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('onBeforeUnmount', onBeforeUnmount)
vi.stubGlobal('onUnmounted', onUnmounted)
vi.stubGlobal('toRefs', toRefs)
vi.stubGlobal('unref', unref)
vi.stubGlobal('isRef', isRef)
vi.stubGlobal('shallowRef', shallowRef)
vi.stubGlobal('markRaw', markRaw)
vi.stubGlobal('defineComponent', defineComponent)
vi.stubGlobal('getCurrentInstance', getCurrentInstance)
vi.stubGlobal('inject', inject)
vi.stubGlobal('provide', provide)
vi.stubGlobal('h', h)
vi.stubGlobal('resolveComponent', resolveComponent)
vi.stubGlobal('useTemplateRef', useTemplateRef)
vi.stubGlobal('useAttrs', useAttrs)
vi.stubGlobal('Fragment', Fragment)
vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => {
  setTimeout(() => cb(Date.now()), 0)
  return 0
})

// ── 导入被测组件 ──────────────────────────────────────────────────────────────
import SettingItem from '../SettingItem.vue'

// ── 全局 stubs ───────────────────────────────────────────────────────────────
const elGlobalStubs: Record<string, any> = {
  ElSwitch: {
    name: 'ElSwitch',
    template:
      '<div class="el-switch-stub" :class="{ \'is-disabled\': disabled }"><span class="el-switch-label">{{ disabled ? "disabled" : "enabled" }}</span></div>',
    props: ['modelValue', 'disabled'],
    emits: ['change', 'update:modelValue']
  },
  ElInputNumber: {
    name: 'ElInputNumber',
    template: '<div class="el-input-number-stub" />',
    props: ['modelValue', 'min', 'max', 'step', 'style', 'controlsPosition'],
    emits: ['change', 'update:modelValue']
  },
  ElSelect: {
    name: 'ElSelect',
    template: '<div class="el-select-stub"><slot /></div>',
    props: ['modelValue', 'style'],
    emits: ['change', 'update:modelValue']
  },
  ElOption: {
    name: 'ElOption',
    template: '<div class="el-option-stub" />',
    props: ['label', 'value']
  }
}

function makeGlobal() {
  return {
    stubs: elGlobalStubs,
    directives: {}
  }
}

// ── 类型定义（与源码一致）────────────────────────────────────────────────────
interface SettingItemConfig {
  key: string
  label: string
  type: 'switch' | 'input-number' | 'select'
  handler: string
  mobileHide?: boolean
  min?: number
  max?: number
  step?: number
  style?: Record<string, string>
  controlsPosition?: '' | 'right'
  disabled?: () => boolean
  options?: Array<{ value: string | number | boolean; label: string }>
}

describe('SettingItem.vue - R_USER 水印开关 disabled 绑定', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // disabled 绑定测试
  // ═══════════════════════════════════════════════════════════════════════════
  describe('ElSwitch disabled 绑定', () => {
    it('disabled 回调返回 true 时 ElSwitch 为 disabled', () => {
      const config: SettingItemConfig = {
        key: 'watermarkVisible',
        label: '水印',
        type: 'switch',
        handler: 'watermark',
        disabled: () => true
      }
      const wrapper = mount(SettingItem, {
        props: { config, modelValue: true },
        global: makeGlobal()
      })
      const elSwitch = wrapper.find('.el-switch-stub')
      expect(elSwitch.classes()).toContain('is-disabled')
      expect(elSwitch.find('.el-switch-label').text()).toBe('disabled')
    })

    it('disabled 回调返回 false 时 ElSwitch 为 enabled', () => {
      const config: SettingItemConfig = {
        key: 'watermarkVisible',
        label: '水印',
        type: 'switch',
        handler: 'watermark',
        disabled: () => false
      }
      const wrapper = mount(SettingItem, {
        props: { config, modelValue: true },
        global: makeGlobal()
      })
      const elSwitch = wrapper.find('.el-switch-stub')
      expect(elSwitch.classes()).not.toContain('is-disabled')
      expect(elSwitch.find('.el-switch-label').text()).toBe('enabled')
    })

    it('没有 disabled 回调时 ElSwitch 为 enabled（默认行为）', () => {
      const config: SettingItemConfig = {
        key: 'showWorkTab',
        label: '多标签',
        type: 'switch',
        handler: 'workTab'
      }
      const wrapper = mount(SettingItem, {
        props: { config, modelValue: true },
        global: makeGlobal()
      })
      const elSwitch = wrapper.find('.el-switch-stub')
      expect(elSwitch.classes()).not.toContain('is-disabled')
      expect(elSwitch.find('.el-switch-label').text()).toBe('enabled')
    })

    it('disabled 回调返回 undefined 时使用 ?? false 降级为 enabled', () => {
      const config: SettingItemConfig = {
        key: 'watermarkVisible',
        label: '水印',
        type: 'switch',
        handler: 'watermark',
        disabled: () => undefined as unknown as boolean
      }
      const wrapper = mount(SettingItem, {
        props: { config, modelValue: true },
        global: makeGlobal()
      })
      const elSwitch = wrapper.find('.el-switch-stub')
      // undefined ?? false → false → enabled
      expect(elSwitch.classes()).not.toContain('is-disabled')
    })

    it('disabled 回调返回 null 时使用 ?? false 降级为 enabled', () => {
      const config: SettingItemConfig = {
        key: 'watermarkVisible',
        label: '水印',
        type: 'switch',
        handler: 'watermark',
        disabled: () => null as unknown as boolean
      }
      const wrapper = mount(SettingItem, {
        props: { config, modelValue: true },
        global: makeGlobal()
      })
      const elSwitch = wrapper.find('.el-switch-stub')
      // null ?? false → false → enabled
      expect(elSwitch.classes()).not.toContain('is-disabled')
    })
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 回归测试：其他类型不受影响
  // ═══════════════════════════════════════════════════════════════════════════
  describe('回归测试：其他控件类型不受 disabled 影响', () => {
    it('input-number 类型即使有 disabled 回调也不会报错', () => {
      const config: SettingItemConfig = {
        key: 'menuOpenWidth',
        label: '菜单宽度',
        type: 'input-number',
        handler: 'menuOpenWidth',
        min: 180,
        max: 320,
        step: 10,
        disabled: () => true
      }
      expect(() => {
        mount(SettingItem, {
          props: { config, modelValue: 200 },
          global: makeGlobal()
        })
      }).not.toThrow()
    })

    it('select 类型即使有 disabled 回调也不会报错', () => {
      const config: SettingItemConfig = {
        key: 'tabStyle',
        label: '标签风格',
        type: 'select',
        handler: 'tabStyle',
        options: [{ value: 'tab-default', label: '默认' }],
        disabled: () => true
      }
      expect(() => {
        mount(SettingItem, {
          props: { config, modelValue: 'tab-default' },
          global: makeGlobal()
        })
      }).not.toThrow()
    })
  })
})
