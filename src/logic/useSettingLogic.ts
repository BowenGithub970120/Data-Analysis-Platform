/**
 * 系统设置逻辑 Composable
 *
 * 提供完整的系统设置状态管理逻辑（不含 Pinia 持久化）
 * 由 useSettingStore 引用作为 thin wrapper
 *
 * @module logic/useSettingLogic
 */
import { ref, computed } from 'vue'
import { type MenuThemeType } from '@/types/store'
import AppConfig from '@/config'
import {
  SystemThemeEnum,
  type MenuThemeEnum,
  type MenuTypeEnum,
  type ContainerWidthEnum
} from '@/enums/appEnum'
import { setElementThemeColor } from '@/utils/ui'
import { useCeremony } from '@/composables'
import { StorageConfig } from '@/utils'
import { SETTING_DEFAULT_CONFIG } from '@/config/setting'

// ── 状态 ──────────────────────────────────────────────────────────────────────

/** 菜单类型 */
export const menuType = ref(SETTING_DEFAULT_CONFIG.menuType)
/** 菜单展开宽度 */
export const menuOpenWidth = ref(SETTING_DEFAULT_CONFIG.menuOpenWidth)
/** 菜单是否展开 */
export const menuOpen = ref(SETTING_DEFAULT_CONFIG.menuOpen)
/** 双菜单是否显示文本 */
export const dualMenuShowText = ref(SETTING_DEFAULT_CONFIG.dualMenuShowText)

/** 系统主题类型 */
export const systemThemeType = ref(SETTING_DEFAULT_CONFIG.systemThemeType)
/** 系统主题模式 */
export const systemThemeMode = ref(SETTING_DEFAULT_CONFIG.systemThemeMode)
/** 菜单主题类型 */
export const menuThemeType = ref(SETTING_DEFAULT_CONFIG.menuThemeType)
/** 系统主题颜色 */
export const systemThemeColor = ref(SETTING_DEFAULT_CONFIG.systemThemeColor)

/** 是否显示菜单按钮 */
export const showMenuButton = ref(SETTING_DEFAULT_CONFIG.showMenuButton)
/** 是否显示快速入口 */
export const showFastEnter = ref(SETTING_DEFAULT_CONFIG.showFastEnter)
/** 是否显示刷新按钮 */
export const showRefreshButton = ref(SETTING_DEFAULT_CONFIG.showRefreshButton)
/** 是否显示面包屑 */
export const showCrumbs = ref(SETTING_DEFAULT_CONFIG.showCrumbs)
/** 是否显示工作台标签 */
export const showWorkTab = ref(SETTING_DEFAULT_CONFIG.showWorkTab)
/** 是否显示语言切换 */
export const showLanguage = ref(SETTING_DEFAULT_CONFIG.showLanguage)
/** 是否显示进度条 */
export const showNprogress = ref(SETTING_DEFAULT_CONFIG.showNprogress)
/** 是否显示设置引导 */
export const showSettingGuide = ref(SETTING_DEFAULT_CONFIG.showSettingGuide)
/** 是否显示节日文本 */
export const showFestivalText = ref(SETTING_DEFAULT_CONFIG.showFestivalText)
/** 是否显示水印 */
export const watermarkVisible = ref(SETTING_DEFAULT_CONFIG.watermarkVisible)

/** 是否自动关闭 */
export const autoClose = ref(SETTING_DEFAULT_CONFIG.autoClose)
/** 是否唯一展开 */
export const uniqueOpened = ref(SETTING_DEFAULT_CONFIG.uniqueOpened)
/** 是否色弱模式 */
export const colorWeak = ref(SETTING_DEFAULT_CONFIG.colorWeak)
/** 是否灰度模式 */
export const grayMode = ref(SETTING_DEFAULT_CONFIG.grayMode)
/** 是否刷新 */
export const refresh = ref(SETTING_DEFAULT_CONFIG.refresh)
/** 是否加载节日烟花 */
export const holidayFireworksLoaded = ref(SETTING_DEFAULT_CONFIG.holidayFireworksLoaded)

/** 边框模式 */
export const boxBorderMode = ref(SETTING_DEFAULT_CONFIG.boxBorderMode)
/** 页面过渡效果 */
export const pageTransition = ref(SETTING_DEFAULT_CONFIG.pageTransition)
/** 标签页样式 */
export const tabStyle = ref(SETTING_DEFAULT_CONFIG.tabStyle)
/** 自定义圆角 */
export const customRadius = ref(SETTING_DEFAULT_CONFIG.customRadius)
/** 容器宽度 */
export const containerWidth = ref(SETTING_DEFAULT_CONFIG.containerWidth)

/** 节日日期 */
export const festivalDate = ref('')

// ── 计算属性 ──────────────────────────────────────────────────────────────────

/**
 * 获取菜单主题
 * 根据当前主题类型和暗色模式返回对应的主题配置
 */
export const getMenuTheme = computed((): MenuThemeType => {
  const list = AppConfig.themeList.filter((item) => item.theme === menuThemeType.value)
  if (isDark.value) {
    return AppConfig.darkMenuStyles[0]
  } else {
    return list[0]
  }
})

/**
 * 判断是否为暗色模式
 */
export const isDark = computed((): boolean => {
  return systemThemeType.value === SystemThemeEnum.DARK
})

/**
 * 获取菜单展开宽度
 */
export const getMenuOpenWidth = computed((): string => {
  return (menuOpenWidth.value || SETTING_DEFAULT_CONFIG.menuOpenWidth) + 'px'
})

/**
 * 获取自定义圆角
 */
export const getCustomRadius = computed((): string => {
  return (customRadius.value || SETTING_DEFAULT_CONFIG.customRadius) + 'rem'
})

/**
 * 是否显示烟花
 * 根据当前日期和节日日期判断是否显示烟花效果
 */
export const isShowFireworks = computed((): boolean => {
  return festivalDate.value === useCeremony().currentFestivalData.value?.date
})

// ── 方法 ──────────────────────────────────────────────────────────────────────

/**
 * 切换菜单布局
 * @param type 菜单类型
 */
export const switchMenuLayouts = (type: MenuTypeEnum) => {
  menuType.value = type
}

/**
 * 设置菜单展开宽度
 * @param width 宽度值
 */
export const setMenuOpenWidth = (width: number) => {
  menuOpenWidth.value = width
}

/**
 * 设置全局主题
 * @param theme 主题类型
 * @param themeMode 主题模式
 */
export const setGlopTheme = (theme: SystemThemeEnum, themeMode: SystemThemeEnum) => {
  systemThemeType.value = theme
  systemThemeMode.value = themeMode
  localStorage.setItem(StorageConfig.THEME_KEY, theme)
}

/**
 * 切换菜单样式
 * @param theme 菜单主题
 */
export const switchMenuStyles = (theme: MenuThemeEnum) => {
  menuThemeType.value = theme
}

/**
 * 设置Element Plus主题颜色
 * @param theme 主题颜色
 */
export const setElementTheme = (theme: string) => {
  systemThemeColor.value = theme
  setElementThemeColor(theme)
}

/**
 * 切换边框模式
 */
export const setBorderMode = () => {
  boxBorderMode.value = !boxBorderMode.value
}

/**
 * 设置容器宽度
 * @param width 容器宽度枚举值
 */
export const setContainerWidth = (width: ContainerWidthEnum) => {
  containerWidth.value = width
}

/**
 * 切换唯一展开模式
 */
export const setUniqueOpened = () => {
  uniqueOpened.value = !uniqueOpened.value
}

/**
 * 切换菜单按钮显示
 */
export const setButton = () => {
  showMenuButton.value = !showMenuButton.value
}

/**
 * 切换快速入口显示
 */
export const setFastEnter = () => {
  showFastEnter.value = !showFastEnter.value
}

/**
 * 切换自动关闭
 */
export const setAutoClose = () => {
  autoClose.value = !autoClose.value
}

/**
 * 切换刷新按钮显示
 */
export const setShowRefreshButton = () => {
  showRefreshButton.value = !showRefreshButton.value
}

/**
 * 切换面包屑显示
 */
export const setCrumbs = () => {
  showCrumbs.value = !showCrumbs.value
}

/**
 * 设置工作台标签显示
 * @param show 是否显示
 */
export const setWorkTab = (show: boolean) => {
  showWorkTab.value = show
}

/**
 * 切换语言切换显示
 */
export const setLanguage = () => {
  showLanguage.value = !showLanguage.value
}

/**
 * 切换进度条显示
 */
export const setNprogress = () => {
  showNprogress.value = !showNprogress.value
}

/**
 * 切换色弱模式
 */
export const setColorWeak = () => {
  colorWeak.value = !colorWeak.value
}

/**
 * 切换灰度模式
 */
export const setGrayMode = () => {
  grayMode.value = !grayMode.value
}

/**
 * 隐藏设置引导
 */
export const hideSettingGuide = () => {
  showSettingGuide.value = false
}

/**
 * 显示设置引导
 */
export const openSettingGuide = () => {
  showSettingGuide.value = true
}

/**
 * 设置页面过渡效果
 * @param transition 过渡效果名称
 */
export const setPageTransition = (transition: string) => {
  pageTransition.value = transition
}

/**
 * 设置标签页样式
 * @param style 样式名称
 */
export const setTabStyle = (style: string) => {
  tabStyle.value = style
}

/**
 * 设置菜单展开状态
 * @param open 是否展开
 */
export const setMenuOpen = (open: boolean) => {
  menuOpen.value = open
}

/**
 * 刷新页面
 */
export const reload = () => {
  refresh.value = !refresh.value
}

/**
 * 设置水印显示
 * @param visible 是否显示
 */
export const setWatermarkVisible = (visible: boolean) => {
  watermarkVisible.value = visible
}

/**
 * 设置自定义圆角
 * @param radius 圆角值
 */
export const setCustomRadius = (radius: string) => {
  customRadius.value = radius
  document.documentElement.style.setProperty('--custom-radius', `${radius}rem`)
}

/**
 * 设置节日烟花加载状态
 * @param isLoad 是否已加载
 */
export const setholidayFireworksLoaded = (isLoad: boolean) => {
  holidayFireworksLoaded.value = isLoad
}

/**
 * 设置节日文本显示
 * @param show 是否显示
 */
export const setShowFestivalText = (show: boolean) => {
  showFestivalText.value = show
}

/**
 * 设置节日日期
 * @param date 日期字符串
 */
export const setFestivalDate = (date: string) => {
  festivalDate.value = date
}

/**
 * 设置双菜单文本显示
 * @param show 是否显示
 */
export const setDualMenuShowText = (show: boolean) => {
  dualMenuShowText.value = show
}
