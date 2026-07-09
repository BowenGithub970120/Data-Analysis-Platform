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
const BUTTON_AUTH_KEY_PATTERN = /^([a-z0-9-]+(?::[a-zA-Z][\w-]*)+)$/
const BUTTON_LABEL_MAP: Record<string, string> = {
  article: '文章管理',
  'article:list': '文章列表',
  'article:category': '分类管理',
  'article:tag': '标签管理',
  'article:recycle': '回收站',
  system: '系统管理',
  'system:role': '角色管理',
  'system:user': '用户管理',
  'system:menu': '菜单管理',
  'system:dept': '部门管理',
  'system:notification': '通知管理',
  data: '数据中心',
  'data:dict': '字典管理',
  'data:basedata': '基础数据',
  'data:attachment': '附件管理',
  monitor: '监控管理',
  'monitor:ip': 'IP白名单',
  'monitor:logs': '日志管理',
  'market-analysis': '市场分析',
  'market-data': '行情数据',
  'business-analysis': '经营分析',
  'customer-analysis': '客户分析',
  'inventory-analysis': '库存分析',
  'quant-analysis': '量化分析'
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
      }
    ]
  },
  {
    key: 'system',
    label: '系统管理',
    groups: [
      {
        key: 'system:role',
        label: '角色管理',
        buttons: [
          { key: 'system:role:add', label: '新增角色', icon: 'ri:add-line' },
          { key: 'system:role:edit', label: '编辑角色', icon: 'ri:edit-line' },
          { key: 'system:role:delete', label: '删除角色', icon: 'ri:delete-bin-line' },
          { key: 'system:role:assign_menu', label: '分配菜单', icon: 'ri:menu-2-line' },
          { key: 'system:role:assign_button', label: '分配按钮', icon: 'ri:key-2-line' },
          { key: 'system:role:assign_user', label: '分配用户', icon: 'ri:user-add-line' },
          { key: 'system:role:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:user',
        label: '用户管理',
        buttons: [
          { key: 'system:user:add', label: '新增用户', icon: 'ri:user-add-line' },
          { key: 'system:user:edit', label: '编辑用户', icon: 'ri:edit-line' },
          { key: 'system:user:delete', label: '删除用户', icon: 'ri:delete-bin-line' },
          { key: 'system:user:resetPassword', label: '重置密码', icon: 'ri:lock-password-line' },
          { key: 'system:user:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:menu',
        label: '菜单管理',
        buttons: [
          { key: 'system:menu:add', label: '添加菜单', icon: 'ri:add-line' },
          { key: 'system:menu:edit', label: '编辑菜单', icon: 'ri:edit-line' },
          { key: 'system:menu:delete', label: '删除菜单', icon: 'ri:delete-bin-line' },
          { key: 'system:menu:sync', label: '同步菜单', icon: 'ri:refresh-line' },
          { key: 'system:menu:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:dept',
        label: '部门管理',
        buttons: [
          { key: 'system:dept:add', label: '新增部门', icon: 'ri:add-line' },
          { key: 'system:dept:edit', label: '编辑部门', icon: 'ri:edit-line' },
          { key: 'system:dept:delete', label: '删除部门', icon: 'ri:delete-bin-line' },
          { key: 'system:dept:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:notification',
        label: '通知管理',
        buttons: [
          { key: 'system:notification:add', label: '发布通知', icon: 'ri:notification-line' },
          { key: 'system:notification:edit', label: '编辑通知', icon: 'ri:edit-line' },
          { key: 'system:notification:delete', label: '删除通知', icon: 'ri:delete-bin-line' },
          { key: 'system:notification:clear', label: '清空通知', icon: 'ri:delete-bin-line' },
          { key: 'system:notification:operation', label: '操作列', icon: 'ri:menu-line' }
        ]
      },
      {
        key: 'system:crawler-console',
        label: '爬虫控制台',
        buttons: [
          { key: 'system:crawler-console:manage', label: '管理', icon: 'ri:settings-line' },
          { key: 'system:crawler-console:edit', label: '编辑', icon: 'ri:edit-line' },
          { key: 'system:crawler-console:save', label: '保存', icon: 'ri:save-line' },
          { key: 'system:crawler-console:sync', label: '同步', icon: 'ri:refresh-line' },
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
    key: 'inventory-analysis',
    label: '库存分析',
    groups: [
      {
        key: 'inventory-analysis:scale',
        label: '库存规模',
        buttons: [
          { key: 'inventory-analysis:scale:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'inventory-analysis:scale:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'inventory-analysis:structure',
        label: '库存结构',
        buttons: [
          { key: 'inventory-analysis:structure:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'inventory-analysis:structure:export', label: '导出', icon: 'ri:download-line' }
        ]
      },
      {
        key: 'inventory-analysis:location',
        label: '库存库龄',
        buttons: [
          { key: 'inventory-analysis:location:refresh', label: '刷新', icon: 'ri:refresh-line' },
          { key: 'inventory-analysis:location:export', label: '导出', icon: 'ri:download-line' }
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
  { moduleKey: 'market-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'business-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'customer-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'inventory-analysis', roles: ['R_SUPER', 'R_ADMIN'] },
  { moduleKey: 'quant-analysis', roles: ['R_SUPER', 'R_ADMIN'] }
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

function inferModuleKeyFromAuthKey(authKey: string): string {
  return authKey.split(':')[0] || authKey
}

function inferGroupKeyFromAuthKey(authKey: string): string {
  const segments = authKey.split(':')
  return segments.length > 2 ? segments.slice(0, -1).join(':') : authKey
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
    forceLogout: '强制下线'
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
    forceLogout: 'ri:logout-box-r-line'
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

  const walk = (items: AppRouteRecord[]) => {
    items.forEach((item) => {
      if (item.meta?.authMark && BUTTON_AUTH_KEY_PATTERN.test(item.meta.authMark)) {
        collected.add(item.meta.authMark)
      }
      if (item.name && BUTTON_AUTH_KEY_PATTERN.test(item.name)) {
        collected.add(item.name)
      }
      if (item.children?.length) {
        walk(item.children)
      }
    })
  }

  walk(routes)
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

function getConfiguredButtonKeyMap() {
  const buttonToGroupMap = new Map<string, { moduleKey: string; groupKey: string }>()

  BUTTON_PERMISSION_CONFIG.forEach((module) => {
    module.groups.forEach((group) => {
      group.buttons.forEach((button) => {
        buttonToGroupMap.set(button.key, {
          moduleKey: module.key,
          groupKey: group.key
        })
      })
    })
  })

  return buttonToGroupMap
}

function buildAutoButtonPermissionModules(): UnifiedButtonPermissionModule[] {
  const moduleMap = new Map<string, UnifiedButtonPermissionModule>()
  const configuredButtonKeyMap = getConfiguredButtonKeyMap()

  collectButtonPermissionKeys().forEach((authKey) => {
    if (configuredButtonKeyMap.has(authKey)) {
      return
    }

    const moduleKey = inferModuleKeyFromAuthKey(authKey)
    const groupKey = inferGroupKeyFromAuthKey(authKey)
    const moduleLabel = inferDisplayLabel(moduleKey, moduleKey)
    const groupLabel = inferDisplayLabel(groupKey, groupKey)

    if (!moduleMap.has(moduleKey)) {
      moduleMap.set(moduleKey, {
        key: moduleKey,
        label: moduleLabel,
        groups: []
      })
    }

    const module = moduleMap.get(moduleKey)!
    let group = module.groups.find((item) => item.key === groupKey)
    if (!group) {
      group = {
        key: groupKey,
        label: groupLabel,
        buttons: []
      }
      module.groups.push(group)
    }

    if (!group.buttons.some((button) => button.key === authKey)) {
      group.buttons.push({
        key: authKey,
        label: inferButtonLabelFromAuthKey(authKey),
        icon: inferButtonIconFromAuthKey(authKey)
      })
    }
  })

  return Array.from(moduleMap.values())
}

function mergeButtonPermissionModules(
  baseModules: UnifiedButtonPermissionModule[],
  runtimeModules: UnifiedButtonPermissionModule[]
): UnifiedButtonPermissionModule[] {
  const moduleMap = new Map<string, UnifiedButtonPermissionModule>()

  const ensureModule = (module: UnifiedButtonPermissionModule) => {
    if (!moduleMap.has(module.key)) {
      moduleMap.set(module.key, {
        key: module.key,
        label: module.label,
        groups: []
      })
    }
    return moduleMap.get(module.key)!
  }

  const mergeModule = (module: UnifiedButtonPermissionModule) => {
    const targetModule = ensureModule(module)

    module.groups.forEach((group) => {
      let targetGroup = targetModule.groups.find((item) => item.key === group.key)
      if (!targetGroup) {
        targetGroup = {
          key: group.key,
          label: group.label,
          buttons: []
        }
        targetModule.groups.push(targetGroup)
      }

      group.buttons.forEach((button) => {
        if (!targetGroup!.buttons.some((item) => item.key === button.key)) {
          targetGroup!.buttons.push({ ...button })
        }
      })
    })
  }

  baseModules.forEach(mergeModule)
  runtimeModules.forEach(mergeModule)

  return Array.from(moduleMap.values())
}

function getMergedButtonPermissionConfig(): UnifiedButtonPermissionModule[] {
  return mergeButtonPermissionModules(BUTTON_PERMISSION_CONFIG, buildAutoButtonPermissionModules())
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
