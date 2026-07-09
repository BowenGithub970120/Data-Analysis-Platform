<template>
  <div class="cgv2-cs-downstream">
    <!-- 关键指标折线图（替代 KpiCards：直接展示后端时间序列） -->
    <CountryKeyMetricTrend
      v-if="keyMetricSeries.length > 0"
      :country-id="countryId"
      :series="keyMetricSeries"
      :loading="loading"
    />
    <!-- 卡片 1：PPI 肉牛价格指数 2014-2016=100 — 单图（Canada 专属，其他国家显示对应多线） -->
    <ChartTableCard
      v-if="countryId === 'canada' && ppiIndexSeries"
      title="PPI 肉牛价格指数（FAO Canada，2014-2016=100）"
      :option="ppiIndexOption"
      :meta="faoPpiMeta"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 2：PPI 肉牛本币 vs 美元 同图对比（年度数据，xAxis 自动对齐到年） -->
    <ChartTableCard
      v-if="countryId === 'canada' && cadUsdOption && cadSeries && usdSeries"
      title="PPI 肉牛本币/美元价格（FAO Canada，CAD/吨 vs USD/吨）"
      :option="cadUsdOption"
      :meta="faoPpiMeta"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 4（非 Canada）：基础分类价格多线 -->
    <ChartTableCard
      v-if="countryId !== 'canada' && data.price.multiLine.length > 0"
      :title="multiLineTitle"
      :option="multiLineOption"
      :meta="data.price.multiLineMeta"
      :loading="loading"
      height="360px"
    />
    <div v-else-if="countryId !== 'canada'" class="cgv2-cs-downstream__empty-cell">
      <CountryEmptyState
        variant="source-uncovered"
        :meta="{ country: countryId, section: 'downstream', field: 'price.multiLine' }"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryDownstreamSection — 下游段（价格与期货）
   * CountryKeyMetricTrend + 基础图（价格多线）
   * + Canada 专属：FAO PPI 肉牛 — 3 张独立折线图（指数 / 本币 / 美元）
   * 改动：删除"分类按头价值（多指标）"重复图（4 条线全画在一起，重复且难读）
   * 改动：删除"双轴对比图"（CAD 与 USD 单位差 1.4 倍，没必要双轴）
   * 改动：每张图独立一个指标 → 清晰可读
   */
  defineOptions({ name: 'CountryDownstreamSection' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import type { PriceSeries } from '@/types/cattle-global'
  import CountryKeyMetricTrend from './CountryKeyMetricTrend.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<CountrySectionProps>()

  // 关键指标折线数据（来自 KPI sparkline）
  const keyMetricSeries = computed<PriceSeries[]>(() => {
    const out: PriceSeries[] = []
    for (const k of props.data.overview.kpis) {
      if (k.sparkline && k.sparkline.length >= 2) {
        out.push({
          name: k.label,
          data: k.sparkline,
          unit: k.unit,
          source: k.source || 'INAC'
        } as PriceSeries)
      }
    }
    return out
  })

  // 下游价格系列名翻译
  const MULTILINE_LABEL_MAP: Record<string, string> = {
    'Boi Gordo CEPEA/ESALQ': '育肥牛 CEPEA/ESALQ',
    Bezerro: '犊牛',
    Novilho: '小公牛',
    Vaca: '母牛',
    TERNERO: '犊牛',
    NOVILLOS: '阉牛 / 育肥牛',
    'Novillos gordos (En pie)': '育肥公牛（活体价）',
    'Novillos gordos (Cuarta balanza)': '育肥公牛（4 段称重）',
    'Vacas gordas (Cuarta balanza)': '育肥母牛（4 段称重）',
    'Vaca Media Res (En gancho de carniceria)': '母牛半胴（胴体价）',
    'Novillo Media Res (En gancho de carniceria)': '公牛半胴（胴体价）',
    'Corderos (En gancho)': '羊羔（胴体价）',
    'Meat and edible meat offal': '肉类及可食用杂碎',
    'Meat and meat preparations': '肉及肉制品',
    'Live animals': '活动物',
    'Live animals, animal products (01)': '活动物及动物产品 (01)',
    'Steers 35-65 percent Choice': '公牛 35-65% Choice',
    'Steers 65-80 percent Choice': '公牛 65-80% Choice',
    'Heifers: medium and large #1 450-500 pounds': '母牛 中大号 #1 450-500磅',
    'Heifers: medium and large #1 700-750 pounds': '母牛 中大号 #1 700-750磅'
  }

  function tMulti(s: string): string {
    return MULTILINE_LABEL_MAP[s] || s
  }

  // ── 非 Canada：基础分类价格多线 ──
  const multiLineOption = computed(() => {
    const data = props.data.price.multiLine.map((s) => ({
      name: tMulti(s.name),
      data: s.data,
      unit: s.unit
    }))
    return buildMultiLineChart(data, '分类价格对比')
  })

  const multiLineTitle = computed(() => {
    switch (props.countryId) {
      case 'uruguay':
        return '分类价格对比（乌拉圭 INAC，USD/kg）'
      case 'brazil':
        return '分类价格对比（巴西 CEPEA，BRL/arroba）'
      case 'argentina':
        return '分类价格对比（阿根廷 MAGyP，ARS/kg & USD/kg）'
      case 'usa':
        return '分类价格对比（美国 USDA Cattle，USD/cwt）'
      case 'australia':
        return '分类价格对比（澳洲 MLA 出口价格指数，Index）'
      default:
        return '分类价格对比'
    }
  })

  // ── Canada 专属：FAO PPI 肉牛 3 张独立折线图 ──
  const findSeries = (name: string) =>
    props.data.price.multiLine.find((s) => s.name === name)

  const ppiIndexSeries = computed<PriceSeries | undefined>(() =>
    findSeries('PPI 肉牛 (2014-2016=100)')
  )
  const cadSeries = computed<PriceSeries | undefined>(() =>
    findSeries('PPI 肉牛 (CAD/吨)')
  )
  const usdSeries = computed<PriceSeries | undefined>(() =>
    findSeries('PPI 肉牛 (USD/吨)')
  )

  // 图1：PPI 肉牛价格指数单图（1991-2025 完整）
  const ppiIndexOption = computed(() => {
    if (!ppiIndexSeries.value) return {}
    return buildMultiLineChart(
      [{ name: 'PPI 肉牛 (2014-2016=100)', data: ppiIndexSeries.value.data, unit: 'Index' }],
      'PPI 肉牛价格指数'
    )
  })

  // 图2：CAD/吨 + USD/吨 合并折线图（都是年度 FAO 数据，单位不同但趋势可比）
  // 用 multiLine 同图对比，xAxis 自动按年度对齐
  const cadUsdOption = computed(() => {
    if (!cadSeries.value || !usdSeries.value) return {}
    return buildMultiLineChart(
      [
        { name: 'PPI 肉牛 (CAD/吨)', data: cadSeries.value.data, unit: 'CAD/吨' },
        { name: 'PPI 肉牛 (USD/吨)', data: usdSeries.value.data, unit: 'USD/吨' }
      ],
      'PPI 肉牛本币/美元价格（FAO Canada）'
    )
  })

  const faoPpiMeta = { frequency: '年度', source: 'FAO', unit: '多指标' }
</script>

<style scoped lang="scss">
  .cgv2-cs-downstream {
    // CRITICAL: contents 让子卡片直接进入父 grid，不影响 2 列布局
    display: contents;
  }

  .cgv2-cs-downstream__empty-cell {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
