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
import { markRaw } from 'vue'

// ── Brazil 专属 section 组件 ──
import BrazilLiveCattleSection from '../brazil/BrazilLiveCattleSection.vue'
import BrazilMidstream from '../brazil/BrazilMidstream.vue'
import BrazilBeefPriceSection from '../brazil/BrazilBeefPriceSection.vue'
import BrazilTradeSection from '../brazil/BrazilTradeSection.vue'
import ForageSection from '../forage/ForageSection.vue'

// ── Argentina 专属 section 组件 ──
import ArgentinaLiveCattleSection from '../argentina/ArgentinaLiveCattleSection.vue'
import ArgentinaMidstream from '../argentina/ArgentinaMidstream.vue'
import ArgentinaBeefPriceSection from '../argentina/ArgentinaBeefPriceSection.vue'
import ArgentinaTradeSection from '../argentina/ArgentinaTradeSection.vue'

// ── 6 国通用 section 组件 (CountryDashboard 使用) ──
import CountryUpstreamSection from '../sections/CountryUpstreamSection.vue'
import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
import CountryTradeSection from '../sections/CountryTradeSection.vue'

// ── 气候 6 段 section 组件（v2.0 重组：概览/热带/年代际/遥相关/监测/类比）──
import OverviewSection from '../climate/OverviewSection.vue'
import TropicalSection from '../climate/TropicalSection.vue'
import DecadalSection from '../climate/DecadalSection.vue'
import TeleconnectionSection from '../climate/TeleconnectionSection.vue'
import MonitorSection from '../climate/MonitorSection.vue'
import AnalogSection from '../climate/AnalogSection.vue'

// ── 全球供需 dashboard section 组件 (2026-07-11 新增) ──
import BalanceSheetSection from '../global/BalanceSheetSection.vue'
import ChinaBeefSection from '../global/ChinaBeefSection.vue'

// ── Phase 1: 全球气候指数 section 组件 ──
import PdsiSection from '../../sections/global/PdsiSection.vue'
import NdviSection from '../../sections/global/NdviSection.vue'

// ── T05: 全球贸易流向 section 组件 ──
import ComtradeSection from '../../sections/global/ComtradeSection.vue'

// ── USA 5段 Composite 组件 ──
import USAFeedComposite from '../us/USAFeedComposite.vue'
import USALiveCattleComposite from '../us/USALiveCattleComposite.vue'
import USASlaughterComposite from '../us/USASlaughterComposite.vue'
import USABeefPriceComposite from '../us/USABeefPriceComposite.vue'
import USAExportComposite from '../us/USAExportComposite.vue'

// ── Australia Composite 组件（合并通用 + MLA 数据源）──
import AustraliaLiveCattleComposite from '../australia/AustraliaLiveCattleComposite.vue'
import AustraliaSlaughterComposite from '../australia/AustraliaSlaughterComposite.vue'
import AustraliaBeefPriceComposite from '../australia/AustraliaBeefPriceComposite.vue'
import AustraliaExportComposite from '../australia/AustraliaExportComposite.vue'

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
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'brazil' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: BrazilLiveCattleSection
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: BrazilMidstream
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: false,
    component: BrazilBeefPriceSection
  },
  {
    key: 'export',
    chain: 'export',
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
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'argentina' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: ArgentinaLiveCattleSection
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: ArgentinaMidstream
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: false,
    component: ArgentinaBeefPriceSection
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: ArgentinaTradeSection
  }
])

/**
 * Uruguay 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const URUGUAY_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'uruguay' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: CountryUpstreamSection,
    props: { mode: 'live-cattle', countryId: 'uruguay' }
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: CountryMidstreamSection,
    props: { countryId: 'uruguay' }
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: true,
    component: CountryDownstreamSection,
    props: { countryId: 'uruguay' }
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: CountryTradeSection,
    props: { countryId: 'uruguay' }
  }
])

/**
 * USA 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 * 使用 Composite 组件（T02 创建）
 */
export const USA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: USAFeedComposite
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: USALiveCattleComposite
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: USASlaughterComposite
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: true,
    component: USABeefPriceComposite
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: USAExportComposite
  }
])

/**
 * Canada 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const CANADA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'canada' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: CountryUpstreamSection,
    props: { mode: 'live-cattle', countryId: 'canada' }
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: CountryMidstreamSection,
    props: { countryId: 'canada' }
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: true,
    component: CountryDownstreamSection,
    props: { countryId: 'canada' }
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: CountryTradeSection,
    props: { countryId: 'canada' }
  }
])

/**
 * Australia 5 段（v3 重组：使用 Composite 组件合并通用 + MLA 数据源）
 *
 * 每个 Composite 组件内部用一个 ChainSection 包裹，同时渲染通用 section 的子图 + MLA section 的子图。
 * 数据通过 countryData 顶层传入（含 mlaData 字段），Composite 组件内部自行提取 data.mlaData。
 * 段序：S1饲料 → S2养殖(+MLA活牛价格) → S3屠宰(+MLA屠宰产量+NLRS) → S4消费(+MLA全球牛价) → S5出口(+MLA出口流向+拍卖场)
 */
export const AUSTRALIA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    navLabel: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'australia' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    navLabel: 'S2 养殖',
    defaultOpen: true,
    component: AustraliaLiveCattleComposite,
    props: { countryId: 'australia' }
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    navLabel: 'S3 屠宰',
    defaultOpen: true,
    component: AustraliaSlaughterComposite,
    props: { countryId: 'australia' }
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    navLabel: 'S4 消费',
    defaultOpen: true,
    component: AustraliaBeefPriceComposite,
    props: { countryId: 'australia' }
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    navLabel: 'S5 出口',
    defaultOpen: true,
    component: AustraliaExportComposite,
    props: { countryId: 'australia' }
  }
])

/**
 * Australia MLA 独立 Dashboard（已废弃 — 2026-01 合并到 AUSTRALIA_CHAIN_SECTIONS）
/**
 * New Zealand 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const NEW_ZEALAND_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'new_zealand' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: CountryUpstreamSection,
    props: { mode: 'live-cattle', countryId: 'new_zealand' }
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: CountryMidstreamSection,
    props: { countryId: 'new_zealand' }
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: true,
    component: CountryDownstreamSection,
    props: { countryId: 'new_zealand' }
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: CountryTradeSection,
    props: { countryId: 'new_zealand' }
  }
])

/**
 * Europe 5 段（v3 重组：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口）
 */
export const EUROPE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'feed',
    chain: 'feed',
    title: 'S1 饲料',
    defaultOpen: true,
    component: ForageSection,
    props: { countryId: 'europe' }
  },
  {
    key: 'live-cattle',
    chain: 'live-cattle',
    title: 'S2 养殖',
    defaultOpen: true,
    component: CountryUpstreamSection,
    props: { mode: 'live-cattle', countryId: 'europe' }
  },
  {
    key: 'slaughter',
    chain: 'slaughter',
    title: 'S3 屠宰',
    defaultOpen: true,
    component: CountryMidstreamSection,
    props: { countryId: 'europe' }
  },
  {
    key: 'beef-price',
    chain: 'beef-price',
    title: 'S4 消费',
    defaultOpen: true,
    component: CountryDownstreamSection,
    props: { countryId: 'europe' }
  },
  {
    key: 'export',
    chain: 'export',
    title: 'S5 出口',
    defaultOpen: true,
    component: CountryTradeSection,
    props: { countryId: 'europe' }
  }
])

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
 * 牧区分析 3 段（链类型 drought，2列布局与巴西 Tab 一致）
 */
export const PASTURE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'pdsi',
    chain: 'drought',
    title: '水分与干旱',
    navLabel: '干旱',
    defaultOpen: true,
    component: PdsiSection // fallback, overridden by PastureDashboard slot
  },
  {
    key: 'weather',
    chain: 'drought',
    title: '温度与热应激',
    navLabel: '热应激',
    defaultOpen: true,
    component: PdsiSection // fallback
  },
  {
    key: 'ndvi',
    chain: 'drought',
    title: '牧草生长',
    navLabel: '牧草',
    defaultOpen: true,
    component: NdviSection // fallback
  },
  {
    key: 'nass',
    chain: 'drought',
    title: '美国牧场状况 (NASS)',
    navLabel: 'NASS',
    defaultOpen: false,
    component: PdsiSection // fallback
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
  // T05: 全球贸易流向
  {
    key: 'comtrade',
    chain: 'trade-flow',
    title: '牛肉贸易流向',
    navLabel: '贸易流向',
    defaultOpen: true,
    component: ComtradeSection
  }
])
