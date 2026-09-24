/**
 * 静态按钮权限配置 — 量化域（quant-analysis 策略 / 回测 / 因子 / 模拟盘 / 监控）。
 */

import type { UnifiedButtonPermissionModule } from './shared'

export const QUANT_ANALYSIS_BUTTON_PERMISSION_MODULES: UnifiedButtonPermissionModule[] = [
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
