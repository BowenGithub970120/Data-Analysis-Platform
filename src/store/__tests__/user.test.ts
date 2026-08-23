/**
 * user Store 行为测试
 *
 * user store 是 thin wrapper，实际逻辑在 @/logic/useUserLogic。
 * 测试验证：store 正确代理了 logic 层的 state 和 actions。
 *
 * 修复 mock hoisting：vi.mock 工厂被提升到文件顶部，不能引用顶层 const 变量。
 * 使用 vi.hoisted 创建共享容器 M，在异步 mock 工厂内创建 ref/computed/vi.fn，
 * 工厂执行时（模块导入触发）填充 M，之后在模块体中解构获取引用。
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

// ── vi.hoisted: 共享容器（在所有 import 之前执行）──
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
const M = vi.hoisted(() => ({}) as Record<string, any>)

// ── Mock useUserLogic ─────────────────────────────────────────────────────────
vi.mock('@/logic/useUserLogic', async () => {
  const { ref, computed } = await import('vue')

  M.mockIsLogin = ref(false)
  M.mockLanguage = ref('zh')
  M.mockIsLock = ref(false)
  M.mockLockPassword = ref('')
  M.mockInfo = ref<Record<string, unknown>>({})
  M.mockSearchHistory = ref<string[]>([])
  M.mockDictMap = ref<Record<string, unknown>>({})
  M.mockButtonPermissions = ref<string[]>([])

  M.mockGetDictMap = vi.fn()
  M.mockGetUserInfo = vi.fn()
  M.mockGetSettingState = computed(() => ({}))
  M.mockGetWorktabState = computed(() => ({}))
  M.mockGetDictLabelByValue = vi.fn()
  M.mockSetDictMap = vi.fn()
  M.mockClearDictCache = vi.fn()
  M.mockSetButtonPermissions = vi.fn()
  M.mockSetUserInfo = vi.fn()
  M.mockSetLoginStatus = vi.fn()
  M.mockSetLanguage = vi.fn()
  M.mockSetSearchHistory = vi.fn()
  M.mockSetLockStatus = vi.fn()
  M.mockSetLockPassword = vi.fn()
  M.mockLogOut = vi.fn()
  M.mockCheckAndClearWorkTabs = vi.fn()
  M.mockFetchUserInfo = vi.fn()
  M.mockFetchDictList = vi.fn()
  M.mockFetchButtonPermissions = vi.fn()

  return {
    language: M.mockLanguage,
    isLogin: M.mockIsLogin,
    isLock: M.mockIsLock,
    lockPassword: M.mockLockPassword,
    info: M.mockInfo,
    searchHistory: M.mockSearchHistory,
    dictMap: M.mockDictMap,
    buttonPermissions: M.mockButtonPermissions,
    getDictMap: M.mockGetDictMap,
    getUserInfo: M.mockGetUserInfo,
    getSettingState: M.mockGetSettingState,
    getWorktabState: M.mockGetWorktabState,
    getDictLabelByValue: M.mockGetDictLabelByValue,
    setDictMap: M.mockSetDictMap,
    clearDictCache: M.mockClearDictCache,
    setButtonPermissions: M.mockSetButtonPermissions,
    setUserInfo: M.mockSetUserInfo,
    setLoginStatus: M.mockSetLoginStatus,
    setLanguage: M.mockSetLanguage,
    setSearchHistory: M.mockSetSearchHistory,
    setLockStatus: M.mockSetLockStatus,
    setLockPassword: M.mockSetLockPassword,
    logOut: M.mockLogOut,
    checkAndClearWorkTabs: M.mockCheckAndClearWorkTabs,
    fetchUserInfo: M.mockFetchUserInfo,
    fetchDictList: M.mockFetchDictList,
    fetchButtonPermissions: M.mockFetchButtonPermissions
  }
})

import { useUserStore } from '@/store/modules/user'

// ── 从容器解构 mock 引用（import 触发 mock 工厂后 M 已填充）──
const {
  mockIsLogin,
  mockLanguage,
  mockIsLock,
  mockLockPassword,
  mockInfo,
  mockSearchHistory,
  mockDictMap,
  mockButtonPermissions,
  _mockGetDictMap,
  mockGetUserInfo,
  _mockGetSettingState,
  _mockGetWorktabState,
  mockGetDictLabelByValue,
  mockSetDictMap,
  mockClearDictCache,
  mockSetButtonPermissions,
  mockSetUserInfo,
  mockSetLoginStatus,
  _mockSetLanguage,
  mockSetSearchHistory,
  mockSetLockStatus,
  mockSetLockPassword,
  mockLogOut,
  mockCheckAndClearWorkTabs,
  mockFetchUserInfo,
  mockFetchDictList,
  mockFetchButtonPermissions
} = M

describe('useUserStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()

    // 重置状态
    mockIsLogin.value = false
    mockLanguage.value = 'zh'
    mockIsLock.value = false
    mockLockPassword.value = ''
    mockInfo.value = {}
    mockSearchHistory.value = []
    mockDictMap.value = {}
    mockButtonPermissions.value = []
  })

  describe('Store 基础', () => {
    it('应正确创建 store 实例', () => {
      const store = useUserStore()
      expect(store).toBeDefined()
    })

    it('store.$id 应为 userStore', () => {
      const store = useUserStore()
      expect(store.$id).toBe('userStore')
    })
  })

  describe('初始 state（代理 logic 层）', () => {
    it('isLogin 默认 false', () => {
      const store = useUserStore()
      expect(store.isLogin).toBe(false)
    })

    it('language 默认 zh', () => {
      const store = useUserStore()
      expect(store.language).toBe('zh')
    })

    it('isLock 默认 false', () => {
      const store = useUserStore()
      expect(store.isLock).toBe(false)
    })

    it('lockPassword 默认空字符串', () => {
      const store = useUserStore()
      expect(store.lockPassword).toBe('')
    })

    it('info 默认空对象', () => {
      const store = useUserStore()
      expect(store.info).toEqual({})
    })

    it('searchHistory 默认空数组', () => {
      const store = useUserStore()
      expect(store.searchHistory).toEqual([])
    })

    it('dictMap 默认空对象', () => {
      const store = useUserStore()
      expect(store.dictMap).toEqual({})
    })

    it('buttonPermissions 默认空数组', () => {
      const store = useUserStore()
      expect(store.buttonPermissions).toEqual([])
    })
  })

  describe('actions 代理', () => {
    it('调用 setLoginStatus 应代理到 mock', () => {
      const store = useUserStore()
      store.setLoginStatus(true)
      expect(mockSetLoginStatus).toHaveBeenCalledWith(true)
    })

    it('调用 setLockStatus 应代理到 mock', () => {
      const store = useUserStore()
      store.setLockStatus(true)
      expect(mockSetLockStatus).toHaveBeenCalledWith(true)
    })

    it('调用 setLockPassword 应代理到 mock', () => {
      const store = useUserStore()
      store.setLockPassword('1234')
      expect(mockSetLockPassword).toHaveBeenCalledWith('1234')
    })

    it('调用 setSearchHistory 应代理到 mock', () => {
      const store = useUserStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.setSearchHistory([{ path: '搜索词1' } as any])
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(mockSetSearchHistory).toHaveBeenCalledWith([{ path: '搜索词1' } as any])
    })

    it('调用 logOut 应代理到 mock', () => {
      const store = useUserStore()
      store.logOut()
      expect(mockLogOut).toHaveBeenCalled()
    })

    it('调用 checkAndClearWorkTabs 应代理到 mock', () => {
      const store = useUserStore()
      store.checkAndClearWorkTabs()
      expect(mockCheckAndClearWorkTabs).toHaveBeenCalled()
    })

    it('调用 fetchUserInfo 应代理到 mock', () => {
      const store = useUserStore()
      store.fetchUserInfo()
      expect(mockFetchUserInfo).toHaveBeenCalled()
    })

    it('调用 fetchDictList 应代理到 mock', () => {
      const store = useUserStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(store.fetchDictList as any)('type_code')
      expect(mockFetchDictList).toHaveBeenCalledWith('type_code')
    })

    it('调用 fetchButtonPermissions 应代理到 mock', () => {
      const store = useUserStore()
      store.fetchButtonPermissions()
      expect(mockFetchButtonPermissions).toHaveBeenCalled()
    })

    it('调用 setDictMap 应代理到 mock', () => {
      const store = useUserStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.setDictMap({ key: 'val' as any })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(mockSetDictMap).toHaveBeenCalledWith({ key: 'val' as any })
    })

    it('调用 clearDictCache 应代理到 mock', () => {
      const store = useUserStore()
      store.clearDictCache()
      expect(mockClearDictCache).toHaveBeenCalled()
    })

    it('调用 setButtonPermissions 应代理到 mock', () => {
      const store = useUserStore()
      store.setButtonPermissions(['btn1', 'btn2'])
      expect(mockSetButtonPermissions).toHaveBeenCalledWith(['btn1', 'btn2'])
    })

    it('调用 setUserInfo 应代理到 mock', () => {
      const store = useUserStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const userData = { name: 'test', id: '1' } as any
      store.setUserInfo(userData)
      expect(mockSetUserInfo).toHaveBeenCalledWith(userData)
    })
  })

  describe('getters/计算属性代理', () => {
    it('getUserInfo 应代理到 mock', () => {
      const store = useUserStore()
      expect(store.getUserInfo).toBeDefined()
      expect(mockGetUserInfo).toBeDefined()
    })

    it('getSettingState 可访问', () => {
      const store = useUserStore()
      expect(store.getSettingState).toEqual({})
    })

    it('getWorktabState 可访问', () => {
      const store = useUserStore()
      expect(store.getWorktabState).toEqual({})
    })

    it('getDictLabelByValue 可调用', () => {
      const store = useUserStore()
      store.getDictLabelByValue('dictType', 'val')
      expect(mockGetDictLabelByValue).toHaveBeenCalledWith('dictType', 'val')
    })

    it('getDictMap 可访问', () => {
      const store = useUserStore()
      expect(store.getDictMap).toBeDefined()
    })
  })
})
