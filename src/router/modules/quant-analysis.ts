import { type AppRouteRecord } from '@/types/router'

// ============================================================
// 量化分析主工作台路由 — v3 升级（最终方案）
// 当前主菜单统一承载 3 个分组：
//
// ── ① 策略研发 ──
//   数据中心 / 策略研究（抽屉内嵌模板库）/ 因子研究 / 市场环境
// ── ② 回测验证 ──
//   策略回测（Tab: 回测|优化|批量） / 策略工作台 / 绩效分析
// ── ③ 实盘执行 ──
//   交易管理（Tab: 模拟|实盘|风控） / 告警与通知
//
// 📊 量化总览: Dashboard 入口（新增 P0）
//
// 软隐藏策略：
// - workflow（工作流编辑器）→ isHide: true
// - experiment（实验管道）→ isHide: true
// - live-trading（旧实盘交易）→ isHide: true（合并到交易管理）
// - paper-trade（旧模拟交易）→ isHide: true（合并到交易管理）
// - strategy-template（旧模板库）→ isHide: true（内嵌到策略研究抽屉）
// ============================================================

export const quantAnalysisRoutes: AppRouteRecord = {
  path: '/quant-analysis',
  name: 'QuantAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.quantAnalysis.title',
    icon: 'ri-bar-chart-box-line',
    order: 6,
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
    keepAlive: false,
    authMark: 'quantanalysis'
  },
  children: [
    // ── 📊 量化总览（新增 P0）──
    {
      path: 'dashboard',
      name: 'QuantDashboard',
      component: () => import('@/views/quant-analysis/dashboard/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.dashboard',
        icon: 'ri:dashboard-3-line',
        order: -1,
        group: 'overview',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:dashboard'
      }
    },
    // ── P0-1: 数据中心 ──
    {
      path: 'data-center',
      name: 'QuantDataCenter',
      component: () => import('@/views/quant-analysis/data-center/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.dataCenter',
        icon: 'ri:database-2-line',
        order: 0,
        group: 'research',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:data-center'
      }
    },
    // ── ① 策略研发 ─────────────────────────
    // P1-3: 策略模板库（软隐藏：内嵌到策略研究抽屉）
    {
      path: 'strategy-template',
      name: 'QuantStrategyTemplate',
      component: () => import('@/views/quant-analysis/strategy-template/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.strategyTemplate',
        icon: 'ri:file-code-line',
        order: 0.5,
        group: 'research',
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:strategy-template'
      }
    },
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
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:strategy',
        authActions: ['operation', 'copy', 'import', 'export-template']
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
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:factor',
        authActions: ['operation']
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
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:market-regime'
      }
    },
    // ── ② 回测验证 ─────────────────────────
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
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:backtest-hub',
        authActions: ['operation', 'stop', 'view-log']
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
        isHide: true,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:workflow'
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
        isHide: true,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:experiment'
      }
    },
    // P0-2: 绩效分析（放在回测验证分组末尾）
    {
      path: 'performance',
      name: 'QuantPerformance',
      component: () => import('@/views/quant-analysis/performance/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.performance',
        icon: 'ri:bar-chart-grouped-line',
        order: 6.8,
        group: 'validation',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:performance'
      }
    },
    // P2-1: 策略工作台（替代 workflow + experiment）
    {
      path: 'strategy-workbench',
      name: 'QuantStrategyWorkbench',
      component: () => import('@/views/quant-analysis/strategy-workbench/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.strategyWorkbench',
        icon: 'ri:apps-2-line',
        order: 5.5,
        group: 'validation',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:strategy-workbench'
      }
    },
    // ── ③ 实盘执行 ─────────────────────────
    // 交易管理（新增 P0：合并 模拟|实盘|风控 三 Tab）
    {
      path: 'trading',
      name: 'QuantTrading',
      component: () => import('@/views/quant-analysis/trading/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.trading',
        icon: 'ri:exchange-dollar-line',
        order: 6.5,
        group: 'trading',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:trading'
      }
    },
    // P2-3: 模拟交易（软隐藏：合并到交易管理）
    {
      path: 'paper-trade',
      name: 'QuantPaperTrade',
      component: () => import('@/views/quant-analysis/paper-trade/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.paperTrade',
        icon: 'ri:test-tube-line',
        order: 6.6,
        group: 'trading',
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:paper-trade',
        authActions: ['operation', 'start', 'stop', 'reset']
      }
    },
    {
      path: 'live-trading',
      name: 'QuantLiveTrading',
      component: '/quant-analysis/live-trading/index',
      meta: {
        title: 'menus.quantAnalysis.liveTrading',
        icon: 'ri-stock-line',
        order: 7,
        group: 'trading',
        isHide: true,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'quant-analysis:live-trading'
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
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:monitor',
        authActions: ['operation']
      }
    }
  ]
}
