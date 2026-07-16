<template>
  <ChainSection
    chain="climate-index"
    title="牧区干旱监测 — 干旱指数 / NDVI / SPEI"
    :count="3"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 干旱指数折线图 -->
    <ChartTableCard
      title="牧区干旱指数"
      :option="droughtOption"
      :meta="CLIMATE_META.pastureDrought"
      :latest-value="latestDroughtScore"
      height="360px"
    />

    <!-- NDVI 多指标折线图 -->
    <ChartTableCard
      title="牧区 NDVI 植被指数"
      :option="ndviOption"
      :meta="CLIMATE_META.pastureNdvi"
      :latest-value="latestNdviSoilMoisture"
      height="360px"
    />

    <!-- SPEI 折线图 -->
    <ChartTableCard
      title="牧区 SPEI 标准化降水蒸散指数"
      :option="speiOption"
      :meta="CLIMATE_META.pastureSpei"
      :latest-value="latestSpei"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * PastureDroughtSection — 牧区干旱监测
   *
   * 3 张图表：干旱指数多指标折线、NDVI 多指标折线、SPEI 折线
   * 数据按 region 分组展示多条折线。
   */
  defineOptions({ name: 'PastureDroughtSection' })

  import { computed } from 'vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'
  import type { EChartsCoreOption } from 'echarts/core'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── 干旱指数（按 region 分组：droughtScore / precipAnomaly / tempAnomaly） ──
  const droughtOption = computed<EChartsCoreOption>(() => {
    const drought = props.data?.pastureDrought ?? []
    const regions = [...new Set(drought.map((d) => d.region))].sort()

    if (regions.length === 0) {
      return {} as EChartsCoreOption
    }

    // 按 region 构建 droughtScore 系列
    const droughtSeries = regions.map((region) => {
      const regionData = drought
        .filter((d) => d.region === region)
        .sort((a, b) => a.date.localeCompare(b.date))
      return {
        name: `${region} 干旱指数`,
        data: regionData.map((d) => ({ date: d.date, value: d.droughtScore })),
        unit: '指数'
      }
    })

    return buildMultiLineChart(droughtSeries, '牧区干旱指数', CLIMATE_META.pastureDrought)
  })

  const latestDroughtScore = computed(() => {
    const arr = props.data?.pastureDrought ?? []
    return arr.length ? arr[arr.length - 1].droughtScore : null
  })

  // ── NDVI（按 region 分组：soilMoisture / evapotranspiration / temp） ──
  const ndviOption = computed<EChartsCoreOption>(() => {
    const ndvi = props.data?.pastureNdvi ?? []
    const regions = [...new Set(ndvi.map((d) => d.region))].sort()

    if (regions.length === 0) {
      return {} as EChartsCoreOption
    }

    // 使用 soilMoisture 作为主要指标按 region 分组
    const ndviSeries = regions.map((region) => {
      const regionData = ndvi
        .filter((d) => d.region === region)
        .sort((a, b) => a.date.localeCompare(b.date))
      return {
        name: `${region} 土壤湿度`,
        data: regionData.map((d) => ({ date: d.date, value: d.soilMoisture })),
        unit: '指数'
      }
    })

    return buildMultiLineChart(ndviSeries, '牧区 NDVI 土壤湿度', CLIMATE_META.pastureNdvi)
  })

  const latestNdviSoilMoisture = computed(() => {
    const arr = props.data?.pastureNdvi ?? []
    return arr.length ? arr[arr.length - 1].soilMoisture : null
  })

  // ── SPEI（按 region 分组） ──
  const speiOption = computed<EChartsCoreOption>(() => {
    const spei = props.data?.pastureSpei ?? []
    const regions = [...new Set(spei.map((d) => d.region))].sort()

    if (regions.length === 0) {
      return {} as EChartsCoreOption
    }

    const speiSeries = regions.map((region) => {
      const regionData = spei
        .filter((d) => d.region === region)
        .sort((a, b) => a.date.localeCompare(b.date))
      return {
        name: `${region} SPEI`,
        data: regionData.map((d) => ({ date: d.date, value: d.spei })),
        unit: '指数'
      }
    })

    return buildMultiLineChart(speiSeries, '牧区 SPEI', CLIMATE_META.pastureSpei)
  })

  const latestSpei = computed(() => {
    const arr = props.data?.pastureSpei ?? []
    return arr.length ? arr[arr.length - 1].spei : null
  })
</script>

<style scoped></style>
