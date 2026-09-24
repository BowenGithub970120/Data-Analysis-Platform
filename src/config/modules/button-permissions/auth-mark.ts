/**
 * authMark 元数据与路由自动推导。
 *
 * AUTH_MARK_META 声明各页面除默认 add/edit/delete/export 之外的特殊按钮
 * （分配菜单、重置密码、版本管理 …）；本模块再从 `routeModules` 走一遍路由树，
 * 收集 authMark / authActions / authExcludeActions 并自动构建权限模块配置。
 */

import { routeModules } from '@/router/modules'
import { type AppRouteRecord } from '@/types/router'
import type { UnifiedButtonPermissionModule } from './shared'
import { inferDisplayLabel, inferButtonLabelFromAuthKey, inferButtonIconFromAuthKey } from './infer'

// ============================================================
// 默认按钮动作集 — 每个页面默认拥有 add/edit/delete/export
// ============================================================
const DEFAULT_ACTIONS = ['add', 'edit', 'delete', 'export'] as const

// ============================================================
// AUTH_MARK_META — 特殊按钮的 label/icon 元数据
// 默认 add/edit/delete/export 自动推断，不在此声明
// ============================================================
interface AuthMarkExtraAction {
  label: string
  icon: string
}

export const AUTH_MARK_META: Record<
  string,
  {
    label?: string
    icon?: string
    extraActions?: Record<string, AuthMarkExtraAction>
  }
> = {
  'iam:role': {
    extraActions: {
      assign_menu: { label: '分配菜单', icon: 'ri:menu-2-line' },
      assign_button: { label: '分配按钮', icon: 'ri:key-2-line' },
      assign_user: { label: '分配用户', icon: 'ri:user-add-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'iam:user': {
    extraActions: {
      resetPassword: { label: '重置密码', icon: 'ri:lock-password-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'iam:menu': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'iam:dept': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'iam:notification': {
    extraActions: {
      clear: { label: '清空通知', icon: 'ri:delete-bin-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'monitor:ip': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'monitor:logs': {
    extraActions: {
      clear: { label: '清空日志', icon: 'ri:delete-bin-line' },
      view: { label: '查看详情', icon: 'ri:eye-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'monitor:online-users': {
    extraActions: {
      forceLogout: { label: '强制下线', icon: 'ri:logout-box-r-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'data:dict': {
    extraActions: {
      batchDelete: { label: '批量删除字典', icon: 'ri:delete-bin-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'data:basedata': {
    extraActions: {
      addTab: { label: '新增Tab', icon: 'ri:add-line' },
      editTab: { label: '编辑Tab', icon: 'ri:edit-line' },
      deleteTab: { label: '删除Tab', icon: 'ri:delete-bin-line' },
      manage: { label: '管理Tab', icon: 'ri:settings-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'article:recycle': {
    extraActions: {
      restore: { label: '恢复文章', icon: 'ri:arrow-go-back-line' },
      clear: { label: '清空回收站', icon: 'ri:delete-bin-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'business-analysis:profit-analysis': {
    extraActions: {
      import: { label: '导入', icon: 'ri:upload-line' },
      'export-detail': { label: '导出明细', icon: 'ri:download-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'business-analysis:break-even-analysis': {
    extraActions: {
      import: { label: '导入', icon: 'ri:upload-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'customer-analysis:basic-info': {
    extraActions: {
      import: { label: '导入', icon: 'ri:upload-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'customer-analysis:business-analysis': {
    extraActions: {
      import: { label: '导入', icon: 'ri:upload-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'customer-analysis:risk-management': {
    extraActions: {
      import: { label: '导入', icon: 'ri:upload-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'quant-analysis:strategy': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' },
      copy: { label: '复制策略', icon: 'ri:file-copy-line' },
      import: { label: '导入', icon: 'ri:upload-line' },
      'export-template': { label: '导出模板', icon: 'ri:download-line' }
    }
  },
  'quant-analysis:backtest-hub': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' },
      stop: { label: '停止回测', icon: 'ri:stop-line' },
      'view-log': { label: '查看日志', icon: 'ri:file-list-line' }
    }
  },
  'quant-analysis:factor': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'quant-analysis:paper-trade': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' },
      start: { label: '启动交易', icon: 'ri:play-line' },
      stop: { label: '停止交易', icon: 'ri:stop-line' },
      reset: { label: '重置账户', icon: 'ri:refresh-line' }
    }
  },
  'quant-analysis:monitor': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'system:crawler-console': {
    extraActions: {
      start: { label: '启动', icon: 'ri:play-line' },
      stop: { label: '停止', icon: 'ri:stop-line' },
      restart: { label: '重启', icon: 'ri:refresh-line' },
      'view-log': { label: '查看日志', icon: 'ri:file-list-line' },
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'system:user-center': {
    extraActions: {
      operation: { label: '操作列', icon: 'ri:menu-line' }
    }
  },
  'market-analysis:macro-analysis': {
    extraActions: {
      config: { label: '参数配置', icon: 'ri:settings-3-line' },
      'view-config': { label: '查看参数配置', icon: 'ri:settings-3-line' },
      upload: { label: '上传Excel', icon: 'ri:upload-line' },
      download: { label: '下载模板', icon: 'ri:download-line' },
      train: { label: '训练模型', icon: 'ri:play-circle-line' }
    }
  },
  'market-analysis:insight': {
    extraActions: {
      config: { label: '统一设置', icon: 'ri:settings-3-line' },
      'save-settings': { label: '保存设置', icon: 'ri:save-line' },
      exog: { label: '外部变量', icon: 'ri:eye-line' },
      version: { label: '版本管理', icon: 'ri:git-commit-line' }
    }
  }
}

// ============================================================
// deriveButtonKeysFromAuthMark — 从页面级 authMark 推导按钮权限码
// ============================================================
export function deriveButtonKeysFromAuthMark(
  authMark: string,
  extraActions?: string[],
  excludeActions?: string[]
): string[] {
  const baseActions = DEFAULT_ACTIONS.filter((a) => !excludeActions?.includes(a))
  const allActions = [...new Set([...baseActions, ...(extraActions || [])])]
  return allActions.map((action) => `${authMark}:${action}`)
}

// ============================================================
// 从路由树收集 authMark + authActions + authExcludeActions
// ============================================================
interface RouteAuthMarkInfo {
  authMark: string
  authActions?: string[]
  authExcludeActions?: string[]
}

export function collectAuthMarkInfosFromRoutes(routes: AppRouteRecord[]): RouteAuthMarkInfo[] {
  const result: RouteAuthMarkInfo[] = []
  const seen = new Set<string>()

  const walk = (items: AppRouteRecord[]) => {
    items.forEach((item) => {
      if (item.meta?.authMark) {
        const authMark = item.meta.authMark
        if (!seen.has(authMark)) {
          seen.add(authMark)
          result.push({
            authMark,
            authActions: item.meta.authActions,
            authExcludeActions: item.meta.authExcludeActions
          })
        }
      }
      if (item.children?.length) {
        walk(item.children)
      }
    })
  }

  walk(routes)
  return result
}

// ============================================================
// buildButtonPermissionConfig — 从路由 authMark 自动构建配置
// ============================================================
export function buildButtonPermissionConfigFromRoutes(): UnifiedButtonPermissionModule[] {
  const authMarkInfos = collectAuthMarkInfosFromRoutes(routeModules)

  const moduleMap = new Map<string, UnifiedButtonPermissionModule>()

  authMarkInfos.forEach(({ authMark, authActions, authExcludeActions }) => {
    const segments = authMark.split(':')
    const moduleKey = segments.length >= 2 ? segments.slice(0, 2).join(':') : segments[0]
    const groupKey = authMark

    // 推导按钮权限码
    const buttonKeys = deriveButtonKeysFromAuthMark(authMark, authActions, authExcludeActions)

    if (!moduleMap.has(moduleKey)) {
      moduleMap.set(moduleKey, {
        key: moduleKey,
        label: inferDisplayLabel(moduleKey, moduleKey),
        groups: []
      })
    }

    const module = moduleMap.get(moduleKey)!
    let group = module.groups.find((g) => g.key === groupKey)
    if (!group) {
      group = {
        key: groupKey,
        label: inferDisplayLabel(groupKey, groupKey),
        buttons: []
      }
      module.groups.push(group)
    }

    buttonKeys.forEach((buttonKey) => {
      if (!group!.buttons.some((b) => b.key === buttonKey)) {
        group!.buttons.push({
          key: buttonKey,
          label: inferButtonLabelFromAuthKey(buttonKey),
          icon: inferButtonIconFromAuthKey(buttonKey)
        })
      }
    })
  })

  return Array.from(moduleMap.values())
}
