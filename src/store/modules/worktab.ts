/**
 * 工作标签页状态管理模块
 *
 * 本文件为 thin wrapper，实际逻辑在 src/logic/useWorktabLogic.ts
 *
 * @module store/modules/worktab
 */
import { defineStore } from 'pinia'
import {
  current,
  opened,
  keepAliveExclude,
  hasOpenedTabs,
  hasMultipleTabs,
  currentTabIndex,
  openTab,
  removeTab,
  removeLeft,
  removeRight,
  removeOthers,
  removeAll,
  toggleFixedTab,
  validateWorktabs,
  clearAll,
  getStateSnapshot,
  findTabIndex,
  getTab,
  isTabClosable,
  addKeepAliveExclude,
  removeKeepAliveExclude,
  markTabsToRemove,
  getTabTitle,
  updateTabTitle,
  resetTabTitle
} from '@/logic/useWorktabLogic'

export const useWorktabStore = defineStore(
  'worktabStore',
  () => ({
    // 状态
    current,
    opened,
    keepAliveExclude,

    // 计算属性
    hasOpenedTabs,
    hasMultipleTabs,
    currentTabIndex,

    // 方法
    openTab,
    removeTab,
    removeLeft,
    removeRight,
    removeOthers,
    removeAll,
    toggleFixedTab,
    validateWorktabs,
    clearAll,
    getStateSnapshot,

    // 工具方法
    findTabIndex,
    getTab,
    isTabClosable,
    addKeepAliveExclude,
    removeKeepAliveExclude,
    markTabsToRemove,
    getTabTitle,
    updateTabTitle,
    resetTabTitle
  }),
  {
    persist: {
      key: 'worktab',
      storage: sessionStorage
    }
  }
)
