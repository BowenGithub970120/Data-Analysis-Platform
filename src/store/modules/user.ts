/**
 * 用户状态管理模块
 *
 * 本文件为 thin wrapper，实际逻辑在 src/logic/useUserLogic.ts
 *
 * @module store/modules/user
 */
import { defineStore } from 'pinia'
import {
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
  getSettingState,
  getWorktabState,
  getDictLabelByValue,
  setDictMap,
  clearDictCache,
  setButtonPermissions,
  setUserInfo,
  setLoginStatus,
  setLanguage,
  setSearchHistory,
  setLockStatus,
  setLockPassword,
  logOut,
  checkAndClearWorkTabs,
  fetchUserInfo,
  fetchDictList,
  fetchButtonPermissions
} from '@/logic/useUserLogic'

export const useUserStore = defineStore(
  'userStore',
  () => ({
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
    getSettingState,
    getWorktabState,
    getDictLabelByValue,
    setDictMap,
    clearDictCache,
    setButtonPermissions,
    setUserInfo,
    setLoginStatus,
    setLanguage,
    setSearchHistory,
    setLockStatus,
    setLockPassword,
    logOut,
    checkAndClearWorkTabs,
    fetchUserInfo,
    fetchDictList,
    fetchButtonPermissions
  }),
  {
    persist: {
      storage: sessionStorage,
      pick: ['isLogin', 'language', 'isLock']
    }
  }
)
