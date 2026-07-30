/**
 * R_USER 强制水印功能测试
 *
 * 验证当用户角色为 R_USER 时：
 * 1. 水印始终显示，无视 watermarkVisible 设置
 * 2. 水印内容强制为"仅供个人学习使用，严禁商业目的"
 * 3. fontSize 强制为 20，gap 强制为 150x150
 * 4. 非 R_USER 用户行为不变
 * 5. 空值防御（userStore.info 为空对象时不报错）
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

// ── 可动态控制的响应式 store 状态 ──────────────────────────────────────────────
const mockWatermarkVisible = ref(false)
const mockIsDark = ref(false)
const mockUserInfo = ref<Partial<{ roles: string[]; userId?: number; userName?: string }>>({})

// ── Mock @/config ────────────────────────────────────────────────────────────
vi.mock('@/config', () => ({
  default: {
    systemInfo: { name: '测试系统' }
  }
}))

// ── Mock @/store/modules/setting ─────────────────────────────────────────────
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({
    watermarkVisible: mockWatermarkVisible,
    isDark: mockIsDark
  })
}))

// ── Mock @/store/modules/user ────────────────────────────────────────────────
// 注意：Pinia store 会自动解包 ref，所以 userStore.info 返回的是 .value。
// Mock 中使用 getter 模拟此行为。
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    get info() {
      return mockUserInfo.value
    }
  })
}))

// ── Mock @/store (storeToRefs re-export) ─────────────────────────────────────
vi.mock('@/store', () => ({
  storeToRefs: (store: Record<string, unknown>) => {
    const result: Record<string, unknown> = {}
    for (const key of Object.keys(store)) {
      result[key] = store[key] // 直接返回原始 ref，保持响应性
    }
    return result
  }
}))

// ── Mock vue-router storeToRefs（auto-import）─────────────────────────────────
vi.stubGlobal('storeToRefs', (store: Record<string, unknown>) => {
  const result: Record<string, unknown> = {}
  for (const key of Object.keys(store)) {
    result[key] = store[key]
  }
  return result
})

// ── Mock ArtSvgIcon ──────────────────────────────────────────────────────────
vi.mock('@/components/core/base/art-svg-icon/index.vue', () => ({
  default: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class', 'style']
  }
}))

// ── 导入被测组件 ──────────────────────────────────────────────────────────────
import ArtWatermark from '../art-watermark/index.vue'

// ── 全局 stubs ───────────────────────────────────────────────────────────────
const elGlobalStubs: Record<string, any> = {
  ElWatermark: {
    name: 'ElWatermark',
    template: '<div class="el-watermark"><slot /></div>',
    props: ['content', 'font', 'rotate', 'gap', 'offset']
  }
}

function makeGlobal() {
  return {
    stubs: elGlobalStubs,
    directives: {}
  }
}

describe('ArtWatermark - R_USER 强制水印功能', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    // 重置为默认状态
    mockWatermarkVisible.value = false
    mockIsDark.value = false
    mockUserInfo.value = {}
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 场景 1: R_USER 水印强制显示
  // ═══════════════════════════════════════════════════════════════════════════
  describe('场景1: R_USER 水印强制显示', () => {
    beforeEach(() => {
      mockUserInfo.value = { roles: ['R_USER'] }
      mockWatermarkVisible.value = false
    })

    it('R_USER 时即使 watermarkVisible=false，水印也强制显示', () => {
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      // effectiveVisible = isRUser || watermarkVisible = true || false = true
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('R_USER 时水印内容强制为"仅供个人学习使用，严禁商业目的"', () => {
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, content: '原始内容' },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('content')).toBe('仅供个人学习使用，严禁商业目的')
    })

    it('R_USER 时 fontSize 强制为 20', () => {
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, fontSize: 12 },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('font')).toEqual({ fontSize: 20, color: 'rgba(128, 128, 128, 0.2)' })
    })

    it('R_USER 时 gapX 强制为 150', () => {
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, gapX: 50 },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('gap')).toEqual([150, 150])
    })

    it('R_USER 时 gapY 强制为 150', () => {
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, gapY: 50 },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('gap')).toEqual([150, 150])
    })
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 场景 2: R_USER 水印无法关闭
  // ═══════════════════════════════════════════════════════════════════════════
  describe('场景2: R_USER 水印无法关闭', () => {
    beforeEach(() => {
      mockUserInfo.value = { roles: ['R_USER'] }
    })

    it('R_USER + watermarkVisible=false 时水印仍然显示', () => {
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('R_USER + watermarkVisible=true 时水印当然显示', () => {
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('R_USER 水印强制内容不受 visible prop 影响', () => {
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, {
        props: { visible: false, content: '不应该出现' },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('content')).toBe('仅供个人学习使用，严禁商业目的')
    })
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 场景 3: 非 R_USER 行为不变（R_SUPER / R_ADMIN）
  // ═══════════════════════════════════════════════════════════════════════════
  describe('场景3: 非 R_USER 行为不变', () => {
    it('R_SUPER + watermarkVisible=false → 水印不显示', () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })

    it('R_SUPER + watermarkVisible=true → 水印显示且使用自定义内容', () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, content: 'R_SUPER水印' },
        global: makeGlobal()
      })
      expect(wrapper.find('.fixed').exists()).toBe(true)
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('content')).toBe('R_SUPER水印')
    })

    it('R_ADMIN + watermarkVisible=false → 水印不显示', () => {
      mockUserInfo.value = { roles: ['R_ADMIN'] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })

    it('R_ADMIN + watermarkVisible=true → 水印显示', () => {
      mockUserInfo.value = { roles: ['R_ADMIN'] }
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('R_SUPER 时 fontSize 使用 props 值（非强制20）', () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, fontSize: 12 },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('font').fontSize).toBe(12)
    })

    it('R_SUPER 时 gap 使用 props 值（非强制150）', () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, gapX: 80, gapY: 60 },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('gap')).toEqual([80, 60])
    })
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 场景 4: 空值防御
  // ═══════════════════════════════════════════════════════════════════════════
  describe('场景4: 空值防御', () => {
    it('userStore.info 为空对象 {} 时不报错', () => {
      mockUserInfo.value = {} as unknown as { roles: string[] }
      mockWatermarkVisible.value = false
      expect(() => {
        mount(ArtWatermark, { global: makeGlobal() })
      }).not.toThrow()
    })

    it('userStore.info 为空对象时水印不显示（非R_USER行为）', () => {
      mockUserInfo.value = {} as unknown as { roles: string[] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })

    it('userStore.info.roles 为 undefined 时不报错', () => {
      mockUserInfo.value = { roles: undefined as unknown as string[] }
      mockWatermarkVisible.value = false
      expect(() => {
        mount(ArtWatermark, { global: makeGlobal() })
      }).not.toThrow()
    })

    it('userStore.info.roles 为 null 时不报错', () => {
      mockUserInfo.value = { roles: null as unknown as string[] }
      mockWatermarkVisible.value = false
      expect(() => {
        mount(ArtWatermark, { global: makeGlobal() })
      }).not.toThrow()
    })

    it('userStore.info.roles 不是数组时不报错', () => {
      mockUserInfo.value = { roles: 'R_USER' as unknown as string[] }
      mockWatermarkVisible.value = false
      expect(() => {
        mount(ArtWatermark, { global: makeGlobal() })
      }).not.toThrow()
    })

    it('userStore.info.roles 是空数组时行为等同于非R_USER', () => {
      mockUserInfo.value = { roles: [] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })
  })

  // ═══════════════════════════════════════════════════════════════════════════
  // 场景 5: 响应性 - 用户角色动态变化
  // ═══════════════════════════════════════════════════════════════════════════
  describe('场景5: 响应性 - 角色动态切换', () => {
    it('从非R_USER切换为R_USER后，水印强制显示', async () => {
      // 初始: R_SUPER, watermarkVisible=false
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(false)

      // 切换为 R_USER
      mockUserInfo.value = { roles: ['R_USER'] }
      await nextTick()
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('从R_USER切换为非R_USER后，水印恢复跟随设置', async () => {
      // 初始: R_USER, watermarkVisible=false → 水印显示
      mockUserInfo.value = { roles: ['R_USER'] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(true)

      // 切换为 R_SUPER, watermarkVisible 仍为 false
      mockUserInfo.value = { roles: ['R_SUPER'] }
      await nextTick()
      expect(wrapper.find('.fixed').exists()).toBe(false)
    })

    it('R_USER时动态修改watermarkVisible不影响水印显示', async () => {
      mockUserInfo.value = { roles: ['R_USER'] }
      mockWatermarkVisible.value = false
      const wrapper = mount(ArtWatermark, { global: makeGlobal() })
      expect(wrapper.find('.fixed').exists()).toBe(true)

      // watermarkVisible 变为 false 后仍然显示
      mockWatermarkVisible.value = false
      await nextTick()
      expect(wrapper.find('.fixed').exists()).toBe(true)

      // watermarkVisible 变为 true 也显示
      mockWatermarkVisible.value = true
      await nextTick()
      expect(wrapper.find('.fixed').exists()).toBe(true)
    })

    it('R_USER角色动态变化时水印内容也动态切换', async () => {
      mockUserInfo.value = { roles: ['R_SUPER'] }
      mockWatermarkVisible.value = true
      const wrapper = mount(ArtWatermark, {
        props: { visible: true, content: '普通水印' },
        global: makeGlobal()
      })
      const elWatermark = wrapper.findComponent(elGlobalStubs.ElWatermark)
      expect(elWatermark.props('content')).toBe('普通水印')

      // 切换为 R_USER → 内容应变为强制文案
      mockUserInfo.value = { roles: ['R_USER'] }
      await nextTick()
      expect(elWatermark.props('content')).toBe('仅供个人学习使用，严禁商业目的')
    })
  })
})
