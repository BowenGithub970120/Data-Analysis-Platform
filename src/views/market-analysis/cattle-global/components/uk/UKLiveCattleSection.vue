<!--
  UKLiveCattleSection — 英国 S2 养殖段
  展示 UK 胴体价格：加权均价趋势 + 按 EUROP 等级/地区分维度对比

  支持 embedded 模式（不包裹 ChainSection），供欧盟 Tab 合并 composite 内嵌使用。
-->
<template>
  <template v-if="embedded">
    <!-- 加权均价趋势线 -->
    <ChartTableCard
      v-if="weightedPriceOption"
      title="胴体价格加权均价（英国）"
      :option="weightedPriceOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />

    <!-- 维度切换：总体/按EUROP等级/地区 -->
    <ChartTableCard
      v-if="dimensionOption"
      title="胴体价格分维度对比（英国）"
      :option="dimensionOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="dimensionMode" size="small">
          <el-radio-button value="overall">总体</el-radio-button>
          <el-radio-button value="europGrade">按EUROP等级</el-radio-button>
          <el-radio-button value="region">按地区</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 胴体价格按品种 -->
    <ChartTableCard
      v-if="breedOption"
      title="胴体价格按品种（英国）"
      :option="breedOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </template>
  <ChainSection
    v-else
    chain="live-cattle"
    :title="title ?? 'S2 养殖'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <!-- 加权均价趋势线 -->
    <ChartTableCard
      v-if="weightedPriceOption"
      title="胴体价格加权均价（英国）"
      :option="weightedPriceOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />

    <!-- 维度切换：总体/按EUROP等级/地区 -->
    <ChartTableCard
      v-if="dimensionOption"
      title="胴体价格分维度对比（英国）"
      :option="dimensionOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="dimensionMode" size="small">
          <el-radio-button value="overall">总体</el-radio-button>
          <el-radio-button value="europGrade">按EUROP等级</el-radio-button>
          <el-radio-button value="region">按地区</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <!-- 胴体价格按品种 -->
    <ChartTableCard
      v-if="breedOption"
      title="胴体价格按品种（英国）"
      :option="breedOption"
      :meta="{
        frequency: '月度',
        source: 'AHDB',
        unit: 'GBP/kg',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'UKLiveCattleSection' })

  import { toRef } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useUKUpstreamCharts } from '../../composables/use-uk-charts'

  const props = defineProps<{
    data: CountryAggregatedData | null
    countryId: string
    open: boolean
    loading?: boolean
    error?: string | null
    /** 段标题覆盖（用于欧盟 Tab 内嵌时显示「（英国）」） */
    title?: string
    /** 嵌入模式：不包裹 ChainSection，供欧盟 Tab 合并 composite 使用 */
    embedded?: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  const { weightedPriceOption, dimensionMode, dimensionOption, breedOption, chartCount } =
    useUKUpstreamCharts(toRef(() => props.data))

  // 供欧盟 Tab 合并 composite 通过 ref 读取图表数量
  defineExpose({ chartCount })
</script>
