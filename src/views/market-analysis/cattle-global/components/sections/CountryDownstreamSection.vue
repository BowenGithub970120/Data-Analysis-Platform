<template>
  <div v-if="embedded" class="cgv2-cs-downstream">
    <!-- 卡片 1：PPI 肉牛价格指数 2014-2016=100 — 单图（Canada 专属，其他国家显示对应多线） -->
    <ChartTableCard
      v-if="countryId === 'canada' && ppiIndexSeries"
      title="PPI 肉牛价格指数"
      :option="ppiIndexOption"
      :meta="{ frequency: '年度', source: 'FAO', unit: '指数', updateFrequency: '每月15号左右' }"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 2：PPI 肉牛本币 + 美元 — 双轴合并图 -->
    <ChartTableCard
      v-if="countryId === 'canada' && cadUsdDualOption"
      title="PPI 肉牛价格"
      :option="cadUsdDualOption"
      :meta="{ frequency: '年度', source: 'FAO', unit: 'CAD/吨', updateFrequency: '每月15号左右' }"
      :loading="loading"
      height="360px"
    />
    <!-- 卡片 4（非 Canada）：基础分类价格多线 — 按 unit 分组（NZ 无独立采集计划，不显示） -->
    <template
      v-if="
        countryId !== 'canada' &&
        countryId !== 'new_zealand' &&
        Object.values(multiLineUnitGroups).filter((g) => g.length > 0).length > 0
      "
    >
      <template v-for="(group, unit) in multiLineUnitGroups">
        <ChartTableCard
          v-if="group.length > 0"
          :key="unit"
          :title="`分类价格对比`"
          :option="multiLineGroupOptions.get(unit)"
          :meta="{ ...data.price.multiLineMeta, unit, updateFrequency: '每月15号左右' }"
          :loading="loading"
          height="360px"
        />
      </template>
    </template>
    <div v-else-if="false" class="cgv2-cs-downstream__empty-cell">
      <CountryEmptyState
        :variant="downstreamEmptyVariant"
        :meta="{
          country: countryId,
          section: 'downstream',
          field: 'price.multiLine',
          updateFrequency: '每月15号左右'
        }"
      />
    </div>
    <!-- JP/KR 本国价格趋势 -->
    <ChartTableCard
      v-if="hasCountryPrices"
      :title="countryPricesTitle"
      :option="countryPricesOption"
      :meta="countryPricesMeta"
      :loading="loading"
      height="360px"
    />
    <!-- KR 韩牛等级分解（gradePrices） -->
    <ChartTableCard
      v-if="hasGradePrices"
      title="韩牛等级价格趋势"
      :option="gradePricesOption ?? {}"
      :meta="gradePricesMeta"
      :loading="loading"
      height="360px"
    />
    <!-- 日本 e-Stat 价格趋势 -->
    <ChartTableCard
      v-if="hasJapanEstatPrice"
      title="日本和牛枝肉价格趋势（e-Stat）"
      :option="japanEstatPriceOption"
      :meta="japanEstatPriceMeta"
      :loading="loading"
      height="360px"
    />
    <!-- 下游牛肉价格趋势（price.prices） -->
    <ChartTableCard
      v-if="hasPricePrices"
      title="下游牛肉价格趋势"
      :option="pricePricesOption ?? {}"
      :meta="pricePricesMeta"
      :loading="loading"
      height="360px"
    />
    <!-- K线图（price.ohlc） -->
    <ChartTableCard
      v-if="hasOHLC"
      title="牛肉价格 K 线图"
      :option="ohlcOption ?? {}"
      :meta="data.price.ohlcMeta"
      :loading="loading"
      height="400px"
    />
    <!-- 牛肉价格趋势（原月度热力图，改为折线趋势图） -->
    <ChartTableCard
      v-if="hasCalendarHeatmap"
      title="牛肉价格趋势"
      :option="calendarHeatmapOption ?? {}"
      :meta="data.price.calendarHeatmapMeta"
      :loading="loading"
      height="360px"
    />

    <!-- ═══════════════════════════════════════════════════════════════ -->
    <!-- USA 专属：extended 数据字段图表（下游：奶业 + 肉类产量） -->
    <!-- ═══════════════════════════════════════════════════════════════ -->

    <!-- USA 奶业合并图：下拉切换 8 合 1 -->
    <ChartTableCard
      v-if="usaDairySelectOptions.length > 0"
      :title="currentDairyEntry?.label || '关联市场：奶业'"
      :option="currentDairyEntry?.option || {}"
      :meta="currentDairyEntry?.meta || usaDairyMeta"
      :loading="loading"
      height="360px"
    >
      <template #title-extra>
        <el-select
          v-model="currentDairyChart"
          size="small"
          style="width: 200px"
          placeholder="选择奶业图表"
        >
          <el-option
            v-for="opt in usaDairySelectOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </template>
    </ChartTableCard>

    <!-- USA D4/D5 已删除：与中游 A5(USA 奶业生产) 和 A6(USA 奶业状况) 重复 -->

    <!-- AUS D6：澳大利亚各州牛肉产量（aus_meat_prod_v2，ABS 数据源） -->
    <ChartTableCard
      v-if="data?.extended?.stateMeatProd?.length"
      title="澳大利亚各州牛肉产量（按州堆叠）"
      :option="usaStateMeatProdOption"
      :meta="usaMeatMeta"
      :loading="loading"
      height="400px"
    />
    <!-- EU 专属：Agridata 牛肉胴体价格 — 按成员国多折线 -->
    <ChartTableCard
      v-if="countryId === 'europe' && agridataCarcassOption"
      title="EU 活牛价格（Young bulls，按成员国）"
      :option="agridataCarcassOption"
      :meta="{
        frequency: '周度',
        source: 'Agridata EU',
        unit: '€/100Kg',
        updateFrequency: '每周更新'
      }"
      :loading="loading"
      height="400px"
    />
    <!-- EU 专属：OECD EU-27 人均消费量 -->
    <ChartTableCard
      v-if="countryId === 'europe' && oecdConsumptionOption"
      title="EU-27 人均牛肉消费量"
      :option="oecdConsumptionOption"
      :meta="{
        frequency: '年度',
        source: 'OECD-FAO Agricultural Outlook',
        unit: 'KG/人',
        updateFrequency: '每月15号左右'
      }"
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
        :meta="{ frequency: '年度', source: 'FAO', unit: '指数', updateFrequency: '每月15号左右' }"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 2：PPI 肉牛本币 + 美元 — 双轴合并图 -->
      <ChartTableCard
        v-if="countryId === 'canada' && cadUsdDualOption"
        title="PPI 肉牛价格"
        :option="cadUsdDualOption"
        :meta="{
          frequency: '年度',
          source: 'FAO',
          unit: 'CAD/吨',
          updateFrequency: '每月15号左右'
        }"
        :loading="loading"
        height="360px"
      />
      <!-- 卡片 4（非 Canada）：基础分类价格多线 — 按 unit 分组（NZ 无独立采集计划，不显示） -->
      <template
        v-if="
          countryId !== 'canada' &&
          countryId !== 'new_zealand' &&
          Object.values(multiLineUnitGroups).filter((g) => g.length > 0).length > 0
        "
      >
        <template v-for="(group, unit) in multiLineUnitGroups">
          <ChartTableCard
            v-if="group.length > 0"
            :key="unit"
            :title="`分类价格对比`"
            :option="multiLineGroupOptions.get(unit)"
            :meta="{ ...data.price.multiLineMeta, unit, updateFrequency: '每月15号左右' }"
            :loading="loading"
            height="360px"
          />
        </template>
      </template>
      <div v-else-if="false" class="cgv2-cs-downstream__empty-cell">
        <CountryEmptyState
          :variant="downstreamEmptyVariant"
          :meta="{
            country: countryId,
            section: 'downstream',
            field: 'price.multiLine',
            updateFrequency: '每月15号左右'
          }"
        />
      </div>
      <!-- JP/KR 本国价格趋势 -->
      <ChartTableCard
        v-if="hasCountryPrices"
        :title="countryPricesTitle"
        :option="countryPricesOption"
        :meta="countryPricesMeta"
        :loading="loading"
        height="360px"
      />
      <!-- KR 韩牛等级分解（gradePrices） -->
      <ChartTableCard
        v-if="hasGradePrices"
        title="韩牛等级价格趋势"
        :option="gradePricesOption ?? {}"
        :meta="gradePricesMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 日本 e-Stat 价格趋势 -->
      <ChartTableCard
        v-if="hasJapanEstatPrice"
        title="日本和牛枝肉价格趋势（e-Stat）"
        :option="japanEstatPriceOption"
        :meta="japanEstatPriceMeta"
        :loading="loading"
        height="360px"
      />
      <!-- 下游牛肉价格趋势（price.prices） -->
      <ChartTableCard
        v-if="hasPricePrices"
        title="下游牛肉价格趋势"
        :option="pricePricesOption ?? {}"
        :meta="pricePricesMeta"
        :loading="loading"
        height="360px"
      />
      <!-- K线图（price.ohlc） -->
      <ChartTableCard
        v-if="hasOHLC"
        title="牛肉价格 K 线图"
        :option="ohlcOption ?? {}"
        :meta="data.price.ohlcMeta"
        :loading="loading"
        height="400px"
      />
      <!-- 牛肉价格趋势（原月度热力图，改为折线趋势图） -->
      <ChartTableCard
        v-if="hasCalendarHeatmap"
        title="牛肉价格趋势"
        :option="calendarHeatmapOption ?? {}"
        :meta="data.price.calendarHeatmapMeta"
        :loading="loading"
        height="360px"
      />

      <!-- ═══════════════════════════════════════════════════════════════ -->
      <!-- USA 专属：extended 数据字段图表（下游：奶业 + 肉类产量） -->
      <!-- ═══════════════════════════════════════════════════════════════ -->

      <!-- USA 奶业合并图：下拉切换 8 合 1 -->
      <ChartTableCard
        v-if="usaDairySelectOptions.length > 0"
        :title="currentDairyEntry?.label || '关联市场：奶业'"
        :option="currentDairyEntry?.option || {}"
        :meta="currentDairyEntry?.meta || usaDairyMeta"
        :loading="loading"
        height="360px"
      >
        <template #title-extra>
          <el-select
            v-model="currentDairyChart"
            size="small"
            style="width: 200px"
            placeholder="选择奶业图表"
          >
            <el-option
              v-for="opt in usaDairySelectOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </template>
      </ChartTableCard>

      <!-- USA D4/D5 已删除：与中游 A5(USA 奶业生产) 和 A6(USA 奶业状况) 重复 -->

      <!-- AUS D6：澳大利亚各州牛肉产量（aus_meat_prod_v2，ABS 数据源） -->
      <ChartTableCard
        v-if="data?.extended?.stateMeatProd?.length"
        title="澳大利亚各州牛肉产量（按州堆叠）"
        :option="usaStateMeatProdOption"
        :meta="usaMeatMeta"
        :loading="loading"
        height="400px"
      />
      <!-- EU 专属：Agridata 牛肉胴体价格 — 按成员国多折线 -->
      <ChartTableCard
        v-if="countryId === 'europe' && agridataCarcassOption"
        title="EU 活牛价格（Young bulls，按成员国）"
        :option="agridataCarcassOption"
        :meta="{
          frequency: '周度',
          source: 'Agridata EU',
          unit: '€/100Kg',
          updateFrequency: '每周更新'
        }"
        :loading="loading"
        height="400px"
      />
      <!-- EU 专属：OECD EU-27 人均消费量 -->
      <ChartTableCard
        v-if="countryId === 'europe' && oecdConsumptionOption"
        title="EU-27 人均牛肉消费量"
        :option="oecdConsumptionOption"
        :meta="{
          frequency: '年度',
          source: 'OECD-FAO Agricultural Outlook',
          unit: 'KG/人',
          updateFrequency: '每月15号左右'
        }"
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
   * + price.prices / price.ohlc / price.calendarHeatmap（通用下游图表）
   * 改动：删除"分类按头价值（多指标）"重复图（4 条线全画在一起，重复且难读）
   * 改动：删除"双轴对比图"（CAD 与 USD 单位差 1.4 倍，没必要双轴）
   * 改动：每张图独立一个指标 → 清晰可读
   */
  defineOptions({ name: 'CountryDownstreamSection' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { useCountryDownstreamCharts } from '@/views/market-analysis/cattle-global/composables/use-country-downstream-charts'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { MIDSTREAM_LABELS } from '@/utils/cattle-global/midstream-labels'

  /** 翻译 helper —— JP/KR 本国价格系列名等标签 */
  const t = (s: string): string => MIDSTREAM_LABELS[s] || s

  /** KR 韩牛等级翻译 */
  const GRADE_LABELS: Record<string, string> = {
    '1++': '1++ 级',
    '1+': '1+ 级',
    '1': '1 级',
    '2': '2 级',
    '3': '3 级'
  }
  const tGrade = (s: string): string => GRADE_LABELS[s] || s

  const props = defineProps<
    CountrySectionProps & { open: boolean; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const {
    downstreamEmptyVariant,
    multiLineUnitGroups,
    multiLineGroupOptions,
    ppiIndexSeries,
    ppiIndexOption,
    cadUsdDualOption,
    usaDairyMeta,
    usaMeatMeta,
    currentDairyChart,
    usaDairySelectOptions,
    currentDairyEntry,
    usaStateMeatProdOption,
    oecdConsumptionOption,
    agridataCarcassOption,
    hasPricePrices,
    pricePricesOption,
    pricePricesMeta,
    hasOHLC,
    ohlcOption,
    hasCalendarHeatmap,
    calendarHeatmapOption,
    chartCount
  } = useCountryDownstreamCharts(
    () => props.data,
    () => props.countryId
  )

  // ── JP/KR 本国价格趋势 ──
  const hasCountryPrices = computed(() => (props.data.extended?.countryPrices?.length ?? 0) > 0)
  const countryPricesTitle = computed(() => {
    if (props.countryId === 'japan') return '和牛胴体价格趋势'
    if (props.countryId === 'korea') return '韩牛价格趋势'
    return '本国价格趋势'
  })
  const countryPricesOption = computed(() =>
    buildMultiLineChart(
      (props.data.extended?.countryPrices ?? []).map((s) => ({ ...s, name: t(s.name) })),
      countryPricesTitle.value
    )
  )
  const countryPricesMeta = computed(() => {
    const series = props.data.extended?.countryPrices?.[0]
    return {
      frequency: series?.frequency || '月度',
      source: series?.source || '本国统计',
      unit: series?.unit || '',
      updateFrequency: series?.updateFrequency || '每月15号左右'
    }
  })

  // ── KR 韩牛等级分解 ──
  const hasGradePrices = computed(() => (props.data.extended?.gradePrices?.length ?? 0) > 0)
  const gradePricesOption = computed(() => {
    const grades = props.data.extended?.gradePrices ?? []
    if (!grades.length) return null
    const series = grades.map((g) => ({
      name: tGrade(g.grade),
      data: g.data,
      unit: g.unit
    }))
    return buildMultiLineChart(series, '韩牛等级价格趋势')
  })
  const gradePricesMeta = computed(() => {
    const grades = props.data.extended?.gradePrices
    if (!grades?.length)
      return { frequency: '月度', source: 'KREI', unit: 'KRW/kg', updateFrequency: '每月15号左右' }
    return {
      frequency: '月度',
      source: 'KREI',
      unit: grades[0].unit || 'KRW/kg',
      updateFrequency: '每月15号左右'
    }
  })

  // ── 日本 e-Stat 价格趋势（japan_estat_price）──
  const hasJapanEstatPrice = computed(
    () =>
      props.countryId === 'japan' && (props.data.extended?.japanEstatPricePoints?.length ?? 0) > 0
  )
  const japanEstatPriceOption = computed(() =>
    buildMultiLineChart(
      [
        {
          name: '和牛枝肉价格',
          data: props.data.extended?.japanEstatPricePoints ?? [],
          unit: 'JPY/kg'
        }
      ],
      '日本和牛枝肉价格趋势（e-Stat）'
    )
  )
  const japanEstatPriceMeta = {
    frequency: '月度',
    source: 'e-Stat 畜産物流通調査',
    unit: 'JPY/kg',
    updateFrequency: '每月15号左右'
  }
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
