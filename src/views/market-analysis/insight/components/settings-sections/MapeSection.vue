@ts-nocheck
<template>
  <SectionShell title="MAPE 评估" badge="4 项" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide">配置衰减MAPE与分段时间窗，更精准地衡量近期预测能力。</div>
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="启用衰减MAPE">
        <div class="form-item--with-desc">
          <ElSwitch v-model="store.mapeDecayEnabled" />
          <div class="drawer-help-text"
            >启用后，近期的预测误差将获得更高权重，更准确反映当前预测能力</div
          >
        </div>
      </ElFormItem>
      <ElFormItem v-if="store.mapeDecayEnabled" label="衰减强度">
        <ElSlider
          v-model="store.mapeDecayRate"
          :min="0.5"
          :max="0.95"
          :step="0.05"
          :marks="decayMarks"
          show-stops
        />
        <div class="drawer-help-text"
          >控制近期误差的权重比例。轻度=近6期权重≈60%，中度=近3期权重≈60%，强衰减=近1期权重≈50%</div
        >
      </ElFormItem>
      <ElFormItem label="近期窗口">
        <ElCheckboxGroup v-model="store.mapeSegmentWindows">
          <ElCheckbox :value="3">近3期</ElCheckbox>
          <ElCheckbox :value="6">近6期</ElCheckbox>
          <ElCheckbox :value="12">近12期</ElCheckbox>
        </ElCheckboxGroup>
        <div class="drawer-help-text">计算"近N期MAPE"时使用的窗口大小，可多选</div>
      </ElFormItem>
      <ElFormItem label="显示趋势信号">
        <div class="form-item--with-desc">
          <ElSwitch v-model="store.mapeShowTrendSignal" />
          <div class="drawer-help-text">对比近期与全期MAPE，显示改善↑/稳定→/恶化↓信号</div>
        </div>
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

  const decayMarks: Record<number, string> = {
    0.5: '强衰减',
    0.7: '中度',
    0.85: '轻度',
    0.95: '微弱'
  }
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
