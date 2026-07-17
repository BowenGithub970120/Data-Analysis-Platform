<template>
  <ChainSection
    chain="export"
    title="S5 出口"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="comtradeExportOption"
      title="阿根廷牛肉相关品类出口金额(累计)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeExportOption"
      height="360px"
    />
    <ChartTableCard
      v-if="comtradeImportOption"
      title="阿根廷牛肉相关品类进口金额(累计)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeImportOption"
      height="360px"
    />
    <ChartTableCard
      v-if="comtradeNetTradeOption"
      title="阿根廷牛肉贸易差额 (净出口)"
      :meta="{ frequency: '年度', source: 'UN Comtrade', unit: 'USD' }"
      :option="comtradeNetTradeOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b7bOption"
      title="出口价格与出口量"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg / 吨' }"
      :option="b7bOption"
      height="400px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaTradeSection' })

  import { computed } from 'vue'
  import type { PricePoint, PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildAreaChart,
    buildDualAxisLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // A3: COMTRADE 出口
  const comtradeExportOption = computed(() => {
    if (!props.data?.comtradeExport.length) return null
    // 多线折线图：按品类展示每年出口金额（后端数据为各年独立值，非累计值）
    return buildMultiLineChart(props.data.comtradeExport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // A4: COMTRADE 进口
  const comtradeImportOption = computed(() => {
    if (!props.data?.comtradeImport.length) return null
    // 多线折线图：按品类展示每年进口金额（后端数据为各年独立值，非累计值）
    return buildMultiLineChart(props.data.comtradeImport, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // A5: COMTRADE 贸易差额
  const comtradeNetTradeOption = computed(() => {
    if (!props.data?.comtradeNetTrade.length || !props.data.comtradeNetTrade[0]?.data.length)
      return null
    return buildAreaChart(props.data.comtradeNetTrade[0].data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })
  })

  // B7b: 出口价格与出口量（双轴：左轴出口价 USD/kg，右轴出口量 吨）
  const b7bOption = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    const exportPrecio = ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || []
    const exportVol =
      ind[
        'EXPORTACION DE CARNE VACUNA / Volumen                 (en toneladas equivalentes  res con hueso)'
      ] || []

    const validIdx = timeArr
      .map((_, i) => i)
      .filter((i) => !isNaN(exportPrecio[i]) || !isNaN(exportVol[i]))
    if (!validIdx.length) return null

    const leftData: PricePoint[] = validIdx
      .map((i) => ({ date: timeArr[i], value: exportPrecio[i] }))
      .filter((p) => !isNaN(p.value))
    const rightData: PricePoint[] = validIdx
      .map((i) => ({ date: timeArr[i], value: exportVol[i] }))
      .filter((p) => !isNaN(p.value))

    return buildDualAxisLineChart(
      leftData,
      rightData,
      '出口价(USD/kg)',
      '出口量(吨)',
      undefined,
      undefined,
      'USD/kg',
      '吨',
      { frequency: '月度', source: 'MAGyP', unit: 'USD/kg / 吨' }
    )
  })

  const chartCount = computed(() => {
    let n = 0
    if (comtradeExportOption.value) n++
    if (comtradeImportOption.value) n++
    if (comtradeNetTradeOption.value) n++
    if (b7bOption.value) n++
    return n
  })
</script>
