<template>
  <ChainSection
    chain="downstream"
    title="下游 — 国内价格"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="c1Option"
      title="公牛价 Novillos ARS+USD"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }"
      :option="c1Option"
      height="380px"
    />
    <ChartTableCard
      v-if="c2Option"
      title="屠钩价格(日度)"
      :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重参考)' }"
      :option="c2Option"
      height="380px"
    >
      <template #actions>
        <el-select
          v-model="c2SelectedSeries"
          multiple
          collapse-tags
          collapse-tags-tooltip
          size="small"
          placeholder="选择品类"
          style="width: 220px"
        >
          <el-option
            v-for="s in c2AvailableSeries"
            :key="s"
            :label="GANCHO_LABELS[s] || s"
            :value="s"
          />
        </el-select>
      </template>
    </ChartTableCard>
    <ChartTableCard
      v-if="c3Option"
      :title="c3Title"
      :meta="{ frequency: '日度', source: 'IPCVA', unit: 'ARS/kg (活重)' }"
      :option="c3Option"
      height="380px"
    >
      <template #actions>
        <el-radio-group v-model="c3Tab" size="small">
          <el-radio-button value="weight">按重量</el-radio-button>
          <el-radio-button value="origin">按产地</el-radio-button>
          <el-radio-button value="intl">国际参照</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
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
    <ChartTableCard
      v-if="c5Option"
      title="南共市牛价对比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
      :option="c5Option"
      height="380px"
    />
    <ChartTableCard
      v-if="c6Option"
      title="国际牛价对比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg' }"
      :option="c6Option"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaDownstream' })

  import { ref, computed, watch } from 'vue'
  import type { PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import {
    GANCHO_LABELS,
    PIE_LABELS,
    CONSUMER_LABELS
  } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildDualAxisLineChart
  } from '@/utils/cattle-global/echarts-builder'

  // C3: 活体价格 - 按重量/产地/国际参照 三种视图
  // 单位策略:
  //   - weight: ARS/kg (国内按重量)
  //   - origin: ARS/kg (国内按产地)
  //   - intl: 单位混合 (Argentina=ARS/kg, 其他=USD/kg) → 使用 buildDualAxisLineChart
  //     左轴 Argentina (ARS/kg), 右轴 海外 (USD/kg)
  // 关键修复：之前 intl tab 单轴混 ARS/USD，用户难以识别单位

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // ── 响应式状态 ──

  const c2SelectedSeries = ref<string[]>([
    'novillo',
    'vaca',
    'vaquillona',
    'exportacion_manufactura_480kg',
    'consumo_420_440kg'
  ])
  const c2AvailableSeries = ref<string[]>([])
  const c3Tab = ref<'weight' | 'origin' | 'intl'>('weight')
  const c4SelectedSeries = ref<string[]>(['asado', 'lomo', 'nalga', 'bife_angosto', 'pollo_entero'])
  const c4AvailableSeries = ref<string[]>([])

  // 同步可用系列列表（从computed中移出副作用）
  watch(
    () => props.data,
    (d) => {
      if (!d) return
      const gd = d.ipcvaGanchoData
      const cd = d.ipcvaConsumerData
      c2AvailableSeries.value = Object.keys(gd).filter(
        (k) =>
          k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
      c4AvailableSeries.value = Object.keys(cd).filter(
        (k) =>
          k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
      )
    },
    { immediate: true }
  )

  // C1: Novillos ARS+USD 双Y轴
  const c1Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: any[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    const ars = ind['NOVILLOS / Precio (KgVivo en Pesos)'] || []
    const usd = ind['NOVILLOS / Precio (Kg Vivo en Dólares)'] || []

    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(ars[i]) || !isNaN(usd[i]))
    if (!validIdx.length) return null

    const arsPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: ars[i] }))
      .filter((p) => !isNaN(p.value))
    const usdPoints = validIdx
      .map((i) => ({ date: timeArr[i], value: usd[i] }))
      .filter((p) => !isNaN(p.value))

    return buildDualAxisLineChart(
      arsPoints,
      usdPoints,
      'ARS/kg',
      'USD/kg',
      undefined,
      undefined,
      'ARS/kg',
      'USD/kg',
      { frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / USD/kg' }
    )
  })

  // C2: 屠钩价格
  const c2Option = computed(() => {
    const d = props.data
    if (!d) return null
    const gd = d.ipcvaGanchoData
    const allKeys = Object.keys(gd).filter(
      (k) =>
        k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    // Note: c2AvailableSeries updated via watch in onMounted
    const selected = c2SelectedSeries.value.filter((s) => allKeys.includes(s))
    if (!selected.length) return null

    const series = buildPriceSeries(gd, 'date', selected, GANCHO_LABELS)
    if (!series.length) return null
    return buildMultiLineChart(series, '屠钩价格', {
      frequency: '日度',
      source: 'IPCVA',
      unit: 'ARS/kg (活重参考)'
    })
  })

  // C3: 活体价格
  const c3Title = computed(() => {
    const labels: Record<string, string> = {
      weight: '活体价格 — 按重量',
      origin: '活体价格 — 按产地',
      intl: '活体价格 — 国际参照'
    }
    return labels[c3Tab.value] || '活体价格'
  })

  const c3Option = computed(() => {
    const d = props.data
    if (!d) return null
    const pd = d.ipcvaPieData
    const allKeys = Object.keys(pd).filter(
      (k) =>
        k !== 'date' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )

    // 分组
    const weightKeys = allKeys.filter((k) => /kg|kilo|peso|liviano|pesado/i.test(k))
    const originKeys = allKeys.filter((k) =>
      /provincia|buenos|cordoba|santa_fe|entre_rios|la_pampa/i.test(k)
    )
    const intlKeys = allKeys.filter((k) => /uruguay|paraguay|brasil|chile|eeuu/i.test(k))

    let keys: string[]
    switch (c3Tab.value) {
      case 'weight':
        keys = weightKeys.length ? weightKeys : allKeys.slice(0, 5)
        break
      case 'origin':
        keys = originKeys.length ? originKeys : allKeys.slice(5, 13)
        break
      case 'intl':
        keys = intlKeys.length ? intlKeys : allKeys.slice(13, 18)
        break
    }

    const series = buildPriceSeries(pd, 'date', keys.slice(0, 8), PIE_LABELS)
    if (!series.length) return null

    // intl tab 特殊处理：Argentina=ARS/kg + 海外=USD/kg 单位混合
    // 之前单轴混合 ARS/USD 难以识别。修复：Argentina 单独左轴，主海外指标单独右轴
    if (c3Tab.value === 'intl') {
      const isArgSeries = (s: PriceSeries) => s.name.includes('阿根廷') || /argentina/i.test(s.name)
      const arsSeries = series.find(isArgSeries)
      const usdSeriesList = series.filter((s) => !isArgSeries(s))
      if (arsSeries && usdSeriesList.length > 0) {
        return buildDualAxisLineChart(
          arsSeries.data,
          usdSeriesList[0].data,
          arsSeries.name,
          usdSeriesList[0].name,
          undefined,
          undefined,
          'ARS/kg',
          'USD/kg',
          {
            frequency: '日度',
            source: 'IPCVA',
            unit: 'ARS/kg / USD/kg'
          }
        )
      }
      // 如果只有 Argentina 没有海外数据，走单图
      if (arsSeries && usdSeriesList.length === 0) {
        return buildMultiLineChart([arsSeries], c3Title.value, {
          frequency: '日度',
          source: 'IPCVA',
          unit: 'ARS/kg (活体)'
        })
      }
      // 如果只有海外没有 Argentina
      if (!arsSeries && usdSeriesList.length > 0) {
        return buildMultiLineChart(usdSeriesList, c3Title.value, {
          frequency: '日度',
          source: 'IPCVA',
          unit: 'USD/kg (活体)'
        })
      }
    }

    return buildMultiLineChart(series, c3Title.value, {
      frequency: '日度',
      source: 'IPCVA',
      unit: 'ARS/kg (活重)'
    })
  })

  // C4: 零售部位价格
  const c4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const cd = d.ipcvaConsumerData
    const allKeys = Object.keys(cd).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    // Note: c4AvailableSeries updated via watch in onMounted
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

  // C5: 南共市对比
  const c5Option = computed(() => {
    const d = props.data
    if (!d) return null
    const mp = d.mercosurPriceData
    const keys = Object.keys(mp).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    const series = buildPriceSeries(mp, 'period', keys, {
      Argentina: '阿根廷',
      'Brasil - SP (San Pablo)': '巴西(圣保罗)',
      'Brasil - MT (Rondonópolis)': '巴西(龙多诺波利斯)',
      'Brasil - MS (Três Lagoas)': '巴西(特里斯拉瓜斯)',
      Uruguay: '乌拉圭',
      Paraguay: '巴拉圭'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '南共市牛价对比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'USD/kg'
    })
  })

  // C6: 国际对比
  const c6Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ip = d.intlPriceData
    const keys = Object.keys(ip).filter(
      (k) =>
        k !== 'period' && !k.startsWith('id') && !k.startsWith('row_') && !k.startsWith('crawled')
    )
    const series = buildPriceSeries(ip, 'period', keys, {
      'EE.UU / Novillo Choice': '美国阉公牛(Choice)',
      'EE.UU / Vaquillona Choice': '美国青年母牛(Choice)',
      'Canadá / Novillo': '加拿大阉公牛',
      'Canadá / Vaquillona': '加拿大青年母牛',
      'Australia / Novillo (1)': '澳大利亚阉公牛(1)',
      'Australia / Novillo (2)': '澳大利亚阉公牛(2)'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, '国际牛价对比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'USD/kg'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (c1Option.value) n++
    if (c2Option.value) n++
    if (c3Option.value) n++
    if (c4Option.value) n++
    if (c5Option.value) n++
    if (c6Option.value) n++
    return n
  })
</script>
