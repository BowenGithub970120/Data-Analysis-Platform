/**
 * ui-extra.test.ts
 * 覆盖 animation.ts、loading.ts、ui/index.ts 的导出
 * 不与已有的 colors.test.ts、ui-tabs.test.ts、emojo.test.ts 重复
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── mock 依赖 ──────────────────────────────────────────────

// hooks 模块（animation.ts 依赖）
const mockSwitchThemeStyles = vi.fn()
const mockRefresh = vi.fn()
const mockHomePath = { value: '/home' }
vi.mock('@/hooks', () => ({
  useTheme: () => ({ switchThemeStyles: mockSwitchThemeStyles }),
  useCommon: () => ({ refresh: mockRefresh, homePath: mockHomePath })
}))

// utils/ui/animation.ts 实际从 @/composables 导入 useTheme/useCommon（非 @/hooks），
// 挂同一受控桩（测试级 mock 优先于 vitest.setup.ts 的全局 @/composables 桩）。
vi.mock('@/composables', () => ({
  useTheme: () => ({ switchThemeStyles: mockSwitchThemeStyles }),
  useCommon: () => ({ refresh: mockRefresh, homePath: mockHomePath })
}))

// store
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ systemThemeType: 'LIGHT', isDark: false })
}))

// enums
vi.mock('@/enums/appEnum', () => ({
  SystemThemeEnum: { LIGHT: 'LIGHT', DARK: 'DARK' }
}))

// SVG loading asset
vi.mock('@/assets/svg/loading', () => ({
  fourDotsSpinnerSvg: '<svg>mock</svg>'
}))

// ElLoading 全局（loading.ts 直接引用全局变量）
const mockElLoadingClose = vi.fn()
const mockElLoadingService = vi.fn(() => ({ close: mockElLoadingClose }))
vi.stubGlobal('ElLoading', { service: mockElLoadingService })

// ElMessage（colors.ts 中的全局引用）
vi.stubGlobal('ElMessage', {
  warning: vi.fn(),
  error: vi.fn(),
  success: vi.fn()
})

// ── 导入被测模块 ────────────────────────────────────────────
import { themeAnimation, toggleTransition } from '@/utils/ui/animation'
import { loadingService } from '@/utils/ui/loading'
import * as uiIndex from '@/utils/ui/index'

// ── animation.ts ────────────────────────────────────────────

describe('utils/ui/animation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // 重置 DOM 状态
    document.documentElement.style.setProperty = vi.fn()
    document.body.classList.add = vi.fn()
    document.body.classList.remove = vi.fn()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('themeAnimation', () => {
    it('应设置 CSS 变量 --x/--y/--r', () => {
      const fakeEvent = { clientX: 100, clientY: 200 } as MouseEvent
      // mock startViewTransition 不存在 → 走 toggleTheme 分支
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      delete (document as any).startViewTransition

      themeAnimation(fakeEvent)

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      expect(setProp).toHaveBeenCalledWith('--x', '100px')
      expect(setProp).toHaveBeenCalledWith('--y', '200px')
      // --r 是计算值，检查格式
      expect(setProp).toHaveBeenCalledWith('--r', expect.stringMatching(/^\d+(\.\d+)?px$/))
    })

    it('有 startViewTransition 时应调用它', () => {
      const fakeEvent = { clientX: 0, clientY: 0 } as MouseEvent
      const mockStartViewTransition = vi.fn((cb: () => void) => cb())
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(document as any).startViewTransition = mockStartViewTransition

      themeAnimation(fakeEvent)

      expect(mockStartViewTransition).toHaveBeenCalledTimes(1)
      // 回调中应切换主题
      expect(mockSwitchThemeStyles).toHaveBeenCalled()
      expect(mockRefresh).toHaveBeenCalled()
    })

    it('无 startViewTransition 时应直接 toggleTheme', () => {
      const fakeEvent = { clientX: 10, clientY: 10 } as MouseEvent
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      delete (document as any).startViewTransition

      themeAnimation(fakeEvent)

      expect(mockSwitchThemeStyles).toHaveBeenCalledWith('DARK')
      expect(mockRefresh).toHaveBeenCalled()
    })

    it('应正确计算到视窗角落的最大半径', () => {
      // innerWidth / innerHeight 在 happy-dom 中有默认值
      const fakeEvent = { clientX: 0, clientY: 0 } as MouseEvent
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      delete (document as any).startViewTransition

      themeAnimation(fakeEvent)

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const setProp = document.documentElement.style.setProperty as any
      // 第三次调用是 --r
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const rCall = setProp.mock.calls.find((c: any[]) => c[0] === '--r')
      expect(rCall).toBeDefined()
      const radius = parseFloat(rCall[1])
      // 半径应 > 0（取决于 happy-dom 的 innerWidth/innerHeight）
      expect(radius).toBeGreaterThan(0)
    })
  })

  describe('toggleTransition', () => {
    it('enable=true 时应添加 theme-change class', () => {
      toggleTransition(true)
      expect(document.body.classList.add).toHaveBeenCalledWith('theme-change')
    })

    it('enable=false 时应在 300ms 后移除 theme-change class', () => {
      vi.useFakeTimers()
      toggleTransition(false)
      expect(document.body.classList.remove).not.toHaveBeenCalled()
      vi.advanceTimersByTime(300)
      expect(document.body.classList.remove).toHaveBeenCalledWith('theme-change')
      vi.useRealTimers()
    })
  })
})

// ── loading.ts ──────────────────────────────────────────────

describe('utils/ui/loading', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // 重置单例：先 hide 清除可能残留的 instance
    loadingService.hideLoading()
    // 再次 clear，因为 hideLoading 可能调用了 close
    mockElLoadingClose.mockClear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('loadingService.showLoading', () => {
    it('应调用 ElLoading.service 创建 loading', () => {
      loadingService.showLoading()
      expect(mockElLoadingService).toHaveBeenCalledTimes(1)
    })

    it('应返回一个关闭函数', () => {
      const closeFn = loadingService.showLoading()
      expect(typeof closeFn).toBe('function')
    })

    it('单例模式：已存在 instance 时不重复创建', () => {
      loadingService.showLoading()
      loadingService.showLoading()
      expect(mockElLoadingService).toHaveBeenCalledTimes(1)
    })

    it('应传入包含 svg 和 customClass 的配置', () => {
      loadingService.showLoading()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      const config = (mockElLoadingService.mock.calls[0] as any)[0]
      expect(config.svg).toBe('<svg>mock</svg>')
      expect(config.svgViewBox).toBe('0 0 40 40')
      expect(config.customClass).toBe('art-loading-fix')
      expect(config.lock).toBe(true)
    })

    it('应根据暗色主题设置背景色', () => {
      // mock dark class
      vi.spyOn(document.documentElement.classList, 'contains').mockReturnValue(true)
      loadingService.showLoading()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      const config = (mockElLoadingService.mock.calls[0] as any)[0]
      expect(config.background).toBe('rgba(7, 7, 7, 0.85)')
    })

    it('应根据亮色主题设置背景色', () => {
      vi.spyOn(document.documentElement.classList, 'contains').mockReturnValue(false)
      loadingService.showLoading()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
      const config = (mockElLoadingService.mock.calls[0] as any)[0]
      expect(config.background).toBe('#fff')
    })
  })

  describe('loadingService.hideLoading', () => {
    it('有实例时应调用 close', () => {
      loadingService.showLoading()
      mockElLoadingClose.mockClear() // showLoading 不调用 close，但保险起见
      loadingService.hideLoading()
      expect(mockElLoadingClose).toHaveBeenCalledTimes(1)
    })

    it('无实例时不应报错', () => {
      expect(() => loadingService.hideLoading()).not.toThrow()
      expect(mockElLoadingClose).not.toHaveBeenCalled()
    })

    it('关闭后应允许再次创建', () => {
      loadingService.showLoading()
      loadingService.hideLoading()
      loadingService.showLoading()
      expect(mockElLoadingService).toHaveBeenCalledTimes(2)
    })
  })

  describe('showLoading 返回的关闭函数', () => {
    it('调用返回的函数应等同于 hideLoading', () => {
      const closeFn = loadingService.showLoading()
      mockElLoadingClose.mockClear()
      closeFn()
      expect(mockElLoadingClose).toHaveBeenCalledTimes(1)
    })
  })
})

// ── ui/index.ts ─────────────────────────────────────────────

describe('utils/ui/index (barrel export)', () => {
  it('应导出 colors 模块内容', () => {
    expect(uiIndex.hexToRgba).toBeDefined()
    expect(uiIndex.hexToRgb).toBeDefined()
    expect(uiIndex.rgbToHex).toBeDefined()
    expect(uiIndex.colourBlend).toBeDefined()
    expect(uiIndex.getLightColor).toBeDefined()
    expect(uiIndex.getDarkColor).toBeDefined()
    expect(uiIndex.handleElementThemeColor).toBeDefined()
    expect(uiIndex.setElementThemeColor).toBeDefined()
    expect(uiIndex.getCssVar).toBeDefined()
  })

  it('应导出 loading 模块内容', () => {
    expect(uiIndex.loadingService).toBeDefined()
    expect(typeof uiIndex.loadingService.showLoading).toBe('function')
    expect(typeof uiIndex.loadingService.hideLoading).toBe('function')
  })

  it('应导出 tabs 模块内容', () => {
    expect(uiIndex.TAB_CONFIG).toBeDefined()
    expect(uiIndex.getTabConfig).toBeDefined()
  })

  it('应导出 emojo 模块内容', () => {
    expect(uiIndex.EmojiText).toBeDefined()
  })
})
