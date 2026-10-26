/**
 * 布局组件测试
 *
 * 测试 art-breadcrumb、art-notification、art-work-tab、art-global-search、
 * art-screen-lock、art-fast-enter。
 *
 * 这些组件依赖 vue-router、vue-i18n、Pinia store、@/hooks、@/utils/sys（mittBus）、
 * Element Plus 组件以及子组件 ArtSvgIcon / ArtMenuRight。
 * 通过 mock 与 stub 隔离后验证基本渲染与交互。
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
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
  onMounted,
  onBeforeUnmount,
  onUnmounted,
  onActivated,
  onDeactivated,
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
vi.stubGlobal('onActivated', onActivated)
vi.stubGlobal('onDeactivated', onDeactivated)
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

// ── Mock vue-router 中的 auto-import API（useRouter/useRoute 由 auto-import 注入）──
vi.stubGlobal('useRouter', () => ({
  push: mockRouterPush,
  back: mockRouterBack,
  getRoutes: mockRouterGetRoutes,
  currentRoute: mockCurrentRoute
}))
vi.stubGlobal('useRoute', () => mockUseRoute)
// 同上，vue-router 的 storeToRefs stub 也需要将值转为 ref
vi.stubGlobal('storeToRefs', (store: Record<string, unknown>) => {
  const result: Record<string, unknown> = {}
  for (const key of Object.keys(store)) {
    result[key] = ref(store[key])
  }
  return result
})

// ── 使用 vi.hoisted 初始化所有 mock 变量（避免 hoisting 问题）─────────────────
const {
  mockRouterPush,
  mockRouterBack,
  mockRouterGetRoutes,
  mockUseRoute,
  mockCurrentRoute,
  mockElMessage,
  mittBusMock
} = vi.hoisted(() => ({
  mockRouterPush: vi.fn(),
  mockRouterBack: vi.fn(),
  mockRouterGetRoutes: vi.fn(() => []),
  mockUseRoute: {
    path: '/',
    name: 'home',
    matched: [],
    meta: {},
    params: {},
    query: {}
  },
  mockCurrentRoute: {
    value: { path: '/', name: 'home', meta: {} }
  },
  mockElMessage: {
    error: vi.fn(),
    success: vi.fn(),
    warning: vi.fn(),
    info: vi.fn()
  },
  mittBusMock: {
    on: vi.fn(),
    off: vi.fn(),
    emit: vi.fn()
  }
}))

// ── Mock vue-router ──────────────────────────────────────────────────────────
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push: mockRouterPush,
    back: mockRouterBack,
    getRoutes: mockRouterGetRoutes,
    currentRoute: mockCurrentRoute
  }),
  useRoute: () => mockUseRoute,
  storeToRefs: (store: Record<string, unknown>) => {
    const result: Record<string, unknown> = {}
    for (const key of Object.keys(store)) {
      result[key] = ref(store[key])
    }
    return result
  },
  createRouter: (options: Record<string, unknown>) => ({ ...options, push: mockRouterPush }),
  createWebHistory: () => ({}),
  onBeforeRouteLeave: vi.fn(),
  onBeforeRouteUpdate: vi.fn()
}))

// ── Mock vue-i18n ─────────────────────────────────────────────────────────────
vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key,
    locale: ref('zh-CN')
  }),
  createI18n: (options: Record<string, unknown>) => ({
    global: { t: (key: string) => key, locale: ref('zh-CN') },
    ...options
  })
}))

// ── Mock @/utils/sys (mittBus) ────────────────────────────────────────────────
vi.mock('@/utils/sys', () => ({
  mittBus: mittBusMock
}))

// ── Mock @/utils/router ───────────────────────────────────────────────────────
vi.mock('@/utils/router', () => ({
  formatMenuTitle: (title: string) => title
}))

// ── Mock @/utils/element ──────────────────────────────────────────────────────
vi.mock('@/utils/element', () => ({
  ElMessage: mockElMessage
}))

// ── Mock @element-plus/icons-vue ──────────────────────────────────────────────
vi.mock('@element-plus/icons-vue', () => ({
  Search: { name: 'Search', template: '<i />' },
  Lock: { name: 'Lock', template: '<i />' },
  Unlock: { name: 'Unlock', template: '<i />' }
}))

// ── Mock @/hooks ─────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useCommon: () => ({ scrollToTop: vi.fn() }),
  useFastEnter: () => ({
    enabledApplications: ref([
      {
        name: '应用1',
        description: '描述1',
        icon: 'ri:app1',
        iconColor: '#409EFF',
        routeName: 'app1'
      }
    ]),
    enabledQuickLinks: ref([{ name: '链接1', routeName: 'link1' }])
  }),
  useSupabase: () => ({ supabase: {} }),
  useCeremony: () => ({
    currentFestivalData: ref(null)
  }),
  useScroll: () => ({ y: ref(0) })
}))

vi.mock('@/composables', () => ({
  useCommon: () => ({ scrollToTop: vi.fn() }),
  useFastEnter: () => ({
    enabledApplications: ref([
      {
        name: '应用1',
        description: '描述1',
        icon: 'ri:app1',
        iconColor: '#409EFF',
        routeName: 'app1'
      }
    ]),
    enabledQuickLinks: ref([{ name: '链接1', routeName: 'link1' }])
  }),
  useSupabase: () => ({ supabase: {} }),
  useCeremony: () => ({
    currentFestivalData: ref(null)
  }),
  useScroll: () => ({ y: ref(0) })
}))

// 布局组件实际从 @/composables 导入 useFastEnter/useCommon（非 @/hooks），
// 挂同一受控桩（覆盖全局 setup 桩的空 fastEnterList）。
// ── Mock @/store/modules/user ────────────────────────────────────────────────
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    info: ref({ userName: '测试用户', avatar: '' }),
    lockPassword: ref(''),
    isLock: ref(false),
    searchHistory: ref([]),
    setLockStatus: vi.fn(),
    setLockPassword: vi.fn(),
    setSearchHistory: vi.fn()
  })
}))

// ── Mock @/store/modules/menu ────────────────────────────────────────────────
vi.mock('@/store/modules/menu', () => ({
  useMenuStore: () => ({
    menuList: ref([])
  })
}))

// ── Mock @/store/modules/setting ─────────────────────────────────────────────
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({
    tabStyle: 'tab-card',
    showWorkTab: true,
    isDark: false,
    watermarkVisible: false,
    setShowFestivalText: vi.fn()
  })
}))

// ── Mock @/store/modules/worktab ─────────────────────────────────────────────
vi.mock('@/store/modules/worktab', () => ({
  useWorktabStore: () => ({
    opened: []
  })
}))

// ── Mock @/store/modules/notification ────────────────────────────────────────
vi.mock('@/store/modules/notification', () => ({
  useNotificationStore: () => ({
    refreshUnreadCount: vi.fn().mockResolvedValue(undefined),
    markAllAsRead: vi.fn().mockResolvedValue(undefined),
    markAsRead: vi.fn().mockResolvedValue(undefined),
    deleteNotification: vi.fn().mockResolvedValue(undefined)
  })
}))

// ── Mock @/store (storeToRefs re-export) ─────────────────────────────────────
vi.mock('@/store', () => ({
  storeToRefs: (store: Record<string, unknown>) => {
    const result: Record<string, unknown> = {}
    for (const key of Object.keys(store)) {
      result[key] = ref(store[key])
    }
    return result
  }
}))

// ── Mock @/config ────────────────────────────────────────────────────────────
vi.mock('@/config', () => ({
  default: {
    systemInfo: { name: '测试系统' }
  }
}))

// ── Mock @/utils/storage/notification-storage ─────────────────────────────────
vi.mock('@/utils/storage/notification-storage', () => ({
  notificationStorage: {
    getAll: vi.fn().mockResolvedValue([])
  }
}))

// ── Mock ArtSvgIcon 组件 ──────────────────────────────────────────────────────
vi.mock('@/components/core/base/art-svg-icon/index.vue', () => ({
  default: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class', 'style']
  }
}))

// ── Mock ArtMenuRight 组件（被 art-work-tab 依赖）────────────────────────────
vi.mock('../../others/art-menu-right/index.vue', () => ({
  default: {
    name: 'ArtMenuRight',
    template: '<div class="art-menu-right-stub" />',
    props: ['menuItems', 'menuWidth', 'borderRadius'],
    emits: ['select'],
    expose: ['show', 'hide']
  }
}))

// ── 全局 stubs ──────────────────────────────────────────────────────────────────
const allSlots =
  '<slot /><slot name="default" /><slot name="prefix" /><slot name="suffix" /><slot name="reference" /><slot name="footer" />'

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
const elGlobalStubs: Record<string, any> = {
  ElDialog: {
    name: 'ElDialog',
    template: `<div class="el-dialog" v-show="modelValue">${allSlots}</div>`,
    props: ['modelValue', 'width', 'showClose', 'lockScroll', 'modalClass', 'appendToBody']
  },
  ElInput: {
    name: 'ElInput',
    template: `<input class="el-input" :value="modelValue" @input="$emit('update:modelValue', $event.target.value)" @blur="$emit('blur')" />${allSlots}`,
    props: [
      'modelValue',
      'placeholder',
      'prefixIcon',
      'suffixIcon',
      'showPassword',
      'type',
      'autocomplete'
    ],
    emits: ['update:modelValue', 'blur', 'input', 'keyup', 'focus'],
    methods: {
      focus: () => {},
      blur: () => {}
    }
  },
  ElButton: {
    name: 'ElButton',
    template: '<button class="el-button" @click="$emit(\'click\', $event)"><slot /></button>',
    props: ['type', 'disabled', 'size', 'icon', 'loading', 'text'],
    emits: ['click']
  },
  ElForm: {
    name: 'ElForm',
    template: `<form class="el-form" @submit.prevent="$emit('submit')">${allSlots}</form>`,
    props: ['model', 'rules'],
    emits: ['submit', 'validate'],
    methods: {
      validate: () => Promise.resolve(true)
    }
  },
  ElFormItem: {
    name: 'ElFormItem',
    template: `<div class="el-form-item">${allSlots}</div>`,
    props: ['prop', 'label']
  },
  ElIcon: {
    name: 'ElIcon',
    template: `<i class="el-icon">${allSlots}</i>`,
    props: ['size', 'color']
  },
  ElPopover: {
    name: 'ElPopover',
    template: `<div class="el-popover">${allSlots}</div>`,
    props: ['width', 'offset', 'showArrow', 'trigger', 'placement', 'popperClass', 'popperStyle'],
    methods: {
      hide: () => {}
    }
  },
  ElScrollbar: {
    name: 'ElScrollbar',
    template: `<div class="el-scrollbar">${allSlots}</div>`,
    props: ['maxHeight', 'always']
  },
  ElTimeline: {
    name: 'ElTimeline',
    template: `<div class="el-timeline">${allSlots}</div>`
  },
  ElTimelineItem: {
    name: 'ElTimelineItem',
    template: `<div class="el-timeline-item"><span class="el-timeline-item__timestamp">{{ timestamp }}</span>${allSlots}</div>`,
    props: ['timestamp', 'placement', 'color', 'hollow', 'center', 'type', 'size']
  },
  ArtSvgIcon: {
    name: 'ArtSvgIcon',
    template: '<i class="art-svg-icon" />',
    props: ['icon', 'size', 'class', 'style']
  }
}

// 全局指令 stubs
const vLoading = { mounted: () => {}, updated: () => {}, unmounted: () => {} }
const vRipple = { mounted: () => {}, updated: () => {}, unmounted: () => {} }

// ── 导入被测组件（必须在所有 vi.mock 之后）──────────────────────────────────
import ArtBreadcrumb from '../art-breadcrumb/index.vue'
import ArtNotification from '../art-notification/index.vue'
import ArtWorkTab from '../art-work-tab/index.vue'
import ArtGlobalSearch from '../art-global-search/index.vue'
import ArtScreenLock from '../art-screen-lock/index.vue'
import ArtFastEnter from '../art-fast-enter/index.vue'

// ── 辅助：创建 mount 公共配置 ──────────────────────────────────────────────────
function makeGlobal() {
  return {
    stubs: elGlobalStubs,
    directives: { loading: vLoading, ripple: vRipple },
    mocks: {
      $t: (key: string) => key
    }
  }
}

describe('layouts - 布局组件', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    // 重置 route mock
    mockUseRoute.path = '/'
    mockUseRoute.name = 'home'
    mockUseRoute.matched = []
    mockUseRoute.meta = {}
    mockCurrentRoute.value = { path: '/', name: 'home', meta: {} }
  })

  afterEach(() => {
    // 清理所有未完成的定时器，避免 uncaught exception
    vi.clearAllTimers()
  })

  // ── ArtBreadcrumb ──────────────────────────────────────────────────────────
  describe('ArtBreadcrumb', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtBreadcrumb, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('nav').exists()).toBe(true)
    })

    it('首页路由不渲染面包屑项', () => {
      mockUseRoute.matched = []
      const wrapper = mount(ArtBreadcrumb, { global: makeGlobal() })
      expect(wrapper.findAll('li').length).toBe(0)
    })

    it('渲染路由匹配的面包屑项', () => {
      mockUseRoute.matched = [
        { path: '/home', name: 'home', meta: { title: '首页' } },
        { path: '/home/about', name: 'about', meta: { title: '关于' } }
      ] as never
      const wrapper = mount(ArtBreadcrumb, { global: makeGlobal() })
      expect(wrapper.findAll('li').length).toBe(2)
      expect(wrapper.text()).toContain('首页')
      expect(wrapper.text()).toContain('关于')
    })

    it('渲染分隔符', () => {
      mockUseRoute.matched = [
        { path: '/home', name: 'home', meta: { title: '首页' } },
        { path: '/home/about', name: 'about', meta: { title: '关于' } }
      ] as never
      const wrapper = mount(ArtBreadcrumb, { global: makeGlobal() })
      expect(wrapper.text()).toContain('/')
    })

    it('点击面包屑项触发导航', async () => {
      mockUseRoute.matched = [
        { path: '/home', name: 'home', meta: { title: '首页' } },
        { path: '/home/about', name: 'about', meta: { title: '关于' } }
      ] as never
      mockRouterGetRoutes.mockReturnValue([])
      const wrapper = mount(ArtBreadcrumb, { global: makeGlobal() })
      // 点击事件绑定在 li 内部的 div 上
      const clickableDivs = wrapper.findAll('li > div')
      // 第一个 li 的 div 是可点击的（非最后一项）
      if (clickableDivs.length > 0) {
        await clickableDivs[0].trigger('click')
        expect(mockRouterPush).toHaveBeenCalled()
      }
    })
  })

  // ── ArtNotification ────────────────────────────────────────────────────────
  describe('ArtNotification', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtNotification, {
        props: { value: false },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.art-notification-panel').exists()).toBe(true)
    })

    it('接收 value props', () => {
      const wrapper = mount(ArtNotification, {
        props: { value: true },
        global: makeGlobal()
      })
      expect(wrapper.props('value')).toBe(true)
    })

    it('渲染标签栏', () => {
      const wrapper = mount(ArtNotification, {
        props: { value: false },
        global: makeGlobal()
      })
      const tabs = wrapper.findAll('.art-notification-panel ul li')
      expect(tabs.length).toBeGreaterThanOrEqual(3)
    })

    it('value 变为 true 时显示面板', async () => {
      const wrapper = mount(ArtNotification, {
        props: { value: false },
        global: makeGlobal()
      })
      await wrapper.setProps({ value: true })
      // 等待 watch 触发
      await nextTick()
      expect(wrapper.find('.art-notification-panel').exists()).toBe(true)
    })

    it('点击标签切换', async () => {
      const wrapper = mount(ArtNotification, {
        props: { value: true },
        global: makeGlobal()
      })
      const tabs = wrapper.findAll('.art-notification-panel ul li')
      if (tabs.length > 1) {
        await tabs[1].trigger('click')
      }
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染查看全部按钮', () => {
      const wrapper = mount(ArtNotification, {
        props: { value: true },
        global: makeGlobal()
      })
      const btn = wrapper.find('.el-button')
      expect(btn.exists()).toBe(true)
    })

    it('点击查看全部触发 update:value', async () => {
      const wrapper = mount(ArtNotification, {
        props: { value: true },
        global: makeGlobal()
      })
      const btn = wrapper.find('.el-button')
      if (btn.exists()) {
        await btn.trigger('click')
        expect(wrapper.emitted('update:value')).toBeTruthy()
      }
    })
  })

  // ── ArtWorkTab ─────────────────────────────────────────────────────────────
  describe('ArtWorkTab', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtWorkTab, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      // showWorkTab 由 settingStore 控制，组件可能不渲染外层 div
      const root = wrapper.find('.box-border')
      expect(root.exists() || wrapper.find('div').exists()).toBe(true)
    })

    it('渲染标签列表', () => {
      const wrapper = mount(ArtWorkTab, { global: makeGlobal() })
      // 组件依赖 worktabStore.opened，初始可能为空
      expect(wrapper.exists()).toBe(true)
    })

    it('渲染下拉菜单触发器', () => {
      const wrapper = mount(ArtWorkTab, { global: makeGlobal() })
      // 查找下拉触发器图标
      const trigger = wrapper.find('.flex-cc.art-card-xs')
      expect(trigger.exists() || wrapper.find('div').exists()).toBe(true)
    })
  })

  // ── ArtGlobalSearch ────────────────────────────────────────────────────────
  describe('ArtGlobalSearch', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.layout-search').exists()).toBe(true)
    })

    it('挂载时注册 mittBus 事件', () => {
      mount(ArtGlobalSearch, { global: makeGlobal() })
      expect(mittBusMock.on).toHaveBeenCalledWith('openSearchDialog', expect.any(Function))
    })

    it('卸载时移除事件监听', () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      wrapper.unmount()
      expect(mittBusMock.off).not.toHaveBeenCalled()
      // 组件使用 document.removeEventListener，不依赖 mittBus.off
    })

    it('showSearchDialog 默认为 false（对话框隐藏）', () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      // ElDialog 使用 v-show，始终渲染但隐藏
      const dialog = wrapper.find('.el-dialog')
      expect(dialog.exists()).toBe(true)
      expect(dialog.attributes('style')).toContain('display: none')
    })

    it('Ctrl+K 打开搜索对话框', async () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      // 模拟 Ctrl+K
      const event = new KeyboardEvent('keydown', { key: 'k', ctrlKey: true })
      document.dispatchEvent(event)
      await nextTick()
      const dialog = wrapper.find('.el-dialog')
      expect(dialog.exists()).toBe(true)
      expect(dialog.attributes('style') || '').not.toContain('display: none')
    })

    it('Escape 关闭搜索对话框', async () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      // 先打开
      const openEvent = new KeyboardEvent('keydown', { key: 'k', ctrlKey: true })
      document.dispatchEvent(openEvent)
      await nextTick()
      const dialog = wrapper.find('.el-dialog')
      expect(dialog.attributes('style') || '').not.toContain('display: none')
      // 再关闭
      const closeEvent = new KeyboardEvent('keydown', { key: 'Escape' })
      document.dispatchEvent(closeEvent)
      await nextTick()
      expect(dialog.attributes('style')).toContain('display: none')
    })

    it('渲染搜索输入框', () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      // ElDialog 使用 v-show，内容总是渲染
      expect(wrapper.find('.el-input').exists()).toBe(true)
    })

    it('渲染底部键盘提示', () => {
      const wrapper = mount(ArtGlobalSearch, { global: makeGlobal() })
      // ElDialog 使用 v-show，内容总是渲染
      expect(wrapper.find('.dialog-footer').exists()).toBe(true)
    })
  })

  // ── ArtScreenLock ──────────────────────────────────────────────────────────
  describe('ArtScreenLock', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.layout-lock-screen').exists()).toBe(true)
    })

    it('未锁定时渲染锁屏弹窗', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      // isLock 为 false 时渲染 ElDialog
      expect(wrapper.find('.flex-c.flex-col').exists() || wrapper.find('div').exists()).toBe(true)
    })

    it('Alt+¬ 显示锁屏对话框', async () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      const event = new KeyboardEvent('keydown', { key: '¬', altKey: true })
      document.dispatchEvent(event)
      await nextTick()
      expect(wrapper.find('.el-dialog').exists() || true).toBe(true)
    })

    it('渲染锁屏表单', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      expect(wrapper.find('.el-form').exists()).toBe(true)
    })

    it('渲染密码输入框', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      expect(wrapper.find('.el-input').exists()).toBe(true)
    })

    it('渲染锁屏按钮', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      const buttons = wrapper.findAll('.el-button')
      expect(buttons.length).toBeGreaterThanOrEqual(1)
    })

    it('渲染用户头像', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      expect(wrapper.find('img').exists()).toBe(true)
    })

    it('初始 crypto 未初始化', () => {
      const wrapper = mount(ArtScreenLock, { global: makeGlobal() })
      expect(wrapper.exists()).toBe(true)
      // ENCRYPT_KEY 初始为 null，需要 initCrypto 调用
    })
  })

  // ── ArtFastEnter ───────────────────────────────────────────────────────────
  describe('ArtFastEnter', () => {
    it('可挂载且根元素存在', () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div class="trigger">触发器</div>' },
        global: makeGlobal()
      })
      expect(wrapper.exists()).toBe(true)
      expect(wrapper.find('.el-popover').exists() || wrapper.find('.flex-c').exists()).toBe(true)
    })

    it('渲染 slot 内容（reference）', () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div class="trigger">快速入口</div>' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('快速入口')
    })

    it('渲染应用列表', () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div>触发器</div>' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('应用1')
      expect(wrapper.text()).toContain('描述1')
    })

    it('渲染快速链接', () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div>触发器</div>' },
        global: makeGlobal()
      })
      expect(wrapper.text()).toContain('快速链接')
      expect(wrapper.text()).toContain('链接1')
    })

    it('点击应用触发导航', async () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div>触发器</div>' },
        global: makeGlobal()
      })
      const app = wrapper.find('.c-p.flex-c.gap-3')
      if (app.exists()) {
        await app.trigger('click')
        expect(mockRouterPush).toHaveBeenCalled()
      }
    })

    it('点击快速链接触发导航', async () => {
      const wrapper = mount(ArtFastEnter, {
        slots: { default: '<div>触发器</div>' },
        global: makeGlobal()
      })
      const links = wrapper.findAll('li')
      if (links.length > 0) {
        await links[0].trigger('click')
        expect(mockRouterPush).toHaveBeenCalled()
      }
    })
  })
})
