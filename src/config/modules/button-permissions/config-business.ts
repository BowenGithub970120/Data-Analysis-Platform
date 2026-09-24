/**
 * 静态按钮权限配置 — 经营与客户域（business-analysis / customer-analysis）。
 */

import type { UnifiedButtonPermissionModule } from './shared'

export const BUSINESS_ANALYSIS_BUTTON_PERMISSION_MODULES: UnifiedButtonPermissionModule[] = [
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
  }
]
