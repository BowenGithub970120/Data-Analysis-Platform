/**
 * useAuth - 权限验证管理
 *
 * 提供统一的权限验证功能，支持前端和后端两种权限模式。
 * 用于控制页面按钮、操作等功能的显示和访问权限。
 *
 * ## 主要功能
 *
 * 1. 权限检查 - 检查用户是否拥有指定的权限标识
 * 2. 双模式支持 - 自动适配前端模式和后端模式的权限验证
 * 3. 超级管理员 - 自动拥有所有权限
 * 4. 按钮权限 - 优先使用新的按钮权限系统
 *
 * ## 使用示例
 *
 * ```typescript
 * const { hasAuth } = useAuth()
 *
 * // 检查是否有新增权限
 * if (hasAuth('article:add')) {
 *   // 显示新增按钮
 * }
 *
 * // 在模板中使用
 * <el-button v-if="hasAuth('article:edit')">编辑</el-button>
 * <el-button v-if="hasAuth('article:delete')">删除</el-button>
 * ```
 *
 * @module useAuth
 */
import { storeToRefs } from '@/store'
import { useUserStore } from '@/store/modules/user'
import { useAppMode } from '@/hooks/core/useAppMode'
import type { AppRouteRecord } from '@/types/router'
import { useMenuStore } from '@/store/modules/menu'

export const useAuth = () => {
  const { isFrontendMode } = useAppMode()
  const userStore = useUserStore()
  const menuStore = useMenuStore()
  const { info, buttonPermissions } = storeToRefs(userStore)
  const { buttonList } = storeToRefs(menuStore)

  /**
   * 检查是否为管理员角色（超级管理员或管理员）
   * @returns 是否为管理员
   */
  const isAdmin = (): boolean => {
    const userInfo = info!.value
    const roles: string[] = (userInfo?.roles as string[]) || []
    return roles.includes('R_SUPER') || roles.includes('R_ADMIN')
  }

  /**
   * 检查是否拥有某权限标识（前后端模式通用）
   * @param auth 权限标识
   * @returns 是否有权限
   */
  const hasAuth = (auth: string): boolean => {
    // 超级管理员自动拥有所有权限
    const userInfo = info!.value
    const roles = (userInfo?.roles as string[] | undefined) ?? []
    const isSuperAdmin = roles.includes('R_SUPER')
    if (isSuperAdmin) {
      return true
    }

    // 优先使用新的按钮权限系统
    const perms = buttonPermissions!.value ?? []
    if (perms.length > 0) {
      return perms.includes(auth)
    }

    // 前端模式 - 降级到旧系统
    if (isFrontendMode.value) {
      const frontendAuthList: string[] = (userInfo as { buttons?: string[] })?.buttons ?? []
      return frontendAuthList.includes(auth)
    }

    // 后端模式 - 降级到旧系统
    const list = buttonList!.value
    const backendAuthList: AppRouteRecord[] = Array.isArray(list)
      ? (list as AppRouteRecord[])
      : []
    return backendAuthList.some((item) => item?.name === auth)
  }

  return {
    hasAuth,
    isAdmin
  }
}
