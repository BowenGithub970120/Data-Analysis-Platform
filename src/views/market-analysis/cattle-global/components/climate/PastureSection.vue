<!--
  PastureSection — 牧区饲草生长条件（气候Tab新增段）

  数据来源：cattle_climate.db / pasture_weather_monthly（由PastureWeatherCollector采集）
  图表：3张（8牧区月降水 + 8牧区月均气温 + 8牧区热应激天数）

  行情含义：
    降水 <100mm=偏旱 / >200mm=充足
    气温 <-10℃=冬季停止生长 / >25℃=热应激风险
    THI>72天数越多→采食量下降→增重减缓
-->
<template>
  <ChainSection
    chain="regional"
    title="牧区饲草生长条件"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- F1: 8牧区月降水量 -->
    <ChartTableCard
      v-if="precipOption"
      title="8牧区月降水量"
      :meta="{ frequency: '月度', source: 'Open-Meteo ERA5', unit: 'mm' }"
      :option="precipOption"
      height="360px"
    >
      <template #actions>
        <span class="pasture-hint">&lt;100mm=偏旱 / &gt;200mm=充足</span>
      </template>
    </ChartTableCard>

    <!-- F2: 8牧区月均气温 -->
    <ChartTableCard
      v-if="tempOption"
      title="8牧区月均气温"
      :meta="{ frequency: '月度', source: 'Open-Meteo ERA5', unit: '℃' }"
      :option="tempOption"
      height="360px"
    >
      <template #actions>
        <span class="pasture-hint">&lt;-10℃=冬季停止生长 / &gt;25℃=热应激风险</span>
      </template>
    </ChartTableCard>

    <!-- F3: 8牧区热应激天数 -->
    <ChartTableCard
      v-if="thiOption"
      title="8牧区热应激天数（THI>72）"
      :meta="{ frequency: '月度', source: 'Open-Meteo ERA5 (自算)', unit: '天' }"
      :option="thiOption"
      height="360px"
    >
      <template #actions>
        <span class="pasture-hint">THI>72天数越多→采食量下降→增重减缓</span>
      </template>
    </ChartTableCard>

    <!-- F4: 8牧区SPEI干旱指数 -->
    <ChartTableCard
      v-if="speiOption"
      title="8牧区SPEI干旱指数"
      :meta="{ frequency: '月度', source: 'Thornthwaite自算', unit: 'SPEI' }"
      :option="speiOption"
      height="360px"
    >
      <template #actions>
        <span class="pasture-hint">SPEI&lt;-1.5=严重干旱 / &gt;1.5=严重湿润</span>
      </template>
    </ChartTableCard>

    <!-- F5: 8牧区土壤湿度(植被代理) -->
    <ChartTableCard
      v-if="ndviOption"
      title="8牧区土壤湿度（牧草生长代理）"
      :meta="{ frequency: '月度', source: 'NASA POWER', unit: '比例(0-1)' }"
      :option="ndviOption"
      height="360px"
    >
      <template #actions>
        <span class="pasture-hint">&gt;0.5=牧草长势良好 / &lt;0.3=牧草稀疏</span>
      </template>
    </ChartTableCard>

    <!-- 无数据时显示提示 -->
    <EmptyState
      v-if="chartCount === 0"
      type="empty"
      title="牧区气象数据暂未采集"
      description="请在爬虫控制台执行 PastureWeather 采集后刷新"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'PastureSection' })

  import { computed } from 'vue'
  import type { ClimateData, PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import EmptyState from '../../../_shared/EmptyState.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ClimateData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 牧区中文名映射
  const REGION_NAMES_ZH: Record<string, string> = {
    brazil_cerrado: '巴西塞拉多',
    argentina_pampas: '阿根廷潘帕斯',
    australia_qld: '澳洲昆士兰',
    australia_nsw: '澳洲新南威尔士',
    us_central: '美国中部',
    uruguay: '乌拉圭',
    paraguay: '巴拉圭',
    europe_france: '欧洲法国'
  }

  // 将 { date, region, value }[] 转为 PriceSeries[]
  function toSeries(data: { date: string; region: string; value: number }[]): PriceSeries[] {
    if (!data?.length) return []
    const byRegion = new Map<string, { date: string; value: number }[]>()
    for (const p of data) {
      if (!byRegion.has(p.region)) byRegion.set(p.region, [])
      byRegion.get(p.region)!.push({ date: p.date, value: p.value })
    }
    const series: PriceSeries[] = []
    for (const [region, points] of byRegion) {
      if (points.length > 0) {
        series.push({
          name: REGION_NAMES_ZH[region] || region,
          data: points.sort((a, b) => a.date.localeCompare(b.date)),
          unit: '',
          frequency: '月度',
          source: 'Open-Meteo ERA5'
        })
      }
    }
    return series
  }

  // F1: 月降水
  const precipOption = computed(() => {
    const series = toSeries(props.data?.pasturePrecip ?? [])
    if (!series.length) return null
    return buildMultiLineChart(series, '8牧区月降水量', {
      frequency: '月度',
      source: 'Open-Meteo ERA5',
      unit: 'mm'
    })
  })

  // F2: 月均气温
  const tempOption = computed(() => {
    const series = toSeries(props.data?.pastureTemp ?? [])
    if (!series.length) return null
    return buildMultiLineChart(series, '8牧区月均气温', {
      frequency: '月度',
      source: 'Open-Meteo ERA5',
      unit: '℃'
    })
  })

  // F3: 热应激天数
  const thiOption = computed(() => {
    const series = toSeries(props.data?.pastureThi ?? [])
    if (!series.length) return null
    return buildMultiLineChart(series, '8牧区热应激天数', {
      frequency: '月度',
      source: 'Open-Meteo ERA5',
      unit: '天'
    })
  })

  // F4: SPEI干旱指数
  const speiOption = computed(() => {
    const series = toSeries(props.data?.pastureSpei ?? [])
    if (!series.length) return null
    return buildMultiLineChart(series, '8牧区SPEI干旱指数', {
      frequency: '月度',
      source: 'Thornthwaite自算',
      unit: 'SPEI'
    })
  })

  // F5: 土壤湿度(植被代理)
  const ndviOption = computed(() => {
    const series = toSeries(props.data?.pastureNdvi ?? [])
    if (!series.length) return null
    return buildMultiLineChart(series, '8牧区土壤湿度', {
      frequency: '月度',
      source: 'NASA POWER',
      unit: '比例(0-1)'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (precipOption.value) n++
    if (tempOption.value) n++
    if (thiOption.value) n++
    if (speiOption.value) n++
    if (ndviOption.value) n++
    return n
  })
</script>

<style scoped lang="scss">
  .pasture-hint {
    font-size: 11px;
    color: var(--text-muted);
    white-space: nowrap;
  }
</style>
