/**
 * 静态按钮权限配置 — 系统域（system 系统管理 / data 数据中心 / monitor 监控管理）。
 */

import type { UnifiedButtonPermissionModule } from './shared'

export const SYSTEM_BUTTON_PERMISSION_MODULES: UnifiedButtonPermissionModule[] = [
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
  }
]
