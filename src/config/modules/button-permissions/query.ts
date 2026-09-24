/**
 * 按钮权限对外查询接口。
 *
 * 全部基于 `getMergedButtonPermissionConfig()` 派生：角色映射、权限模块树、
 * 全量权限码、角色→权限码 Map、单键元数据查询，以及运行时路由记录构造。
 */

import { type AppRouteRecord } from '@/types/router'
import type { UnifiedButtonPermissionItem, UnifiedButtonPermissionModule } from './shared'
import { defaultButtonIcon } from './shared'
import type { UnifiedButtonPermissionRoleMapping } from './infer'
import {
  BUTTON_PERMISSION_ROLE_MAPPINGS,
  R_USER_DENY_PATTERNS,
  inferRolesFromRoutePath
} from './infer'
import { getMergedButtonPermissionConfig } from './discovery'

// 注：AUTH_MARK_META / deriveButtonKeysFromAuthMark 由 ./auth-mark 声明并导出，
// barrel 的 `export *` 已把它们带上，此处不再重复 re-export（重复会导致
// `export *` 同名歧义而被静默丢弃）。

export function getUnifiedButtonPermissionRoleMappings(): UnifiedButtonPermissionRoleMapping[] {
  return BUTTON_PERMISSION_ROLE_MAPPINGS.map((item) => ({
    moduleKey: item.moduleKey,
    roles: [...item.roles]
  }))
}

export function getUnifiedButtonPermissionModules(): UnifiedButtonPermissionModule[] {
  return getMergedButtonPermissionConfig().map((module) => ({
    ...module,
    groups: module.groups.map((group) => ({
      ...group,
      buttons: group.buttons.map((button) => ({ ...button }))
    }))
  }))
}

export function getAllUnifiedButtonPermissionKeys(): string[] {
  return getMergedButtonPermissionConfig().flatMap((module) =>
    module.groups.flatMap((group) => group.buttons.map((button) => button.key))
  )
}

export function getUnifiedButtonPermissionRoleMap(): Map<string, Set<string>> {
  const roleMap = new Map<string, Set<string>>()

  getMergedButtonPermissionConfig().forEach((module) => {
    module.groups.forEach((group) => {
      const inferredRoles = inferRolesFromRoutePath(group.key)
      const fallbackRoles = inferredRoles.length
        ? inferredRoles
        : inferRolesFromRoutePath(module.key)
      if (!fallbackRoles.length) return

      group.buttons.forEach((button) => {
        fallbackRoles.forEach((roleCode) => {
          if (!roleMap.has(roleCode)) {
            roleMap.set(roleCode, new Set())
          }
          roleMap.get(roleCode)?.add(button.key)
        })
      })
    })
  })

  // 对 R_USER 角色过滤掉禁止的权限码（导出/导入/上传）
  const rUserPermissions = roleMap.get('R_USER')
  if (rUserPermissions) {
    const filtered = new Set<string>()
    for (const perm of rUserPermissions) {
      const isDenied = R_USER_DENY_PATTERNS.some((pattern) => pattern.test(perm))
      if (!isDenied) {
        filtered.add(perm)
      }
    }
    roleMap.set('R_USER', filtered)
  }

  return roleMap
}

export function findUnifiedButtonPermissionMeta(
  buttonKey: string
): UnifiedButtonPermissionItem | null {
  for (const module of getMergedButtonPermissionConfig()) {
    for (const group of module.groups) {
      const target = group.buttons.find((button) => button.key === buttonKey)
      if (target) {
        return { ...target }
      }
    }
  }
  return null
}

export function createRuntimeButtonPermissionRouteRecords(): AppRouteRecord[] {
  return getMergedButtonPermissionConfig().map((module) => ({
    path: `/${module.key}`,
    name: `${module.key}-buttons-root`,
    component: '/index/index',
    meta: {
      title: module.label,
      icon: defaultButtonIcon,
      roles: inferRolesFromRoutePath(module.key),
      isHide: true
    },
    children: module.groups.map((group) => ({
      path: group.key,
      name: `${group.key}-buttons-group`,
      component: '/index/index',
      meta: {
        title: group.label,
        icon: defaultButtonIcon,
        roles: inferRolesFromRoutePath(group.key).length
          ? inferRolesFromRoutePath(group.key)
          : inferRolesFromRoutePath(module.key),
        isHide: true
      },
      children: group.buttons.map((button) => ({
        path: button.key,
        name: button.key,
        type: 'button',
        meta: {
          title: button.label,
          icon: button.icon,
          roles: inferRolesFromRoutePath(group.key).length
            ? inferRolesFromRoutePath(group.key)
            : inferRolesFromRoutePath(module.key),
          isAuthButton: true,
          authMark: button.key,
          isHide: true
        }
      }))
    }))
  }))
}
