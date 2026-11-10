/**
 * Auth 编排器
 *
 * 负责登录/登出时的跨模块协调：
 * - 登出：清理 auth 状态 → 发布 auth:logout 事件 → 跳转登录页
 * - 登录：设置语言时的页面标题更新
 *
 * 各 Store/模块通过监听 authEventBus 的 'auth:logout' 事件自行清理，
 * 不再由 logout 直接调用各模块的 reset 方法。
 *
 * @module logic/authCoordinator
 */

import { router } from '@/router'
import { setPageTitle } from '@/utils/router'
import { logout } from '@/api/auth'
import { authEventBus } from './authEventManager'
import {
  resetAuthState,
  getCurrentUserId,
  getAndClearLastUserId,
  setLanguageState
} from './authStateManager'
import { type LanguageEnum } from '@/enums/appEnum'

/**
 * 退出登录
 *
 * 流程：
 * 1. 重置 auth 状态（纯状态清理）
 * 2. 调用 API logout（Supabase signOut）
 * 3. 发布 auth:logout 事件（各模块监听后自行清理）
 * 4. 跳转到登录页
 */
export const logOut = async () => {
  // 1. 重置 auth 状态（先清本地，避免失败时残留登录态）
  resetAuthState()

  try {
    // 2. 调用 API 登出
    await logout()
  } finally {
    // 3~4. 无论服务端登出成功与否，都要清理各模块并回到登录页；
    // 失败时异常继续上抛由调用方给出提示，但绝不把用户卡在原页面。
    authEventBus.emit('auth:logout')

    const currentRoute = router.currentRoute.value
    const redirect = currentRoute.name !== 'Login' ? currentRoute.fullPath : undefined
    await router.push({
      name: 'Login',
      query: redirect ? { redirect } : undefined
    })
  }
}

/**
 * 检查并清理工作台标签页
 * 如果不是同一用户登录，清空工作台标签页
 *
 * 注意：这里仍需 worktabStore，因为清理 worktab 是 worktab 模块的职责。
 * 但调用方是 useUserLogic（已依赖 worktabStore），所以在这里显式传入。
 */
export const checkAndClearWorkTabs = (clearWorktabFn: () => void) => {
  const lastUserId = getAndClearLastUserId()
  const currentUserId = getCurrentUserId()

  if (!currentUserId) return
  if (!lastUserId) return

  if (String(currentUserId) !== lastUserId) {
    clearWorktabFn()
  }
}

/**
 * 设置语言（含页面标题更新）
 * 这是唯一需要跨模块协调的语言设置操作
 */
export const setLanguageWithPageTitle = (lang: LanguageEnum) => {
  setPageTitle(router.currentRoute.value)
  setLanguageState(lang)
}
