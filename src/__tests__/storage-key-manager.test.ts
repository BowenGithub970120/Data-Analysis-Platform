/**
 * StorageKeyManager 测试
 * 使用 vi.hoisted() 确保 mock 在 vi.mock 工厂函数中可用
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

const { mockGenerateStorageKey, mockCreateKeyPattern } = vi.hoisted(() => {
  return {
    mockGenerateStorageKey: vi.fn(),
    mockCreateKeyPattern: vi.fn()
  }
})

// D-W2-01：mock 目标从 barrel `@/utils/storage` 改为叶子模块 `@/utils/storage/storage-config`。
// 实现已切断 `storage-key-manager → barrel` 边（barrel → storage.ts → @/router → @/utils/router
// → @/locales 会与 i18n 初始化形成求值循环，使本类在初始化期处于 TDZ）。
// mock 语义不变（仍替换 StorageConfig 的 generateStorageKey / createKeyPattern），
// 与 sys-extra.test.ts / sys-upgrade.test.ts 的既有范式一致。
vi.mock('@/utils/storage/storage-config', () => ({
  StorageConfig: {
    generateStorageKey: mockGenerateStorageKey,
    createKeyPattern: mockCreateKeyPattern
  }
}))

import { StorageKeyManager } from '@/utils/storage/storage-key-manager'

describe('utils/storage/storage-key-manager — StorageKeyManager', () => {
  let manager: StorageKeyManager

  beforeEach(() => {
    vi.clearAllMocks()
    manager = new StorageKeyManager()
    localStorage.clear()

    // 默认 mock 行为
    mockGenerateStorageKey.mockReturnValue('app_v1_myStore')
    mockCreateKeyPattern.mockReturnValue({
      test: (key: string) => /^app_v\d+_myStore$/.test(key)
    })
  })

  afterEach(() => {
    localStorage.clear()
  })

  describe('getStorageKey — 当前版本有数据', () => {
    it('应直接返回当前版本 key', () => {
      localStorage.setItem('app_v1_myStore', 'some-data')
      mockGenerateStorageKey.mockReturnValue('app_v1_myStore')

      const result = manager.getStorageKey('myStore')
      expect(result).toBe('app_v1_myStore')
      expect(mockGenerateStorageKey).toHaveBeenCalledWith('myStore')
    })

    it('不应触发迁移（不调用 setItem）', () => {
      localStorage.setItem('app_v1_myStore', 'data')
      const setItemSpy = vi.spyOn(localStorage, 'setItem')

      manager.getStorageKey('myStore')
      expect(setItemSpy).not.toHaveBeenCalled()
      setItemSpy.mockRestore()
    })
  })

  describe('getStorageKey — 当前版本无数据，存在旧版本', () => {
    it('应找到旧版本 key 并迁移', () => {
      mockGenerateStorageKey.mockReturnValue('app_v2_myStore')
      localStorage.setItem('app_v1_myStore', 'old-data')

      mockCreateKeyPattern.mockReturnValue({
        test: (key: string) => key === 'app_v1_myStore'
      })

      const result = manager.getStorageKey('myStore')
      expect(result).toBe('app_v2_myStore')
      expect(localStorage.getItem('app_v2_myStore')).toBe('old-data')
    })
  })

  describe('getStorageKey — 无任何版本有数据', () => {
    it('应返回当前版本 key（即使无数据）', () => {
      mockGenerateStorageKey.mockReturnValue('app_v1_empty')
      const result = manager.getStorageKey('empty')
      expect(result).toBe('app_v1_empty')
      expect(localStorage.getItem('app_v1_empty')).toBeNull()
    })
  })

  describe('migrateData — 错误处理', () => {
    it('当 localStorage.setItem 抛异常时应静默失败', () => {
      localStorage.setItem('app_v1_E', 'data')
      mockGenerateStorageKey.mockReturnValue('app_v2_E')
      mockCreateKeyPattern.mockReturnValue({ test: () => true })

      const setItemSpy = vi.spyOn(localStorage, 'setItem').mockImplementation(() => {
        throw new Error('QuotaExceeded')
      })
      const consoleWarn = vi.spyOn(console, 'warn').mockImplementation(() => {})

      expect(() => manager.getStorageKey('E')).not.toThrow()
      // 实现经 logger.warn 输出（格式：[App] [时间] WARN, 消息, 错误）
      expect(consoleWarn).toHaveBeenCalledWith(
        expect.any(String),
        expect.stringContaining('[Storage] 数据迁移失败'),
        expect.anything()
      )

      setItemSpy.mockRestore()
      consoleWarn.mockRestore()
    })
  })
})
