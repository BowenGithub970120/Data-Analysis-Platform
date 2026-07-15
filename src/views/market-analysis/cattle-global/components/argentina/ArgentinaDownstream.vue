<template>
  <ChainSection
    chain="downstream"
    title="下游 — 国内价格"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="c4Option"
      title="零售部位价格(月度)"
      :meta="{ frequency: '月度', source: 'IPCVA', unit: 'ARS/kg (INDEC 零售)' }"
      :option="c4Option"
      height="380px"
    >
      <template #actions>
        <el-select
          v-model="c4SelectedSeries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择部位"
          style="width: 220px"
        >
          <el-option
            v-for="s in c4AvailableSeries"
            :key="s"
            :label="CONSUMER_LABELS[s] || s"
            :value="s"
          />
        </el-select>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaDownstream' })

  import { ref, computed, watch } from 'vue'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import { CONSUMER_LABELS } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──
  const c4SelectedSeries = ref<string[]>(['asado', 'lomo', 'nalga', 'bife_angosto', 'pollo_entero'])
  const c4AvailableSeries = ref<string[]>([])

  // 同步可用系列列表
  watch(
    () => props.data,
    (d) => {
      if (!d) return
      const cd = d.ipcvaConsumerData
      c4AvailableSeries.value = Object.keys(cd).filter(
        (k) =>
          k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
    },
    { immediate: true }
  )

  // C4: 零售部位价格
  const c4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const cd = d.ipcvaConsumerData
    const allKeys = Object.keys(cd).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    const selected = c4SelectedSeries.value.filter((s) => allKeys.includes(s))
    if (!selected.length) return null

    const series = buildPriceSeries(cd, 'period', selected, CONSUMER_LABELS)
      // 过滤2005年后数据
      .map((s) => ({
        ...s,
        data: s.data.filter((p) => p.date >= '2005')
      }))
      .filter((s) => s.data.length > 0)

    if (!series.length) return null
    return buildMultiLineChart(series, '零售部位价格', {
      frequency: '月度',
      source: 'IPCVA',
      unit: 'ARS/kg (INDEC 零售)'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (c4Option.value) n++
    return n
  })
</script>
