/**
 * 按钮权限控制 Hook
 *
 * 用于检查当前用户是否有某个按钮的权限
 */

import { computed } from 'vue'
import { useUserStore } from '@/store/modules/user'

export function useButtonPermission() {
  const userStore = useUserStore()

  // 获取当前用户的按钮权限列表
  const buttonPermissions = computed(() => {
    return userStore.buttonPermissions || []
  })

  /**
   * 检查是否有某个按钮权限
   * @param permission 按钮权限标识，如 'market-data:edit'
   * @returns 是否有权限
   */
  const hasPermission = (permission: string): boolean => {
    if (!permission) return true

    const userInfo = userStore.info
    const roles = userInfo?.roles || []

    // 只有明确是 R_SUPER 角色才拥有所有权限
    // 移除了模糊匹配，避免误判
    if (roles.includes('R_SUPER')) {
      return true
    }

    // 检查按钮权限列表
    return buttonPermissions.value.includes(permission)
  }

  /**
   * 检查是否有任意一个权限
   * @param permissions 按钮权限标识数组
   * @returns 是否有任意一个权限
   */
  const hasAnyPermission = (permissions: string[]): boolean => {
    if (!permissions || permissions.length === 0) return true
    return permissions.some((permission) => hasPermission(permission))
  }

  /**
   * 检查是否有所有权限
   * @param permissions 按钮权限标识数组
   * @returns 是否有所有权限
   */
  const hasAllPermissions = (permissions: string[]): boolean => {
    if (!permissions || permissions.length === 0) return true
    return permissions.every((permission) => hasPermission(permission))
  }

  return {
    buttonPermissions,
    hasPermission,
    hasAnyPermission,
    hasAllPermissions
  }
}
