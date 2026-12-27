import { type AppRouteRecord } from '@/types/router'
import { QUANT_ACCESSIBLE_ROLES, QUANT_TRADING_ROLES } from '@/views/quant-analysis/quant-access'
import {
  quantMenuDescKey,
  quantMenuIcon,
  assertQuantPageKeys
} from '@/views/quant-analysis/page-config'

// ============================================================
// 量化分析主工作台路由 — v3 升级（最终方案）
// 信息架构（IA）：以量化从业者工作流为分组依据
//
// 顶层入口（独立置顶，无分组）：
//   量化总览（Dashboard）— 组合 / 账户 / 风险全局视图
//
// ── ⓪ 基础设施 ──
//   数据中心 / 市场环境（跨组共享的数据源与市场状态工具）
// ── ① 策略研发 ──
//   策略研究 / 因子研究
// ── ② 回测验证 ──
//   策略回测（单策略评估） / 绩效分析（收益与风险归因） / 实验工作台（流程编排 + 批量实验 双 Tab）
// ── ③ 实盘执行 ──
//   交易管理（模拟 | 实盘 | 风控 三 Tab，含实时 WS，keepAlive）/ 告警与通知
//   整组仅超级管理员可见（见 QUANT_TRADING_ROLES）
//
// 设计纪律（ADR-054）：
// - 可视化编排 / 批量实验合并为「实验工作台」双 Tab，功能仍完整可见；ADR-054 反对的是藏功能，不是反对 Tab 化
// - 原 workflow / experiment URL 保留为 isHide 深链（不在侧栏渲染，路由仍注册）
// - 模拟交易 / 实盘交易已内嵌进 trading 的「模拟交易 / 实盘执行」Tab（2026-10-29 合并，原子路由已删除）
//
// 排序纪律：meta.order 须与数组顺序 + group 边界保持一致。
// 前端模式按 order 升序排序；当前值 -1 / 0 / 1 / 2 / 3 / 4 / 5 / 6 / 7 / 8 / 9 / 10
// 与数组位置一一对应，避免前端模式下分组标题重复渲染。
// 后端模式按 DB sort（= 同步时的数组下标）排序，本顺序同样自洽。
//
// 审计修复（2026-12-18）：
// - 删除 factor / backtest 的 keepAliveExclude 死配置（P0）：该字段从未被任何代码读取；
//   keepAlive 行为由 keepAlive: true/false 控制，运行时动态排除由 worktabStore 管理。
// - roles 字段统一引用 QUANT_ACCESSIBLE_ROLES / QUANT_TRADING_ROLES 常量（P1-4），消除 10 处重复。
// - isHide 深链 workflow / experiment 的 keepAlive 改为 false（P1-5）：深链是一次性访问，
//   不需要被 KeepAlive 缓存，避免幽灵缓存。
//
// authMark / authActions 说明（P2-9）：
// - authMark：后端 RBAC 权限点标识，system-manage-menus.ts 同步到 sys_menu 表时作为权限锚点。
// - authActions：页面按钮级 action 权限列表，当前前端未消费，供后端权限矩阵同步。
// ============================================================

export const quantAnalysisRoutes: AppRouteRecord = {
  path: '/quant-analysis',
  name: 'QuantAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.quantAnalysis.title',
    icon: 'ri:bar-chart-box-line',
    order: 6,
    roles: [...QUANT_ACCESSIBLE_ROLES],
    keepAlive: false,
    authMark: 'quantanalysis',
    // P2-7：显式标记量化菜单，SidebarSubmenu 可用此 flag 替代字符串匹配 isQuantMenu / isQuantGroup
    isQuantMenu: true,
    isQuantGroup: true
  },
  children: [
    // ── 量化总览（独立置顶入口，无分组）──
    {
      path: 'dashboard',
      name: 'QuantDashboard',
      component: '/quant-analysis/dashboard/index',
      meta: {
        title: 'menus.quantAnalysis.dashboard',
        icon: quantMenuIcon('dashboard'),
        desc: quantMenuDescKey('dashboard'),
        order: -1,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        keepAlive: false,
        authMark: 'quant-analysis:dashboard'
      }
    },
    // ── ⓪ 基础设施（跨组共享的数据源与市场状态工具）─────────
    {
      path: 'data-center',
      name: 'QuantDataCenter',
      component: '/quant-analysis/data-center/index',
      meta: {
        title: 'menus.quantAnalysis.dataCenter',
        icon: quantMenuIcon('dataCenter'),
        desc: quantMenuDescKey('dataCenter'),
        order: 0,
        group: 'infrastructure',
        keepAlive: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        authMark: 'quant-analysis:data-center'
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
        order: 1,
        group: 'infrastructure',
        keepAlive: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:regime'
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
        order: 2,
        group: 'research',
        keepAlive: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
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
        order: 3,
        group: 'research',
        keepAlive: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:factor',
        authActions: ['operation']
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
        roles: [...QUANT_ACCESSIBLE_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:backtest',
        authActions: ['operation', 'stop', 'view-log']
      }
    },
    // P0-2: 绩效分析紧跟策略回测，避免跑完回测后跳过两个 Beta 入口才看到结果
    {
      path: 'performance',
      name: 'QuantPerformance',
      component: '/quant-analysis/performance/index',
      meta: {
        title: 'menus.quantAnalysis.performance',
        icon: quantMenuIcon('performance'),
        desc: quantMenuDescKey('performance'),
        order: 5,
        group: 'validation',
        roles: [...QUANT_ACCESSIBLE_ROLES],
        keepAlive: false,
        authMark: 'quant-analysis:performance'
      }
    },
    // 实验工作台：把「定义 DAG → 发送参数空间 → 批量跑」这条被硬切的任务链收回同一页
    {
      path: 'experiment-workbench',
      name: 'QuantExperimentWorkbench',
      component: '/quant-analysis/experiment-workbench/index',
      meta: {
        title: 'menus.quantAnalysis.experimentWorkbench',
        icon: quantMenuIcon('experimentWorkbench'),
        desc: quantMenuDescKey('experimentWorkbench'),
        order: 6,
        group: 'validation',
        keepAlive: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:experiment-workbench'
      }
    },
    // ── ③ 实盘执行 ─────────────────────────
    // 交易管理（合并 模拟 | 实盘 | 风控 三 Tab，含实时 WS，keepAlive + 全宽）
    // 菜单级门禁：涉及真钱执行，仅超级管理员可见（R_SUPER）
    {
      path: 'trading',
      name: 'QuantTrading',
      component: '/quant-analysis/trading/index',
      meta: {
        title: 'menus.quantAnalysis.trading',
        icon: quantMenuIcon('trading'),
        desc: quantMenuDescKey('trading'),
        order: 7,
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
        order: 8,
        group: 'trading',
        keepAlive: true,
        // 与交易管理同属实盘执行组，共用同一门禁名单
        roles: [...QUANT_TRADING_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:monitor',
        authActions: ['operation']
      }
    },
    // ── 深链保留（isHide：不在侧栏渲染，但路由仍注册）────────────────
    // 两个功能已在实验工作台的 Tab 中完整可见；保留独立 URL 仅为兼容历史书签与外部深链。
    // isHide 深链设 keepAlive: false（P1-5）：一次性访问不需要缓存，避免幽灵实例。
    {
      path: 'workflow',
      name: 'QuantWorkflow',
      component: '/quant-analysis/workflow/index',
      meta: {
        title: 'menus.quantAnalysis.workflow',
        icon: quantMenuIcon('workflow'),
        desc: quantMenuDescKey('workflow'),
        order: 9,
        group: 'validation',
        keepAlive: false,
        isHide: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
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
        order: 10,
        group: 'validation',
        keepAlive: false,
        isHide: true,
        roles: [...QUANT_ACCESSIBLE_ROLES],
        pageWrapperClass: 'is-full-width',
        authMark: 'quant-analysis:experiment'
      }
    }
  ]
}

// P1-3 修复补充：DEV 模式运行时断言，确保 QUANT_PAGES 与路由 children path 对齐。
// 生产环境零开销（import.meta.env.DEV === false 时整段被 tree-shake）。
if (import.meta.env.DEV) {
  assertQuantPageKeys(quantAnalysisRoutes.children?.map((c) => c.path as string) ?? [])
}
