/**
 * 用户逻辑 Composable
 *
 * 提供用户登录状态、个人信息、语言设置、搜索历史、锁屏状态等管理逻辑（不含 Pinia 持久化）
 * 由 useUserStore 引用作为 thin wrapper
 *
 * 重构后：状态管理委托给 authStateManager，跨模块协调委托给 authCoordinator。
 * 本文件仅做组合和 re-export，不再直接依赖 router、menuStore、worktabStore 等模块。
 *
 * @module logic/useUserLogic
 */

// ── 状态管理（纯状态，不依赖 router/store） ──────────────────────────────────
export {
  language,
  isLogin,
  isLock,
  lockPassword,
  info,
  searchHistory,
  dictMap,
  buttonPermissions,
  getDictMap,
  getUserInfo,
  getDictLabelByValue,
  setDictMap,
  clearDictCache,
  setButtonPermissions,
  setUserInfo,
  setLoginStatus,
  setSearchHistory,
  setLockStatus,
  setLockPassword,
  fetchUserInfo,
  fetchDictList,
  fetchButtonPermissions
} from './authStateManager'

// ── 编排层（跨模块协调） ──────────────────────────────────────────────────────
export { logOut } from './authCoordinator'

// ── 事件总线（供 Store 等模块监听 auth 事件） ────────────────────────────────
export { authEventBus } from './authEventManager'

// ── 需要跨模块协调的方法（保持 API 契约） ─────────────────────────────────────

import { computed } from 'vue'
import { useSettingStore } from '@/store/modules/setting'
import { useWorktabStore } from '@/store/modules/worktab'
import {
  setLanguageWithPageTitle,
  checkAndClearWorkTabs as _checkAndClearWorkTabs
} from './authCoordinator'
import { type LanguageEnum } from '@/enums/appEnum'

/** 获取设置状态（计算属性，保持原 API 契约） */
export const getSettingState = computed(() => useSettingStore().$state)

/** 获取工作台状态（计算属性，保持原 API 契约） */
export const getWorktabState = computed(() => useWorktabStore().$state)

/**
 * 设置语言（含页面标题更新）
 */
export const setLanguage = (lang: LanguageEnum) => {
  setLanguageWithPageTitle(lang)
}

/**
 * 检查并清理工作台标签页
 * 如果不是同一用户登录，清空工作台标签页
 * 封装 authCoordinator 的通用版本，注入 worktabStore 的清理逻辑
 */
export const checkAndClearWorkTabs = () => {
  _checkAndClearWorkTabs(() => {
    const worktabStore = useWorktabStore()
    worktabStore.opened = []
    worktabStore.keepAliveExclude = []
  })
}
