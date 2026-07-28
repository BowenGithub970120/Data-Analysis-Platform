import { type AppRouteRecord } from '@/types/router'
import { routeModules } from '@/router/modules'

export interface UnifiedButtonPermissionItem {
  key: string
  label: string
  icon: string
}

export interface UnifiedButtonPermissionGroup {
  key: string
  label: string
  buttons: UnifiedButtonPermissionItem[]
}

export interface UnifiedButtonPermissionModule {
  key: string
  label: string
  groups: UnifiedButtonPermissionGroup[]
}

const defaultButtonIcon = 'ri:checkbox-blank-circle-line'
const BUTTON_LABEL_MAP: Record<string, string> = {
  article: '文章管理',
  'article:list': '文章列表',
  'article:category': '分类管理',
  'article:tag': '标签管理',
  'article:recycle': '回收站',
  system: '系统管理',
  'iam:role': '角色管理',
  'iam:user': '用户管理',
  'iam:menu': '菜单管理',
  'iam:dept': '部门管理',
  'iam:notification': '通知管理',
  data: '数据中心',
  'data:dict': '字典管理',
  'data:basedata': '基础数据',
  'data:attachment': '附件管理',
  monitor: '监控管理',
  'monitor:ip': 'IP白名单',
  'monitor:logs': '日志管理',
  'market-analysis': '市场分析',
  'market-data': '行情数据',
  'market-analysis:customs-database': '海关数据库',
  'business-analysis': '经营分析',
  'customer-analysis': '客户分析',
  'quant-analysis': '量化分析'
}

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

const AUTH_MARK_META: Record<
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
function deriveButtonKeysFromAuthMark(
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

function collectAuthMarkInfosFromRoutes(routes: AppRouteRecord[]): RouteAuthMarkInfo[] {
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
function buildButtonPermissionConfigFromRoutes(): UnifiedButtonPermissionModule[] {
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

const BUTTON_PERMISSION_CONFIG: UnifiedButtonPermissionModule[] = [
  {
    key: 'article',
    label: '文章管理',
    groups: [
      {
        key: 'article:list',
        label: '文章列表',
        buttons: [
          { key: 'article:add', label: '新增文章', icon: 'ri:add-line' },
          { key: 'article:edit', label: '编辑文章', icon: 'ri:edit-line' },
          { key: 'article:delete', label: '删除文章', icon: 'ri:delete-bin-line' },
          { key: 'article:export', label: '导出PDF', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'article:category',
        label: '分类管理',
        buttons: [
          { key: 'article:category:add', label: '新增分类', icon: 'ri:add-line' },
          { key: 'article:category:edit', label: '编辑分类', icon: 'ri:edit-line' },
          { key: 'article:category:delete', label: '删除分类', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:tag',
        label: '标签管理',
        buttons: [
          { key: 'article:tag:add', label: '新增标签', icon: 'ri:price-tag-3-line' },
          { key: 'article:tag:edit', label: '编辑标签', icon: 'ri:edit-line' },
          { key: 'article:tag:delete', label: '删除标签', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:recycle',
        label: '回收站',
        buttons: [
          { key: 'article:recycle:clear', label: '清空回收站', icon: 'ri:delete-bin-line' },
          { key: 'article:recycle:restore', label: '恢复文章', icon: 'ri:arrow-go-back-line' },
          { key: 'article:recycle:delete', label: '永久删除', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'article:detail',
        label: '文章详情',
        buttons: [
          { key: 'article:detail:edit', label: '编辑文章', icon: 'ri:edit-line' },
          { key: 'article:detail:export-pdf', label: '导出PDF', icon: 'ri:file-pdf-line' }
        ]
      }
    ]
  },
  {
    key: 'system',
    label: '系统管理',
    groups: [
      {
        key: 'iam:role',
        label: '角色管理',
        buttons: [
          { key: 'iam:role:add', label: '新增角色', icon: 'ri:add-line' },
          { key: 'iam:role:edit', label: '编辑角色', icon: 'ri:edit-line' },
          { key: 'iam:role:delete', label: '删除角色', icon: 'ri:delete-bin-line' },
          { key: 'iam:role:assign_menu', label: '分配菜单', icon: 'ri:menu-2-line' },
          { key: 'iam:role:assign_button', label: '分配按钮', icon: 'ri:key-2-line' },
          { key: 'iam:role:assign_user', label: '分配用户', icon: 'ri:user-add-line' },
          { key: 'iam:role:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'iam:user',
        label: '用户管理',
        buttons: [
          { key: 'iam:user:add', label: '新增用户', icon: 'ri:user-add-line' },
          { key: 'iam:user:edit', label: '编辑用户', icon: 'ri:edit-line' },
          { key: 'iam:user:delete', label: '删除用户', icon: 'ri:delete-bin-line' },
          { key: 'iam:user:resetPassword', label: '重置密码', icon: 'ri:lock-password-line' },
          { key: 'iam:user:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'iam:menu',
        label: '菜单管理',
        buttons: [
          { key: 'iam:menu:add', label: '添加菜单', icon: 'ri:add-line' },
          { key: 'iam:menu:edit', label: '编辑菜单', icon: 'ri:edit-line' },
          { key: 'iam:menu:delete', label: '删除菜单', icon: 'ri:delete-bin-line' },
          { key: 'iam:menu:sync', label: '同步菜单', icon: 'ri:refresh-line' },
          { key: 'iam:menu:view-db', label: '查看数据库菜单', icon: 'ri:database-2-line' },
          {
            key: 'iam:menu:view-frontend',
            label: '查看前端路由',
            icon: 'ri:code-line'
          },
          { key: 'iam:menu:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'iam:dept',
        label: '部门管理',
        buttons: [
          { key: 'iam:dept:add', label: '新增部门', icon: 'ri:add-line' },
          { key: 'iam:dept:edit', label: '编辑部门', icon: 'ri:edit-line' },
          { key: 'iam:dept:delete', label: '删除部门', icon: 'ri:delete-bin-line' },
          { key: 'iam:dept:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'iam:notification',
        label: '通知管理',
        buttons: [
          { key: 'iam:notification:add', label: '发布通知', icon: 'ri:notification-line' },
          { key: 'iam:notification:edit', label: '编辑通知', icon: 'ri:edit-line' },
          { key: 'iam:notification:delete', label: '删除通知', icon: 'ri:delete-bin-line' },
          { key: 'iam:notification:clear', label: '清空通知', icon: 'ri:delete-bin-line' },
          { key: 'iam:notification:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:crawler-console',
        label: '爬虫控制台',
        buttons: [
          { key: 'system:crawler-console:start', label: '启动爬虫', icon: 'ri:play-line' },
          { key: 'system:crawler-console:stop', label: '停止爬虫', icon: 'ri:stop-line' },
          { key: 'system:crawler-console:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'system:crawler-console:fetch-all', label: '获取全部', icon: 'ri:download-line' },
          { key: 'system:crawler-console:config', label: '配置', icon: 'ri:settings-line' },
          { key: 'system:crawler-console:control', label: '控制', icon: 'ri:remote-control-line' },
          { key: 'system:crawler-console:auth', label: '认证', icon: 'ri:key-2-line' },
          { key: 'system:crawler-console:sync', label: '同步', icon: 'ri:refresh-line' },
          { key: 'system:crawler-console:manage', label: '管理', icon: 'ri:settings-line' },
          { key: 'system:crawler-console:edit', label: '编辑', icon: 'ri:edit-line' },
          { key: 'system:crawler-console:save', label: '保存', icon: 'ri:save-line' },
          { key: 'system:crawler-console:upload', label: '上传', icon: 'ri:upload-line' },
          { key: 'system:crawler-console:export', label: '导出', icon: 'ri:download-line' },
          { key: 'system:crawler-console:clear', label: '清空', icon: 'ri:delete-bin-line' },
          { key: 'system:crawler-console:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:user-center',
        label: '个人中心',
        buttons: [
          { key: 'system:user-center:edit', label: '编辑资料', icon: 'ri:edit-line' },
          {
            key: 'system:user-center:resetPassword',
            label: '修改密码',
            icon: 'ri:lock-password-line'
          },
          { key: 'system:user-center:upload', label: '上传头像', icon: 'ri:upload-line' }
        ]
      },
      {
        key: 'system:login-logs',
        label: '登录日志',
        buttons: [
          { key: 'system:login-logs:export', label: '导出日志', icon: 'ri:download-line' },
          { key: 'system:login-logs:clear', label: '清空日志', icon: 'ri:delete-bin-line' },
          { key: 'system:login-logs:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      }
    ]
  },
  {
    key: 'data',
    label: '数据中心',
    groups: [
      {
        key: 'data:dict',
        label: '字典管理',
        buttons: [
          { key: 'data:dict:add', label: '新增字典', icon: 'ri:add-line' },
          { key: 'data:dict:edit', label: '编辑字典', icon: 'ri:edit-line' },
          { key: 'data:dict:delete', label: '删除字典', icon: 'ri:delete-bin-line' },
          { key: 'data:dict:batchDelete', label: '批量删除字典', icon: 'ri:delete-bin-line' },
          { key: 'data:dict:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'data:basedata',
        label: '基础数据',
        buttons: [
          { key: 'data:basedata:addTab', label: '新增Tab', icon: 'ri:add-line' },
          { key: 'data:basedata:manage', label: '管理Tab', icon: 'ri:settings-line' },
          { key: 'data:basedata:editTab', label: '编辑Tab', icon: 'ri:edit-line' },
          { key: 'data:basedata:deleteTab', label: '删除Tab', icon: 'ri:delete-bin-line' },
          { key: 'data:basedata:add', label: '新增数据', icon: 'ri:add-line' },
          { key: 'data:basedata:edit', label: '编辑数据', icon: 'ri:edit-line' },
          { key: 'data:basedata:delete', label: '删除数据', icon: 'ri:delete-bin-line' },
          { key: 'data:basedata:export', label: '导出数据', icon: 'ri:download-line' },
          { key: 'data:basedata:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'data:attachment',
        label: '附件管理',
        buttons: [
          { key: 'data:attachment:upload', label: '上传附件', icon: 'ri:upload-line' },
          { key: 'data:attachment:delete', label: '删除附件', icon: 'ri:delete-bin-line' },
          { key: 'data:attachment:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'data:sql-console',
        label: 'SQL 控制台',
        buttons: [
          { key: 'data:sql-console:execute', label: '执行 SQL', icon: 'ri:play-line' },
          { key: 'data:sql-console:save', label: '保存', icon: 'ri:save-line' },
          { key: 'data:sql-console:export', label: '导出结果', icon: 'ri:download-line' },
          { key: 'data:sql-console:clear', label: '清空', icon: 'ri:delete-bin-line' }
        ]
      }
    ]
  },
  {
    key: 'monitor',
    label: '监控管理',
    groups: [
      {
        key: 'monitor:ip',
        label: 'IP白名单',
        buttons: [
          { key: 'monitor:ip:add', label: '新增IP', icon: 'ri:add-line' },
          { key: 'monitor:ip:edit', label: '编辑IP', icon: 'ri:edit-line' },
          { key: 'monitor:ip:delete', label: '删除IP', icon: 'ri:delete-bin-line' },
          { key: 'monitor:ip:batchDelete', label: '批量删除IP', icon: 'ri:delete-bin-line' },
          { key: 'monitor:ip:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'monitor:logs',
        label: '日志管理',
        buttons: [
          { key: 'monitor:logs:export', label: '导出日志', icon: 'ri:download-line' },
          { key: 'monitor:logs:clear', label: '清空日志', icon: 'ri:delete-bin-line' },
          { key: 'monitor:logs:view', label: '查看详情', icon: 'ri:eye-line' },
          { key: 'monitor:logs:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'monitor:online-users',
        label: '在线用户',
        buttons: [
          {
            key: 'monitor:online-users:forceLogout',
            label: '强制下线',
            icon: 'ri:logout-box-r-line'
          },
          { key: 'monitor:online-users:export', label: '导出', icon: 'ri:download-line' },
          { key: 'monitor:online-users:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'monitor:operation-logs',
        label: '操作日志',
        buttons: [
          { key: 'monitor:operation-logs:export', label: '导出日志', icon: 'ri:download-line' },
          { key: 'monitor:operation-logs:clear', label: '清空日志', icon: 'ri:delete-bin-line' },
          { key: 'monitor:operation-logs:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'monitor:system-logs',
        label: '系统日志',
        buttons: [
          { key: 'monitor:system-logs:export', label: '导出日志', icon: 'ri:download-line' },
          { key: 'monitor:system-logs:clear', label: '清空日志', icon: 'ri:delete-bin-line' },
          { key: 'monitor:system-logs:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'monitor:job',
        label: '定时任务',
        buttons: [
          { key: 'monitor:job:add', label: '新建任务', icon: 'ri:add-line' },
          { key: 'monitor:job:edit', label: '编辑任务', icon: 'ri:edit-line' },
          { key: 'monitor:job:delete', label: '删除任务', icon: 'ri:delete-bin-line' },
          { key: 'monitor:job:start', label: '启动任务', icon: 'ri:play-line' },
          { key: 'monitor:job:pause', label: '暂停任务', icon: 'ri:pause-line' },
          { key: 'monitor:job:run', label: '立即执行', icon: 'ri:play-circle-line' },
          {
            key: 'monitor:job:start-scheduler',
            label: '启动调度器',
            icon: 'ri:play-line'
          },
          {
            key: 'monitor:job:stop-scheduler',
            label: '停止调度器',
            icon: 'ri:stop-line'
          }
        ]
      },
      {
        key: 'monitor:cache',
        label: '缓存管理',
        buttons: [
          {
            key: 'monitor:cache:clear-namespace',
            label: '清除命名空间',
            icon: 'ri:delete-bin-line'
          },
          { key: 'monitor:cache:clear-all', label: '清空全部缓存', icon: 'ri:delete-bin-line' }
        ]
      },
      {
        key: 'monitor:server-monitor',
        label: '服务监控',
        buttons: [
          { key: 'monitor:server-monitor:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'monitor:server-monitor:export', label: '导出', icon: 'ri:download-line' }
        ]
      }
    ]
  },
  {
    key: 'market-analysis',
    label: '市场分析',
    groups: [
      {
        key: 'market-data',
        label: '行情数据',
        buttons: [
          { key: 'market-data:add', label: '新增', icon: 'ri:add-line' },
          { key: 'market-data:manage', label: '管理', icon: 'ri:settings-line' },
          { key: 'market-data:edit', label: '编辑', icon: 'ri:edit-line' },
          { key: 'market-data:delete', label: '删除', icon: 'ri:delete-bin-line' },
          { key: 'market-data:export', label: '导出数据', icon: 'ri:download-line' },
          { key: 'market-data:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'market-analysis:beef-articles',
        label: '牛肉文章',
        buttons: [
          { key: 'market-analysis:beef-articles:add', label: '新增文章', icon: 'ri:add-line' },
          { key: 'market-analysis:beef-articles:edit', label: '编辑文章', icon: 'ri:edit-line' },
          {
            key: 'market-analysis:beef-articles:delete',
            label: '删除文章',
            icon: 'ri:delete-bin-line'
          },
          { key: 'market-analysis:beef-articles:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'market-analysis:charts',
        label: '市场图表',
        buttons: [
          { key: 'market-analysis:charts:export', label: '导出图表', icon: 'ri:download-line' },
          { key: 'market-analysis:charts:refresh', label: '刷新', icon: 'ri:refresh-line' }
        ]
      },
      {
        key: 'market-analysis:overview',
        label: '市场概览',
        buttons: [
          { key: 'market-analysis:overview:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'market-analysis:overview:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'market-analysis:customs-database',
        label: '海关数据库',
        buttons: [
          {
            key: 'market-analysis:customs-database:manage',
            label: '管理',
            icon: 'ri:settings-line'
          },
          { key: 'market-analysis:customs-database:search', label: '查询', icon: 'ri:search-line' }
        ]
      }
    ]
  },
  {
    key: 'business-analysis',
    label: '经营分析',
    groups: [
      {
        key: 'business-analysis:profit-analysis',
        label: '利润分析',
        buttons: [
          { key: 'business-analysis:profit-analysis:add', label: '新增', icon: 'ri:add-line' },
          { key: 'business-analysis:profit-analysis:edit', label: '编辑', icon: 'ri:edit-line' },
          {
            key: 'business-analysis:profit-analysis:delete',
            label: '删除',
            icon: 'ri:delete-bin-line'
          },
          {
            key: 'business-analysis:profit-analysis:export',
            label: '导出',
            icon: 'ri:download-line'
          },
          {
            key: 'business-analysis:profit-analysis:manage',
            label: '管理',
            icon: 'ri:settings-line'
          },
          { key: 'business-analysis:profit-analysis:save', label: '保存', icon: 'ri:save-line' }
        ]
      },
      {
        key: 'business-analysis:break-even-analysis',
        label: '盈亏平衡分析',
        buttons: [
          {
            key: 'business-analysis:break-even-analysis:calculate',
            label: '计算',
            icon: 'ri:calculator-line'
          },
          {
            key: 'business-analysis:break-even-analysis:export',
            label: '导出',
            icon: 'ri:download-line'
          },
          {
            key: 'business-analysis:break-even-analysis:refresh',
            label: '刷新',
            icon: 'ri:refresh-line'
          }
        ]
      }
    ]
  },
  {
    key: 'customer-analysis',
    label: '客户分析',
    groups: [
      {
        key: 'customer-analysis:basic-info',
        label: '客户基础信息',
        buttons: [
          { key: 'customer-analysis:basic-info:add', label: '新增', icon: 'ri:add-line' },
          { key: 'customer-analysis:basic-info:edit', label: '编辑', icon: 'ri:edit-line' },
          { key: 'customer-analysis:basic-info:delete', label: '删除', icon: 'ri:delete-bin-line' },
          { key: 'customer-analysis:basic-info:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'customer-analysis:business-analysis',
        label: '客户经营分析',
        buttons: [
          {
            key: 'customer-analysis:business-analysis:analyze',
            label: '分析',
            icon: 'ri:bar-chart-line'
          },
          {
            key: 'customer-analysis:business-analysis:export',
            label: '导出',
            icon: 'ri:download-line'
          },
          {
            key: 'customer-analysis:business-analysis:refresh',
            label: '刷新',
            icon: 'ri:refresh-line'
          }
        ]
      },
      {
        key: 'customer-analysis:risk-management',
        label: '客户风控',
        buttons: [
          { key: 'customer-analysis:risk-management:add', label: '新增规则', icon: 'ri:add-line' },
          {
            key: 'customer-analysis:risk-management:edit',
            label: '编辑规则',
            icon: 'ri:edit-line'
          },
          {
            key: 'customer-analysis:risk-management:delete',
            label: '删除规则',
            icon: 'ri:delete-bin-line'
          },
          {
            key: 'customer-analysis:risk-management:export',
            label: '导出',
            icon: 'ri:download-line'
          }
        ]
      }
    ]
  },
  {
    key: 'quant-analysis',
    label: '量化分析',
    groups: [
      {
        key: 'quant-analysis:strategy',
        label: '策略研究',
        buttons: [
          { key: 'quant-analysis:strategy:add', label: '新建策略', icon: 'ri:add-line' },
          { key: 'quant-analysis:strategy:edit', label: '编辑策略', icon: 'ri:edit-line' },
          { key: 'quant-analysis:strategy:delete', label: '删除策略', icon: 'ri:delete-bin-line' },
          { key: 'quant-analysis:strategy:save', label: '保存策略', icon: 'ri:save-line' },
          { key: 'quant-analysis:strategy:version', label: '历史版本', icon: 'ri:git-commit-line' },
          {
            key: 'quant-analysis:strategy:backtest',
            label: '进入回测',
            icon: 'ri:line-chart-line'
          },
          { key: 'quant-analysis:strategy:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'quant-analysis:backtest-hub',
        label: '策略回测',
        buttons: [
          { key: 'quant-analysis:backtest-hub:run', label: '运行回测', icon: 'ri:play-line' },
          { key: 'quant-analysis:backtest-hub:stop', label: '停止回测', icon: 'ri:stop-line' },
          {
            key: 'quant-analysis:backtest-hub:history',
            label: '查看历史',
            icon: 'ri:history-line'
          },
          {
            key: 'quant-analysis:backtest-hub:compare',
            label: '对比分析',
            icon: 'ri:bar-chart-grouped-line'
          },
          {
            key: 'quant-analysis:backtest-hub:export',
            label: '导出报告',
            icon: 'ri:download-line'
          },
          {
            key: 'quant-analysis:backtest-hub:optimization',
            label: '参数优化',
            icon: 'ri:settings-4-line'
          }
        ]
      },
      {
        key: 'quant-analysis:factor',
        label: '因子分析',
        buttons: [
          { key: 'quant-analysis:factor:add', label: '新建因子', icon: 'ri:add-line' },
          { key: 'quant-analysis:factor:edit', label: '编辑因子', icon: 'ri:edit-line' },
          { key: 'quant-analysis:factor:delete', label: '删除因子', icon: 'ri:delete-bin-line' },
          { key: 'quant-analysis:factor:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'quant-analysis:paper-trade',
        label: '模拟交易',
        buttons: [
          { key: 'quant-analysis:paper-trade:add', label: '新建账户', icon: 'ri:add-line' },
          { key: 'quant-analysis:paper-trade:edit', label: '编辑账户', icon: 'ri:edit-line' },
          {
            key: 'quant-analysis:paper-trade:delete',
            label: '删除账户',
            icon: 'ri:delete-bin-line'
          },
          {
            key: 'quant-analysis:paper-trade:trade',
            label: '下单交易',
            icon: 'ri:exchange-dollar-line'
          },
          { key: 'quant-analysis:paper-trade:cancel', label: '撤单', icon: 'ri:close-line' }
        ]
      },
      {
        key: 'quant-analysis:gateway',
        label: '实盘交易',
        buttons: [
          { key: 'quant-analysis:gateway:add', label: '连接通道', icon: 'ri:link' },
          { key: 'quant-analysis:gateway:delete', label: '断开通道', icon: 'ri:link-unlink' },
          {
            key: 'quant-analysis:gateway:trade',
            label: '提交委托',
            icon: 'ri:exchange-dollar-line'
          },
          {
            key: 'quant-analysis:gateway:manage',
            label: '配置告警',
            icon: 'ri:alarm-warning-line'
          },
          { key: 'quant-analysis:gateway:refresh', label: '刷新', icon: 'ri:refresh-line' }
        ]
      },
      {
        key: 'quant-analysis:monitor',
        label: '量化监控',
        buttons: [
          { key: 'quant-analysis:monitor:add', label: '新增监控', icon: 'ri:add-line' },
          { key: 'quant-analysis:monitor:edit', label: '编辑监控', icon: 'ri:edit-line' },
          { key: 'quant-analysis:monitor:delete', label: '删除监控', icon: 'ri:delete-bin-line' },
          { key: 'quant-analysis:monitor:export', label: '导出', icon: 'ri:download-line' }
        ]
      }
    ]
  }
]

export interface UnifiedButtonPermissionRoleMapping {
  moduleKey: string
  roles: string[]
}

const BUTTON_PERMISSION_ROLE_MAPPINGS: UnifiedButtonPermissionRoleMapping[] = [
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

function inferRolesFromRoutePath(pathKey: string): string[] {
  const normalizedKey = pathKey.replace(/^\//, '')

  const matched = BUTTON_PERMISSION_ROLE_MAPPINGS.find(
    ({ moduleKey }) =>
      normalizedKey === moduleKey ||
      normalizedKey.startsWith(`${moduleKey}/`) ||
      normalizedKey.startsWith(`${moduleKey}:`)
  )

  return matched?.roles || []
}

function inferDisplayLabel(key: string, fallback: string): string {
  return BUTTON_LABEL_MAP[key] || fallback
}

function inferButtonLabelFromAction(action: string): string {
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

function inferButtonLabelFromAuthKey(authKey: string): string {
  const segments = authKey.split(':')
  const action = segments[segments.length - 1] || authKey
  return inferButtonLabelFromAction(action)
}

function inferButtonIconFromAction(action: string): string {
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

function inferButtonIconFromAuthKey(authKey: string): string {
  const segments = authKey.split(':')
  const action = segments[segments.length - 1] || authKey
  return inferButtonIconFromAction(action)
}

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

function getMergedButtonPermissionConfig(): UnifiedButtonPermissionModule[] {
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

// 导出 AUTH_MARK_META 供外部使用（如 AuthButton 组件）
export { AUTH_MARK_META, deriveButtonKeysFromAuthMark }
