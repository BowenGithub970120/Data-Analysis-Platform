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
import CountryKeyMetricTrend from '../sections/CountryKeyMetricTrend.vue'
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
import SpeiSection from '../../sections/global/SpeiSection.vue'
import NdviSection from '../../sections/global/NdviSection.vue'

// ── T05: 全球贸易流向 + FAO 供需 section 组件 ──
import ComtradeSection from '../../sections/global/ComtradeSection.vue'
import FaoSection from '../../sections/global/FaoSection.vue'

// ── Phase 1: USA 专属 section 组件 ──
import CftcCotSection from '../../sections/us/CftcCotSection.vue'
import NassPastureSection from '../../sections/us/NassPastureSection.vue'
import NassCropProgressSection from '../../sections/us/NassCropProgressSection.vue'

// ── Phase 2: USA MARS Boxed Beef + Feeder Cattle section 组件 ──
import BoxedBeefCutoutSection from '../../sections/us/BoxedBeefCutoutSection.vue'
import FeederCattleSection from '../../sections/us/FeederCattleSection.vue'

// ── T03 P1: USA Cold Storage + Market Depth section 组件 ──
import ColdStorageSection from '../../sections/us/ColdStorageSection.vue'
import UsaMarketDepthSection from '../../sections/us/UsaMarketDepthSection.vue'

// ── T05: USA 干旱监测 section 组件 ──
import DroughtMonitorChart from '../../sections/us/DroughtMonitorChart.vue'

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
/**
 * Brazil 5 段（v3 重构：活牛→饲草→中游→牛肉→出口）
 * upstream-live → forage → midstream → downstream-beef → trade
 */
export const BRAZIL_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'upstream-live',
    chain: 'upstream',
    title: '上游 — 活牛与原材料',
    defaultOpen: true,
    component: BrazilLiveCattleSection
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
    key: 'downstream-beef',
    chain: 'downstream',
    title: '下游 — 牛肉价格与消费',
    defaultOpen: false,
    component: BrazilBeefPriceSection
  },
  {
    key: 'trade',
    chain: 'trade',
    title: '出口快照',
    defaultOpen: true,
    component: BrazilTradeSection
  }
])

/**
 * Argentina 5 段（v3 重构：活牛→饲草→中游→牛肉→出口）
 * upstream-live → forage → midstream → downstream-beef → trade
 */
export const ARGENTINA_CHAIN_SECTIONS: ChainSectionConfig[] = markRaw([
  {
    key: 'upstream-live',
    chain: 'upstream',
    title: '上游 — 活牛与国际对比',
    defaultOpen: true,
    component: ArgentinaLiveCattleSection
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
    component: ArgentinaMidstream
  },
  {
    key: 'downstream-beef',
    chain: 'downstream',
    title: '下游 — 牛肉价格与消费',
    defaultOpen: false,
    component: ArgentinaBeefPriceSection
  },
  {
    key: 'trade',
    chain: 'trade',
    title: '出口快照',
    defaultOpen: true,
    component: ArgentinaTradeSection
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
    title: '上游 · 活牛价格与饲草',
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
  // USA 专属：育肥牛拍卖 + CFTC 持仓（上游活牛相关）
  {
    key: 'feeder-cattle',
    chain: 'feeder-cattle',
    title: '上游 · 育肥牛拍卖价格（按重量段）',
    defaultOpen: true,
    component: FeederCattleSection
  },
  {
    key: 'cftc-cot',
    chain: 'cftc',
    title: '上游 · CFTC COT 持仓报告',
    defaultOpen: true,
    component: CftcCotSection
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
    title: '下游 · 牛肉价格与库存',
    defaultOpen: true,
    component: CountryDownstreamSection
  },
  // USA 专属：Boxed Beef + Cold Storage（下游成品价格/库存）
  {
    key: 'boxed-beef',
    chain: 'boxed-beef',
    title: '下游 · Boxed Beef 分割肉价格',
    defaultOpen: true,
    component: BoxedBeefCutoutSection
  },
  {
    key: 'cold-storage',
    chain: 'cold-storage',
    title: '下游 · 冷库库存',
    defaultOpen: true,
    component: ColdStorageSection
  },
  // USA 专属：市场深度（干草/屠宰/利润/育肥成本）
  {
    key: 'market-depth',
    chain: 'market-depth',
    title: '美国市场深度',
    defaultOpen: true,
    component: UsaMarketDepthSection
  },
  {
    key: 'trade',
    chain: 'downstream',
    title: '出口快照',
    defaultOpen: true,
    component: CountryTradeSection
  },
  // USA 专属：干旱与牧场
  {
    key: 'drought',
    chain: 'drought',
    title: '干旱与牧场 · 美国干旱监测',
    defaultOpen: true,
    component: DroughtMonitorChart
  },
  {
    key: 'nass-pasture',
    chain: 'nass',
    title: '干旱与牧场 · NASS 牧场状况',
    defaultOpen: true,
    component: NassPastureSection
  },
  {
    key: 'nass-crop-progress',
    chain: 'nass',
    title: '干旱与牧场 · NASS 作物进度',
    defaultOpen: true,
    component: NassCropProgressSection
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
    defaultOpen: true,
    component: OverviewSection
  },
  {
    key: 'tropical',
    chain: 'tropical',
    title: '热带信号 — ENSO + IOD 联合诊断',
    defaultOpen: true,
    component: TropicalSection
  },
  {
    key: 'decadal',
    chain: 'decadal',
    title: '年代际背景 — PDO / AMO',
    defaultOpen: true,
    component: DecadalSection
  },
  {
    key: 'teleconnection',
    chain: 'teleconnection',
    title: '遥相关 — 全球气候模式联动',
    defaultOpen: true,
    component: TeleconnectionSection
  },
  {
    key: 'monitor',
    chain: 'monitor',
    title: '高频监测 — MJO + 极端事件',
    defaultOpen: false,
    component: MonitorSection
  },
  {
    key: 'analog',
    chain: 'analog',
    title: '历史事件对比器 — 相似气候年',
    defaultOpen: false,
    component: AnalogSection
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
  // Phase 1: 全球气候指数 Section
  {
    key: 'pdsi',
    chain: 'climate-index',
    title: 'PDSI 干旱指数（美国18州）',
    defaultOpen: true,
    component: PdsiSection
  },
  {
    key: 'spei',
    chain: 'climate-index',
    title: 'SPEI 标准化降水蒸散指数（8牧区）',
    defaultOpen: true,
    component: SpeiSection
  },
  {
    key: 'ndvi',
    chain: 'climate-index',
    title: '牧区植被指数（8牧区土壤湿度/蒸散/温度）',
    defaultOpen: true,
    component: NdviSection
  },
  // T05: 全球贸易流向 + FAO 供需
  {
    key: 'comtrade',
    chain: 'trade-flow',
    title: '牛肉贸易流向',
    defaultOpen: true,
    component: ComtradeSection
  },
  {
    key: 'fao-supply',
    chain: 'fao-supply',
    title: 'FAO 供需平衡',
    defaultOpen: true,
    component: FaoSection
  }
])
