<template>
  <ChainSection
    chain="midstream"
    title="中游 — 屠宰与生产"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="b1aOption"
      title="全国屠宰量"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '头' }"
      :option="b1aOption"
      height="360px"
    />
    <ChartTableCard
      v-if="b1bOption"
      title="全国产量 + 同比变化率"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '千吨 / %' }"
      :option="b1bOption"
      height="400px"
    />
    <ChartTableCard
      v-if="b1cOption"
      title="全国胴体重"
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
    <!-- B7a 行业结构：母牛占比 -->
    <ChartTableCard
      v-if="b7aHembrasOption"
      title="行业结构：母牛占比"
      :meta="{ frequency: '月度', source: 'MAGyP', unit: '%' }"
      :option="b7aHembrasOption"
      height="380px"
    />
    <ChartTableCard
      v-if="b3Option"
      title="平均胴体重历史"
      :meta="{ frequency: '月度', source: 'IPCVA', unit: 'kg/头' }"
      :option="b3Option"
      height="300px"
    />
    <!-- B4: 产量变化趋势（ipcva_production） -->
    <ChartTableCard
      v-if="b4Option"
      title="产量变化趋势"
      :meta="{ frequency: '月度', source: 'IPCVA', unit: '变幅 / 头' }"
      :option="b4Option"
      height="360px"
    >
      <template #actions>
        <div v-if="b4Indicator" class="production-indicator">
          <span class="indicator-label">最新统计总头数：</span>
          <span class="indicator-value">{{ b4Indicator }}</span>
        </div>
      </template>
    </ChartTableCard>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'ArgentinaMidstream' })

  import { ref, computed } from 'vue'
  import type { ChartMeta, PriceSeries } from '@/types/cattle-global'
  import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'
  import { buildPriceSeries } from '@/utils/cattle-global/argentina-data'
  import { SLAUGHTER_LABELS } from '@/utils/cattle-global/argentina-labels'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import {
    buildMultiLineChart,
    buildStackedLineChart,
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

  // B4: 产量变化趋势（ipcva_production）
  const b4Option = computed(() => {
    const d = props.data
    if (!d) return null
    const pd = d.ipcvaProductionData
    const timeArrRaw: unknown[] = pd['period'] || []
    const timeArr: string[] = timeArrRaw.map((t: unknown) => String(t ?? ''))
    if (!timeArr.length) return null

    const variacion = pd['variacion_produccion'] || []
    const validIdx = timeArr.map((_, i) => i).filter((i) => !isNaN(variacion[i]))
    if (!validIdx.length) return null

    const series: PriceSeries[] = [
      {
        name: '产量变化量',
        data: validIdx
          .map((i) => ({ date: timeArr[i], value: variacion[i] }))
          .filter((p) => !isNaN(p.value)),
        unit: '变幅'
      }
    ]
    return buildMultiLineChart(series, '产量变化趋势', {
      frequency: '月度',
      source: 'IPCVA',
      unit: '变幅'
    })
  })

  /** B4 指标卡：最新统计总头数 */
  const b4Indicator = computed(() => {
    const d = props.data
    if (!d) return null
    const pd = d.ipcvaProductionData
    const participacion = pd['participacion_categoria_total'] || []
    // 取最后一个非NaN值
    for (let i = participacion.length - 1; i >= 0; i--) {
      if (!isNaN(participacion[i])) {
        return Number(participacion[i]).toLocaleString('en-US') + ' 头'
      }
    }
    return null
  })

  // DUAL_AXIS_IMPORT_REMOVED: b6/b7b 已移入 ArgentinaBeefPriceSection / ArgentinaTradeSection
  // B7a: 行业结构（母牛占比，%）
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

  // B7b 已移入 ArgentinaTradeSection

  const chartCount = computed(() => {
    let n = 0
    if (b1aOption.value) n++
    if (b1bOption.value) n++
    if (b1cOption.value) n++
    if (b2Option.value) n++
    if (b3Option.value) n++
    if (b4Option.value) n++
    if (b7aHembrasOption.value) n++
    return n
  })
</script>
