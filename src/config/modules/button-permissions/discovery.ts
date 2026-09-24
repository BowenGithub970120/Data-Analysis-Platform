/**
 * 按钮权限自动发现与合并。
 *
 * 从路由树与视图源码收集已声明的权限码，构建自动模块，再与静态配置按
 * 「静态优先」合并，并注入 AUTH_MARK_META 中声明的 extraActions，
 * 产出 `getMergedButtonPermissionConfig()` 这一份运行时真相。
 */

import { type AppRouteRecord } from '@/types/router'
import type { UnifiedButtonPermissionModule } from './shared'
import { AUTH_MARK_META, buildButtonPermissionConfigFromRoutes } from './auth-mark'
import { deriveButtonKeysFromAuthMark, collectAuthMarkInfosFromRoutes } from './auth-mark'
import { inferDisplayLabel } from './infer'
import { routeModules } from '@/router/modules'
import { BUTTON_PERMISSION_CONFIG } from './aggregate'

function collectButtonPermissionKeysFromRoutes(routes: AppRouteRecord[]): string[] {
  const collected = new Set<string>()
  const authMarkInfos = collectAuthMarkInfosFromRoutes(routes)

  authMarkInfos.forEach(({ authMark, authActions, authExcludeActions }) => {
    const buttonKeys = deriveButtonKeysFromAuthMark(authMark, authActions, authExcludeActions)
    buttonKeys.forEach((key) => collected.add(key))
  })

  return Array.from(collected)
}

function collectButtonPermissionKeysFromViewSources(): string[] {
  // 临时禁用：import.meta.glob 的 raw 导入导致构建错误
  // TODO: 使用正确的路径解析后重新启用
  return []
}

function collectButtonPermissionKeys(): string[] {
  return Array.from(
    new Set([
      ...collectButtonPermissionKeysFromRoutes(routeModules),
      ...collectButtonPermissionKeysFromViewSources()
    ])
  )
}

function buildAutoButtonPermissionModules(): UnifiedButtonPermissionModule[] {
  return buildButtonPermissionConfigFromRoutes()
}

function mergeButtonPermissionModules(
  autoModules: UnifiedButtonPermissionModule[],
  staticModules: UnifiedButtonPermissionModule[]
): UnifiedButtonPermissionModule[] {
  const moduleMap = new Map<string, UnifiedButtonPermissionModule>()

  // 先加载自动发现的模块
  autoModules.forEach((mod) => {
    moduleMap.set(mod.key, {
      key: mod.key,
      label: mod.label,
      groups: mod.groups.map((g) => ({
        key: g.key,
        label: g.label,
        buttons: [...g.buttons]
      }))
    })
  })

  // 用静态配置覆盖/补充（静态配置优先级更高）
  staticModules.forEach((staticMod) => {
    if (!moduleMap.has(staticMod.key)) {
      moduleMap.set(staticMod.key, {
        key: staticMod.key,
        label: staticMod.label,
        groups: []
      })
    }

    const targetModule = moduleMap.get(staticMod.key)!

    staticMod.groups.forEach((staticGroup) => {
      let targetGroup = targetModule.groups.find((g) => g.key === staticGroup.key)
      if (!targetGroup) {
        targetGroup = {
          key: staticGroup.key,
          label: staticGroup.label,
          buttons: []
        }
        targetModule.groups.push(targetGroup)
      }

      staticGroup.buttons.forEach((button) => {
        const existingIdx = targetGroup!.buttons.findIndex((b) => b.key === button.key)
        if (existingIdx >= 0) {
          // 静态配置覆盖 label/icon
          targetGroup!.buttons[existingIdx] = { ...button }
        } else {
          targetGroup!.buttons.push({ ...button })
        }
      })
    })
  })

  return Array.from(moduleMap.values())
}

export function getMergedButtonPermissionConfig(): UnifiedButtonPermissionModule[] {
  const merged = mergeButtonPermissionModules(
    buildAutoButtonPermissionModules(),
    BUTTON_PERMISSION_CONFIG
  )

  // 注入 AUTH_MARK_META 中声明的 extraActions，确保 view-config 等特殊按钮
  // 不会被 buildAutoButtonPermissionModules（仅从路由 meta.authActions 推导）遗漏
  for (const [authMark, meta] of Object.entries(AUTH_MARK_META)) {
    if (!meta.extraActions) continue

    const segments = authMark.split(':')
    const moduleKey = segments.length >= 2 ? segments.slice(0, 2).join(':') : segments[0]
    const groupKey = authMark

    // 查找或创建目标 module
    let module = merged.find((m) => m.key === moduleKey)
    if (!module) {
      module = {
        key: moduleKey,
        label: inferDisplayLabel(moduleKey, moduleKey),
        groups: []
      }
      merged.push(module)
    }

    // 查找或创建目标 group
    let group = module.groups.find((g) => g.key === groupKey)
    if (!group) {
      group = {
        key: groupKey,
        label: inferDisplayLabel(groupKey, groupKey),
        buttons: []
      }
      module.groups.push(group)
    }

    // 将 extraActions 作为 button items 注入（已存在的不重复添加）
    for (const [actionKey, actionMeta] of Object.entries(meta.extraActions)) {
      const buttonKey = `${authMark}:${actionKey}`
      if (!group.buttons.some((b) => b.key === buttonKey)) {
        group.buttons.push({
          key: buttonKey,
          label: actionMeta.label,
          icon: actionMeta.icon
        })
      }
    }
  }

  return merged
}

export function getAutoDiscoveredButtonPermissions(): string[] {
  return collectButtonPermissionKeys()
}

export function getMissingConfiguredButtonPermissions(): string[] {
  const configured = new Set(
    BUTTON_PERMISSION_CONFIG.flatMap((module) =>
      module.groups.flatMap((group) => group.buttons.map((button) => button.key))
    )
  )

  return getAutoDiscoveredButtonPermissions().filter((key) => !configured.has(key))
}
