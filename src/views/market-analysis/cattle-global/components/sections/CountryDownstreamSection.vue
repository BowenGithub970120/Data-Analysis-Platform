<template>
  <div v-if="embedded" class="cgv2-cs-downstream">
    <!-- 卡片 1：PPI 肉牛价格指数 2014-2016=100 — 单图（Canada 专属，其他国家显示对应多线） -->
    <ChartTableCard
      v-if="countryId === 'canada' && ppiIndexSeries"
      title="PPI 肉牛价格指数"
      :option="ppiIndexOption"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'Index' }"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 2：PPI 肉牛本币 + 美元 — 双轴合并图 -->
    <ChartTableCard
      v-if="countryId === 'canada' && cadUsdDualOption"
      title="PPI 肉牛价格"
      :option="cadUsdDualOption"
      :meta="{ frequency: '月度', source: 'StatCan', unit: '' }"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 4（非 Canada）：基础分类价格多线 — 按 unit 分组（NZ/EU 无独立采集计划，不显示） -->
    <template
      v-if="
        countryId !== 'canada' &&
        countryId !== 'new_zealand' &&
        countryId !== 'europe' &&
        Object.values(multiLineUnitGroups).filter((g) => g.length > 0).length > 0
      "
    >
      <template v-for="(group, unit) in multiLineUnitGroups">
        <ChartTableCard
          v-if="group.length > 0"
          :key="unit"
          :title="`分类价格对比`"
          :option="multiLineGroupOptions.get(unit)"
          :meta="{ ...data.price.multiLineMeta, unit }"
          :loading="loading"
          height="360px"
        />
      </template>
    </template>
    <div v-else-if="false" class="cgv2-cs-downstream__empty-cell">
      <CountryEmptyState
        :variant="downstreamEmptyVariant"
        :meta="{ country: countryId, section: 'downstream', field: 'price.multiLine' }"
      />
    </div>

    <!-- ═══════════════════════════════════════════════════════════════ -->
    <!-- USA 专属：extended 数据字段图表（下游：奶业 + 肉类产量） -->
    <!-- ═══════════════════════════════════════════════════════════════ -->

    <!-- USA D1：奶业年度多指标（usda_dairy_annual）— 按 unit 分组 -->
    <template
      v-if="data?.extended?.dairyAnnual?.length && Object.keys(usaDairyAnnualGroups).length > 0"
    >
      <ChartTableCard
        v-for="(group, unit) in usaDairyAnnualGroups"
        :key="unit"
        :title="usaDairyAnnualTitles.get(unit) || `USA 奶业年度指标`"
        :option="usaDairyAnnualGroupOptions.get(unit)"
        :meta="usaDairyMeta"
        :loading="loading"
        height="360px"
      />
    </template>

    <!-- USA D2：50 州奶用母牛（usda_dairy_cows_state）堆叠柱状图 (关联市场标注) -->
    <ChartTableCard
      v-if="data?.extended?.dairyByState?.length"
      title="关联市场：奶业 — 50 州奶用母牛存栏（按州堆叠）"
      :option="usaDairyByStateOption"
      :meta="usaDairyMeta"
      :loading="loading"
      height="400px"
    />

    <!-- USA D3：奶品供给多线（usda_dairy_milk_supply + usda_dairy_product_supply） (关联市场标注) -->
    <ChartTableCard
      v-if="data?.extended?.dairySupply?.length"
      title="关联市场：奶业 — 奶品供给多指标"
      :option="usaDairySupplyOption"
      :meta="usaDairyMeta"
      :loading="loading"
      height="360px"
    />

    <!-- USA D4/D5 已删除：与中游 A5(USA 奶业生产) 和 A6(USA 奶业状况) 重复 -->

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
  <ChainSection
    v-else
    chain="downstream"
    :title="chainTitle || '下游 · 消费与价格'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-downstream">
      <!-- 卡片 1：PPI 肉牛价格指数 2014-2016=100 — 单图（Canada 专属，其他国家显示对应多线） -->
      <ChartTableCard
        v-if="countryId === 'canada' && ppiIndexSeries"
        title="PPI 肉牛价格指数"
        :option="ppiIndexOption"
        :meta="{ frequency: '年度', source: 'FAO', unit: 'Index' }"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 2：PPI 肉牛本币 + 美元 — 双轴合并图 -->
      <ChartTableCard
        v-if="countryId === 'canada' && cadUsdDualOption"
        title="PPI 肉牛价格"
        :option="cadUsdDualOption"
        :meta="{ frequency: '月度', source: 'StatCan', unit: '' }"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 4（非 Canada）：基础分类价格多线 — 按 unit 分组（NZ/EU 无独立采集计划，不显示） -->
      <template
        v-if="
          countryId !== 'canada' &&
          countryId !== 'new_zealand' &&
          countryId !== 'europe' &&
          Object.values(multiLineUnitGroups).filter((g) => g.length > 0).length > 0
        "
      >
        <template v-for="(group, unit) in multiLineUnitGroups">
          <ChartTableCard
            v-if="group.length > 0"
            :key="unit"
            :title="`分类价格对比`"
            :option="multiLineGroupOptions.get(unit)"
            :meta="{ ...data.price.multiLineMeta, unit }"
            :loading="loading"
            height="360px"
          />
        </template>
      </template>
      <div v-else-if="false" class="cgv2-cs-downstream__empty-cell">
        <CountryEmptyState
          :variant="downstreamEmptyVariant"
          :meta="{ country: countryId, section: 'downstream', field: 'price.multiLine' }"
        />
      </div>

      <!-- ═══════════════════════════════════════════════════════════════ -->
      <!-- USA 专属：extended 数据字段图表（下游：奶业 + 肉类产量） -->
      <!-- ═══════════════════════════════════════════════════════════════ -->

      <!-- USA D1：奶业年度多指标（usda_dairy_annual）— 按 unit 分组 -->
      <template
        v-if="data?.extended?.dairyAnnual?.length && Object.keys(usaDairyAnnualGroups).length > 0"
      >
        <ChartTableCard
          v-for="(group, unit) in usaDairyAnnualGroups"
          :key="unit"
          :title="usaDairyAnnualTitles.get(unit) || `USA 奶业年度指标`"
          :option="usaDairyAnnualGroupOptions.get(unit)"
          :meta="usaDairyMeta"
          :loading="loading"
          height="360px"
        />
      </template>

      <!-- USA D2：50 州奶用母牛（usda_dairy_cows_state）堆叠柱状图 (关联市场标注) -->
      <ChartTableCard
        v-if="data?.extended?.dairyByState?.length"
        title="关联市场：奶业 — 50 州奶用母牛存栏（按州堆叠）"
        :option="usaDairyByStateOption"
        :meta="usaDairyMeta"
        :loading="loading"
        height="400px"
      />

      <!-- USA D3：奶品供给多线（usda_dairy_milk_supply + usda_dairy_product_supply） (关联市场标注) -->
      <ChartTableCard
        v-if="data?.extended?.dairySupply?.length"
        title="关联市场：奶业 — 奶品供给多指标"
        :option="usaDairySupplyOption"
        :meta="usaDairyMeta"
        :loading="loading"
        height="360px"
      />

      <!-- USA D4/D5 已删除：与中游 A5(USA 奶业生产) 和 A6(USA 奶业状况) 重复 -->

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
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * CountryDownstreamSection — 下游段（价格与期货）
   * 基础图（价格多线）
   * + Canada 专属：FAO PPI 肉牛 — 3 张独立折线图（指数 / 本币 / 美元）
   * 改动：删除"分类按头价值（多指标）"重复图（4 条线全画在一起，重复且难读）
   * 改动：删除"双轴对比图"（CAD 与 USD 单位差 1.4 倍，没必要双轴）
   * 改动：每张图独立一个指标 → 清晰可读
   */
  defineOptions({ name: 'CountryDownstreamSection' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import type { PriceSeries } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildMultiLineChart, buildStackedBarChart } from '@/utils/cattle-global/echarts-builder'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import {
    MIDSTREAM_LABELS,
    DAIRY_ANNUAL_LABELS,
    DAIRY_ANNUAL_UNITS,
    DAIRY_SUPPLY_LABELS
  } from '@/utils/cattle-global/midstream-labels'

  const props = defineProps<
    CountrySectionProps & { open: boolean; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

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
    'Heifers: medium and large #1 700-750 pounds': '母牛 中大号 #1 700-750磅',
    'Terneros (En pie)': '犊牛（活体价）',
    'Toros (En pie)': '公牛（活体价）',
    'Vaquillonas (En pie)': '青年母牛（活体价）',
    'Terneros (Cuarta balanza)': '犊牛（4段称重）',
    'Toros (Cuarta balanza)': '公牛（4段称重）',
    'Vaquillonas (Cuarta balanza)': '青年母牛（4段称重）'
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
            props.countryId === 'australia' ? '分类价格对比' : `分类价格对比`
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

  // 图2：PPI 肉牛 CAD + USD 双轴图
  const cadUsdDualOption = computed(() => {
    const cad = findSeries('PPI 肉牛 (CAD/吨)')
    const usd = findSeries('PPI 肉牛 (USD/吨)')
    if (!cad && !usd) return null

    const xData = [
      ...new Set([...(cad?.data.map((d) => d.date) ?? []), ...(usd?.data.map((d) => d.date) ?? [])])
    ].sort()

    const series: any[] = []
    const yAxis: any[] = []

    if (cad) {
      const dataMap = new Map(cad.data.map((d) => [d.date, d.value]))
      series.push({
        name: 'CAD/吨',
        type: 'line',
        data: xData.map((d) => dataMap.get(d) ?? null),
        smooth: true,
        symbol: 'none',
        yAxisIndex: 0
      })
      yAxis.push({ type: 'value', name: 'CAD/吨', nameTextStyle: { fontSize: 12 } })
    }

    if (usd) {
      const dataMap = new Map(usd.data.map((d) => [d.date, d.value]))
      series.push({
        name: 'USD/吨',
        type: 'line',
        data: xData.map((d) => dataMap.get(d) ?? null),
        smooth: true,
        symbol: 'none',
        yAxisIndex: cad ? 1 : 0
      })
      yAxis.push({ type: 'value', name: 'USD/吨', nameTextStyle: { fontSize: 12 } })
    }

    return {
      tooltip: {
        trigger: 'axis',
        formatter: makeTooltipFormatter(xData)
      },
      legend: { top: 10, data: series.map((s) => s.name) },
      grid: {
        left: '3%',
        right: cad && usd ? '8%' : '3%',
        bottom: '3%',
        top: 60,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: xData,
        boundaryGap: false,
        axisLabel: {
          formatter: (value: string) => formatXAxisDate(value, xData)
        }
      },
      yAxis,
      series
    }
  })

  // ═══════════════════════════════════════════════════════════════════
  // USA 专属：extended 数据字段图表计算
  // ═══════════════════════════════════════════════════════════════════

  /** 翻译 helper（MIDSTREAM_LABELS → DAIRY_ANNUAL_LABELS → DAIRY_SUPPLY_LABELS fallthrough） */
  const t = (s: string): string =>
    MIDSTREAM_LABELS[s] || DAIRY_ANNUAL_LABELS[s] || DAIRY_SUPPLY_LABELS[s] || s

  /** USA 奶业元数据 */
  const usaDairyMeta = { frequency: '年度', source: 'USDA', unit: '' }
  const usaMeatMeta = { frequency: '年度', source: 'USDA', unit: '吨' }

  // ── D1：奶业年度多指标 — 按 unit 分组 ──
  const usaDairyAnnualGroups = computed(() => {
    const items = props.data.extended.dairyAnnual
    if (!items.length)
      return {} as Record<string, { name: string; data: { date: string; value: number }[] }[]>
    const groups = new Map<string, Map<string, { date: string; value: number }[]>>()
    for (const r of items) {
      const rawUnit = (r as any).unit || '未知单位'
      const unit = DAIRY_ANNUAL_UNITS[rawUnit] || rawUnit
      if (!groups.has(unit)) groups.set(unit, new Map())
      const unitMap = groups.get(unit)!
      const key = t(r.dataItem)
      if (!unitMap.has(key)) unitMap.set(key, [])
      unitMap.get(key)!.push({ date: r.date, value: r.value })
    }
    const result: Record<string, { name: string; data: { date: string; value: number }[] }[]> = {}
    for (const [unit, unitMap] of groups) {
      result[unit] = []
      for (const [name, data] of unitMap) {
        result[unit].push({ name, data })
      }
    }
    return result
  })

  /** 映射 unit → category（取该 unit 组内第一个非空 category） */
  const usaDairyAnnualUnitCategories = computed(() => {
    const items = props.data.extended.dairyAnnual
    const map = new Map<string, string>()
    for (const r of items) {
      const rawUnit = (r as any).unit || '未知单位'
      const unit = DAIRY_ANNUAL_UNITS[rawUnit] || rawUnit
      if (!map.has(unit)) {
        const cat = (r as any).category || ''
        map.set(unit, cat)
      }
    }
    return map
  })

  /** USDA category → 图表标题映射（v2：标注「关联市场：奶业→牛肉传导」） */
  const CATEGORY_TITLES: Record<string, string> = {
    'Production indicators': '关联市场：奶业 — 生产指标',
    'Milk and feed price indicators': '关联市场：奶业 — 奶价与饲料指标',
    'Dairy cow indicators': '关联市场：奶业 — 奶牛指标',
    'January 1 inventory': '关联市场：奶业 — 1月1日存栏',
    'Other indicators': '关联市场：奶业 — 其他指标'
  }

  /** 按 unit 分组的图表标题（基于 category 映射） */
  const usaDairyAnnualTitles = computed(() => {
    const map = new Map<string, string>()
    for (const unit of Object.keys(usaDairyAnnualGroups.value)) {
      const cat = usaDairyAnnualUnitCategories.value.get(unit) || ''
      map.set(unit, CATEGORY_TITLES[cat] || `USA 奶业 — ${unit}`)
    }
    return map
  })

  const usaDairyAnnualGroupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, series] of Object.entries(usaDairyAnnualGroups.value)) {
      if (series.length > 0) {
        map.set(
          unit,
          buildMultiLineChart(
            series.map((s) => ({ name: s.name, data: s.data, unit: unit })),
            `USA 奶业年度指标（${unit}）`
          )
        )
      }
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
      items.map((s) => ({ name: t(s.name), data: s.data, unit: '' })),
      'USA 奶品供给多指标'
    )
  })

  // ── D4/D5 已删除：与中游 A5(USA 奶业生产) 和 A6(USA 奶业状况) 重复 ──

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

  // 图表数量
  const chartCount = computed(() => {
    let n = 0
    if (props.countryId === 'canada' && ppiIndexSeries.value) n++
    if (props.countryId === 'canada' && cadUsdDualOption.value) n++
    if (
      props.countryId !== 'canada' &&
      props.countryId !== 'new_zealand' &&
      props.countryId !== 'europe'
    ) {
      n += Object.values(multiLineUnitGroups.value).filter((g) => g.length > 0).length
    }
    if (
      props.data?.extended?.dairyAnnual?.length &&
      Object.keys(usaDairyAnnualGroups.value).length > 0
    ) {
      n += Object.keys(usaDairyAnnualGroups.value).length
    }
    if (props.data?.extended?.dairyByState?.length) n++
    if (props.data?.extended?.dairySupply?.length) n++
    if (props.data?.extended?.stateMeatProd?.length) n++
    return n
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
