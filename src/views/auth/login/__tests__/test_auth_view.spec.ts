/**
 * auth/login 模块视图冒烟测试
 * 验证 Login 组件可以挂载，不测试复杂交互
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import { computed, ref, reactive, watch, onMounted, nextTick } from 'vue'

// ── Stub auto-imported Vue globals (vitest globals:true doesn't cover auto-import) ─
vi.stubGlobal('ref', ref)
vi.stubGlobal('reactive', reactive)
vi.stubGlobal('computed', computed)
vi.stubGlobal('watch', watch)
vi.stubGlobal('onMounted', onMounted)
vi.stubGlobal('nextTick', nextTick)
vi.stubGlobal('storeToRefs', (store: Record<string, unknown>) => {
  const refs: Record<string, unknown> = {}
  for (const key of Object.keys(store)) {
    refs[key] = computed(() => (store as Record<string, unknown>)[key])
  }
  return refs
})

// ── Mock @/hooks ──────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useSupabase: () => ({ supabase: null })
}))

// ── Mock stores (must provide storeToRefs-like behaviour) ─────────────────────
const mockIsDark = ref(false)

vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({
    setLoginStatus: vi.fn(),
    fetchUserInfo: vi.fn(),
    fetchDictList: vi.fn(),
    fetchButtonPermissions: vi.fn()
  })
}))

vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ isDark: mockIsDark })
}))

// ── Mock i18n ─────────────────────────────────────────────────────────────────
const mockT = vi.fn((key: string) => key)
vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: mockT,
    locale: ref('zh')
  }),
  createI18n: () => ({
    global: {
      t: mockT,
      locale: { value: 'zh' }
    },
    install: vi.fn()
  })
}))

// ── Mock API ──────────────────────────────────────────────────────────────────
vi.mock('@/api/auth', () => ({
  login: vi.fn(),
  isNetworkError: vi.fn(() => false),
  getAuthErrorMessage: vi.fn(() => '登录失败')
}))

// ── Mock preload routes ───────────────────────────────────────────────────────
vi.mock('@/utils/navigation/preload', () => ({
  preloadRoutes: vi.fn(async () => {})
}))

// ── Mock element-plus 服务 ────────────────────────────────────────────────────
vi.mock('@/utils/element', () => ({
  ElNotification: vi.fn(),
  ElMessage: vi.fn(),
  ElMessageBox: vi.fn(),
  HttpError: class HttpError extends Error {
    constructor(message: string) {
      super(message)
      this.name = 'HttpError'
    }
  }
}))

// ── Stub auto-imported globals ────────────────────────────────────────────────
vi.stubGlobal('ElMessage', { error: vi.fn(), success: vi.fn(), warning: vi.fn() })
vi.stubGlobal('ElNotification', vi.fn())
vi.stubGlobal('ElMessageBox', { confirm: vi.fn(), alert: vi.fn() })
vi.stubGlobal('ElLoading', { service: vi.fn(() => ({ close: vi.fn() })) })

// ── Mock router ───────────────────────────────────────────────────────────────
const mockPush = vi.fn()
const mockRoute = {
  query: {},
  params: {},
  path: '/login',
  name: 'Login'
}

const mockUseRouter = () => ({
  push: mockPush,
  replace: vi.fn(),
  currentRoute: { value: mockRoute }
})
const mockUseRoute = () => mockRoute

vi.mock('vue-router', () => ({
  useRouter: mockUseRouter,
  useRoute: mockUseRoute,
  createRouter: vi.fn(() => ({
    install: vi.fn(),
    push: vi.fn(),
    replace: vi.fn()
  })),
  createWebHistory: vi.fn(() => ({}))
}))

// Stub auto-imported router functions
vi.stubGlobal('useRouter', mockUseRouter)
vi.stubGlobal('useRoute', mockUseRoute)

// ── Mock Config ───────────────────────────────────────────────────────────────
vi.mock('@/config', () => ({
  default: {
    systemInfo: { name: 'DataAnalysis' }
  }
}))

// ── Mock 子组件（避免复杂渲染）────────────────────────────────────────────────
// Use stubGlobal for component mocks since these are auto-imported
vi.mock('@/components/core/views/login/LoginParticlesBg.vue', () => ({
  default: {
    template: '<div class="mock-particles-bg"></div>',
    name: 'LoginParticlesBg'
  }
}))
vi.mock('@/components/core/views/login/AuthTopBar.vue', () => ({
  default: {
    template: '<div class="mock-auth-topbar"></div>',
    name: 'AuthTopBar'
  }
}))
vi.mock('@/components/core/forms/art-drag-verify/index.vue', () => ({
  default: {
    template: '<div class="mock-drag-verify"></div>',
    name: 'ArtDragVerify',
    props: ['text', 'textColor', 'successText', 'progressBarBg', 'background'],
    methods: { reset: vi.fn() }
  }
}))

// ── Import after mocks ────────────────────────────────────────────────────────
import Login from '@/views/auth/login/index.vue'

// Common element-plus stubs
const elementStubs = {
  RouterLink: { template: '<a><slot /></a>', props: ['to'] },
  ElForm: { template: '<form><slot /></form>', props: ['model', 'rules', 'ref'] },
  ElFormItem: { template: '<div><slot /></div>', props: ['prop'] },
  ElInput: {
    template: '<input />',
    props: ['modelValue', 'placeholder', 'type', 'autocomplete', 'showPassword']
  },
  ElButton: {
    template: '<button><slot /></button>',
    props: ['type', 'loading', 'class', 'circle']
  },
  ElSelect: { template: '<select><slot /></select>', props: ['modelValue'] },
  ElOption: { template: '<option><slot /></option>', props: ['key', 'label', 'value'] }
}

describe('auth/login', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('Login 组件', () => {
    it('应该可以挂载（不抛异常）', () => {
      const wrapper = mount(Login, {
        global: {
          stubs: elementStubs,
          mocks: {
            $t: mockT
          }
        }
      })
      expect(wrapper.exists()).toBe(true)
    })

    it('应该包含登录表单元素', () => {
      const wrapper = mount(Login, {
        global: {
          stubs: elementStubs,
          mocks: {
            $t: mockT
          }
        }
      })

      const html = wrapper.html()
      expect(html).toContain('login.title')
      expect(html).toContain('login.subTitle')
    })
  })
})
