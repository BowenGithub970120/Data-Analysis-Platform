/**
 * src/hooks 模块测试
 *
 * 覆盖：useBreakpoints, useAppMode, useFastEnter
 *
 * 策略：
 *  - 使用 withSetup 辅助函数在组件上下文中调用 composable
 *  - mock @vueuse/core 的 useWindowSize / usePreferredDark
 *  - mock @/config 的 appConfig
 *  - 验证响应式计算逻辑
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { defineComponent, h, nextTick } from 'vue'
import { mount } from '@vue/test-utils'

// ── mock @vueuse/core + @/config ──────────────────────────────────────────────
// 使用 vi.hoisted 提升 mock 数据，避免 vi.mock 工厂引用未初始化变量
// 在 hoisted 块中使用 require('vue') 创建真正的 ref，确保响应式可用
const { mockWidthRef, mockHeightRef, mockAppConfig } = vi.hoisted(() => {
  const { ref } = require('vue') as typeof import('vue') // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法
  return {
    mockWidthRef: ref(1024),
    mockHeightRef: ref(768),
    mockAppConfig: {
      fastEnter: {
        applications: [
          { name: 'App1', path: '/app1', enabled: true, order: 2 },
          { name: 'App2', path: '/app2', enabled: false, order: 1 },
          { name: 'App3', path: '/app3', enabled: true, order: 1 }
        ],
        quickLinks: [
          { name: 'Link1', path: '/link1', enabled: true, order: 2 },
          { name: 'Link2', path: '/link2', enabled: true, order: 1 },
          { name: 'Link3', path: '/link3', enabled: false, order: 3 }
        ],
        minWidth: 1000
      }
    }
  }
})

vi.mock('@vueuse/core', () => ({
  useWindowSize: vi.fn(() => ({ width: mockWidthRef, height: mockHeightRef })),
  useElementSize: vi.fn(() => ({ width: { value: 0 }, height: { value: 0 } })),
  usePreferredDark: vi.fn(() => ({ value: false }))
}))

vi.mock('@/config', () => ({
  default: mockAppConfig
}))

// ── withSetup 辅助函数 ────────────────────────────────────────────────────────
/**
 * 在组件上下文中调用 composable，返回其返回值
 * 使用 mount 挂载一个空组件，在 setup 中调用 composable
 */
function withSetup<T>(composable: () => T): { result: T; unmount: () => void } {
  let result!: T
  const app = defineComponent({
    setup() {
      result = composable()
      return () => h('div')
    }
  })
  const wrapper = mount(app)
  return { result, unmount: () => wrapper.unmount() }
}

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import { useBreakpoints, BREAKPOINTS } from '../core/useBreakpoints'
import { useAppMode } from '../core/useAppMode'
import { useFastEnter } from '../core/useFastEnter'

// ═══════════════════════════════════════════════════════════════════════════════
// useBreakpoints
// ═══════════════════════════════════════════════════════════════════════════════

describe('useBreakpoints', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockWidthRef.value = 1024
  })

  it('BREAKPOINTS 常量包含正确的断点值', () => {
    expect(BREAKPOINTS.xs).toBe(480)
    expect(BREAKPOINTS.sm).toBe(640)
    expect(BREAKPOINTS.md).toBe(768)
    expect(BREAKPOINTS.lg).toBe(1024)
    expect(BREAKPOINTS.xl).toBe(1280)
    expect(BREAKPOINTS.xxl).toBe(1536)
  })

  it('桌面宽度 (1024px) 时 isDesktop=true, isMobile=false', () => {
    mockWidthRef.value = 1024
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isDesktop.value).toBe(true)
    expect(result.isMobile.value).toBe(false)
    expect(result.isTablet.value).toBe(false)
    unmount()
  })

  it('移动端宽度 (500px) 时 isMobile=true, isDesktop=false', () => {
    mockWidthRef.value = 500
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isMobile.value).toBe(true)
    expect(result.isDesktop.value).toBe(false)
    unmount()
  })

  it('平板宽度 (800px) 时 isTablet=true', () => {
    mockWidthRef.value = 800
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isTablet.value).toBe(true)
    expect(result.isMobile.value).toBe(false)
    expect(result.isDesktop.value).toBe(false)
    unmount()
  })

  it('宽屏 (1400px) 时 isWide=true', () => {
    mockWidthRef.value = 1400
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isWide.value).toBe(true)
    expect(result.isDesktop.value).toBe(true)
    unmount()
  })

  it('侧边栏折叠断点 (1180px)', () => {
    mockWidthRef.value = 1100
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isSidebarCollapsed.value).toBe(true)
    unmount()
  })

  it('侧边栏展开断点 (1200px)', () => {
    mockWidthRef.value = 1200
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isSidebarCollapsed.value).toBe(false)
    unmount()
  })

  it('below() 判断小于指定断点', () => {
    mockWidthRef.value = 700
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.below('lg')).toBe(true)
    expect(result.below('md')).toBe(true)
    unmount()
  })

  it('above() 判断大于等于指定断点', () => {
    mockWidthRef.value = 1024
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.above('lg')).toBe(true)
    expect(result.above('xl')).toBe(false)
    unmount()
  })

  it('响应式更新：宽度变化时 isMobile 切换', async () => {
    mockWidthRef.value = 1024
    const { result, unmount } = withSetup(useBreakpoints)
    expect(result.isMobile.value).toBe(false)

    mockWidthRef.value = 500
    await nextTick()
    expect(result.isMobile.value).toBe(true)
    unmount()
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// useAppMode
// ═══════════════════════════════════════════════════════════════════════════════

describe('useAppMode', () => {
  const originalEnv = import.meta.env.VITE_ACCESS_MODE

  afterEach(() => {
    // 恢复原始环境变量
    vi.stubEnv('VITE_ACCESS_MODE', originalEnv)
  })

  it('VITE_ACCESS_MODE=frontend 时 isFrontendMode=true', () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'frontend')
    const { result, unmount } = withSetup(useAppMode)
    expect(result.isFrontendMode.value).toBe(true)
    expect(result.isBackendMode.value).toBe(false)
    expect(result.currentMode.value).toBe('frontend')
    unmount()
  })

  it('VITE_ACCESS_MODE=backend 时 isBackendMode=true', () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'backend')
    const { result, unmount } = withSetup(useAppMode)
    expect(result.isBackendMode.value).toBe(true)
    expect(result.isFrontendMode.value).toBe(false)
    expect(result.currentMode.value).toBe('backend')
    unmount()
  })

  it('VITE_ACCESS_MODE=rbac 时 isBackendMode=true（别名）', () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'rbac')
    const { result, unmount } = withSetup(useAppMode)
    expect(result.isBackendMode.value).toBe(true)
    expect(result.isFrontendMode.value).toBe(false)
    expect(result.currentMode.value).toBe('rbac')
    unmount()
  })

  it('VITE_ACCESS_MODE 为其他值时两者都为 false', () => {
    vi.stubEnv('VITE_ACCESS_MODE', 'custom')
    const { result, unmount } = withSetup(useAppMode)
    expect(result.isFrontendMode.value).toBe(false)
    expect(result.isBackendMode.value).toBe(false)
    expect(result.currentMode.value).toBe('custom')
    unmount()
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// useFastEnter
// ═══════════════════════════════════════════════════════════════════════════════

describe('useFastEnter', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // 重置 mock 配置
    mockAppConfig.fastEnter.applications = [
      { name: 'App1', path: '/app1', enabled: true, order: 2 },
      { name: 'App2', path: '/app2', enabled: false, order: 1 },
      { name: 'App3', path: '/app3', enabled: true, order: 1 }
    ]
    mockAppConfig.fastEnter.quickLinks = [
      { name: 'Link1', path: '/link1', enabled: true, order: 2 },
      { name: 'Link2', path: '/link2', enabled: true, order: 1 },
      { name: 'Link3', path: '/link3', enabled: false, order: 3 }
    ]
    mockAppConfig.fastEnter.minWidth = 1000
  })

  it('enabledApplications 过滤 enabled=false 并按 order 排序', () => {
    const { result, unmount } = withSetup(useFastEnter)
    const apps = result.enabledApplications.value
    expect(apps).toHaveLength(2)
    // order=1 在前，order=2 在后
    expect(apps[0].name).toBe('App3')
    expect(apps[1].name).toBe('App1')
    unmount()
  })

  it('enabledQuickLinks 过滤 enabled=false 并按 order 排序', () => {
    const { result, unmount } = withSetup(useFastEnter)
    const links = result.enabledQuickLinks.value
    expect(links).toHaveLength(2)
    expect(links[0].name).toBe('Link2')
    expect(links[1].name).toBe('Link1')
    unmount()
  })

  it('minWidth 从配置读取', () => {
    const { result, unmount } = withSetup(useFastEnter)
    expect(result.minWidth.value).toBe(1000)
    unmount()
  })

  it('配置不存在时返回空数组 + 默认 minWidth', () => {
    const originalFastEnter = mockAppConfig.fastEnter
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    mockAppConfig.fastEnter = undefined as any
    const { result, unmount } = withSetup(useFastEnter)
    expect(result.enabledApplications.value).toEqual([])
    expect(result.enabledQuickLinks.value).toEqual([])
    expect(result.minWidth.value).toBe(1200)
    mockAppConfig.fastEnter = originalFastEnter
    unmount()
  })

  it('applications 无 enabled 字段时默认显示', () => {
    mockAppConfig.fastEnter.applications = [
      { name: 'App1', path: '/app1', enabled: true, order: 1 },
      { name: 'App2', path: '/app2', enabled: true, order: 2 }
    ]
    const { result, unmount } = withSetup(useFastEnter)
    const apps = result.enabledApplications.value
    expect(apps).toHaveLength(2)
    unmount()
  })

  it('applications 无 order 字段时默认 order=0', () => {
    mockAppConfig.fastEnter.applications = [
      { name: 'App1', path: '/app1', enabled: true, order: 0 },
      { name: 'App2', path: '/app2', enabled: true, order: 0 }
    ]
    const { result, unmount } = withSetup(useFastEnter)
    const apps = result.enabledApplications.value
    expect(apps).toHaveLength(2)
    // 两个 order 都是 0，顺序不变
    expect(apps[0].name).toBe('App1')
    expect(apps[1].name).toBe('App2')
    unmount()
  })
})
