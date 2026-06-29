<template>
  <SectionShell title="基础设置" badge="4 项" :active="active" @toggle="$emit('toggle')">
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="预测期数">
        <ElInputNumber
          v-model="store.forecastHorizon"
          :min="1"
          :max="12"
          :step="1"
          class="w-full"
        />
        <div class="drawer-help-text">向前预测 1~12 期（月度），1 期为下月</div>
      </ElFormItem>
      <ElFormItem label="历史窗口">
        <ElInputNumber
          v-model="store.historyWindow"
          :min="3"
          :max="60"
          controls-position="right"
          class="w-full"
        />
        <div class="drawer-help-text">图表展示的历史月份数量</div>
      </ElFormItem>
      <ElFormItem label="残差校正">
        <ElSwitch
          v-model="store.residualCorrectionEnabled"
          active-text="开启"
          inactive-text="关闭"
        />
        <div class="drawer-help-text"> 预测后用线性回归校正残差偏移，可提升趋势跟踪精度 </div>
      </ElFormItem>
      <ElFormItem label="集成模型上限">
        <ElInputNumber
          v-model="store.ensembleMaxModels"
          :min="2"
          :max="8"
          :step="1"
          class="w-full"
        />
        <div class="drawer-help-text">混合集成模型最多组合 2~8 个基模型，越大约化越多但越慢</div>
      </ElFormItem>
    </ElForm>
  </SectionShell>
</template>

<script setup lang="ts">
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import SectionShell from './SectionShell.vue'

  const store = useMarketInsightStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()
</script>

<style lang="scss" scoped>
  @use './shared';
</style>
