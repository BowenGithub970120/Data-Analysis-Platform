/**
 * =============================================================================
 * Supabase 权限管理 Hook
 * 项目：数据分析平台
 * =============================================================================
 */

import { computed } from 'vue'
import type { DirectiveBinding } from 'vue'
import { useSupabase } from '@/hooks/core/useSupabase'
import { getSession as getAuthSession } from '@/services/auth/auth-service'
import { RoleCode, isSuperAdmin, isAdmin, hasRole, hasPermission } from '@/config/supabase.config'
import type { AppUser, Role, Menu } from '@/types/supabase'

const { supabase } = useSupabase()

/**
 * 权限管理 Hook
 */
export function usePermission() {
  // 当前用户信息
  const currentUser = ref<AppUser | null>(null)
  const currentRole = ref<Role | null>(null)
  const userPermissions = ref<string[]>([])
  const userMenus = ref<Menu[]>([])

  /**
   * 获取当前用户信息
   */
  const fetchCurrentUser = async () => {
    try {
      const { data: session } = await getAuthSession()
      const uid = session?.session?.user?.id

      if (!uid) {
        currentUser.value = null
        currentRole.value = null
        userPermissions.value = []
        return
      }

      const { data, error } = await supabase
        .from('app_users')
        .select('*, roles(*)')
        .eq('auth_user_id', uid)
        .single()

      if (error) {
        console.error('获取用户信息失败:', error)
        return
      }

      currentUser.value = data as unknown as AppUser
      currentRole.value = data.roles as unknown as Role

      // 设置权限
      if (data.roles?.role_code === RoleCode.SUPER) {
        userPermissions.value = ['*']
      } else {
        // 根据角色获取权限（可以从配置或数据库获取）
        userPermissions.value = getRolePermissions(data.roles?.role_code)
      }
    } catch (error) {
      console.error('获取用户信息异常:', error)
    }
  }

  /**
   * 获取用户菜单
   */
  const fetchUserMenus = async () => {
    try {
      const { data, error } = await supabase.rpc('get_menus_for_current_user')

      if (error) {
        console.error('获取用户菜单失败:', error)
        return
      }

      userMenus.value = data as unknown as Menu[]
    } catch (error) {
      console.error('获取用户菜单异常:', error)
    }
  }

  /**
   * 根据角色代码获取权限列表
   */
  const getRolePermissions = (roleCode?: string): string[] => {
    if (!roleCode) return []

    switch (roleCode) {
      case RoleCode.SUPER:
        return ['*']
      case RoleCode.ADMIN:
        return [
          'user:read',
          'user:create',
          'user:update',
          'user:delete',
          'dept:read',
          'dept:create',
          'dept:update',
          'dept:delete',
          'menu:read'
        ]
      case RoleCode.USER:
        return ['dashboard:read', 'profile:read', 'profile:update']
      default:
        return []
    }
  }

  /**
   * 检查是否拥有指定权限
   */
  const checkPermission = (permission: string): boolean => {
    return hasPermission(userPermissions.value, permission)
  }

  /**
   * 检查是否拥有指定角色
   */
  const checkRole = (roles: RoleCode[]): boolean => {
    if (!currentRole.value?.roleCode) return false
    return hasRole(currentRole.value.roleCode, roles)
  }

  /**
   * 是否为超级管理员
   */
  const isSuperAdminUser = computed(() => {
    return currentRole.value?.roleCode === RoleCode.SUPER
  })

  /**
   * 是否为管理员（包括超级管理员）
   */
  const isAdminUser = computed(() => {
    return isAdmin(currentRole.value?.roleCode || '')
  })

  /**
   * 是否为普通用户
   */
  const isNormalUser = computed(() => {
    return currentRole.value?.roleCode === RoleCode.USER
  })

  /**
   * 用户角色代码
   */
  const roleCode = computed(() => currentRole.value?.roleCode || '')

  /**
   * 用户角色名称
   */
  const roleName = computed(() => currentRole.value?.roleName || '')

  /**
   * 初始化
   */
  const init = async () => {
    await fetchCurrentUser()
    await fetchUserMenus()
  }

  return {
    // 状态
    currentUser,
    currentRole,
    userPermissions,
    userMenus,
    roleCode,
    roleName,
    isSuperAdminUser,
    isAdminUser,
    isNormalUser,

    // 方法
    fetchCurrentUser,
    fetchUserMenus,
    checkPermission,
    checkRole,
    init
  }
}

/**
 * 权限指令（用于 v-permission）
 */
export const permissionDirective = {
  mounted(el: HTMLElement, binding: DirectiveBinding<string>) {
    const { value } = binding
    const { checkPermission } = usePermission()

    if (value && !checkPermission(value)) {
      el.parentNode?.removeChild(el)
    }
  }
}

/**
 * 角色指令（用于 v-role）
 */
export const roleDirective = {
  mounted(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
    const { value } = binding
    const { checkRole } = usePermission()

    const roles = Array.isArray(value) ? value : [value]
    if (value && !checkRole(roles as RoleCode[])) {
      el.parentNode?.removeChild(el)
    }
  }
}
