import { useSettingStore } from '@/store/modules/setting'
import { MenuThemeEnum, MenuTypeEnum } from '@/enums/appEnum'

/**
 * 设置状态管理
 */
export function useSettingsState() {
  const settingStore = useSettingStore()

  // 色弱模式初始化
  const initColorWeak = () => {
    const el = document.getElementsByTagName('html')[0]
    if (settingStore.colorWeak) {
      setTimeout(() => {
        el.classList.add('color-weak')
      }, 100)
    }
  }

  // 灰度模式初始化
  const initGrayMode = () => {
    const el = document.getElementsByTagName('html')[0]
    if (settingStore.grayMode) {
      setTimeout(() => {
        el.classList.add('gray-mode')
      }, 100)
    }
  }

  // 菜单布局切换
  const switchMenuLayouts = (type: MenuTypeEnum) => {
    if (type === MenuTypeEnum.LEFT || type === MenuTypeEnum.TOP_LEFT) {
      settingStore.setMenuOpen(true)
    }
    settingStore.switchMenuLayouts(type)
    if (type === MenuTypeEnum.DUAL_MENU) {
      settingStore.switchMenuStyles(MenuThemeEnum.DESIGN)
      settingStore.setMenuOpen(true)
    }
  }

  return {
    // 方法
    initColorWeak,
    initGrayMode,
    switchMenuLayouts
  }
}
