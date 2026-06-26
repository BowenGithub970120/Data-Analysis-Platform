/**
 * user Store 行为测试
 *
 * user store 是 thin wrapper，实际逻辑在 @/logic/useUserLogic。
 * 测试验证：store 正确代理了 logic 层的 state 和 actions。
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { ref, computed } from 'vue'

// ── Mock useUserLogic ─────────────────────────────────────────────────────────
const mockIsLogin = ref(false)
const mockLanguage = ref('zh')
const mockIsLock = ref(false)
const mockLockPassword = ref('')
const mockInfo = ref<Record<string, unknown>>({})
const mockSearchHistory = ref<string[]>([])
const mockDictMap = ref<Record<string, unknown>>({})
const mockButtonPermissions = ref<string[]>([])

const mockGetDictMap = vi.fn()
const mockGetUserInfo = vi.fn()
const mockGetSettingState = computed(() => ({}))
const mockGetWorktabState = computed(() => ({}))
const mockGetDictLabelByValue = vi.fn()
const mockSetDictMap = vi.fn()
const mockClearDictCache = vi.fn()
const mockSetButtonPermissions = vi.fn()
const mockSetUserInfo = vi.fn()
const mockSetLoginStatus = vi.fn()
const mockSetLanguage = vi.fn()
const mockSetSearchHistory = vi.fn()
const mockSetLockStatus = vi.fn()
const mockSetLockPassword = vi.fn()
const mockLogOut = vi.fn()
const mockCheckAndClearWorkTabs = vi.fn()
const mockFetchUserInfo = vi.fn()
const mockFetchDictList = vi.fn()
const mockFetchButtonPermissions = vi.fn()

vi.mock('@/logic/useUserLogic', () => ({
  language: mockLanguage,
  isLogin: mockIsLogin,
  isLock: mockIsLock,
  lockPassword: mockLockPassword,
  info: mockInfo,
  searchHistory: mockSearchHistory,
  dictMap: mockDictMap,
  buttonPermissions: mockButtonPermissions,
  getDictMap: mockGetDictMap,
  getUserInfo: mockGetUserInfo,
  getSettingState: mockGetSettingState,
  getWorktabState: mockGetWorktabState,
  getDictLabelByValue: mockGetDictLabelByValue,
  setDictMap: mockSetDictMap,
  clearDictCache: mockClearDictCache,
  setButtonPermissions: mockSetButtonPermissions,
  setUserInfo: mockSetUserInfo,
  setLoginStatus: mockSetLoginStatus,
  setLanguage: mockSetLanguage,
  setSearchHistory: mockSetSearchHistory,
  setLockStatus: mockSetLockStatus,
  setLockPassword: mockSetLockPassword,
  logOut: mockLogOut,
  checkAndClearWorkTabs: mockCheckAndClearWorkTabs,
  fetchUserInfo: mockFetchUserInfo,
  fetchDictList: mockFetchDictList,
  fetchButtonPermissions: mockFetchButtonPermissions
}))

import { useUserStore } from '@/store/modules/user'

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
      store.setSearchHistory([{ path: '搜索词1' } as any])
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
      store.setDictMap({ key: 'val' as any })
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
