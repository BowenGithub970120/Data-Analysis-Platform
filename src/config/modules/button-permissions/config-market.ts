/**
 * 静态按钮权限配置 — 市场分析域（market-analysis）。
 */

import type { UnifiedButtonPermissionModule } from './shared'

export const MARKET_ANALYSIS_BUTTON_PERMISSION_MODULES: UnifiedButtonPermissionModule[] = [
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
  }
]
