import { type AppRouteRecord } from '@/types/router'

// ============================================================
// 量化分析主工作台路由
// 当前主菜单统一承载 3 个分组 8 个子页面：
//
// 量化研究：策略研究 / 因子研究 / 市场环境
// 量化验证：策略回测 / 工作流编辑器 / 实验管道
// 量化交易：实盘交易 / 告警与通知
//
// 说明：
// - 策略评价 / 风险分析 / 批量回测 已并入"策略回测"工作台
// - gateway（网关管理）已并入"实盘交易"页面（Tab: 网关管理）
// - notification（通知配置）已并入"告警与通知"页面（Tab: 通知配置 + 信号日志）
// - 模板中心与绩效 Tear Sheet 已收敛到各自主工作区能力，不再单独挂在量化主菜单下
// - 模拟交易（paper-trade）已合并到"策略回测"页面的"前向测试"Tab，菜单已移除（P0-1）
// ============================================================

export const quantAnalysisRoutes: AppRouteRecord = {
  path: '/quant-analysis',
  name: 'QuantAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.quantAnalysis.title',
    icon: 'ri-bar-chart-box-line',
    order: 6,
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER']
  },
  children: [
    // ── 量化研究 ─────────────────────────
    {
      path: 'strategy',
      name: 'QuantStrategy',
      component: '/quant-analysis/strategy/index',
      meta: {
        title: 'menus.quantAnalysis.strategy',
        icon: 'ri-code-box-line',
        order: 1,
        group: 'research',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'factor',
      name: 'QuantFactor',
      component: '/quant-analysis/factor/index',
      meta: {
        title: 'menus.quantAnalysis.factor',
        icon: 'ri-flashlight-line',
        order: 2,
        group: 'research',
        keepAlive: true,
        keepAliveExclude: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'regime',
      name: 'QuantRegime',
      component: '/quant-analysis/market-regime/index',
      meta: {
        title: 'menus.quantAnalysis.regime',
        icon: 'ri-pulse-line',
        order: 3,
        group: 'research',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    // ── 量化验证 ─────────────────────────
    {
      path: 'backtest',
      name: 'QuantBacktest',
      component: '/quant-analysis/backtest-hub/index',
      meta: {
        title: 'menus.quantAnalysis.backtest',
        icon: 'ri-flask-line',
        order: 4,
        group: 'validation',
        keepAlive: true,
        keepAliveExclude: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'workflow',
      name: 'QuantWorkflow',
      component: '/quant-analysis/workflow/index',
      meta: {
        title: 'menus.quantAnalysis.workflow',
        icon: 'ri-flow-chart',
        order: 5,
        group: 'validation',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'experiment',
      name: 'QuantExperiment',
      component: '/quant-analysis/experiment/index',
      meta: {
        title: 'menus.quantAnalysis.experiment',
        icon: 'ri-test-tube-line',
        order: 6,
        group: 'validation',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    },
    // ── 量化交易 ─────────────────────────
    // P0-1: 模拟交易（paper-trade）菜单已移除，功能合并到回测中心"前向测试"Tab
    {
      path: 'live-trading',
      name: 'QuantLiveTrading',
      component: '/quant-analysis/live-trading/index',
      meta: {
        title: 'menus.quantAnalysis.liveTrading',
        icon: 'ri-stock-line',
        order: 7,
        group: 'trading',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN']
      }
    },
    {
      path: 'monitor',
      name: 'QuantMonitorAlerts',
      component: '/quant-analysis/monitor/index',
      meta: {
        title: 'menus.quantAnalysis.monitor',
        icon: 'ri-alarm-warning-line',
        order: 8,
        group: 'trading',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width'
      }
    }
  ]
}
