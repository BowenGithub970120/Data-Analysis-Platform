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

  import type { CountrySectionProps } from './country-section-types'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { useCountryDownstreamCharts } from '@/views/market-analysis/cattle-global/composables/use-country-downstream-charts'

  const props = defineProps<
    CountrySectionProps & { open: boolean; chainTitle?: string; embedded?: boolean }
  >()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const {
    hasMultiLine,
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
    chartCount
  } = useCountryDownstreamCharts(
    () => props.data,
    () => props.countryId
  )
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
