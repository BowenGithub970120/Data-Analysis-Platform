/**
 * setting Store 行为测试
 *
 * setting store 是 thin wrapper，实际逻辑在 @/logic/useSettingLogic。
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

// ── Mock useSettingLogic ──────────────────────────────────────────────────────
vi.mock('@/logic/useSettingLogic', async () => {
  const { ref, computed } = await import('vue')

  // State refs
  M.mockMenuType = ref('left')
  M.mockMenuOpenWidth = ref(230)
  M.mockSystemThemeType = ref('auto')
  M.mockSystemThemeMode = ref('auto')
  M.mockMenuThemeType = ref('design')
  M.mockSystemThemeColor = ref('#409EFF')
  M.mockBoxBorderMode = ref(true)
  M.mockUniqueOpened = ref(true)
  M.mockShowMenuButton = ref(true)
  M.mockShowFastEnter = ref(true)
  M.mockShowRefreshButton = ref(true)
  M.mockShowCrumbs = ref(true)
  M.mockAutoClose = ref(false)
  M.mockShowWorkTab = ref(true)
  M.mockShowLanguage = ref(true)
  M.mockShowNprogress = ref(true)
  M.mockColorWeak = ref(false)
  M.mockGrayMode = ref(false)
  M.mockShowSettingGuide = ref(true)
  M.mockPageTransition = ref('fade')
  M.mockTabStyle = ref('tab-default')
  M.mockMenuOpen = ref(true)
  M.mockRefresh = ref(false)
  M.mockWatermarkVisible = ref(false)
  M.mockCustomRadius = ref('0.75')
  M.mockHolidayFireworksLoaded = ref(false)
  M.mockShowFestivalText = ref(false)
  M.mockFestivalDate = ref('')
  M.mockDualMenuShowText = ref(false)
  M.mockContainerWidth = ref('100%')

  // Computed getters
  M.mockGetMenuTheme = computed(() => ({
    theme: 'design',
    background: '#fff',
    systemNameColor: '#333',
    textColor: '#666',
    iconColor: '#999'
  }))
  M.mockIsDark = computed(() => false)
  M.mockGetMenuOpenWidth = computed(() => '230px')
  M.mockGetCustomRadius = computed(() => '0.75rem')
  M.mockIsShowFireworks = computed(() => false)

  // Action fns
  M.mockSwitchMenuLayouts = vi.fn()
  M.mockSetMenuOpenWidth = vi.fn()
  M.mockSetGlopTheme = vi.fn()
  M.mockSwitchMenuStyles = vi.fn()
  M.mockSetElementTheme = vi.fn()
  M.mockSetBorderMode = vi.fn()
  M.mockSetContainerWidth = vi.fn()
  M.mockSetUniqueOpened = vi.fn()
  M.mockSetButton = vi.fn()
  M.mockSetFastEnter = vi.fn()
  M.mockSetAutoClose = vi.fn()
  M.mockSetShowRefreshButton = vi.fn()
  M.mockSetCrumbs = vi.fn()
  M.mockSetWorkTab = vi.fn()
  M.mockSetLanguage = vi.fn()
  M.mockSetNprogress = vi.fn()
  M.mockSetColorWeak = vi.fn()
  M.mockSetGrayMode = vi.fn()
  M.mockHideSettingGuide = vi.fn()
  M.mockOpenSettingGuide = vi.fn()
  M.mockSetPageTransition = vi.fn()
  M.mockSetTabStyle = vi.fn()
  M.mockSetMenuOpen = vi.fn()
  M.mockReload = vi.fn()
  M.mockSetWatermarkVisible = vi.fn()
  M.mockSetCustomRadius = vi.fn()
  M.mockSetholidayFireworksLoaded = vi.fn()
  M.mockSetShowFestivalText = vi.fn()
  M.mockSetFestivalDate = vi.fn()
  M.mockSetDualMenuShowText = vi.fn()

  return {
    menuType: M.mockMenuType,
    menuOpenWidth: M.mockMenuOpenWidth,
    systemThemeType: M.mockSystemThemeType,
    systemThemeMode: M.mockSystemThemeMode,
    menuThemeType: M.mockMenuThemeType,
    systemThemeColor: M.mockSystemThemeColor,
    boxBorderMode: M.mockBoxBorderMode,
    uniqueOpened: M.mockUniqueOpened,
    showMenuButton: M.mockShowMenuButton,
    showFastEnter: M.mockShowFastEnter,
    showRefreshButton: M.mockShowRefreshButton,
    showCrumbs: M.mockShowCrumbs,
    autoClose: M.mockAutoClose,
    showWorkTab: M.mockShowWorkTab,
    showLanguage: M.mockShowLanguage,
    showNprogress: M.mockShowNprogress,
    colorWeak: M.mockColorWeak,
    grayMode: M.mockGrayMode,
    showSettingGuide: M.mockShowSettingGuide,
    pageTransition: M.mockPageTransition,
    tabStyle: M.mockTabStyle,
    menuOpen: M.mockMenuOpen,
    refresh: M.mockRefresh,
    watermarkVisible: M.mockWatermarkVisible,
    customRadius: M.mockCustomRadius,
    holidayFireworksLoaded: M.mockHolidayFireworksLoaded,
    showFestivalText: M.mockShowFestivalText,
    festivalDate: M.mockFestivalDate,
    dualMenuShowText: M.mockDualMenuShowText,
    containerWidth: M.mockContainerWidth,
    getMenuTheme: M.mockGetMenuTheme,
    isDark: M.mockIsDark,
    getMenuOpenWidth: M.mockGetMenuOpenWidth,
    getCustomRadius: M.mockGetCustomRadius,
    isShowFireworks: M.mockIsShowFireworks,
    switchMenuLayouts: M.mockSwitchMenuLayouts,
    setMenuOpenWidth: M.mockSetMenuOpenWidth,
    setGlopTheme: M.mockSetGlopTheme,
    switchMenuStyles: M.mockSwitchMenuStyles,
    setElementTheme: M.mockSetElementTheme,
    setBorderMode: M.mockSetBorderMode,
    setContainerWidth: M.mockSetContainerWidth,
    setUniqueOpened: M.mockSetUniqueOpened,
    setButton: M.mockSetButton,
    setFastEnter: M.mockSetFastEnter,
    setAutoClose: M.mockSetAutoClose,
    setShowRefreshButton: M.mockSetShowRefreshButton,
    setCrumbs: M.mockSetCrumbs,
    setWorkTab: M.mockSetWorkTab,
    setLanguage: M.mockSetLanguage,
    setNprogress: M.mockSetNprogress,
    setColorWeak: M.mockSetColorWeak,
    setGrayMode: M.mockSetGrayMode,
    hideSettingGuide: M.mockHideSettingGuide,
    openSettingGuide: M.mockOpenSettingGuide,
    setPageTransition: M.mockSetPageTransition,
    setTabStyle: M.mockSetTabStyle,
    setMenuOpen: M.mockSetMenuOpen,
    reload: M.mockReload,
    setWatermarkVisible: M.mockSetWatermarkVisible,
    setCustomRadius: M.mockSetCustomRadius,
    setholidayFireworksLoaded: M.mockSetholidayFireworksLoaded,
    setShowFestivalText: M.mockSetShowFestivalText,
    setFestivalDate: M.mockSetFestivalDate,
    setDualMenuShowText: M.mockSetDualMenuShowText
  }
})

import { useSettingStore } from '@/store/modules/setting'

// ── 从容器解构 mock 引用（import 触发 mock 工厂后 M 已填充）──
const {
  mockMenuType,
  mockMenuOpenWidth,
  mockSystemThemeType,
  mockSystemThemeMode,
  mockMenuThemeType,
  mockSystemThemeColor,
  mockBoxBorderMode,
  mockUniqueOpened,
  mockShowMenuButton,
  mockShowFastEnter,
  mockShowRefreshButton,
  mockShowCrumbs,
  mockAutoClose,
  mockShowWorkTab,
  mockShowLanguage,
  mockShowNprogress,
  mockColorWeak,
  mockShowSettingGuide,
  mockPageTransition,
  mockTabStyle,
  mockMenuOpen,
  mockRefresh,
  mockWatermarkVisible,
  mockCustomRadius,
  mockHolidayFireworksLoaded,
  mockShowFestivalText,
  mockFestivalDate,
  mockDualMenuShowText,
  mockContainerWidth,
  _mockGetMenuTheme,
  _mockIsDark,
  _mockGetMenuOpenWidth,
  _mockGetCustomRadius,
  _mockIsShowFireworks,
  mockSwitchMenuLayouts,
  _mockSetMenuOpenWidth,
  mockSetGlopTheme,
  mockSwitchMenuStyles,
  mockSetElementTheme,
  mockSetBorderMode,
  mockSetContainerWidth,
  mockSetUniqueOpened,
  mockSetButton,
  _mockSetFastEnter,
  mockSetAutoClose,
  _mockSetShowRefreshButton,
  mockSetCrumbs,
  mockSetWorkTab,
  _mockSetLanguage,
  _mockSetNprogress,
  mockSetColorWeak,
  mockHideSettingGuide,
  mockOpenSettingGuide,
  _mockSetPageTransition,
  _mockSetTabStyle,
  mockSetMenuOpen,
  mockReload,
  mockSetWatermarkVisible,
  mockSetCustomRadius,
  _mockSetholidayFireworksLoaded,
  mockSetShowFestivalText,
  mockSetFestivalDate,
  mockSetDualMenuShowText
} = M

describe('useSettingStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()

    // 重置所有 ref 值
    mockMenuType.value = 'left'
    mockMenuOpenWidth.value = 230
    mockSystemThemeType.value = 'auto'
    mockSystemThemeMode.value = 'auto'
    mockMenuThemeType.value = 'design'
    mockSystemThemeColor.value = '#409EFF'
    mockBoxBorderMode.value = true
    mockUniqueOpened.value = true
    mockShowMenuButton.value = true
    mockShowFastEnter.value = true
    mockShowRefreshButton.value = true
    mockShowCrumbs.value = true
    mockAutoClose.value = false
    mockShowWorkTab.value = true
    mockShowLanguage.value = true
    mockShowNprogress.value = true
    mockColorWeak.value = false
    mockShowSettingGuide.value = true
    mockPageTransition.value = 'fade'
    mockTabStyle.value = 'tab-default'
    mockMenuOpen.value = true
    mockRefresh.value = false
    mockWatermarkVisible.value = false
    mockCustomRadius.value = '0.75'
    mockHolidayFireworksLoaded.value = false
    mockShowFestivalText.value = false
    mockFestivalDate.value = ''
    mockDualMenuShowText.value = false
    mockContainerWidth.value = '100%'
  })

  describe('Store 基础', () => {
    it('应正确创建 store 实例', () => {
      const store = useSettingStore()
      expect(store).toBeDefined()
    })

    it('store.$id 应为 settingStore', () => {
      const store = useSettingStore()
      expect(store.$id).toBe('settingStore')
    })
  })

  describe('初始 state（代理 logic 层）', () => {
    it('menuType 默认为 left', () => {
      const store = useSettingStore()
      expect(store.menuType).toBe('left')
    })

    it('systemThemeType 默认为 auto', () => {
      const store = useSettingStore()
      expect(store.systemThemeType).toBe('auto')
    })

    it('menuOpenWidth 默认为 230', () => {
      const store = useSettingStore()
      expect(store.menuOpenWidth).toBe(230)
    })

    it('showCrumbs 默认为 true', () => {
      const store = useSettingStore()
      expect(store.showCrumbs).toBe(true)
    })

    it('colorWeak 默认为 false', () => {
      const store = useSettingStore()
      expect(store.colorWeak).toBe(false)
    })

    it('boxBorderMode 默认为 true', () => {
      const store = useSettingStore()
      expect(store.boxBorderMode).toBe(true)
    })

    it('pageTransition 默认为 fade', () => {
      const store = useSettingStore()
      expect(store.pageTransition).toBe('fade')
    })

    it('watermarkVisible 默认为 false', () => {
      const store = useSettingStore()
      expect(store.watermarkVisible).toBe(false)
    })

    it('customRadius 默认为 0.75', () => {
      const store = useSettingStore()
      expect(store.customRadius).toBe('0.75')
    })
  })

  describe('computed getters 代理', () => {
    it('getMenuTheme 可访问', () => {
      const store = useSettingStore()
      expect(store.getMenuTheme).toBeDefined()
      // 主题信息应包含必要字段
      const theme = store.getMenuTheme
      expect(theme).toHaveProperty('theme', 'design')
    })

    it('isDark 应返回 false（默认浅色）', () => {
      const store = useSettingStore()
      expect(store.isDark).toBe(false)
    })

    it('getMenuOpenWidth 应返回带 px 后缀的值', () => {
      const store = useSettingStore()
      expect(store.getMenuOpenWidth).toBe('230px')
    })

    it('getCustomRadius 应返回带 rem 后缀的值', () => {
      const store = useSettingStore()
      expect(store.getCustomRadius).toBe('0.75rem')
    })

    it('isShowFireworks 默认为 false', () => {
      const store = useSettingStore()
      expect(store.isShowFireworks).toBe(false)
    })
  })

  describe('核心 actions 代理', () => {
    it('switchMenuLayouts 应代理到 mock', () => {
      const store = useSettingStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.switchMenuLayouts('top' as any)
      expect(mockSwitchMenuLayouts).toHaveBeenCalledWith('top')
    })

    it('setGlopTheme 应代理到 mock', () => {
      const store = useSettingStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.setGlopTheme('dark' as any, 'dark' as any)
      expect(mockSetGlopTheme).toHaveBeenCalledWith('dark', 'dark')
    })

    it('setElementTheme 应代理到 mock', () => {
      const store = useSettingStore()
      store.setElementTheme('#ff0000')
      expect(mockSetElementTheme).toHaveBeenCalledWith('#ff0000')
    })

    it('setBorderMode 应代理到 mock（toggle）', () => {
      const store = useSettingStore()
      store.setBorderMode()
      expect(mockSetBorderMode).toHaveBeenCalled()
    })

    it('setUniqueOpened 应代理到 mock', () => {
      const store = useSettingStore()
      store.setUniqueOpened()
      expect(mockSetUniqueOpened).toHaveBeenCalled()
    })

    it('setButton 应代理到 mock', () => {
      const store = useSettingStore()
      store.setButton()
      expect(mockSetButton).toHaveBeenCalled()
    })

    it('setAutoClose 应代理到 mock', () => {
      const store = useSettingStore()
      store.setAutoClose()
      expect(mockSetAutoClose).toHaveBeenCalled()
    })

    it('setCrumbs 应代理到 mock', () => {
      const store = useSettingStore()
      store.setCrumbs()
      expect(mockSetCrumbs).toHaveBeenCalled()
    })

    it('setWorkTab 应代理到 mock', () => {
      const store = useSettingStore()
      store.setWorkTab(false)
      expect(mockSetWorkTab).toHaveBeenCalledWith(false)
    })

    it('setColorWeak 应代理到 mock', () => {
      const store = useSettingStore()
      store.setColorWeak()
      expect(mockSetColorWeak).toHaveBeenCalled()
    })

    it('hideSettingGuide 应代理到 mock', () => {
      const store = useSettingStore()
      store.hideSettingGuide()
      expect(mockHideSettingGuide).toHaveBeenCalled()
    })

    it('openSettingGuide 应代理到 mock', () => {
      const store = useSettingStore()
      store.openSettingGuide()
      expect(mockOpenSettingGuide).toHaveBeenCalled()
    })

    it('reload 应代理到 mock', () => {
      const store = useSettingStore()
      store.reload()
      expect(mockReload).toHaveBeenCalled()
    })

    it('setWatermarkVisible 应代理到 mock', () => {
      const store = useSettingStore()
      store.setWatermarkVisible(true)
      expect(mockSetWatermarkVisible).toHaveBeenCalledWith(true)
    })

    it('setCustomRadius 应代理到 mock', () => {
      const store = useSettingStore()
      store.setCustomRadius('1.0')
      expect(mockSetCustomRadius).toHaveBeenCalledWith('1.0')
    })

    it('setMenuOpen 应代理到 mock', () => {
      const store = useSettingStore()
      store.setMenuOpen(false)
      expect(mockSetMenuOpen).toHaveBeenCalledWith(false)
    })

    it('switchMenuStyles 应代理到 mock', () => {
      const store = useSettingStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.switchMenuStyles('dark' as any)
      expect(mockSwitchMenuStyles).toHaveBeenCalledWith('dark')
    })

    it('setContainerWidth 应代理到 mock', () => {
      const store = useSettingStore()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.setContainerWidth('1200px' as any)
      expect(mockSetContainerWidth).toHaveBeenCalledWith('1200px')
    })

    it('setFestivalDate 应代理到 mock', () => {
      const store = useSettingStore()
      store.setFestivalDate('2026-01-01')
      expect(mockSetFestivalDate).toHaveBeenCalledWith('2026-01-01')
    })

    it('setShowFestivalText 应代理到 mock', () => {
      const store = useSettingStore()
      store.setShowFestivalText(true)
      expect(mockSetShowFestivalText).toHaveBeenCalledWith(true)
    })

    it('setDualMenuShowText 应代理到 mock', () => {
      const store = useSettingStore()
      store.setDualMenuShowText(true)
      expect(mockSetDualMenuShowText).toHaveBeenCalledWith(true)
    })
  })
})
