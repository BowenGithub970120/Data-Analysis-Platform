/**
 * 量化分析模块「页面身份」唯一真相源
 * ---------------------------------------------------------------------------
 * 背景：此前菜单 meta（router/modules/quant-analysis.ts）与 11 个页面的
 * <PageHeader> 各写一份 eyebrow / title / icon / description / Beta 标签，
 * 导致同一页面在侧栏与落地页出现两种名字、两种图标、三种文案长度。
 *
 * 纪律（新增页面必须遵守）：
 * 1. 页面标题只来自 i18n `menus.quantAnalysis.*`，本文件只存 key；
 * 2. 页面描述 / 菜单副标题只来自 i18n `quantPages.*`；
 * 3. 图标统一 Iconify `ri:` 前缀，菜单 icon 与页头 titleIcon 同源；
 * 4. 状态标签（Beta / 实盘真钱）由 PageHeader 依 status 统一渲染，
 *    禁止在页面里手写 <el-tag>；
 * 5. Tab 定义收敛到本文件，页面只负责 activeTab 与内容。
 *
 * 用法：
 *   <PageHeader v-bind="header" v-model="activeTab" :stats="stats" />
 *   const header = quantPageHeaderProps('dashboard')  // 或 QUANT_PAGES.dashboard
 */

import { computed, type Ref } from 'vue'

export type QuantPageKey =
  | 'dashboard'
  | 'dataCenter'
  | 'strategy'
  | 'factor'
  | 'regime'
  | 'backtest'
  | 'workflow'
  | 'experiment'
  | 'experimentWorkbench'
  | 'performance'
  | 'trading'
  | 'monitor'
  // 内嵌工作台（不作为独立菜单，仅用于二级工具条）
  | 'paperWorkspace'
  | 'liveWorkspace'

/** 页面状态标签：由 PageHeader 统一渲染，避免各页手写 el-tag */
export type QuantPageStatus = 'beta' | 'live'

/**
 * 页面数据源可信状态（V0.2 可信护栏 / AC-10）。
 * real       = 该页核心数据已有真实记录
 * mock       = 当前展示的是模拟 / 降级行情产生的结果
 * fixture    = 当前展示的数据含测试夹具
 * unmeasured = 核心业务表尚无真实记录，页面数字不可当作实测值
 * 由 QUANT_PAGES 声明基线，页面可用 :data-source 按运行时结果覆盖。
 */
export type QuantDataSource = 'real' | 'mock' | 'fixture' | 'unmeasured'

export interface QuantPageTab {
  key: string
  label: string
  icon: string
}

export interface QuantPageConfig {
  key: QuantPageKey
  /** 标题 i18n key —— 与菜单 meta.title 共用 */
  titleKey: string
  /** 英文小标（设计元素，不翻译） */
  eyebrow: string
  /** Iconify 图标名，统一带 ri: 前缀 */
  icon: string
  /** 页头描述 i18n key */
  descriptionKey: string
  /** 侧栏副标题 i18n key */
  menuDescKey: string
  status?: QuantPageStatus
  /** 数据源可信状态基线（V0.2）；未声明时不渲染徽标 */
  dataSource?: QuantDataSource
  tabs?: QuantPageTab[]
}

const page = (
  key: QuantPageKey,
  titleKey: string,
  eyebrow: string,
  icon: string,
  extra: Partial<Omit<QuantPageConfig, 'key' | 'titleKey' | 'eyebrow' | 'icon'>> = {}
): QuantPageConfig => ({
  key,
  titleKey,
  eyebrow,
  icon,
  descriptionKey: `quantPages.${key}.desc`,
  menuDescKey: `quantPages.${key}.menuDesc`,
  ...extra
})

export const QUANT_PAGES = {
  dashboard: page(
    'dashboard',
    'menus.quantAnalysis.dashboard',
    'Quant Dashboard',
    'ri:dashboard-3-line'
  ),
  dataCenter: page(
    'dataCenter',
    'menus.quantAnalysis.dataCenter',
    'Data Center',
    'ri:database-2-line'
  ),
  strategy: page(
    'strategy',
    'menus.quantAnalysis.strategy',
    'Strategy Research',
    'ri:code-box-line'
  ),
  factor: page('factor', 'menus.quantAnalysis.factor', 'Factor Research', 'ri:flashlight-line', {
    dataSource: 'unmeasured'
  }),
  regime: page('regime', 'menus.quantAnalysis.regime', 'Market Regime', 'ri:pulse-line', {
    dataSource: 'unmeasured'
  }),
  backtest: page(
    'backtest',
    'menus.quantAnalysis.backtest',
    'Backtest Command Center',
    'ri:bar-chart-grouped-line',
    // A4 已产生 1 行真实记录；运行时若为 mock 由 backtest-hub 覆盖
    { dataSource: 'real' }
  ),
  workflow: page('workflow', 'menus.quantAnalysis.workflow', 'Workflow Editor', 'ri:flow-chart', {
    status: 'beta',
    dataSource: 'unmeasured'
  }),
  experiment: page(
    'experiment',
    'menus.quantAnalysis.experiment',
    'Experiment Pipeline',
    'ri:test-tube-line',
    { status: 'beta', dataSource: 'unmeasured' }
  ),
  experimentWorkbench: page(
    'experimentWorkbench',
    'menus.quantAnalysis.experimentWorkbench',
    'Experiment Workbench',
    'ri:node-tree',
    {
      tabs: [
        { key: 'workflow', label: '流程编排', icon: 'ri-flow-chart' },
        { key: 'experiment', label: '批量实验', icon: 'ri-test-tube-line' }
      ]
    }
  ),
  performance: page(
    'performance',
    'menus.quantAnalysis.performance',
    'Performance Analysis',
    'ri:line-chart-line',
    {
      tabs: [
        { key: 'comparison', label: '跨批次对比', icon: 'ri-git-compare-line' },
        { key: 'factors', label: '因子表现', icon: 'ri-flashlight-line' },
        { key: 'attribution', label: '策略归因', icon: 'ri-pie-chart-2-line' }
      ],
      // V0.3：1248 行 test-user-123 夹具已按七步协议清理（QBC_STEP1_PASS 12/12）；
      // 对比记录列表为空，不再把夹具误标为数据源
      dataSource: 'unmeasured'
    }
  ),
  trading: page(
    'trading',
    'menus.quantAnalysis.trading',
    'Trading Management',
    'ri:exchange-dollar-line',
    {
      tabs: [
        { key: 'paper', label: '模拟交易', icon: 'ri-computer-line' },
        { key: 'live', label: '实盘执行', icon: 'ri-rocket-line' },
        { key: 'risk', label: '风控管理', icon: 'ri-shield-check-line' }
      ],
      dataSource: 'unmeasured'
    }
  ),
  monitor: page(
    'monitor',
    'menus.quantAnalysis.monitor',
    'Alert & Notification Center',
    'ri:alarm-warning-line',
    {
      status: 'beta',
      dataSource: 'unmeasured',
      tabs: [
        { key: 'rules', label: '告警规则', icon: 'ri-alarm-warning-line' },
        { key: 'history', label: '告警历史', icon: 'ri-history-line' },
        { key: 'notifications', label: '通知中心', icon: 'ri-notification-3-line' },
        { key: 'signals', label: '信号日志', icon: 'ri-signal-tower-line' },
        { key: 'realtime', label: '实时指标', icon: 'ri-line-chart-line' },
        { key: 'breakers', label: '熔断器', icon: 'ri-shield-flash-line' }
      ]
    }
  ),

  // ── 内嵌工作台：只渲染二级工具条，不渲染 Hero（见 trading/index.vue）──
  paperWorkspace: page(
    'paperWorkspace',
    'quantPages.paperWorkspace.title',
    'Paper Trading',
    'ri:computer-line',
    {
      status: 'beta',
      tabs: [
        { key: 'overview', label: '账户概览', icon: 'ri-bank-line' },
        { key: 'trading', label: '交易面板', icon: 'ri-exchange-line' }
      ]
    }
  ),
  liveWorkspace: page(
    'liveWorkspace',
    'quantPages.liveWorkspace.title',
    'Live Trading',
    'ri:rocket-line',
    {
      status: 'live',
      tabs: [
        { key: 'overview', label: '网关概览', icon: 'ri-dashboard-line' },
        { key: 'trading', label: '交易面板', icon: 'ri-exchange-line' },
        { key: 'account', label: '账户资产', icon: 'ri-wallet-3-line' },
        { key: 'conditions', label: '条件单', icon: 'ri-stop-circle-line' },
        { key: 'risk', label: '风控设置', icon: 'ri-shield-check-line' }
      ]
    }
  )
} satisfies Record<QuantPageKey, QuantPageConfig>

/**
 * 生成 <PageHeader> 的静态 props。
 * title / description 传 i18n key，由 PageHeader 内部解析，保证中英切换一致。
 */
export function quantPageHeaderProps(key: QuantPageKey) {
  const c = QUANT_PAGES[key]
  return {
    titleKey: c.titleKey,
    eyebrow: c.eyebrow,
    titleIcon: c.icon,
    descriptionKey: c.descriptionKey,
    status: c.status,
    dataSource: c.dataSource,
    tabs: c.tabs ?? []
  }
}

/** 菜单副标题 i18n key 列表（供路由 meta.desc 使用） */
export function quantMenuDescKey(key: QuantPageKey): string {
  return QUANT_PAGES[key].menuDescKey
}

/** 菜单图标（统一 ri: 前缀） */
export function quantMenuIcon(key: QuantPageKey): string {
  return QUANT_PAGES[key].icon
}

/**
 * 生成带页面级异步状态的 PageHeader props。
 * 传入页面已有的 loading / error ref，页头统一渲染加载条与可重试错误条，
 * 避免各页自己造一套「请求中显示旧数据、失败只弹 toast」的反馈。
 */
export function useQuantPageHeader(
  key: QuantPageKey,
  // 用结构类型而非 Ref<T>，以兼容 Ref<string> / Ref<string | null> / ComputedRef<string>
  state?: {
    loading?: { readonly value: boolean }
    error?: { readonly value: string | null | undefined }
  }
) {
  return computed(() => ({
    ...quantPageHeaderProps(key),
    loading: state?.loading?.value ?? false,
    error: state?.error?.value ?? ''
  }))
}
