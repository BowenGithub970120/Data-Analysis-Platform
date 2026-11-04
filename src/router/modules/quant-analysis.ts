import { type AppRouteRecord } from '@/types/router'
import { QUANT_TRADING_ROLES } from '@/views/quant-analysis/quant-access'
import { quantMenuDescKey, quantMenuIcon } from '@/views/quant-analysis/page-config'

// ============================================================
// 量化分析主工作台路由 — v3 升级（最终方案）
// 信息架构（IA）：以量化从业者工作流为分组依据
//
// 顶层入口（独立置顶，无分组）：
//   量化总览（Dashboard）— 组合 / 账户 / 风险全局视图
//
// ── ① 策略研发 ──
//   数据中心 / 策略研究 / 因子研究 / 市场环境
// ── ② 回测验证 ──
//   策略回测（单策略评估） / 工作流编辑器（可视化编排） / 实验管道（批量参数扫描） / 绩效分析（收益与风险归因）
// ── ③ 实盘执行 ──
//   交易管理（模拟 | 实盘 | 风控 三 Tab，含实时 WS，keepAlive）/ 告警与通知
//   整组仅管理员可见（见 QUANT_TRADING_ROLES）
//
// 设计纪律（ADR-054）：
// - workflow / experiment 已取消 isHide：可视化编排与批量实验为独立有效功能
// - 模拟交易 / 实盘交易已内嵌进 trading 的「模拟交易 / 实盘执行」Tab（2026-10-29 合并，原子路由已删除）
//
// 排序纪律（P1 / P2 修复）：meta.order 须与数组顺序 + group 边界保持一致。
// 前端模式按 order 升序排序；当前值 -1 / 0 / 1 / 2 / 3 / 4 / 5 / 6 / 7 / 8 / 9
// 与数组位置一一对应，避免前端模式下分组标题重复渲染。
// 后端模式按 DB sort（= 同步时的数组下标）排序，本顺序同样自洽。
// ============================================================

export const quantAnalysisRoutes: AppRouteRecord = {
  path: '/quant-analysis',
  name: 'QuantAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.quantAnalysis.title',
    icon: 'ri:bar-chart-box-line',
    order: 6,
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
    keepAlive: false,
    authMark: 'quantanalysis'
  },
  children: [
    // ── 量化总览（独立置顶入口，无分组）──
    {
      path: 'dashboard',
      name: 'QuantDashboard',
      component: () => import('@/views/quant-analysis/dashboard/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.dashboard',
        icon: quantMenuIcon('dashboard'),
        desc: quantMenuDescKey('dashboard'),
        order: -1,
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
        icon: quantMenuIcon('dataCenter'),
        desc: quantMenuDescKey('dataCenter'),
        order: 0,
        group: 'research',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: true,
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
        icon: quantMenuIcon('strategy'),
        desc: quantMenuDescKey('strategy'),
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
        icon: quantMenuIcon('factor'),
        desc: quantMenuDescKey('factor'),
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
        icon: quantMenuIcon('regime'),
        desc: quantMenuDescKey('regime'),
        order: 3,
        group: 'research',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:regime'
      }
    },
    // ── ② 回测验证 ─────────────────────────
    {
      path: 'backtest',
      name: 'QuantBacktest',
      component: '/quant-analysis/backtest-hub/index',
      meta: {
        title: 'menus.quantAnalysis.backtest',
        icon: quantMenuIcon('backtest'),
        desc: quantMenuDescKey('backtest'),
        order: 4,
        group: 'validation',
        keepAlive: true,
        keepAliveExclude: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:backtest',
        authActions: ['operation', 'stop', 'view-log']
      }
    },
    {
      path: 'workflow',
      name: 'QuantWorkflow',
      component: '/quant-analysis/workflow/index',
      meta: {
        title: 'menus.quantAnalysis.workflow',
        icon: quantMenuIcon('workflow'),
        desc: quantMenuDescKey('workflow'),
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
        icon: quantMenuIcon('experiment'),
        desc: quantMenuDescKey('experiment'),
        order: 6,
        group: 'validation',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:experiment'
      }
    },
    // P0-2: 绩效分析（回测验证分组末尾）
    {
      path: 'performance',
      name: 'QuantPerformance',
      component: () => import('@/views/quant-analysis/performance/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.performance',
        icon: quantMenuIcon('performance'),
        desc: quantMenuDescKey('performance'),
        order: 7,
        group: 'validation',
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        keepAlive: false,
        authMark: 'quant-analysis:performance'
      }
    },
    // ── ③ 实盘执行 ─────────────────────────
    // 交易管理（合并 模拟 | 实盘 | 风控 三 Tab，含实时 WS，keepAlive + 全宽）
    // 菜单级门禁：涉及真钱执行，仅管理员可见（R_SUPER / R_ADMIN）
    {
      path: 'trading',
      name: 'QuantTrading',
      component: () => import('@/views/quant-analysis/trading/index.vue'),
      meta: {
        title: 'menus.quantAnalysis.trading',
        icon: quantMenuIcon('trading'),
        desc: quantMenuDescKey('trading'),
        order: 8,
        group: 'trading',
        roles: [...QUANT_TRADING_ROLES],
        keepAlive: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:trading'
      }
    },
    {
      path: 'monitor',
      name: 'QuantMonitorAlerts',
      component: '/quant-analysis/monitor/index',
      meta: {
        title: 'menus.quantAnalysis.monitor',
        icon: quantMenuIcon('monitor'),
        desc: quantMenuDescKey('monitor'),
        order: 9,
        group: 'trading',
        keepAlive: true,
        // 与交易管理同属实盘执行组，共用同一门禁名单
        roles: [...QUANT_TRADING_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:monitor',
        authActions: ['operation']
      }
    }
  ]
}
