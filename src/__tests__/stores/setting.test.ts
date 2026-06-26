/**
 * setting Store 行为测试
 *
 * setting store 是 thin wrapper，实际逻辑在 @/logic/useSettingLogic。
 * 测试验证：store 正确代理了 logic 层的 state 和 actions。
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { ref, computed } from 'vue'

// ── Mock useSettingLogic ──────────────────────────────────────────────────────
const mockMenuType = ref('left')
const mockMenuOpenWidth = ref(230)
const mockSystemThemeType = ref('auto')
const mockSystemThemeMode = ref('auto')
const mockMenuThemeType = ref('design')
const mockSystemThemeColor = ref('#409EFF')
const mockBoxBorderMode = ref(true)
const mockUniqueOpened = ref(true)
const mockShowMenuButton = ref(true)
const mockShowFastEnter = ref(true)
const mockShowRefreshButton = ref(true)
const mockShowCrumbs = ref(true)
const mockAutoClose = ref(false)
const mockShowWorkTab = ref(true)
const mockShowLanguage = ref(true)
const mockShowNprogress = ref(true)
const mockColorWeak = ref(false)
const mockShowSettingGuide = ref(true)
const mockPageTransition = ref('fade')
const mockTabStyle = ref('tab-default')
const mockMenuOpen = ref(true)
const mockRefresh = ref(false)
const mockWatermarkVisible = ref(false)
const mockCustomRadius = ref('0.75')
const mockHolidayFireworksLoaded = ref(false)
const mockShowFestivalText = ref(false)
const mockFestivalDate = ref('')
const mockDualMenuShowText = ref(false)
const mockContainerWidth = ref('100%')

const mockGetMenuTheme = computed(() => ({
  theme: 'design',
  background: '#fff',
  systemNameColor: '#333',
  textColor: '#666',
  iconColor: '#999'
}))
const mockIsDark = computed(() => false)
const mockGetMenuOpenWidth = computed(() => '230px')
const mockGetCustomRadius = computed(() => '0.75rem')
const mockIsShowFireworks = computed(() => false)

const mockSwitchMenuLayouts = vi.fn()
const mockSetMenuOpenWidth = vi.fn()
const mockSetGlopTheme = vi.fn()
const mockSwitchMenuStyles = vi.fn()
const mockSetElementTheme = vi.fn()
const mockSetBorderMode = vi.fn()
const mockSetContainerWidth = vi.fn()
const mockSetUniqueOpened = vi.fn()
const mockSetButton = vi.fn()
const mockSetFastEnter = vi.fn()
const mockSetAutoClose = vi.fn()
const mockSetShowRefreshButton = vi.fn()
const mockSetCrumbs = vi.fn()
const mockSetWorkTab = vi.fn()
const mockSetLanguage = vi.fn()
const mockSetNprogress = vi.fn()
const mockSetColorWeak = vi.fn()
const mockHideSettingGuide = vi.fn()
const mockOpenSettingGuide = vi.fn()
const mockSetPageTransition = vi.fn()
const mockSetTabStyle = vi.fn()
const mockSetMenuOpen = vi.fn()
const mockReload = vi.fn()
const mockSetWatermarkVisible = vi.fn()
const mockSetCustomRadius = vi.fn()
const mockSetholidayFireworksLoaded = vi.fn()
const mockSetShowFestivalText = vi.fn()
const mockSetFestivalDate = vi.fn()
const mockSetDualMenuShowText = vi.fn()

vi.mock('@/logic/useSettingLogic', () => ({
  menuType: mockMenuType,
  menuOpenWidth: mockMenuOpenWidth,
  systemThemeType: mockSystemThemeType,
  systemThemeMode: mockSystemThemeMode,
  menuThemeType: mockMenuThemeType,
  systemThemeColor: mockSystemThemeColor,
  boxBorderMode: mockBoxBorderMode,
  uniqueOpened: mockUniqueOpened,
  showMenuButton: mockShowMenuButton,
  showFastEnter: mockShowFastEnter,
  showRefreshButton: mockShowRefreshButton,
  showCrumbs: mockShowCrumbs,
  autoClose: mockAutoClose,
  showWorkTab: mockShowWorkTab,
  showLanguage: mockShowLanguage,
  showNprogress: mockShowNprogress,
  colorWeak: mockColorWeak,
  showSettingGuide: mockShowSettingGuide,
  pageTransition: mockPageTransition,
  tabStyle: mockTabStyle,
  menuOpen: mockMenuOpen,
  refresh: mockRefresh,
  watermarkVisible: mockWatermarkVisible,
  customRadius: mockCustomRadius,
  holidayFireworksLoaded: mockHolidayFireworksLoaded,
  showFestivalText: mockShowFestivalText,
  festivalDate: mockFestivalDate,
  dualMenuShowText: mockDualMenuShowText,
  containerWidth: mockContainerWidth,
  getMenuTheme: mockGetMenuTheme,
  isDark: mockIsDark,
  getMenuOpenWidth: mockGetMenuOpenWidth,
  getCustomRadius: mockGetCustomRadius,
  isShowFireworks: mockIsShowFireworks,
  switchMenuLayouts: mockSwitchMenuLayouts,
  setMenuOpenWidth: mockSetMenuOpenWidth,
  setGlopTheme: mockSetGlopTheme,
  switchMenuStyles: mockSwitchMenuStyles,
  setElementTheme: mockSetElementTheme,
  setBorderMode: mockSetBorderMode,
  setContainerWidth: mockSetContainerWidth,
  setUniqueOpened: mockSetUniqueOpened,
  setButton: mockSetButton,
  setFastEnter: mockSetFastEnter,
  setAutoClose: mockSetAutoClose,
  setShowRefreshButton: mockSetShowRefreshButton,
  setCrumbs: mockSetCrumbs,
  setWorkTab: mockSetWorkTab,
  setLanguage: mockSetLanguage,
  setNprogress: mockSetNprogress,
  setColorWeak: mockSetColorWeak,
  hideSettingGuide: mockHideSettingGuide,
  openSettingGuide: mockOpenSettingGuide,
  setPageTransition: mockSetPageTransition,
  setTabStyle: mockSetTabStyle,
  setMenuOpen: mockSetMenuOpen,
  reload: mockReload,
  setWatermarkVisible: mockSetWatermarkVisible,
  setCustomRadius: mockSetCustomRadius,
  setholidayFireworksLoaded: mockSetholidayFireworksLoaded,
  setShowFestivalText: mockSetShowFestivalText,
  setFestivalDate: mockSetFestivalDate,
  setDualMenuShowText: mockSetDualMenuShowText
}))

import { useSettingStore } from '@/store/modules/setting'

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
      store.switchMenuLayouts('top' as any)
      expect(mockSwitchMenuLayouts).toHaveBeenCalledWith('top')
    })

    it('setGlopTheme 应代理到 mock', () => {
      const store = useSettingStore()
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
      store.switchMenuStyles('dark' as any)
      expect(mockSwitchMenuStyles).toHaveBeenCalledWith('dark')
    })

    it('setContainerWidth 应代理到 mock', () => {
      const store = useSettingStore()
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
