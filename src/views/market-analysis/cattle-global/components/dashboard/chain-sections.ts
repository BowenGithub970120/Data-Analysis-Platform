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

// ── 气候 5 段 section 组件 ──
import EnsoSection from '../climate/EnsoSection.vue'
import AmplifierSection from '../climate/AmplifierSection.vue'
import RegionalSection from '../climate/RegionalSection.vue'
import BackgroundSection from '../climate/BackgroundSection.vue'
import MonitorSection from '../climate/MonitorSection.vue'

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
 * Brazil 3 段
 * downstream 段 defaultOpen=false（与既有行为一致；下游含 6 张图，默认折叠避免一次性渲染过重）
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
 * Argentina 3 段
 * downstream 段 defaultOpen=false（与既有行为一致）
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
 * 6 国通用（URU/USA/CAN/AUS/NZL/EUR）5 段
 * 5 段默认全部展开（与原 SubTabContent 行为一致）
 * keyMetric 在最前（关键指标趋势 → 用户进 tab 第一眼看到核心 KPI）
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
 * 气候 5 段（v2 调整：Background 提前到第 1）
 * 背景(长期温度趋势) → 主信号(ENSO) → 放大器 → 区域 → 监测(高频极端)
 * 从"长期气候背景"开始, 再看当前 ENSO 主信号, 然后是放大/区域, 最后高频监测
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
    key: 'monitor',
    chain: 'monitor',
    title: '监测 — 极端事件与异常指标',
    defaultOpen: false,
    component: MonitorSection
  }
])
