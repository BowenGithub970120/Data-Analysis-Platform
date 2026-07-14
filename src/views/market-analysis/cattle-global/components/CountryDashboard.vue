<!--
  CountryDashboard — 6 国（URU/USA/CAN/AUS/NZL/EUR）通用产业仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + COUNTRY_CHAIN_SECTIONS 配置。
  USA 专属：通过 #section-forage 插槽替换为 USAForageSection（7张图含USDA饲料成本）。
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="COUNTRY_CHAIN_SECTIONS"
    :country-id="countryId"
    :skeleton-rows="6"
    :empty-title="emptyTitle"
    :empty-description="emptyDescription"
    @retry="$emit('retry')"
  >
    <!-- USA 专属 forage 段（7张图含USDA饲料成本） -->
    <template v-if="countryId === 'usa'" #section-forage="{ data, open, updateOpen }">
      <USAForageSection
        :data="data"
        :country-id="countryId"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- Phase 1: USA 专属 CFTC COT 持仓报告 -->
    <template v-if="countryId === 'usa'" #section-cftc-cot="{ open, updateOpen }">
      <CftcCotSection
        :data="data?.usaExtended?.cftcCot"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- Phase 1: USA 专属 NASS 牧场状况 -->
    <template v-if="countryId === 'usa'" #section-nass-pasture="{ open, updateOpen }">
      <NassPastureSection
        :data="data?.usaExtended?.nassPasture"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- Phase 1: USA 专属 NASS 作物进度 -->
    <template v-if="countryId === 'usa'" #section-nass-crop-progress="{ open, updateOpen }">
      <NassCropProgressSection
        :data="data?.usaExtended?.nassCropProgress"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- Phase 2: USA 专属 MARS Boxed Beef Cutout -->
    <template v-if="countryId === 'usa'" #section-boxed-beef="{ open, updateOpen }">
      <BoxedBeefCutoutSection
        :data="data?.usaExtended?.boxedBeefCutout"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- Phase 2: USA 专属 MARS Feeder Cattle -->
    <template v-if="countryId === 'usa'" #section-feeder-cattle="{ open, updateOpen }">
      <FeederCattleSection
        :data="data?.usaExtended?.feederCattleMkt"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- T03 P1: USA 专属 Cold Storage 冷库库存 -->
    <template v-if="countryId === 'usa'" #section-cold-storage="{ open, updateOpen }">
      <ColdStorageSection
        :data="data?.usaExtended?.coldStorage"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>

    <!-- T03 P1: USA 专属 Market Depth 市场深度 -->
    <template v-if="countryId === 'usa'" #section-market-depth="{ open, updateOpen }">
      <UsaMarketDepthSection
        :data="data?.usaExtended?.marketDepth"
        :loading="loading"
        :open="open"
        @update:open="updateOpen"
      />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard — 6 国通用产业仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + COUNTRY_CHAIN_SECTIONS 接管。
   * 6 段（keyMetric/upstream/forage/midstream/downstream/trade）由配置数组声明。
   * USA 的 forage 段通过插槽覆盖为 USAForageSection（含USDA饲料成本7张图）。
   * USA 新增 CFTC/NASS 段通过插槽注入（Phase 1）。
   * USA 新增 MARS Boxed Beef/Feeder Cattle 段通过插槽注入（Phase 2）。
   */
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import { COUNTRY_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import USAForageSection from './forage/USAForageSection.vue'
  // Phase 1: USA 专属 Section 组件
  import CftcCotSection from '../sections/us/CftcCotSection.vue'
  import NassPastureSection from '../sections/us/NassPastureSection.vue'
  import NassCropProgressSection from '../sections/us/NassCropProgressSection.vue'
  // Phase 2: USA 专属 MARS Section 组件
  import BoxedBeefCutoutSection from '../sections/us/BoxedBeefCutoutSection.vue'
  import FeederCattleSection from '../sections/us/FeederCattleSection.vue'
  // T03 P1: USA 专属 Cold Storage + Market Depth Section 组件
  import ColdStorageSection from '../sections/us/ColdStorageSection.vue'
  import UsaMarketDepthSection from '../sections/us/UsaMarketDepthSection.vue'

  defineOptions({ name: 'CountryDashboard' })

  const props = defineProps<{
    data: any
    countryId: string
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // 各国空态文案
  const emptyTitle = computed(() => {
    const map: Record<string, string> = {
      uruguay: '乌拉圭暂无数据',
      usa: '美国暂无数据',
      canada: '加拿大暂无数据',
      australia: '澳大利亚暂无数据',
      new_zealand: '新西兰暂无数据',
      europe: '欧盟暂无数据',
      uk: '英国暂无数据'
    }
    return map[props.countryId] || '暂无数据'
  })
  const emptyDescription = computed(() => '该国产业数据暂不可用')
</script>
