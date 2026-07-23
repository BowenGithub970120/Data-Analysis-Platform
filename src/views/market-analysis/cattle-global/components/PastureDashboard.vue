<!--
  PastureDashboard — 牧区分析仪表盘（从气候 Tab 独立）

  使用 BaseDashboard + PASTURE_CHAIN_SECTIONS 配置。
  包含：水分与干旱 + 温度与热应激 + 土壤与蒸散 + 美国牧场状况(NASS)（4段）
-->
<template>
  <div class="pasture-dashboard">
    <ChainNavBar :sections="PASTURE_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="PASTURE_CHAIN_SECTIONS"
      :skeleton-rows="4"
      empty-title="暂无牧区数据"
      empty-description="牧区干旱和天气数据暂不可用"
      @retry="$emit('retry')"
    >
      <!-- 水分与干旱（8牧区 droughtScore / precipAnomaly / tempAnomaly + SPEI + GRACE 地下水 + 美国 PDSI 干旱指数） -->
      <template #section-pdsi="{ open, updateOpen }">
        <PastureDroughtSection
          :data="data?.pastureDrought ?? null"
          :spei-data="data?.pastureSpei ?? null"
          :open="open"
          @update:open="updateOpen"
        >
          <template #grace>
            <PastureGraceSection />
          </template>
          <template #pdsi>
            <PasturePdsiSection
              :data="data?.pdsiState ?? null"
            />
          </template>
        </PastureDroughtSection>
      </template>

      <!-- 温度与热应激（8牧区 tempMean / thiDaysGt72 / humidityMean / precipSum）+ 日度天气 -->
      <template #section-weather="{ open, updateOpen }">
        <PastureWeatherSection
          :data="data?.pastureWeatherMonthly ?? null"
          :daily-data="data?.pastureWeatherDaily ?? null"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- 土壤与蒸散（8牧区 NDVI + GEE 卫星 NDVI 植被指数） -->
      <template #section-ndvi="{ open, updateOpen }">
        <PastureNdviSection
          :data="data?.pastureNdvi ?? null"
          :open="open"
          @update:open="updateOpen"
        >
          <template #ndvi-gee>
            <PastureNdviGeeSection />
          </template>
        </PastureNdviSection>
      </template>

      <!-- NASS 美国牧场状况评级 -->
      <template #section-nass="{ open, updateOpen }">
        <PastureNassSection
          :data="data?.nassPastureCondition ?? null"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- 125km 网格天气 -->
      <template #section-weather125="{ open, updateOpen }">
        <PastureWeather125Section
          :data="data?.pastureWeather125 ?? null"
          :open="open"
          @update:open="updateOpen"
        />
      </template>
    </BaseDashboard>
  </div>
</template>

<script setup lang="ts">
  /**
   * PastureDashboard — 牧区分析仪表盘
   *
   * 数据源：复用 aggregateClimateData（包含 pasture_drought_index、
   * pasture_ndvi、pasture_spei、pasture_weather_monthly、nass_pasture_condition）
   */
  import type { ClimateData } from '@/types/cattle-global'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { PASTURE_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import PastureDroughtSection from '../sections/pasture/PastureDroughtSection.vue'
  import PastureNdviSection from '../sections/pasture/PastureNdviSection.vue'
  import PastureNdviGeeSection from '../sections/pasture/PastureNdviGeeSection.vue'
  import PastureGraceSection from '../sections/pasture/PastureGraceSection.vue'
  import PastureWeatherSection from '../sections/pasture/PastureWeatherSection.vue'
  import PastureNassSection from '../sections/pasture/PastureNassSection.vue'
  import PasturePdsiSection from '../sections/pasture/PasturePdsiSection.vue'
  import PastureWeather125Section from '../sections/pasture/PastureWeather125Section.vue'

  defineOptions({ name: 'PastureDashboard' })

  defineProps<{
    data?: ClimateData
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .pasture-dashboard {
    position: relative;
  }

</style>
