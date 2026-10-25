import { type AppRouteRecord } from '@/types/router'

// ============================================================
// 量化分析主工作台路由 — v3 升级（最终方案）
// 当前主菜单统一承载 3 个分组：
//
// ── ① 策略研发 ──
//   数据中心 / 策略研究（抽屉内嵌模板库）/ 因子研究 / 市场环境
// ── ② 回测验证 ──
//   策略回测（Tab: 回测|优化|批量） / 绩效分析
// ── ③ 实盘执行 ──
//   交易管理（Tab: 模拟|实盘|风控） / 告警与通知
//
// 📊 量化总览: Dashboard 入口（新增 P0）
//
// 遗留处置记录（ADR-054，2026-10-25）：
// - workflow / experiment 已取消 isHide：可视化编排与批量实验是独立有效功能，
//   恢复菜单可见（原 strategy-workbench 壳宣称"替代"但实际跳转回旧路由，已删）
// - strategy-template 已删：能力已被 strategy 抽屉内 TemplatesTab 吸收
// 仍软隐藏（留待 Q-P2 核对 trading 能力覆盖后处置）：
// - live-trading（旧实盘交易）→ isHide: true（合并到交易管理）
// - paper-trade（旧模拟交易）→ isHide: true（合并到交易管理）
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
