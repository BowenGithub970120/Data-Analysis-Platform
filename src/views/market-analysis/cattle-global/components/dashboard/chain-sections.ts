/**
 * chain-sections.ts — 4 个 Dashboard 的链段配置中心
 *
 * 设计目标：
 *   - 单一来源：新增/删除/重排 链段只改 1 个常量
 *   - 4 个 Dashboard（Brazil/Argentina/Country/Climate）共用同一渲染逻辑
 *   - BaseDashboard 接收 ChainSectionConfig[] 数组，遍历渲染
 *   - 特殊场景（如 Brazil B3 默认月初始化）通过 BaseDashboard 的 #section-{key} 插槽覆盖
 *
 * 与 ChainSection.vue 的关系：
 *   - ChainSection 是 UI 容器（标题 + 折叠状态），由每个 section 组件内部使用
 *   - 本文件只负责声明 "哪些 section 属于哪个 dashboard" 以及默认展开/折叠
 *
 * 添加新 dashboard：
 *   1. 在此文件新增 1 个 export const XXX_CHAIN_SECTIONS
 *   2. 在 DashboardForTab.vue 的 DASHBOARD_MAP 加一项
 *   3. 如需 loader，在 dashboard-loaders.ts 加 registerDashboardLoader
 */

import type { Component } from 'vue'
import { defineAsyncComponent, markRaw } from 'vue'
import { TAB_KEYS, SECTION_KEYS, CHAIN_TYPES } from '../../constants'

// ── Brazil 专属 section 组件（lazy-load）──
const BrazilLiveCattleSection = defineAsyncComponent(
  () => import('../brazil/BrazilLiveCattleSection.vue')
)
const BrazilMidstream = defineAsyncComponent(() => import('../brazil/BrazilMidstream.vue'))
const BrazilBeefPriceSection = defineAsyncComponent(
  () => import('../brazil/BrazilBeefPriceSection.vue')
)
const BrazilTradeSection = defineAsyncComponent(() => import('../brazil/BrazilTradeSection.vue'))
const ForageSection = defineAsyncComponent(() => import('../forage/ForageSection.vue'))

// ── Argentina 专属 section 组件（lazy-load）──
const ArgentinaLiveCattleSection = defineAsyncComponent(
  () => import('../argentina/ArgentinaLiveCattleSection.vue')
)
const ArgentinaMidstream = defineAsyncComponent(() => import('../argentina/ArgentinaMidstream.vue'))
const ArgentinaBeefPriceSection = defineAsyncComponent(
  () => import('../argentina/ArgentinaBeefPriceSection.vue')
)
const ArgentinaTradeSection = defineAsyncComponent(
  () => import('../argentina/ArgentinaTradeSection.vue')
)

// ── 6 国通用 section 组件 (CountryDashboard 使用, lazy-load) ──
const CountryUpstreamSection = defineAsyncComponent(
  () => import('../sections/CountryUpstreamSection.vue')
)
const CountryMidstreamSection = defineAsyncComponent(
  () => import('../sections/CountryMidstreamSection.vue')
)
const CountryDownstreamSection = defineAsyncComponent(
  () => import('../sections/CountryDownstreamSection.vue')
)
const CountryTradeSection = defineAsyncComponent(
  () => import('../sections/CountryTradeSection.vue')
)

// ── 气候 6 段 section 组件（v2.0 重组：概览/热带/年代际/遥相关/监测/类比, lazy-load）──
const OverviewSection = defineAsyncComponent(() => import('../climate/OverviewSection.vue'))
const TropicalSection = defineAsyncComponent(() => import('../climate/TropicalSection.vue'))
const DecadalSection = defineAsyncComponent(() => import('../climate/DecadalSection.vue'))
const TeleconnectionSection = defineAsyncComponent(
  () => import('../climate/TeleconnectionSection.vue')
)
const MonitorSection = defineAsyncComponent(() => import('../climate/MonitorSection.vue'))
const AnalogSection = defineAsyncComponent(() => import('../climate/AnalogSection.vue'))
// ── 全球供需 dashboard section 组件 (2026-07-11 新增) ──
import BalanceSheetSection from '../global/BalanceSheetSection.vue'
import ChinaBeefSection from '../global/ChinaBeefSection.vue'

// ── P0: WASDE 供需报告 section (2026-07-17 新增) ──
import WasdeSection from '../../sections/global/WasdeSection.vue'

// ── 宏观经济 section (2026-07-23 新增) ──
import MacroSection from '../../sections/global/MacroSection.vue'

// ── 海运运价 section 组件（lazy-load, V2 四个Section）──
const GlobalDryBulkSection = defineAsyncComponent(
  () => import('../shipping/GlobalDryBulkSection.vue')
)
const ChinaEuropeSection = defineAsyncComponent(() => import('../shipping/ChinaEuropeSection.vue'))
const ChinaUSSection = defineAsyncComponent(() => import('../shipping/ChinaUSSection.vue'))
const OtherRoutesSection = defineAsyncComponent(() => import('../shipping/OtherRoutesSection.vue'))

// ── Phase 1: 全球气候指数 section 组件 ──
import PdsiSection from '../../sections/global/PdsiSection.vue'
import NdviSection from '../../sections/global/NdviSection.vue'

// ── T05: 全球贸易流向 section 组件 ──
import ComtradeSection from '../../sections/global/ComtradeSection.vue'

// ── T05: FAO 供需平衡 section 组件 ──
import FaoSection from '../../sections/global/FaoSection.vue'

// ── D4: 全球贸易 section 组件 ──
import GlobalTradeSection from '../../sections/global/GlobalTradeSection.vue'

// ── USA 5段 Composite 组件（lazy-load）──
const USAFeedComposite = defineAsyncComponent(() => import('../us/USAFeedComposite.vue'))
const USALiveCattleComposite = defineAsyncComponent(
  () => import('../us/USALiveCattleComposite.vue')
)
const USASlaughterComposite = defineAsyncComponent(() => import('../us/USASlaughterComposite.vue'))
const USABeefPriceComposite = defineAsyncComponent(() => import('../us/USABeefPriceComposite.vue'))
const USAExportComposite = defineAsyncComponent(() => import('../us/USAExportComposite.vue'))

// ── Australia Composite 组件（合并通用 + MLA 数据源, lazy-load）──
const AustraliaLiveCattleComposite = defineAsyncComponent(
  () => import('../australia/AustraliaLiveCattleComposite.vue')
)
const AustraliaSlaughterComposite = defineAsyncComponent(
  () => import('../australia/AustraliaSlaughterComposite.vue')
)
const AustraliaBeefPriceComposite = defineAsyncComponent(
  () => import('../australia/AustraliaBeefPriceComposite.vue')
)
const AustraliaExportComposite = defineAsyncComponent(
  () => import('../australia/AustraliaExportComposite.vue')
)

/** 7 国 PS&D deep dive 国家清单(与后端 usda_psd.TARGET_COUNTRIES 保持一致) */
import { TARGET_COUNTRIES_PSD } from '@/utils/cattle-global/global-target-countries'

/** 链段类型（与 ChainSection.vue 的 chain prop 对应） */
export type ChainType =
  | 'upstream'
  | 'midstream'
  | 'downstream'
  | 'enso'
  | 'amplifier'
  | 'regional'
  | 'background'
  | 'monitor'
  | 'trade'
  | 'balance'
  | 'balance-sheet'
  | 'china'
  // v2.0 Phase 1 新增
  | 'cftc'
  | 'nass'
  | 'climate-index'
  | 'overview'
  | 'iod'
  | 'analog'
  // v2.0 Phase 2: MARS Boxed Beef + Feeder Cattle
  | 'boxed-beef'
  | 'feeder-cattle'
  // T03 P1: Cold Storage + Market Depth
  | 'cold-storage'
  | 'market-depth'
  // T05: 贸易流向 / FAO 供需 / 干旱监测
  | 'trade-flow'
  | 'fao-supply'
  | 'drought'
  // v2.0 气候 Tab 重组：热带 / 年代际 / 遥相关
  | 'tropical'
  | 'decadal'
  | 'teleconnection'
  // v3: 五段式产业链
  | 'feed'
  | 'live-cattle'
  | 'slaughter'
  | 'beef-price'
  | 'export'

/**
 * 链段配置
 *
 * BaseDashboard 根据此配置渲染：每个 entry 对应一个 ChainSection 块。
 * - key:    唯一标识符，用于 #section-{key} 插槽覆盖
 * - chain:  产业链段类型（控制 ChainSection 的视觉风格/图标）
 * - title:  段标题
 * - defaultOpen: 初始是否展开
 * - component: section 内容组件（已自行包含 ChainSection 包裹）
 */
export interface ChainSectionConfig {
  key: string
  chain: ChainType
  title: string
  /** 导航栏短标签，不填则从 title 截取 */
  navLabel?: string
  defaultOpen: boolean
  component: Component
  /** 可选的 props，传递给 section 组件 */
  props?: Record<string, unknown>
}

/**
 * Brazil 5 段（v3 对齐：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const BRAZIL_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: SECTION_KEYS.FEED,
    chain: CHAIN_TYPES.FEED,
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: TAB_KEYS.BRAZIL }
  },
  {
    key: SECTION_KEYS.LIVE_CATTLE,
    chain: CHAIN_TYPES.LIVE_CATTLE,
    title: 'S2 养殖',
    defaultOpen: true,
    component: BrazilLiveCattleSection
  },
  {
    key: SECTION_KEYS.SLAUGHTER,
    chain: CHAIN_TYPES.SLAUGHTER,
    title: 'S3 屠宰',
    defaultOpen: true,
    component: BrazilMidstream
  },
  {
    key: SECTION_KEYS.BEEF_PRICE,
    chain: CHAIN_TYPES.BEEF_PRICE,
    title: 'S4 消费',
    defaultOpen: false,
    component: BrazilBeefPriceSection
  },
  {
    key: SECTION_KEYS.EXPORT,
    chain: CHAIN_TYPES.EXPORT,
    title: 'S5 出口',
    defaultOpen: true,
    component: BrazilTradeSection
  }
])

/**
 * Argentina 5 段（v3 对齐：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const ARGENTINA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: SECTION_KEYS.FEED,
    chain: CHAIN_TYPES.FEED,
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: TAB_KEYS.ARGENTINA }
  },
  {
    key: SECTION_KEYS.LIVE_CATTLE,
    chain: CHAIN_TYPES.LIVE_CATTLE,
    title: 'S2 养殖',
    defaultOpen: true,
    component: ArgentinaLiveCattleSection
  },
  {
    key: SECTION_KEYS.SLAUGHTER,
    chain: CHAIN_TYPES.SLAUGHTER,
    title: 'S3 屠宰',
    defaultOpen: true,
    component: ArgentinaMidstream
  },
  {
    key: SECTION_KEYS.BEEF_PRICE,
    chain: CHAIN_TYPES.BEEF_PRICE,
    title: 'S4 消费',
    defaultOpen: false,
    component: ArgentinaBeefPriceSection
  },
  {
    key: SECTION_KEYS.EXPORT,
    chain: CHAIN_TYPES.EXPORT,
    title: 'S5 出口',
    defaultOpen: true,
    component: ArgentinaTradeSection
  }
])

/**
 * 工厂函数：生成使用通用 CountrySection 组件的 5 段式国家链段配置
 *
 * 适用于 Uruguay / Canada / New Zealand / Europe 等使用相同组件结构的国家。
 * 与 Brazil / Argentina / USA / Australia 不同，后者使用各自的专属 Composite 组件。
 */
function createGenericCountrySections(countryId: string): ChainSectionConfig[] {
  return markRaw([
    {
      key: SECTION_KEYS.FEED,
      chain: CHAIN_TYPES.FEED as ChainType,
      title: 'S1 饲料',
      defaultOpen: true,
      component: ForageSection,
      props: { countryId }
    },
    {
      key: SECTION_KEYS.LIVE_CATTLE,
      chain: CHAIN_TYPES.LIVE_CATTLE as ChainType,
      title: 'S2 养殖',
      defaultOpen: true,
      component: CountryUpstreamSection,
      props: { mode: SECTION_KEYS.LIVE_CATTLE, countryId, chainTitle: 'S2 养殖' }
    },
    {
      key: SECTION_KEYS.SLAUGHTER,
      chain: CHAIN_TYPES.SLAUGHTER as ChainType,
      title: 'S3 屠宰',
      defaultOpen: true,
      component: CountryMidstreamSection,
      props: { countryId, chainTitle: 'S3 屠宰' }
    },
    {
      key: SECTION_KEYS.BEEF_PRICE,
      chain: CHAIN_TYPES.BEEF_PRICE as ChainType,
      title: 'S4 消费',
      defaultOpen: true,
      component: CountryDownstreamSection,
      props: { countryId, chainTitle: 'S4 消费' }
    },
    {
      key: SECTION_KEYS.EXPORT,
      chain: CHAIN_TYPES.EXPORT as ChainType,
      title: 'S5 出口',
      defaultOpen: true,
      component: CountryTradeSection,
      props: { countryId, chainTitle: 'S5 出口' }
    }
  ])
}

/**
 * Uruguay 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const URUGUAY_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.URUGUAY
)

/**
 * USA 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 * 使用 Composite 组件（T02 创建）
 */
export const USA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: SECTION_KEYS.FEED,
    chain: CHAIN_TYPES.FEED,
    title: 'S1 饲料',
    defaultOpen: true,
    component: USAFeedComposite
  },
  {
    key: SECTION_KEYS.LIVE_CATTLE,
    chain: CHAIN_TYPES.LIVE_CATTLE,
    title: 'S2 养殖',
    defaultOpen: true,
    component: USALiveCattleComposite
  },
  {
    key: SECTION_KEYS.SLAUGHTER,
    chain: CHAIN_TYPES.SLAUGHTER,
    title: 'S3 屠宰',
    defaultOpen: true,
    component: USASlaughterComposite
  },
  {
    key: SECTION_KEYS.BEEF_PRICE,
    chain: CHAIN_TYPES.BEEF_PRICE,
    title: 'S4 消费',
    defaultOpen: true,
    component: USABeefPriceComposite
  },
  {
    key: SECTION_KEYS.EXPORT,
    chain: CHAIN_TYPES.EXPORT,
    title: 'S5 出口',
    defaultOpen: true,
    component: USAExportComposite
  }
])

/**
 * Canada 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const CANADA_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.CANADA
)

/**
 * Australia 5 段（v3 重组：使用 Composite 组件合并通用 + MLA 数据源）
 *
 * 每个 Composite 组件内部用一个 ChainSection 包裹，同时渲染通用 section 的子图 + MLA section 的子图。
 * 数据通过 countryData 顶层传入（含 mlaData 字段），Composite 组件内部自行提取 data.mlaData。
 * 段序：S1饲料 → S2养殖(+MLA活牛价格) → S3屠宰(+MLA屠宰产量+NLRS) → S4消费(+MLA全球牛价) → S5出口(+MLA出口流向+拍卖场)
 */
export const AUSTRALIA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: SECTION_KEYS.FEED,
    chain: CHAIN_TYPES.FEED,
    title: 'S1 饲料',
    navLabel: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: TAB_KEYS.AUSTRALIA }
  },
  {
    key: SECTION_KEYS.LIVE_CATTLE,
    chain: CHAIN_TYPES.LIVE_CATTLE,
    title: 'S2 养殖',
    navLabel: 'S2 养殖',
    defaultOpen: true,
    component: AustraliaLiveCattleComposite,
    props: { countryId: TAB_KEYS.AUSTRALIA }
  },
  {
    key: SECTION_KEYS.SLAUGHTER,
    chain: CHAIN_TYPES.SLAUGHTER,
    title: 'S3 屠宰',
    navLabel: 'S3 屠宰',
    defaultOpen: true,
    component: AustraliaSlaughterComposite,
    props: { countryId: TAB_KEYS.AUSTRALIA }
  },
  {
    key: SECTION_KEYS.BEEF_PRICE,
    chain: CHAIN_TYPES.BEEF_PRICE,
    title: 'S4 消费',
    navLabel: 'S4 消费',
    defaultOpen: true,
    component: AustraliaBeefPriceComposite,
    props: { countryId: TAB_KEYS.AUSTRALIA }
  },
  {
    key: SECTION_KEYS.EXPORT,
    chain: CHAIN_TYPES.EXPORT,
    title: 'S5 出口',
    navLabel: 'S5 出口',
    defaultOpen: true,
    component: AustraliaExportComposite,
    props: { countryId: TAB_KEYS.AUSTRALIA }
  }
])

/**
 * Australia MLA 独立 Dashboard（已废弃 — 2026-01 合并到 AUSTRALIA_CHAIN_SECTIONS）
/**
 * New Zealand 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const NEW_ZEALAND_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.NEW_ZEALAND
)

// ── EU 专属 section 组件（lazy-load）──
const AgridataBeefSection = defineAsyncComponent(
  () => import('../../sections/eu/AgridataBeefSection.vue')
)
const AgridataDairySection = defineAsyncComponent(
  () => import('../../sections/eu/AgridataDairySection.vue')
)

/**
 * Europe 5+1 段（v3 重组 + Agridata 牛肉价格）
 *
 * S1饲料 → S2养殖 → S2b Agridata牛肉价格 → S3屠宰 → S4消费 → S5出口
 *
 * AgridataBeefSection 为自取数据组件（不依赖 store/aggregator），
 * 展示 EU 成员国活牛/胴体价格周度数据。
 */
export const EUROPE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: SECTION_KEYS.FEED,
    chain: CHAIN_TYPES.FEED as ChainType,
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: TAB_KEYS.EUROPE }
  },
  {
    key: SECTION_KEYS.LIVE_CATTLE,
    chain: CHAIN_TYPES.LIVE_CATTLE as ChainType,
    title: 'S2 养殖',
    defaultOpen: true,
    component: CountryUpstreamSection,
    props: { mode: SECTION_KEYS.LIVE_CATTLE, countryId: TAB_KEYS.EUROPE, chainTitle: 'S2 养殖' }
  },
  {
    key: 'agridata-beef',
    chain: CHAIN_TYPES.BEEF_PRICE as ChainType,
    title: 'Agridata 牛肉价格',
    navLabel: 'Agridata牛肉',
    defaultOpen: true,
    component: AgridataBeefSection,
    props: { countryId: TAB_KEYS.EUROPE }
  },
  {
    key: 'agridata-dairy',
    chain: CHAIN_TYPES.BEEF_PRICE as ChainType,
    title: 'Agridata 奶制品价格',
    navLabel: 'Agridata奶制品',
    defaultOpen: false,
    component: AgridataDairySection,
    props: { countryId: TAB_KEYS.EUROPE }
  },
  {
    key: SECTION_KEYS.SLAUGHTER,
    chain: CHAIN_TYPES.SLAUGHTER as ChainType,
    title: 'S3 屠宰',
    defaultOpen: true,
    component: CountryMidstreamSection,
    props: { countryId: TAB_KEYS.EUROPE, chainTitle: 'S3 屠宰' }
  },
  {
    key: SECTION_KEYS.BEEF_PRICE,
    chain: CHAIN_TYPES.BEEF_PRICE as ChainType,
    title: 'S4 消费',
    defaultOpen: true,
    component: CountryDownstreamSection,
    props: { countryId: TAB_KEYS.EUROPE, chainTitle: 'S4 消费' }
  },
  {
    key: SECTION_KEYS.EXPORT,
    chain: CHAIN_TYPES.EXPORT as ChainType,
    title: 'S5 出口',
    defaultOpen: true,
    component: CountryTradeSection,
    props: { countryId: TAB_KEYS.EUROPE, chainTitle: 'S5 出口' }
  }
])

/**
 * 工厂函数：生成仅含贸易流向 section 的最小化链段配置
 *
 * 适用于只有 Comtrade 贸易数据的新增国家（Mexico / Paraguay / India / Japan / Korea / South Africa）。
 * 与 createGenericCountrySections 不同，该函数不包含饲料/养殖/屠宰/消费段。
 */
function createTradeOnlyCountrySections(countryId: string): ChainSectionConfig[] {
  return markRaw([
    {
      key: 'trade-flow',
      chain: 'trade-flow' as ChainType,
      title: 'S5 出口',
      defaultOpen: true,
      component: CountryTradeSection,
      props: { countryId, chainTitle: 'S5 出口' }
    }
  ])
}

/**
 * Mexico 5 段（v3 升级：从 trade-only → 完整 5 段，本国表数据填充 S2-S4）
 */
export const MEXICO_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.MEXICO
)

/**
 * Paraguay 5 段（v3 升级：从 trade-only → 完整 5 段）
 */
export const PARAGUAY_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.PARAGUAY
)

/**
 * India 5 段（v3 升级：从 trade-only → 完整 5 段）
 */
export const INDIA_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.INDIA
)

/**
 * Japan 5 段（v3 升级：从 trade-only → 完整 5 段）
 */
export const JAPAN_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.JAPAN
)

/**
 * Korea 5 段（v3 升级：从 trade-only → 完整 5 段）
 */
export const KOREA_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.KOREA
)

/**
 * South Africa 5 段（v3 升级：从 trade-only → 完整 5 段）
 */
export const SOUTH_AFRICA_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(
  TAB_KEYS.SOUTH_AFRICA
)

/**
 * UK 5 段（v3 新增：cattle_uk.db 3 张表）
 */
export const UK_CHAIN_SECTIONS: ChainSectionConfig[] = createGenericCountrySections(TAB_KEYS.UK)

/**
 * 气候 6 段（v2.0 重组：概览 → 热带信号 → 年代际背景 → 遥相关 → 高频监测 → 历史类比）
 * 移除 background/iod/regional/amplifier，新增 tropical/decadal/teleconnection
 */
export const CLIMATE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'overview',
    chain: 'overview',
    title: '信号速览 — 多尺度气候驱动',
    navLabel: '信号速览',
    defaultOpen: true,
    component: OverviewSection
  },
  {
    key: 'tropical',
    chain: 'tropical',
    title: '热带信号 — ENSO + IOD 联合诊断',
    navLabel: '热带信号',
    defaultOpen: true,
    component: TropicalSection
  },
  {
    key: 'decadal',
    chain: 'decadal',
    title: '年代际背景 — PDO / AMO',
    navLabel: '年代际背景',
    defaultOpen: true,
    component: DecadalSection
  },
  {
    key: 'teleconnection',
    chain: 'teleconnection',
    title: '遥相关 — 全球气候模式联动',
    navLabel: '遥相关',
    defaultOpen: true,
    component: TeleconnectionSection
  },
  {
    key: 'monitor',
    chain: 'monitor',
    title: '高频监测 — MJO + 极端事件',
    navLabel: '高频监测',
    defaultOpen: true,
    component: MonitorSection
  },
  {
    key: 'analog',
    chain: 'analog',
    title: '历史事件对比器 — 相似气候年',
    navLabel: '历史类比',
    defaultOpen: true,
    component: AnalogSection
  }
])

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Pasture Dashboard (牧区分析, 2026-07 从气候 Tab 独立)
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 牧区分析 4 段（链类型 drought，2列布局与巴西 Tab 一致）
 *
 *   - pdsi: 水分与干旱（含 GRACE 地下水 + 美国 PDSI 干旱指数）
 *   - weather: 温度与热应激
 *   - ndvi: 土壤与蒸散（含 GEE 卫星 NDVI 植被指数）
 *   - nass: 美国牧场状况 (NASS)
 */
export const PASTURE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'pdsi',
    chain: 'drought',
    title: '水分与干旱',
    defaultOpen: true,
    component: PdsiSection // fallback, overridden by PastureDashboard slot
  },
  {
    key: 'weather',
    chain: 'drought',
    title: '温度与热应激',
    defaultOpen: true,
    component: PdsiSection // fallback
  },
  {
    key: 'ndvi',
    chain: 'drought',
    title: '土壤与蒸散',
    defaultOpen: true,
    component: NdviSection // fallback, overridden by PastureDashboard slot
  },
  {
    key: 'nass',
    chain: 'drought',
    title: '美国牧场状况 (NASS)',
    defaultOpen: false,
    component: PdsiSection // fallback
  },
  {
    key: 'weather125',
    chain: 'drought',
    title: '125km 网格天气',
    defaultOpen: false,
    component: PdsiSection // fallback, overridden by PastureDashboard slot
  }
])

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Global Dashboard (全球供需平衡表, 2026-07-11 新增)
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 全球供需 dashboard 配置 (v3: 中国优先 + 10 国（非中国）平衡表, 移除矩阵总览)
 *
 *   - 中国: ChinaBeefSection (4 段公式表, 公式引擎驱动) — 排在首位
 *   - 10 国（非中国）: BalanceSheetSection × 10 (单国平衡表)
 *            US / BR / AR / UY / AU / NZ / EU / IN / MX / RU
 *            (CH 跳过 — 中国走独立 ChinaBeefSection)
 *
 * 排序依据: 中国优先 → 各国家平衡表 (按 TARGET_COUNTRIES_PSD 顺序)
 *
 * 数据契约:
 *   - 各 country section 通过 GlobalDashboard 的 #section-country-{code} 插槽注入
 *   - 中国 section 通过 #section-china 插槽注入
 *
 * 标题规范: "{国家} 供需平衡表" / "中国牛肉供需平衡表(公式引擎)"
 */
export const GLOBAL_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'china',
    chain: 'china',
    title: '中国牛肉供需平衡表(公式引擎,2021-2029)',
    navLabel: '中国',
    defaultOpen: true,
    component: ChinaBeefSection
  },
  ...Object.entries(TARGET_COUNTRIES_PSD)
    .filter(([code]) => code !== 'CH')
    .map(
      ([code, name]) =>
        ({
          key: `country-${code}`,
          chain: 'balance-sheet' as ChainType,
          title: `${name} 供需平衡表`,
          defaultOpen: false,
          component: BalanceSheetSection
        }) satisfies ChainSectionConfig
    ),
  // P0: WASDE 月度供需报告
  {
    key: 'wasde',
    chain: 'balance-sheet' as ChainType,
    title: 'USDA WASDE 月度供需报告',
    navLabel: 'WASDE',
    defaultOpen: false,
    component: WasdeSection
  },
  // 宏观经济（世界银行大宗商品 + IMF GDP + FAS 贸易流）
  {
    key: 'macro',
    chain: 'overview',
    title: '宏观经济',
    navLabel: '宏观经济',
    defaultOpen: false,
    component: MacroSection
  },
  // T05: 全球贸易流向
  {
    key: 'comtrade',
    chain: 'trade-flow',
    title: '牛肉贸易流向',
    navLabel: '贸易流向',
    defaultOpen: true,
    component: ComtradeSection
  },
  // T05: FAO 供需平衡
  {
    key: 'fao-supply',
    chain: 'fao-supply',
    title: 'FAO 供需平衡',
    navLabel: 'FAO供需',
    defaultOpen: false,
    component: FaoSection
  },
  // D4: 全球贸易（6 国）
  {
    key: 'global-trade',
    chain: 'trade-flow',
    title: '全球贸易数据',
    navLabel: '全球贸易',
    defaultOpen: true,
    component: GlobalTradeSection
  }
])

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Shipping Dashboard (海运运价, 2026-07-18 新增)
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 海运运价看板 V2 (4 个 Section: 全球干散货 / 中-欧 / 中-美 / 其他航线)
 */
export const SHIPPING_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'global-dry-bulk',
    chain: 'overview',
    title: 'S1 全球干散货 — 波罗的海指数+CDFI',
    defaultOpen: true,
    component: GlobalDryBulkSection
  },
  {
    key: 'china-europe',
    chain: 'trade-flow',
    title: 'S2 中-欧航线 — 进口+出口+期货',
    defaultOpen: true,
    component: ChinaEuropeSection
  },
  {
    key: 'china-us',
    chain: 'trade-flow',
    title: 'S3 中-美航线 — 进口+出口运价',
    defaultOpen: true,
    component: ChinaUSSection
  },
  {
    key: 'other-routes',
    chain: 'trade-flow',
    title: 'S4 其他航线 — 南美/澳新/日韩/东南亚/非洲',
    defaultOpen: true,
    component: OtherRoutesSection
  }
])
