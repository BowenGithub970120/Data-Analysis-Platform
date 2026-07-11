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
import BrazilUpstream from '../brazil/BrazilUpstream.vue'
import BrazilMidstream from '../brazil/BrazilMidstream.vue'
import BrazilDownstream from '../brazil/BrazilDownstream.vue'
import ForageSection from '../forage/ForageSection.vue'

// ── Argentina 专属 section 组件 ──
import ArgentinaUpstream from '../argentina/ArgentinaUpstream.vue'
import ArgentinaMidstream from '../argentina/ArgentinaMidstream.vue'
import ArgentinaDownstream from '../argentina/ArgentinaDownstream.vue'

// ── 6 国通用 section 组件 (CountryDashboard 使用) ──
import CountryKeyMetricTrend from '../sections/CountryKeyMetricTrend.vue'
import CountryUpstreamSection from '../sections/CountryUpstreamSection.vue'
import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
import CountryTradeSection from '../sections/CountryTradeSection.vue'

// ── 气候 5+2 段 section 组件 ──
import EnsoSection from '../climate/EnsoSection.vue'
import AmplifierSection from '../climate/AmplifierSection.vue'
import RegionalSection from '../climate/RegionalSection.vue'
import BackgroundSection from '../climate/BackgroundSection.vue'
import MonitorSection from '../climate/MonitorSection.vue'
import PastureSection from '../climate/PastureSection.vue'
import GrainFuturesSection from '../climate/GrainFuturesSection.vue'

// ── 全球供需 dashboard section 组件 (2026-07-11 新增) ──
import GlobalSupplyDemandSection from '../global/GlobalSupplyDemandSection.vue'
import CountryBalanceSection from '../global/CountryBalanceSection.vue'
import ChinaBeefSection from '../global/ChinaBeefSection.vue'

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
  | 'pasture'
  | 'grain'
  | 'balance'
  | 'china'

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
  defaultOpen: boolean
  component: Component
}

/**
 * Brazil 4 段（新增饲草段）
 * upstream → forage → midstream → downstream
 */
export const BRAZIL_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'upstream',
    chain: 'upstream',
    title: '上游 — 国际基准与贸易',
    defaultOpen: true,
    component: BrazilUpstream
  },
  {
    key: 'forage',
    chain: 'upstream',
    title: '上游 — 饲草与饲料',
    defaultOpen: true,
    component: ForageSection
  },
  {
    key: 'midstream',
    chain: 'midstream',
    title: '中游 — 屠宰与生产',
    defaultOpen: true,
    component: BrazilMidstream
  },
  {
    key: 'downstream',
    chain: 'downstream',
    title: '下游 — 价格与期货',
    defaultOpen: false,
    component: BrazilDownstream
  }
])

/**
 * Argentina 4 段（新增饲草段）
 * upstream → forage → midstream → downstream
 */
export const ARGENTINA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'upstream',
    chain: 'upstream',
    title: '上游 — 国际基准与贸易',
    defaultOpen: true,
    component: ArgentinaUpstream
  },
  {
    key: 'forage',
    chain: 'upstream',
    title: '上游 — 饲草与饲料',
    defaultOpen: true,
    component: ForageSection
  },
  {
    key: 'midstream',
    chain: 'midstream',
    title: '中游 — 屠宰、生产与行业综合',
    defaultOpen: true,
    component: ArgentinaMidstream
  },
  {
    key: 'downstream',
    chain: 'downstream',
    title: '下游 — 国内价格',
    defaultOpen: false,
    component: ArgentinaDownstream
  }
])

/**
 * 6 国通用（URU/USA/CAN/AUS/NZL/EUR）6 段（新增饲草段）
 * keyMetric → upstream → forage → midstream → downstream → trade
 */
export const COUNTRY_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'keyMetric',
    chain: 'midstream',
    title: '关键指标趋势',
    defaultOpen: true,
    component: CountryKeyMetricTrend
  },
  {
    key: 'upstream',
    chain: 'upstream',
    title: '上游 · 国际基准与贸易',
    defaultOpen: true,
    component: CountryUpstreamSection
  },
  {
    key: 'forage',
    chain: 'upstream',
    title: '上游 · 饲草与饲料',
    defaultOpen: true,
    component: ForageSection
  },
  {
    key: 'midstream',
    chain: 'midstream',
    title: '中游 · 屠宰 / 产量 / 存栏',
    defaultOpen: true,
    component: CountryMidstreamSection
  },
  {
    key: 'downstream',
    chain: 'downstream',
    title: '下游 · 价格与期货',
    defaultOpen: true,
    component: CountryDownstreamSection
  },
  {
    key: 'trade',
    chain: 'downstream',
    title: '出口快照',
    defaultOpen: true,
    component: CountryTradeSection
  }
])

/**
 * 气候 7 段（v3 新增牧区+谷物期货段）
 * 背景 → 主信号 → 放大器 → 区域 → 牧区饲草 → 监测 → 谷物期货
 */
export const CLIMATE_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'background',
    chain: 'background',
    title: '背景 — 长期温度趋势',
    defaultOpen: true,
    component: BackgroundSection
  },
  {
    key: 'enso',
    chain: 'enso',
    title: '主信号 — ENSO 状态判断',
    defaultOpen: true,
    component: EnsoSection
  },
  {
    key: 'amplifier',
    chain: 'amplifier',
    title: '放大器 — IOD / PDO / NAO / AO / AAO',
    defaultOpen: true,
    component: AmplifierSection
  },
  {
    key: 'regional',
    chain: 'regional',
    title: '区域 — 牧区气候信号',
    defaultOpen: true,
    component: RegionalSection
  },
  {
    key: 'pasture',
    chain: 'pasture',
    title: '牧区饲草生长条件',
    defaultOpen: true,
    component: PastureSection
  },
  {
    key: 'monitor',
    chain: 'monitor',
    title: '监测 — 极端事件与异常指标',
    defaultOpen: false,
    component: MonitorSection
  },
  {
    key: 'grain',
    chain: 'grain',
    title: '谷物期货（饲料原料前瞻）',
    defaultOpen: false,
    component: GrainFuturesSection
  }
])

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Global Dashboard (全球供需平衡表, 2026-07-11 新增)
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * 全球供需 dashboard 配置 (方案 A: 7 国 deep dive + 中国 4 段公式表)
 *
 *   - 顶部: GlobalSupplyDemandSection  (7 国×5 指标矩阵总览, USDA PS&D)
 *   - 7 国: CountryBalanceSection × 7   (单国 4 段 deep dive)
 *             US / BR / AR / UY / AU / NZ / CN
 *             其中 CN 复用 ChinaBeefSection (公式引擎驱动,与 PS&D 口径不同)
 *   - 中国: ChinaBeefSection            (4 段公式表,实际数据)
 *
 * 排序依据: 矩阵总览 → 各国家 deep dive (按出口量大致排序) → 中国专属
 *
 * 注意:
 *   - 各 country section 通过 GlobalDashboard 的 #section-country-{code} 插槽注入
 *     (每个 section 共享同一 CountryBalanceSection 组件,但 prop.data 不同)
 *   - 中国 section 单独用 #section-china 插槽
 *   - GlobalSupplyDemandSection 矩阵通过 #section-balance 插槽
 */
export const GLOBAL_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'balance',
    chain: 'balance',
    title: '全球 7 国供需平衡表(USDA FAS PS&D)',
    defaultOpen: true,
    component: GlobalSupplyDemandSection
  },
  ...Object.entries(TARGET_COUNTRIES_PSD).map(
    ([code, name]) =>
      ({
        key: `country-${code}`,
        chain: 'balance' as ChainType,
        title: `${name} — USDA PS&D 5 指标 deep dive`,
        defaultOpen: false,
        component: CountryBalanceSection
      }) satisfies ChainSectionConfig
  ),
  {
    key: 'china',
    chain: 'china',
    title: '中国牛肉供需平衡表(公式引擎,2021-2029E)',
    defaultOpen: true,
    component: ChinaBeefSection
  }
])
