<!--
  BaseDashboard — 4 状态通用壳（loading / error / empty / data）+ 链段配置驱动渲染

  4 个 dashboard（Brazil/Argentina/Country/Climate）统一通过 BaseDashboard 渲染：
  - loading: 骨架屏
  - error:   EmptyState + 重试
  - empty:   EmptyState
  - data:    按 chain-sections 配置遍历渲染 sections

  Props:
    data:        聚合数据（可空）
    loading:     是否加载中
    error:       错误信息（null/'' 表示无错）
    sections:    ChainSectionConfig[] — 该 dashboard 的链段配置
    countryId:   可选 — 传递给 section 组件（Country sections 用来过滤某些国家）
    skeletonRows: 骨架屏行数（默认 6）
    emptyTitle/emptyDescription: 空态文案
    errorTitle/errorDescription:  错误态文案

  Slots:
    impact:      可选 — Climate 速查卡专用插槽（仅在 data 态渲染）
    retry:       可选 — 错误态自定义内容
    section-{key}: 可选 — 覆盖指定 section 的默认渲染（用于 Brazil B3 等特殊场景）

  Events:
    retry:       用户点击"重试"时触发
-->
<template>
  <div class="cgv2-base-dashboard">
    <!-- 加载中 -->
    <div v-if="loading" class="cgv2-base-dashboard__skeleton">
      <el-skeleton :rows="skeletonRows" animated />
    </div>

    <!-- 加载出错 -->
    <div v-else-if="error" class="cgv2-base-dashboard__error">
      <slot name="retry">
        <EmptyState
          type="error"
          :title="errorTitle || error"
          :description="errorDescription || '数据加载失败，请稍后重试'"
          action-text="重试"
          @action="emit('retry')"
        />
      </slot>
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!data" class="cgv2-base-dashboard__empty">
      <EmptyState
        type="empty"
        :title="emptyTitle || '暂无数据'"
        :description="emptyDescription || ''"
      />
    </div>

    <!-- 数据内容：impact 插槽 + 各 section -->
    <template v-else>
      <slot name="impact" :data="data" />
      <template v-for="section in sections" :key="section.key">
        <div :id="`chain-section-${section.key}`">
          <slot
            :name="`section-${section.key}`"
            :data="data"
            :open="openState[section.key] ?? section.defaultOpen"
            :update-open="(v: boolean) => (openState[section.key] = v)"
          >
            <component
              :is="section.component"
              :data="sectionData(section)"
              :country-id="countryId"
              :loading="loading"
              :error="error"
              :open="openState[section.key] ?? section.defaultOpen"
              v-bind="section.props"
              @update:open="openState[section.key] = $event"
            />
          </slot>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * BaseDashboard — 4 状态通用壳 + 链段配置驱动渲染
   *
   * 重构后 4 个 dashboard（Brazil/Argentina/Country/Climate）统一通过本组件渲染。
   * 数据加载/缓存由调用方通过 Pinia store 调度，本组件只关心 4 状态 + 链段渲染。
   *
   * 链段管理：
   *   - `sections` prop 提供 ChainSectionConfig[] 数组
   *   - 每个 section 的 defaultOpen 决定初始 openState[section.key]
   *   - 特殊场景可通过 `#section-{key}` 插槽覆盖默认组件渲染
   */
  import { reactive, watch } from 'vue'
  import EmptyState from '@/views/market-analysis/_shared/EmptyState.vue'
  import type { ChainSectionConfig } from './chain-sections'
  import type {
    CountryAggregatedData,
    BrazilAggregatedData,
    ClimateData,
    GlobalAggregatedData
  } from '@/types/cattle-global'
  import type { ShippingDashboardData, ShippingDashboardDataV2 } from '@/types/shipping'

  type BaseDashboardData =
    | CountryAggregatedData
    | BrazilAggregatedData
    | ClimateData
    | GlobalAggregatedData
    | ShippingDashboardData
    | ShippingDashboardDataV2
    | null

  defineOptions({ name: 'BaseDashboard' })

  const props = withDefaults(
    defineProps<{
      /** 聚合数据；null/'' 视为无数据 */
      data?: BaseDashboardData
      /** 是否加载中 */
      loading?: boolean
      /** 错误信息（null/'' 表示无错） */
      error?: string | null
      /** 该 dashboard 的链段配置 */
      sections?: ChainSectionConfig[]
      /** 可选 — 传递给 section 组件（Country sections 用来过滤某些国家） */
      countryId?: string | null
      /** 骨架屏行数 */
      skeletonRows?: number
      /** 空态标题 */
      emptyTitle?: string
      /** 空态描述 */
      emptyDescription?: string
      /** 错误态标题（默认用 error 字符串） */
      errorTitle?: string
      /** 错误态描述 */
      errorDescription?: string
    }>(),
    {
      data: undefined,
      loading: false,
      error: null,
      sections: () => [],
      countryId: null,
      skeletonRows: 6,
      emptyTitle: '',
      emptyDescription: '',
      errorTitle: '',
      errorDescription: ''
    }
  )

  const emit = defineEmits<{
    (e: 'retry'): void
  }>()

  // ── 链段展开状态 ──
  const openState = reactive<Record<string, boolean>>({})

  /**
   * 计算 section 的 data prop
   *
   * 如果 section.props.dataKey 指定了数据子路径（如 'mlaData'），
   * 则传递 data[dataKey] 而非完整 data。用于 Australia 合并场景：
   *   - 通用 section 收到 countryData 顶层
   *   - MLA section 收到 countryData.mlaData
   */
  function sectionData(section: ChainSectionConfig): unknown {
    const dataKey = section.props?.dataKey as string | undefined
    if (dataKey && props.data && typeof props.data === 'object') {
      return (props.data as unknown as Record<string, unknown>)[dataKey] ?? null
    }
    return props.data
  }

  // sections 变化时重置 openState（用 defaultOpen 初始化）
  watch(
    () => props.sections,
    (secs) => {
      for (const s of secs) {
        if (!(s.key in openState)) {
          openState[s.key] = s.defaultOpen
        }
      }
    },
    { immediate: true, deep: true }
  )
</script>

<style lang="scss" scoped>
  .cgv2-base-dashboard {
    display: flex;
    flex-direction: column;
    gap: 20px;

    @media (width <= 767.98px) {
      gap: 14px;
    }
  }

  .cgv2-base-dashboard__skeleton,
  .cgv2-base-dashboard__error,
  .cgv2-base-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;
    padding: 24px;
  }
</style>
