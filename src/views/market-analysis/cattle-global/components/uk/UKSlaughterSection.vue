<!--
  UKSlaughterSection — 英国 S3 屠宰段
  展示 UK 屠宰趋势：总体/按类别/按地区 维度切换

  支持 embedded 模式（不包裹 ChainSection），供欧盟 Tab 合并 composite 内嵌使用。
-->
<template>
  <template v-if="embedded">
    <ChartTableCard
      v-if="dimensionOption"
      title="屠宰趋势（英国）"
      :option="dimensionOption"
      :meta="{
        frequency: '月度',
        source: 'Defra/AHDB',
        unit: '头',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="dimensionMode" size="small">
          <el-radio-button value="overall">总体</el-radio-button>
          <el-radio-button value="category">按类别</el-radio-button>
          <el-radio-button value="region">按地区</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <ChartTableCard
      v-if="productionOption"
      title="产量趋势（英国）"
      :option="productionOption"
      :meta="{
        frequency: '月度',
        source: 'Defra/AHDB',
        unit: '吨',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </template>
  <ChainSection
    v-else
    chain="slaughter"
    :title="title ?? 'S3 屠宰'"
    :count="chartCount"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <ChartTableCard
      v-if="dimensionOption"
      title="屠宰趋势（英国）"
      :option="dimensionOption"
      :meta="{
        frequency: '月度',
        source: 'Defra/AHDB',
        unit: '头',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    >
      <template #actions>
        <el-radio-group v-model="dimensionMode" size="small">
          <el-radio-button value="overall">总体</el-radio-button>
          <el-radio-button value="category">按类别</el-radio-button>
          <el-radio-button value="region">按地区</el-radio-button>
        </el-radio-group>
      </template>
    </ChartTableCard>

    <ChartTableCard
      v-if="productionOption"
      title="产量趋势（英国）"
      :option="productionOption"
      :meta="{
        frequency: '月度',
        source: 'Defra/AHDB',
        unit: '吨',
        updateFrequency: '每月20-25号（滞后2-3月）'
      }"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'UKSlaughterSection' })

  import { toRef } from 'vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import { useUKMidstreamCharts } from '../../composables/use-uk-charts'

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

  const { dimensionMode, dimensionOption, productionOption, chartCount } = useUKMidstreamCharts(
    toRef(() => props.data)
  )

  // 供欧盟 Tab 合并 composite 通过 ref 读取图表数量
  defineExpose({ chartCount })
</script>
