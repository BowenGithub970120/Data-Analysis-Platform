/**
 * quant-exchange Store 行为测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

const mockListAccounts = vi.fn()
const mockCreateAccount = vi.fn()
const mockDeleteAccount = vi.fn()
const mockTestConnection = vi.fn()
const mockGetPositions = vi.fn()

vi.mock('@/utils/logger', () => ({
  log: vi.fn(),
  warn: vi.fn(),
  error: vi.fn()
}))
vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElNotification: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElLoading: { service: vi.fn(() => ({ close: vi.fn() })) }
}))
vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', query: {} } },
    getRoutes: vi.fn(() => []),
    hasRoute: vi.fn(() => false)
  }
}))

vi.mock('@/repositories/quant-exchange', () => ({
  useQuantExchangeRepository: () => ({
    listAccounts: mockListAccounts,
    createAccount: mockCreateAccount,
    deleteAccount: mockDeleteAccount,
    testConnection: mockTestConnection,
    getPositions: mockGetPositions
  })
}))

describe('useQuantExchangeStore', () => {
  let store: ReturnType<(typeof import('@/store/modules/quant-exchange'))['useQuantExchangeStore']> // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法

  beforeEach(async () => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
    mockListAccounts.mockResolvedValue([])
    mockCreateAccount.mockResolvedValue(undefined)
    mockDeleteAccount.mockResolvedValue(undefined)
    mockTestConnection.mockResolvedValue({ connected: true })
    mockGetPositions.mockResolvedValue([])

    const { useQuantExchangeStore } = await import('@/store/modules/quant-exchange')
    store = useQuantExchangeStore()
  })

  describe('initial state', () => {
    it('should have empty accounts array', () => {
      expect(store.accounts).toEqual([])
    })

    it('should have empty positions object', () => {
      expect(store.positions).toEqual({})
    })

    it('should have loading as false', () => {
      expect(store.loading).toBe(false)
    })
  })

  describe('fetchAccounts', () => {
    it('should load accounts into state', async () => {
      const accounts = [{ id: '1', name: 'Account 1', exchange: 'xtp' }]
      mockListAccounts.mockResolvedValue(accounts)

      await store.fetchAccounts()

      expect(store.accounts).toEqual(accounts)
      expect(store.loading).toBe(false)
    })

    it('should set empty accounts on error', async () => {
      store.accounts = [{ id: 'existing' }]
      mockListAccounts.mockRejectedValue(new Error('API Error'))

      await store.fetchAccounts()

      expect(store.accounts).toEqual([])
      expect(store.loading).toBe(false)
    })
  })

  describe('addAccount', () => {
    it('should create account and refresh list', async () => {
      const accounts = [{ id: '1', name: 'New Account' }]
      mockListAccounts.mockResolvedValue(accounts)

      await store.addAccount({ name: 'New Account', exchange: 'xtp' })

      expect(mockCreateAccount).toHaveBeenCalledWith({ name: 'New Account', exchange: 'xtp' })
      expect(store.loading).toBe(false)
    })

    it('should handle create failure gracefully', async () => {
      mockCreateAccount.mockRejectedValue(new Error('Create failed'))
      mockListAccounts.mockResolvedValue([])

      // addAccount 无 try/catch 包裹 createAccount，错误会向上抛出
      await expect(store.addAccount({ name: 'Fail' })).rejects.toThrow('Create failed')
      // finally 块仍会执行，loading 被重置为 false
      expect(store.loading).toBe(false)
    })
  })

  describe('removeAccount', () => {
    it('should delete account and remove from local state', async () => {
      store.accounts = [{ id: '1' }, { id: '2' }]

      await store.removeAccount('1')

      expect(mockDeleteAccount).toHaveBeenCalledWith('1')
      expect(store.accounts).toEqual([{ id: '2' }])
    })
  })

  describe('testConnection', () => {
    it('should test connection successfully', async () => {
      mockTestConnection.mockResolvedValue({ success: true })

      const result = await store.testConnection('acc-1')

      expect(mockTestConnection).toHaveBeenCalledWith('acc-1')
      expect(result).toEqual({ success: true })
    })

    it('should return null on test failure', async () => {
      mockTestConnection.mockRejectedValue(new Error('连接失败'))

      const result = await store.testConnection('acc-1')

      expect(result).toBeNull()
    })
  })

  describe('fetchPositions', () => {
    it('should load positions for an account', async () => {
      const positions = [{ symbol: '000001.SZ', quantity: 100 }]
      mockGetPositions.mockResolvedValue(positions)

      await store.fetchPositions('acc-1')

      expect(mockGetPositions).toHaveBeenCalledWith('acc-1')
      expect(store.positions['acc-1']).toEqual(positions)
    })

    it('should set empty positions on error', async () => {
      mockGetPositions.mockRejectedValue(new Error('Failed'))
      store.positions['acc-1'] = [{ symbol: 'old' }]

      await store.fetchPositions('acc-1')

      expect(store.positions['acc-1']).toEqual([])
    })
  })
})
