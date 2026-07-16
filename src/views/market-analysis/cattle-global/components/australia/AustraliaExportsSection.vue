<!--
  AustraliaExportsSection — 澳洲出口流向 Section
  图表：出口目的国 × 肉种类别堆叠面积图 / 多线图
  支持目的国筛选（Top 10 / 全部）
-->
<template>
  <ChainSection
    chain="export"
    title="出口流向"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 1. 出口目的国堆叠面积图 -->
    <ChartTableCard
      v-if="stackedChartOption"
      title="出口目的国 × 肉种类别"
      :meta="{ frequency: '月度', source: 'MLA', unit: '吨' }"
      :option="stackedChartOption"
      height="420px"
    >
      <template #actions>
        <el-select
          v-model="selectedCountries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择目的国"
          style="width: 240px"
        >
          <el-option
            v-for="c in availableCountries"
            :key="c"
            :label="MLA_COUNTRY_LABELS[c] || c"
            :value="c"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 2. 按肉种类别分组的多线图 -->
    <ChartTableCard
      v-if="meatTypeChartOption"
      title="肉种类别出口趋势"
      :meta="{ frequency: '月度', source: 'MLA', unit: '吨' }"
      :option="meatTypeChartOption"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaExportsSection' })

  import { ref, computed, watch } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import { MLA_COUNTRY_LABELS, MLA_MEAT_TYPE_LABELS } from '@/utils/cattle-global/australia-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  const selectedCountries = ref<string[]>([])
  const availableCountries = ref<string[]>([])

  watch(
    () => props.data,
    (d) => {
      if (!d) return
      const countries = new Set<string>()
      for (const row of d.exportsByCountry) {
        if (row.country) countries.add(row.country)
      }
      availableCountries.value = Array.from(countries).sort()
      // 默认选 Top 10
      selectedCountries.value = availableCountries.value.slice(0, 10)
    },
    { immediate: true }
  )

  const chartCount = computed(() => {
    let n = 0
    if (stackedChartOption.value) n++
    if (meatTypeChartOption.value) n++
    return n
  })

  // ── 聚合辅助：按 date+country 聚合 weightAmt ──
  function aggregateByCountryAndDate(
    rows: typeof props.data.exportsByCountry,
    countries: string[]
  ): Map<string, Map<string, number>> {
    const countrySet = new Set(countries)
    const result = new Map<string, Map<string, number>>() // date → country → total
    for (const row of rows) {
      if (!countrySet.has(row.country)) continue
      const d = row.date?.substring(0, 7) || row.date // YYYY-MM
      if (!d) continue
      if (!result.has(d)) result.set(d, new Map())
      const cm = result.get(d)!
      cm.set(row.country, (cm.get(row.country) || 0) + row.weightAmt)
    }
    return result
  }

  // ── 聚合辅助：按 date+meatType 聚合 weightAmt ──
  function aggregateByMeatTypeAndDate(
    rows: typeof props.data.exportsByCountry
  ): Map<string, Map<string, number>> {
    const result = new Map<string, Map<string, number>>() // date → meatType → total
    for (const row of rows) {
      const d = row.date?.substring(0, 7) || row.date
      if (!d) continue
      if (!result.has(d)) result.set(d, new Map())
      const mm = result.get(d)!
      mm.set(row.meatType, (mm.get(row.meatType) || 0) + row.weightAmt)
    }
    return result
  }

  // ── 1. 出口目的国多线图（按国家） ──
  const stackedChartOption = computed(() => {
    const d = props.data
    if (!d || !d.exportsByCountry.length) return null
    const countries = selectedCountries.value
    if (!countries.length) return null

    const agg = aggregateByCountryAndDate(d.exportsByCountry, countries)
    const allDates = Array.from(agg.keys()).sort()

    const series = countries
      .filter((c) => {
        // 检查是否有数据
        for (const [, cm] of agg) {
          if ((cm.get(c) || 0) > 0) return true
        }
        return false
      })
      .map((c) => ({
        name: MLA_COUNTRY_LABELS[c] || c,
        data: allDates.map((dt) => ({
          date: dt,
          value: agg.get(dt)?.get(c) || 0
        })),
        unit: '吨'
      }))

    if (!series.length) return null

    return buildMultiLineChart(series, '出口目的国 × 肉种类别', {
      frequency: '月度',
      source: 'MLA',
      unit: '吨'
    })
  })

  // ── 2. 肉种类别出口趋势 ──
  const meatTypeChartOption = computed(() => {
    const d = props.data
    if (!d || !d.exportsByCountry.length) return null

    const agg = aggregateByMeatTypeAndDate(d.exportsByCountry)
    const allDates = Array.from(agg.keys()).sort()
    const meatTypes = new Set<string>()
    for (const [, mm] of agg) {
      for (const mt of mm.keys()) meatTypes.add(mt)
    }

    const series = Array.from(meatTypes)
      .filter((mt) => {
        for (const [, mm] of agg) {
          if ((mm.get(mt) || 0) > 0) return true
        }
        return false
      })
      .map((mt) => ({
        name: MLA_MEAT_TYPE_LABELS[mt] || mt,
        data: allDates.map((dt) => ({
          date: dt,
          value: agg.get(dt)?.get(mt) || 0
        })),
        unit: '吨'
      }))

    if (!series.length) return null

    return buildMultiLineChart(series, '肉种类别出口趋势', {
      frequency: '月度',
      source: 'MLA',
      unit: '吨'
    })
  })
</script>
