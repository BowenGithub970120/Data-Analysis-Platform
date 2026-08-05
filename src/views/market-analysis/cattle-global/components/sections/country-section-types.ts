/**
 * Country Section 公共类型（Cattle Global 6 国 Tab 重构）
 *
 * 设计要点：
 *   - 5 个通用段组件（KeyMetric / Upstream / Midstream / Downstream / Trade）共用一套 props 契约
 *   - 数据源复用 CountryAggregatedData，不为 6 国新建独立类型（PRD AC-02 / 架构 §8.2）
 *   - loading 由 BaseDashboard 透传；warnings 已移除（与巴阿一致，无顶层告警）
 *   - open：BaseDashboard 通过 chain-sections 配置传递展开/折叠状态
 */

import type { CountryAggregatedData, CountryId, SubTabName } from '@/types/cattle-global'

/** 段组件通用 props */
export interface CountrySectionProps {
  countryId: CountryId
  data: CountryAggregatedData
  subTab?: SubTabName
  loading?: boolean
}
