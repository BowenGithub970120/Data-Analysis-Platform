<template>
  <SectionShell title="分国预测" badge="Bottom-Up" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide"
      >为每个进口来源国独立配置预测模型，由 Bottom-Up 引擎汇总为总量预测。</div
    >

    <!-- 9国独立模型配置 -->
    <div class="settings-subgroup">
      <div class="settings-subgroup__title">国家模型配置</div>
      <CountryModelSelector />
    </div>

    <!-- 汇总策略 -->
    <ElForm label-position="top" class="mt-3" @submit.prevent>
      <ElFormItem label="汇总策略">
        <ElSelect v-model="store.bottomUpAggregation" class="w-full">
          <ElOption label="直接加总（SUM）" value="sum" />
          <ElOption label="加权平均（预测值权重）" value="weighted_avg" />
        </ElSelect>
        <div class="drawer-help-text">
          直接加总 = Σ各分国预测值；加权平均 = 按历史份额加权后汇总
        </div>
      </ElFormItem>
    </ElForm>
  </SectionShell>
</template>

<script setup lang="ts">
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import SectionShell from './SectionShell.vue'
  import CountryModelSelector from '../CountryModelSelector.vue'

  const store = useMarketInsightStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()
</script>

<style lang="scss" scoped>
  @use './shared';

  .mt-3 {
    margin-top: 12px;
  }
</style>
