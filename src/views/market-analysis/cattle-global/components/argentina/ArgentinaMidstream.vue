<template>
  <ChainSection
    chain="midstream"
    title="中游 — 屠宰、生产与行业综合"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="b1aOption"
      title="全国屠宰量（头）"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '头' }"
      :option="b1aOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b1bOption"
      title="全国产量（千吨，带骨）"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '千吨' }"
      :option="b1bOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b1cOption"
      title="全国胴体重（kg/头）"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'kg/头' }"
      :option="b1cOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b2Option"
      :title="b2Title"
      :meta="b2Meta"
      :option="b2Option"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="slaughterMode" size="small">
          <el-radio-button value="absolute">绝对值</el-radio-button>
          <el-radio-button value="share">占比</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>
    <ChartTableCard
      v-if="b3Option"
      title="平均胴体重历史"
      :meta="{ frequency: '月度', source: 'IPCVA', unit: 'kg/头' }"
      :option="b3Option"
      height="300px"
    />
    <ChartTableCard
      v-if="b4Option"
      title="牛肉产量同比变化率"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '%' }"
      :option="b4Option"
      height="300px"
    />
    <ChartTableCard
      v-if="b6Option"
      title="表观消费量 + 人均消费"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }"
      :option="b6Option"
      height="380px"
    />
    <!-- B7a 行业结构：母牛占比 + 人均消费（拆为 2 张独立图，单位不同不混用） -->
    <ChartTableCard
      v-if="b7aHembrasOption"
      title="行业结构：母牛占比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '%' }"
      :option="b7aHembrasOption"
      height="380px"
    />
    <ChartTableCard
      v-if="b7aPerCapitaOption"
      title="行业结构：人均消费"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'kg/人' }"
      :option="b7aPerCapitaOption"
      height="380px"
    />
    <!-- B7b 出口价格与出口量（双轴：出口价 USD/kg + 出口量 吨） -->
    <ChartTableCard
      v-if="b7bOption"
      title="出口价格与出口量"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'USD/kg / 吨' }"
      :option="b7bOption"
      height="400px"
    />
    <ChartTableCard
      v-if="b8Option"
      title="MAG月度价格指数"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: 'ARS/kg / 指数' }"
      :option="b8Option"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaMidstream' })

  import { ref, computed } from 'vue'
  import type { ChartMeta, PricePoint, PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import { SLAUGHTER_LABELS } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildStackedLineChart,
    buildDualAxisLineChart,
    buildSimpleLineChart
  } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<{
    data: ArgentinaDashboardData
    open: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const slaughterMode = ref<'absolute' | 'share'>('absolute')

  // B1: 屠宰量+产量+胴体重 — 按 unit 拆成三张独立图
  const b1Data = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    const faena = ind['TRANSFORMACIÓN / Faena Total País (Cabezas)'] || []
    const prod = ind['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)'] || []
    const peso = ind['TRANSFORMACIÓN / Peso promedio Res'] || []

    const validIdx = timeArr
      .map((_, i) => i)
      .filter((i) => !isNaN(faena[i]) || !isNaN(prod[i]) || !isNaN(peso[i]))
    if (!validIdx.length) return null

    return { timeArr, validIdx, faena, prod, peso }
  })

  const b1aOption = computed(() => {
    const b = b1Data.value
    if (!b) return null
    const series: PriceSeries[] = [
      {
        name: '屠宰量(头)',
        data: b.validIdx
          .map((i) => ({ date: b.timeArr[i], value: b.faena[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '头'
      }
    ]
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'MAGyP',
      unit: '头'
    })
  })

  const b1bOption = computed(() => {
    const b = b1Data.value
    if (!b) return null
    const series: PriceSeries[] = [
      {
        name: '产量(千吨)',
        data: b.validIdx
          .map((i) => ({ date: b.timeArr[i], value: b.prod[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '千吨'
      }
    ]
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'MAGyP',
      unit: '千吨'
    })
  })

  const b1cOption = computed(() => {
    const b = b1Data.value
    if (!b) return null
    const series: PriceSeries[] = [
      {
        name: '胴体重(kg/头)',
        data: b.validIdx
          .map((i) => ({ date: b.timeArr[i], value: b.peso[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: 'kg/头'
      }
    ]
    return buildMultiLineChart(series, undefined, {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'kg/头'
    })
  })

  // B2: 屠宰量按性别年龄
  const b2Title = computed(() =>
    slaughterMode.value === 'share'
      ? '屠宰量按性别年龄分类（占比）'
      : '屠宰量按性别年龄分类（绝对值）'
  )
  const b2Meta = computed<ChartMeta>(() => ({
    frequency: '月度',
    source: 'MAGyP',
    unit: slaughterMode.value === 'share' ? '%' : '头'
  }))

  const b2Option = computed(() => {
    const d = props.data
    if (!d) return null
    const sd = d.slaughterData
    const timeArr = sd['period'] || []
    const categories = ['Vaquillonas', 'Vacas', 'MEJ', 'Novillitos', 'Novillos', 'Toros']
    const series = buildPriceSeries(sd, 'period', categories, SLAUGHTER_LABELS)

    if (!series.length) return null

    if (slaughterMode.value === 'share') {
      // 计算占比
      const shareSeries = series.map((s) => {
        const shareData = s.data.map((p, i) => {
          const total = series.reduce((sum, ss) => sum + (ss.data[i]?.value || 0), 0)
          return { date: p.date, value: total > 0 ? (p.value / total) * 100 : 0 }
        })
        return { ...s, data: shareData }
      })
      return buildStackedLineChart(shareSeries, b2Title.value, b2Meta.value, 0, 100)
    }
    return buildStackedLineChart(series, b2Title.value, b2Meta.value)
  })

  // B3: 胴体重
  const b3Option = computed(() => {
    if (!props.data?.avgWeightData.length) return null
    return buildSimpleLineChart(props.data.avgWeightData, '平均胴体重', {
      frequency: '月度',
      source: 'IPCVA',
      unit: 'kg/头'
    })
  })

  // B4: 牛肉产量同比变化率（YoY %），避免与 B1 产量指标重复
  const b4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    if (!ind) return null
    const timeArrRaw: any[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    const prodRaw =
      ind['TRANSFORMACIÓN / Producción    (en miles de toneladas res con hueso)'] || []
    const prodValues = prodRaw.map((v: any) => Number(v))
    // 计算同比变化率（12 个月同比）
    const yoyValues = prodValues.map((v: number, i: number) => {
      if (i < 12) return null
      const prev = prodValues[i - 12]
      return prev && prev !== 0 ? ((v - prev) / prev) * 100 : null
    })
    const points: { date: string; value: number }[] = timeArr
      .map((t, i) => ({ date: t, value: yoyValues[i] as number }))
      .filter((p) => p.value !== null && !isNaN(p.value))
    if (!points.length) return null
    return buildSimpleLineChart(points, '牛肉产量同比变化率', {
      frequency: '月度',
      source: 'MAGyP',
      unit: '%'
    })
  })

  // B6: 消费量+人均
  const b6Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: any[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: any) => String(t || ''))
    // 列名实际是 'MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)'
    // 和 'MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'
    const consumo =
      ind['MERCADO INTERNO / Consumo Aparente (en miles de toneladas res  c/hueso)'] || []
    const perCapita = ind['MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'] || []

    const validIdx = timeArr
      .map((_, i) => i)
      .filter((i) => !isNaN(consumo[i]) || !isNaN(perCapita[i]))
    if (!validIdx.length) return null

    const leftSeries: PriceSeries = {
      name: '消费量(千吨)',
      data: validIdx
        .map((i) => ({ date: timeArr[i], value: consumo[i] }))
        .filter((p) => !isNaN(p.value)),
      unit: '千吨'
    }
    const rightSeries: PriceSeries = {
      name: '人均(kg/人)',
      data: validIdx
        .map((i) => ({ date: timeArr[i], value: perCapita[i] }))
        .filter((p) => !isNaN(p.value)),
      unit: 'kg/人'
    }

    return buildDualAxisLineChart(
      leftSeries.data,
      rightSeries.data,
      '消费量(千吨)',
      '人均(kg/人)',
      undefined,
      undefined,
      '千吨',
      'kg/人',
      { frequency: '月度', source: 'MAGyP', unit: '千吨 / kg/人' }
    )
  })

  // B7a: 行业结构（母牛占比 + 人均消费，不同单位 → 拆为两个独立图）
  // 母牛占比 (%) 量级 30-50 vs 人均消费 (kg/人) 量级 40-60 接近，量级检查不可靠
  // 之前用 buildMultiLineChart 单轴双线，Y 轴单位会留空（unit 各自带）
  // 修复：拆为两个独立 ChartTableCard，每张图一个指标
  const b7aHembrasOption = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    const hembras = ind['TRANSFORMACIÓN / % Hembras'] || []
    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(hembras[i]))
    if (!validIdx.length) return null

    const series: PriceSeries[] = [
      {
        name: '母牛占比',
        data: validIdx
          .map((i) => ({ date: timeArr[i], value: hembras[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '%'
      }
    ]

    return buildMultiLineChart(series, '行业结构：母牛占比', {
      frequency: '月度',
      source: 'MAGyP',
      unit: '%'
    })
  })

  const b7aPerCapitaOption = computed(() => {
    const d = props.data
    if (!d) return null
    const ind = d.industryIndicators
    const timeArrRaw: unknown[] = ind['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    const perCapita = ind['MERCADO INTERNO / Consumo per Capita (Kg./Hab.)'] || []
    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(perCapita[i]))
    if (!validIdx.length) return null

    const series: PriceSeries[] = [
      {
        name: '人均消费',
        data: validIdx
          .map((i) => ({ date: timeArr[i], value: perCapita[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: 'kg/人'
      }
    ]

    return buildMultiLineChart(series, '行业结构：人均消费', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'kg/人'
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

  // B8: 月度价格指数
  const b8Option = computed(() => {
    const d = props.data
    if (!d) return null
    const ms = d.monthlySummaryData
    const keys = ['IGMAG', 'Novillos', 'Novillitos', 'Vacas', 'Vaquillonas', 'Toros', 'MEJ']
    const series = buildPriceSeries(ms, 'Periodo', keys, {
      IGMAG: 'MAG价格指数',
      Novillos: '阉公牛',
      Novillitos: '小阉公牛',
      Vacas: '母牛',
      Vaquillonas: '青年母牛',
      Toros: '公牛',
      MEJ: '肉用幼牛'
    })
    if (!series.length) return null
    return buildMultiLineChart(series, 'MAG月度价格指数', {
      frequency: '月度',
      source: 'MAGyP',
      unit: 'ARS/kg / 指数'
    })
  })

  const chartCount = computed(() => {
    let n = 0
    if (b1aOption.value) n++
    if (b1bOption.value) n++
    if (b1cOption.value) n++
    if (b2Option.value) n++
    if (b3Option.value) n++
    if (b4Option.value) n++
    if (b6Option.value) n++
    if (b7aHembrasOption.value) n++
    if (b7aPerCapitaOption.value) n++
    if (b7bOption.value) n++
    if (b8Option.value) n++
    return n
  })
</script>
