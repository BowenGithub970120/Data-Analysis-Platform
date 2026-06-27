@ts-nocheck
<template>
  <SectionShell title="显示偏好" badge="5 项" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide">调整图表展示方式，不影响预测计算结果。</div>
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="图表重心">
        <ElSelect v-model="store.chartFocus" class="w-full">
          <ElOption label="总量趋势优先" value="total" />
          <ElOption label="结构展开优先" value="structure" />
        </ElSelect>
      </ElFormItem>
      <ElFormItem label="指标口径">
        <ElSelect v-model="store.chartMetricMode" class="w-full">
          <ElOption label="吨数" value="level" />
          <ElOption label="份额" value="share" />
        </ElSelect>
      </ElFormItem>
      <div class="form-row--2">
        <ElFormItem label="预测带" class="form-item--switch">
          <ElSwitch v-model="store.chartShowForecastBand" />
        </ElFormItem>
        <ElFormItem label="显示国别" class="form-item--switch">
          <ElSwitch v-model="store.chartShowCountryShare" />
        </ElFormItem>
      </div>
      <ElFormItem label="回看月份">
        <ElSelect
          v-model="store.selectedBackcastTargets"
          class="w-full"
          multiple
          collapse-tags
          collapse-tags-tooltip
        >
          <ElOption
            v-for="item in store.availableBackcastMonths"
            :key="item"
            :label="item"
            :value="item"
          />
        </ElSelect>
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
  @use './shared.scss';
</style>
