/**
 * 角色映射表与 label / icon 推断函数。
 *
 * 从路由 path 反推允许角色（R_SUPER / R_ADMIN / R_USER），以及从按钮动作名
 * （add / resetPassword / view-log …）推断中文标签与 Remix 图标。
 * 同时承载 R_USER 禁止权限码的匹配模式。
 */

import { BUTTON_LABEL_MAP, defaultButtonIcon } from './shared'

export interface UnifiedButtonPermissionRoleMapping {
  moduleKey: string
  roles: string[]
}

export const BUTTON_PERMISSION_ROLE_MAPPINGS: UnifiedButtonPermissionRoleMapping[] = [
  { moduleKey: 'article', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'system', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'data', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'monitor', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'market-analysis', roles: ['R_SUPER', 'R_ADMIN', 'R_USER'] },
  { moduleKey: 'business-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'customer-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'quant-analysis', roles: ['R_SUPER', 'R_ADMIN'] }
]

/**
 * R_USER 角色禁止获得的按钮权限码匹配模式。
 * 匹配包含 :export、:import、:upload 的权限码，确保普通用户无法获得导出/导入/上传类按钮权限。
 */
export const R_USER_DENY_PATTERNS: RegExp[] = [
  /:export/,
  /:import/,
  /:upload/,
  /:download/,
  /:train/,
  /:config$/,
  /:save-settings/,
  /:exog/,
  /:version/
]

export function inferRolesFromRoutePath(pathKey: string): string[] {
  const normalizedKey = pathKey.replace(/^\//, '')

  const matched = BUTTON_PERMISSION_ROLE_MAPPINGS.find(
    ({ moduleKey }) =>
      normalizedKey === moduleKey ||
      normalizedKey.startsWith(`${moduleKey}/`) ||
      normalizedKey.startsWith(`${moduleKey}:`)
  )

  return matched?.roles || []
}

export function inferDisplayLabel(key: string, fallback: string): string {
  return BUTTON_LABEL_MAP[key] || fallback
}

export function inferButtonLabelFromAction(action: string): string {
  const actionLabelMap: Record<string, string> = {
    add: '新增',
    create: '新增',
    edit: '编辑',
    update: '编辑',
    delete: '删除',
    remove: '删除',
    export: '导出',
    import: '导入',
    upload: '上传',
    download: '下载',
    manage: '管理',
    sync: '同步',
    clear: '清空',
    reset: '重置',
    resetPassword: '重置密码',
    assignRoles: '分配角色',
    operation: '操作列',
    view: '查看',
    detail: '详情',
    save: '保存',
    refresh: '刷新',
    search: '查询',
    execute: '执行',
    calculate: '计算',
    analyze: '分析',
    version: '历史版本',
    backtest: '进入回测',
    run: '运行',
    stop: '停止',
    history: '历史',
    compare: '对比',
    optimization: '优化',
    trade: '交易',
    cancel: '撤单',
    forceLogout: '强制下线',
    batchDelete: '批量删除',
    addTab: '新增Tab',
    editTab: '编辑Tab',
    deleteTab: '删除Tab',
    restore: '恢复',
    'export-detail': '导出明细',
    copy: '复制',
    'export-template': '导出模板',
    'view-log': '查看日志',
    start: '启动',
    restart: '重启',
    generate: '生成',
    connect: '连接',
    disconnect: '断开'
  }

  if (actionLabelMap[action]) {
    return actionLabelMap[action]
  }

  return action
    .replace(/([A-Z])/g, ' $1')
    .replace(/[-_]/g, ' ')
    .trim()
    .replace(/^./, (char) => char.toUpperCase())
}

export function inferButtonLabelFromAuthKey(authKey: string): string {
  const segments = authKey.split(':')
  const action = segments[segments.length - 1] || authKey
  return inferButtonLabelFromAction(action)
}

export function inferButtonIconFromAction(action: string): string {
  const iconMap: Record<string, string> = {
    add: 'ri:add-line',
    create: 'ri:add-line',
    edit: 'ri:edit-line',
    update: 'ri:edit-line',
    delete: 'ri:delete-bin-line',
    remove: 'ri:delete-bin-line',
    export: 'ri:download-line',
    import: 'ri:upload-line',
    upload: 'ri:upload-line',
    download: 'ri:download-line',
    manage: 'ri:settings-line',
    sync: 'ri:refresh-line',
    clear: 'ri:delete-bin-line',
    reset: 'ri:refresh-line',
    resetPassword: 'ri:lock-password-line',
    assignRoles: 'ri:user-add-line',
    operation: 'ri:menu-line',
    view: 'ri:eye-line',
    detail: 'ri:file-list-line',
    save: 'ri:save-line',
    refresh: 'ri:refresh-line',
    search: 'ri:search-line',
    execute: 'ri:play-line',
    calculate: 'ri:calculator-line',
    analyze: 'ri:bar-chart-line',
    version: 'ri:git-commit-line',
    backtest: 'ri:line-chart-line',
    run: 'ri:play-line',
    stop: 'ri:stop-line',
    history: 'ri:history-line',
    compare: 'ri:bar-chart-grouped-line',
    optimization: 'ri:settings-4-line',
    trade: 'ri:exchange-dollar-line',
    cancel: 'ri:close-line',
    forceLogout: 'ri:logout-box-r-line',
    batchDelete: 'ri:delete-bin-line',
    addTab: 'ri:add-line',
    editTab: 'ri:edit-line',
    deleteTab: 'ri:delete-bin-line',
    restore: 'ri:arrow-go-back-line',
    'export-detail': 'ri:download-line',
    copy: 'ri:file-copy-line',
    'export-template': 'ri:download-line',
    'view-log': 'ri:file-list-line',
    start: 'ri:play-line',
    restart: 'ri:refresh-line',
    generate: 'ri:file-code-line',
    connect: 'ri:link',
    disconnect: 'ri:link-unlink'
  }

  return iconMap[action] || defaultButtonIcon
}

export function inferButtonIconFromAuthKey(authKey: string): string {
  const segments = authKey.split(':')
  const action = segments[segments.length - 1] || authKey
  return inferButtonIconFromAction(action)
}
