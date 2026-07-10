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
      :meta="{ frequency: '年度', source: 'FAO', unit: 'Index' }"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 2：PPI 肉牛本币 vs 美元 — 按 unit 分组 -->
    <template v-if="countryId === 'canada' && Object.keys(cadUsdUnitGroups).length > 0">
      <ChartTableCard
        v-for="(group, unit) in cadUsdUnitGroups"
        v-show="group.length > 0"
        :key="unit"
        :title="`PPI 肉牛价格（FAO Canada，${unit}）`"
        :option="cadUsdGroupOptions.get(unit)"
        :meta="{ frequency: '年度', source: 'FAO', unit }"
        :loading="loading"
        height="360px"
      />
    </template>
    <!-- 卡片 4（非 Canada）：基础分类价格多线 — 按 unit 分组 -->
    <template v-if="countryId !== 'canada' && Object.keys(multiLineUnitGroups).length > 0">
      <ChartTableCard
        v-for="(group, unit) in multiLineUnitGroups"
        v-show="group.length > 0"
        :key="unit"
        :title="`分类价格对比 (${unit})`"
        :option="multiLineGroupOptions.get(unit)"
        :meta="{ ...data.price.multiLineMeta, unit }"
        :loading="loading"
        height="360px"
      />
    </template>
    <div v-else-if="countryId !== 'canada'" class="cgv2-cs-downstream__empty-cell">
      <CountryEmptyState
        :variant="downstreamEmptyVariant"
        :meta="{ country: countryId, section: 'downstream', field: 'price.multiLine' }"
      />
    </div>

    <!-- ═══════════════════════════════════════════════════════════════ -->
    <!-- USA 专属：extended 数据字段图表（下游：奶业 + 肉类产量） -->
    <!-- ═══════════════════════════════════════════════════════════════ -->

    <!-- USA D1：奶业年度多指标（usda_dairy_annual） — 按 unit 分组 -->
    <template v-if="data?.extended?.dairyAnnual?.length">
      <ChartTableCard
        v-for="(group, unit) in dairyAnnualUnitGroups"
        v-show="group.length > 0"
        :key="`d1-${unit}`"
        :title="`USA 奶业年度（${unit}）`"
        :option="dairyAnnualGroupOptions.get(unit)"
        :meta="{ ...usaDairyMeta, unit }"
        :loading="loading"
        height="360px"
      />
    </template>

    <!-- USA D2：50 州奶用母牛（usda_dairy_cows_state）堆叠柱状图 -->
    <ChartTableCard
      v-if="data?.extended?.dairyByState?.length"
      title="USA 50 州奶用母牛存栏（按州堆叠）"
      :option="usaDairyByStateOption"
      :meta="usaDairyMeta"
      :loading="loading"
      height="400px"
    />

    <!-- USA D3：奶品供给多线（usda_dairy_milk_supply + usda_dairy_product_supply） -->
    <ChartTableCard
      v-if="data?.extended?.dairySupply?.length"
      title="USA 奶品供给多指标"
      :option="usaDairySupplyOption"
      :meta="usaDairyMeta"
      :loading="loading"
      height="360px"
    />

    <!-- USA D4：奶业多指标（usda_dairy_milk_prod） — 按 unit 分组 -->
    <template v-if="data?.extended?.dairyMilkProd?.length">
      <ChartTableCard
        v-for="(group, unit) in dairyMilkProdUnitGroups"
        v-show="group.length > 0"
        :key="`d4-${unit}`"
        :title="`USA 奶业生产（${unit}）`"
        :option="dairyMilkProdGroupOptions.get(unit)"
        :meta="{ ...usaDairyMeta, unit }"
        :loading="loading"
        height="360px"
      />
    </template>

    <!-- USA D5：奶业状况（usda_dairy_situation） — 按 (category, dataItem) 组合分组 -->
    <template v-if="data?.extended?.dairySituation?.length">
      <ChartTableCard
        v-for="(group, key) in dairySituationGroups"
        v-show="group.length > 0"
        :key="`d5-${key}`"
        :title="`USA 奶业状况：${key}`"
        :option="dairySituationGroupOptions.get(key)"
        :meta="{ ...usaDairyMeta, unit: '数量' }"
        :loading="loading"
        height="400px"
      />
    </template>

    <!-- USA D6：各州肉类产量（usda_meat_supply — 当前仅澳洲有数据，USA 预留） -->
    <ChartTableCard
      v-if="data?.extended?.stateMeatProd?.length"
      title="USA 各州肉类产量（按州堆叠）"
      :option="usaStateMeatProdOption"
      :meta="usaMeatMeta"
      :loading="loading"
      height="400px"
    />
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
  import { buildMultiLineChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
  import { MIDSTREAM_LABELS } from '@/utils/cattle-global/midstream-labels'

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

  const hasMultiLine = computed(() => props.data.price.multiLine.length > 0)
  // 非 Canada 国家若无价格数据，EU/NZ 是设计上无独立采集计划，其他国家是采集失败
  const downstreamEmptyVariant = computed<'source-uncovered' | 'db-missing' | 'no-plan'>(() =>
    props.countryId === 'europe' || props.countryId === 'new_zealand' ? 'no-plan' : 'db-missing'
  )

  // ── 非 Canada：基础分类价格多线 — 按 unit 分组 ──
  const multiLineUnitGroups = computed(() => {
    const groups: Record<string, PriceSeries[]> = {}
    for (const s of props.data.price.multiLine) {
      const unit = s.unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(s)
    }
    return groups
  })

  const multiLineGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(multiLineUnitGroups.value)) {
      if (group.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            group.map((s) => ({ name: tMulti(s.name), data: s.data, unit: s.unit })),
            `分类价格对比 (${unit})`
          )
        )
      }
    }
    return map
  })

  // ── Canada 专属：FAO PPI 肉牛 按 unit 分组 ──
  const findSeries = (name: string) => props.data.price.multiLine.find((s) => s.name === name)

  const ppiIndexSeries = computed<PriceSeries | undefined>(() =>
    findSeries('PPI 肉牛 (2014-2016=100)')
  )

  // 图1：PPI 肉牛价格指数单图（1991-2025 完整）
  const ppiIndexOption = computed(() => {
    if (!ppiIndexSeries.value) return {}
    return buildMultiLineChart(
      [{ name: 'PPI 肉牛 (2014-2016=100)', data: ppiIndexSeries.value.data, unit: 'Index' }],
      'PPI 肉牛价格指数'
    )
  })

  // 图2：CAD/吨 + USD/吨 按 unit 分组
  const cadUsdUnitGroups = computed(() => {
    const groups: Record<string, PriceSeries[]> = {}
    const cad = findSeries('PPI 肉牛 (CAD/吨)')
    const usd = findSeries('PPI 肉牛 (USD/吨)')
    for (const s of [cad, usd]) {
      if (!s) continue
      const unit = s.unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(s)
    }
    return groups
  })

  const cadUsdGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(cadUsdUnitGroups.value)) {
      if (group.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            group.map((s) => ({ name: s.name, data: s.data, unit: s.unit })),
            `PPI 肉牛价格（FAO Canada，${unit}）`
          )
        )
      }
    }
    return map
  })

  // ═══════════════════════════════════════════════════════════════════
  // USA 专属：extended 数据字段图表计算
  // ═══════════════════════════════════════════════════════════════════

  /** 翻译 helper（复用 MIDSTREAM_LABELS） */
  const t = (s: string): string => MIDSTREAM_LABELS[s] || s

  /** groupBy helper：将数组按 key 分组，提取 value */
  function groupBy<K extends string, T, V>(
    arr: T[],
    key: (x: T) => K,
    val: (x: T) => V
  ): Map<K, V[]> {
    const m = new Map<K, V[]>()
    for (const x of arr) {
      const k = key(x)
      if (!m.has(k)) m.set(k, [])
      m.get(k)!.push(val(x))
    }
    return m
  }

  /** USA 奶业元数据 */
  const usaDairyMeta = { frequency: '年度', source: 'USDA', unit: '多单位' }
  const usaMeatMeta = { frequency: '年度', source: 'USDA', unit: '吨' }

  // ── D1：奶业年度多指标 — 按 unit 分组 ──
  const dairyAnnualUnitGroups = computed(() => {
    const groups: Record<string, typeof props.data.extended.dairyAnnual> = {}
    for (const r of props.data.extended.dairyAnnual) {
      const unit = (r as any).unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(r)
    }
    return groups
  })

  const dairyAnnualGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(dairyAnnualUnitGroups.value)) {
      const m = groupBy(
        group,
        (r) => t(r.dataItem),
        (r) => ({ date: r.date, value: r.value })
      )
      const series: PriceSeries[] = []
      for (const [k, dd] of m) series.push({ name: k, data: dd, unit })
      map.set(unit, buildMultiLineChart(series, `USA 奶业年度（${unit}）`))
    }
    return map
  })

  // ── D2：50 州奶用母牛（堆叠柱状图）──
  const usaDairyByStateOption = computed(() => {
    const items = props.data.extended.dairyByState
    if (!items.length) return {}
    const m: Record<string, Record<string, number>> = {}
    for (const r of items) {
      m[r.date] ||= {}
      m[r.date][t(r.state)] = (m[r.date][t(r.state)] || 0) + r.value
    }
    return buildStackedBarChart(
      Object.entries(m).map(([date, categories]) => ({ date, categories })),
      { frequency: '年度', source: 'USDA', unit: '千头' }
    )
  })

  // ── D3：奶品供给多线 ──
  const usaDairySupplyOption = computed(() => {
    const items = props.data.extended.dairySupply
    if (!items.length) return {}
    return buildMultiLineChart(
      items.map((s) => ({ name: t(s.name), data: s.data, unit: '数量' })),
      'USA 奶品供给多指标'
    )
  })

  // ── D4：奶业多指标（dairyMilkProd） — 按 unit 分组 ──
  const dairyMilkProdUnitGroups = computed(() => {
    const groups: Record<string, typeof props.data.extended.dairyMilkProd> = {}
    for (const r of props.data.extended.dairyMilkProd) {
      const unit = (r as any).unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(r)
    }
    return groups
  })

  const dairyMilkProdGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(dairyMilkProdUnitGroups.value)) {
      const m = groupBy(
        group,
        (r) => t(r.dataItem),
        (r) => ({ date: r.date, value: r.value })
      )
      const series: PriceSeries[] = []
      for (const [k, dd] of m) series.push({ name: k, data: dd, unit })
      map.set(unit, buildMultiLineChart(series, `USA 奶业生产（${unit}）`))
    }
    return map
  })

  // ── D5：奶业状况（dairySituation） — 按 (category, dataItem) 组合分组，每组一张图 ──
  const dairySituationGroups = computed(() => {
    const groups: Record<string, typeof props.data.extended.dairySituation> = {}
    for (const r of props.data.extended.dairySituation) {
      const key = `${t(r.category)} / ${t(r.dataItem)}`
      if (!groups[key]) groups[key] = []
      groups[key].push(r)
    }
    return groups
  })

  const dairySituationGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [key, group] of Object.entries(dairySituationGroups.value)) {
      const series: PriceSeries[] = [
        {
          name: key,
          data: group.map((r) => ({ date: r.date, value: r.value })),
          unit: (group[0] as any).unit || '数量'
        }
      ]
      map.set(key, buildMultiLineChart(series, `USA 奶业状况：${key}`))
    }
    return map
  })

  // ── D6：各州肉类产量（当前仅澳洲有数据，USA 预留）──
  const usaStateMeatProdOption = computed(() => {
    const items = props.data.extended.stateMeatProd
    if (!items.length) return {}
    const m: Record<string, Record<string, number>> = {}
    for (const r of items) {
      m[r.date] ||= {}
      m[r.date][t(r.state)] = (m[r.date][t(r.state)] || 0) + r.value
    }
    return buildStackedBarChart(
      Object.entries(m).map(([date, categories]) => ({ date, categories })),
      { frequency: '年度', source: 'USDA', unit: '吨' }
    )
  })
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
