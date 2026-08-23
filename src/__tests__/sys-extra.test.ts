/**
 * sys-extra.test.ts
 * 覆盖 sys/console.ts 和 sys/index.ts
 * 不与已有的 mittBus.test.ts、sys-upgrade.test.ts 重复
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── mock 依赖（使用 vi.hoisted 确保 mock 变量在 factory 中可用）────────
const { mockElNotification, mockLogOut, mockStorageConfig } = vi.hoisted(() => ({
  mockElNotification: vi.fn(),
  mockLogOut: vi.fn(),
  mockStorageConfig: {
    VERSION_KEY: 'app_version',
    CURRENT_VERSION: '2.0.0',
    SKIP_UPGRADE_VERSION: '0.0.0',
    UPGRADE_DELAY: 2000,
    generateStorageKey: (suffix: string) => `app_${suffix}`,
    isVersionedKey: (key: string) => key.startsWith('app_'),
    isCurrentVersionKey: (key: string) => key === 'app_2.0.0'
  }
}))

// element-plus notification
vi.mock('@/utils/element', () => ({
  ElNotification: mockElNotification
}))

// user store
vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({ logOut: mockLogOut })
}))

// storage config
vi.mock('@/utils/storage/storage-config', () => ({
  StorageConfig: mockStorageConfig
}))

// ── 导入被测模块 ────────────────────────────────────────────
import * as sysIndex from '@/utils/sys/index'
import { systemUpgrade } from '@/utils/sys/upgrade'

// ── sys/console.ts ──────────────────────────────────────────

describe('utils/sys/console', () => {
  it('模块应仅包含预留注释（无导出）', async () => {
    // console.ts 是空模块（仅注释），动态导入验证不报错
    const mod = await import('@/utils/sys/console')
    expect(Object.keys(mod).length).toBe(0)
  })
})

// ── sys/index.ts barrel 导出 ─────────────────────────────────

describe('utils/sys/index (barrel export)', () => {
  it('应导出 upgrade 模块的 systemUpgrade', () => {
    expect(sysIndex.systemUpgrade).toBeDefined()
    expect(typeof sysIndex.systemUpgrade).toBe('function')
  })

  it('应导出 mittBus（默认导出）', () => {
    expect(sysIndex.mittBus).toBeDefined()
    expect(sysIndex.mittBus.all).toBeDefined() // mitt 实例有 .all Map
    expect(typeof sysIndex.mittBus.on).toBe('function')
    expect(typeof sysIndex.mittBus.emit).toBe('function')
    expect(typeof sysIndex.mittBus.off).toBe('function')
  })
})

// ── sys/upgrade.ts 补充测试 ──────────────────────────────────

describe('utils/sys/upgrade - extra cases', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('首次访问（无 storedVersion）应设置当前版本', async () => {
    await systemUpgrade()
    expect(localStorage.getItem('app_version')).toBe('2.0.0')
  })

  it('版本相同时应跳过升级', async () => {
    localStorage.setItem('app_version', '2.0.0')
    await systemUpgrade()
    // 不应触发通知
    expect(mockElNotification).not.toHaveBeenCalled()
  })

  it('SKIP_UPGRADE_VERSION 等于 CURRENT_VERSION 时应跳过', async () => {
    // 临时修改 mock
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    ;(mockStorageConfig as any).SKIP_UPGRADE_VERSION = '2.0.0'
    localStorage.setItem('app_version', '1.0.0')
    await systemUpgrade()
    expect(mockElNotification).not.toHaveBeenCalled()
    // 恢复
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    ;(mockStorageConfig as any).SKIP_UPGRADE_VERSION = '0.0.0'
  })

  it('有旧版本数据但 upgradeLogList 为空时仅更新版本号', async () => {
    localStorage.setItem('app_version', '1.0.0')
    // 模拟旧版本存储
    localStorage.setItem('app_1.0.0-data', 'old-data')

    await systemUpgrade()

    // 升级日志为空 → 不发通知
    expect(mockElNotification).not.toHaveBeenCalled()
  })

  it('有旧版本存储时应进入升级流程', async () => {
    localStorage.setItem('app_version', '1.0.0')
    // 模拟旧版本存储键（带 - 分隔符）
    localStorage.setItem('app_1.0.0-data', 'old-data')

    // upgradeLogList 为空，executeUpgrade 会直接 return，不发通知
    await systemUpgrade()
    // 升级流程通过 setTimeout 延迟执行，不立即更新版本号
    expect(mockElNotification).not.toHaveBeenCalled()
  })
})

// ── mittBus 通过 barrel 导出的功能验证 ───────────────────────

describe('mittBus via sys/index barrel', () => {
  beforeEach(() => {
    sysIndex.mittBus.all.clear()
  })

  it('应能正常订阅和触发事件', () => {
    const fn = vi.fn()
    sysIndex.mittBus.on('openSetting', fn)
    sysIndex.mittBus.emit('openSetting')
    expect(fn).toHaveBeenCalledOnce()
  })

  it('triggerFireworks 事件应传递参数', () => {
    const fn = vi.fn()
    sysIndex.mittBus.on('triggerFireworks', fn)
    sysIndex.mittBus.emit('triggerFireworks', 'test-url')
    expect(fn).toHaveBeenCalledWith('test-url')
  })

  it('off 应正确取消订阅', () => {
    const fn = vi.fn()
    sysIndex.mittBus.on('openChat', fn)
    sysIndex.mittBus.off('openChat', fn)
    sysIndex.mittBus.emit('openChat')
    expect(fn).not.toHaveBeenCalled()
  })
})
