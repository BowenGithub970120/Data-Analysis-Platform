<!--
  AustraliaYardingsSection — 澳洲拍卖场交易量 Section
  图表：拍卖场 × 州 × 类别分组柱状图
  支持州筛选 + 类别筛选
-->
<template>
  <ChainSection
    chain="slaughter"
    title="拍卖场交易"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <!-- 1. 按州分组柱状图 -->
    <ChartTableCard
      v-if="stateBarOption"
      title="各州拍卖场交易量"
      :meta="{ frequency: '月度', source: 'MLA', unit: '头' }"
      :option="stateBarOption"
      height="380px"
    >
      <template #actions>
        <el-select
          v-model="selectedCategory"
          size="small"
          placeholder="选择类别"
          style="width: 160px"
          clearable
        >
          <el-option
            v-for="cat in availableCategories"
            :key="cat"
            :label="MLA_YARDING_CATEGORY_LABELS[cat] || cat"
            :value="cat"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 2. 按拍卖场分组柱状图 -->
    <ChartTableCard
      v-if="saleyardBarOption"
      title="各拍卖场交易量"
      :meta="{ frequency: '月度', source: 'MLA', unit: '头' }"
      :option="saleyardBarOption"
      height="380px"
    >
      <template #actions>
        <el-select
          v-model="selectedState"
          size="small"
          placeholder="选择州"
          style="width: 140px"
          clearable
        >
          <el-option
            v-for="st in availableStates"
            :key="st"
            :label="MLA_STATE_LABELS[st] || st"
            :value="st"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- 3. 时间序列折线图 -->
    <ChartTableCard
      v-if="timeSeriesOption"
      title="拍卖场交易量趋势"
      :meta="{ frequency: '月度', source: 'MLA', unit: '头' }"
      :option="timeSeriesOption"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'AustraliaYardingsSection' })

  import { ref, computed, watch } from 'vue'
  import type { AustraliaDashboardData } from '@/utils/cattle-global/australia-data'
  import {
    MLA_SALEYARD_LABELS,
    MLA_STATE_LABELS,
    MLA_YARDING_CATEGORY_LABELS
  } from '@/utils/cattle-global/australia-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildGroupedBarChart, buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: AustraliaDashboardData
    open: boolean
  }>()

  const emit = defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  const selectedCategory = ref<string | null>(null)
  const selectedState = ref<string | null>(null)
  const availableCategories = ref<string[]>([])
  const availableStates = ref<string[]>([])

  watch(
    () => props.data,
    (d) => {
      if (!d) return
      const cats = new Set<string>()
      const sts = new Set<string>()
      for (const row of d.yardings) {
        if (row.category) cats.add(row.category)
        if (row.state) sts.add(row.state)
      }
      availableCategories.value = Array.from(cats).sort()
      availableStates.value = Array.from(sts).sort()
      // 默认选中第一个
      if (!selectedCategory.value && availableCategories.value.length) {
        selectedCategory.value = availableCategories.value[0]
      }
      if (!selectedState.value && availableStates.value.length) {
        selectedState.value = availableStates.value[0]
      }
    },
    { immediate: true }
  )

  const chartCount = computed(() => {
    let n = 0
    if (stateBarOption.value) n++
    if (saleyardBarOption.value) n++
    if (timeSeriesOption.value) n++
    return n
  })

  // ── 聚合辅助：按 state 聚合 headCount ──
  function aggregateByState(
    rows: typeof props.data.yardings,
    category: string | null
  ): Map<string, number> {
    const result = new Map<string, number>()
    for (const row of rows) {
      if (category && row.category !== category) continue
      result.set(row.state, (result.get(row.state) || 0) + row.headCount)
    }
    return result
  }

  // ── 聚合辅助：按 saleyard 聚合 headCount ──
  function aggregateBySaleyard(
    rows: typeof props.data.yardings,
    state: string | null
  ): Map<string, number> {
    const result = new Map<string, number>()
    for (const row of rows) {
      if (state && row.state !== state) continue
      result.set(row.saleyard, (result.get(row.saleyard) || 0) + row.headCount)
    }
    return result
  }

  // ── 聚合辅助：按 date+category 聚合 headCount ──
  function aggregateByDateAndCategory(rows: typeof props.data.yardings): {
    dates: string[]
    catMap: Map<string, Map<string, number>>
  } {
    const catMap = new Map<string, Map<string, number>>() // category → date → total
    const allDates = new Set<string>()
    for (const row of rows) {
      const d = row.date?.substring(0, 7) || row.date
      if (!d) continue
      allDates.add(d)
      if (!catMap.has(row.category)) catMap.set(row.category, new Map())
      const dm = catMap.get(row.category)!
      dm.set(d, (dm.get(d) || 0) + row.headCount)
    }
    return { dates: Array.from(allDates).sort(), catMap }
  }

  // ── 1. 按州分组柱状图 ──
  const stateBarOption = computed(() => {
    const d = props.data
    if (!d || !d.yardings.length) return null
    const agg = aggregateByState(d.yardings, selectedCategory.value)
    if (!agg.size) return null
    const categories = Array.from(agg.keys()).sort()
    const data = categories.map((c) => agg.get(c) || 0)
    const labels = categories.map((c) => MLA_STATE_LABELS[c] || c)
    return buildGroupedBarChart(
      labels,
      [
        {
          name: selectedCategory.value
            ? MLA_YARDING_CATEGORY_LABELS[selectedCategory.value] || selectedCategory.value
            : '全部类别',
          data
        }
      ],
      '各州拍卖场交易量',
      '头',
      { frequency: '月度', source: 'MLA', unit: '头' }
    )
  })

  // ── 2. 按拍卖场分组柱状图 ──
  const saleyardBarOption = computed(() => {
    const d = props.data
    if (!d || !d.yardings.length) return null
    const agg = aggregateBySaleyard(d.yardings, selectedState.value)
    if (!agg.size) return null
    const categories = Array.from(agg.keys()).sort()
    const data = categories.map((c) => agg.get(c) || 0)
    const labels = categories.map((c) => MLA_SALEYARD_LABELS[c] || c)
    return buildGroupedBarChart(
      labels,
      [{ name: selectedState.value || '全部州', data }],
      '各拍卖场交易量',
      '头',
      { frequency: '月度', source: 'MLA', unit: '头' }
    )
  })

  // ── 3. 时间序列折线图 ──
  const timeSeriesOption = computed(() => {
    const d = props.data
    if (!d || !d.yardings.length) return null
    const { dates, catMap } = aggregateByDateAndCategory(d.yardings)
    if (!dates.length) return null

    const series = Array.from(catMap.entries())
      .filter(([, dm]) => {
        for (const [, v] of dm) if (v > 0) return true
        return false
      })
      .map(([cat, dm]) => ({
        name: MLA_YARDING_CATEGORY_LABELS[cat] || cat,
        data: dates.map((dt) => ({
          date: dt,
          value: dm.get(dt) || 0
        })),
        unit: '头'
      }))

    if (!series.length) return null

    return buildMultiLineChart(series, '拍卖场交易量趋势', {
      frequency: '月度',
      source: 'MLA',
      unit: '头'
    })
  })
</script>
