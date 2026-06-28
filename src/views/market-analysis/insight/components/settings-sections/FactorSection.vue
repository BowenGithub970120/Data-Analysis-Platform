<template>
  <SectionShell title="因子分析" badge="3 项" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide">配置多维因子分析参数，影响总览Tab中因子分析面板的默认行为。</div>
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="分析方法">
        <ElSelect v-model="store.factorMethod" class="w-full">
          <ElOption label="PCA（主成分分析）" value="pca" />
          <ElOption label="FAMD（混合数据因子分析）" value="famd" />
        </ElSelect>
        <div class="drawer-help-text">PCA 适用于连续型指标；FAMD 可同时处理连续型和分类型指标</div>
      </ElFormItem>

      <ElFormItem label="默认因子数">
        <ElInputNumber
          v-model="store.factorNComponents"
          :min="2"
          :max="10"
          controls-position="right"
          class="w-full"
        />
        <div class="drawer-help-text">因子分析面板打开时的默认因子数量，可在面板中临时调整</div>
      </ElFormItem>

      <ElFormItem label="旋转方法">
        <ElSelect v-model="store.factorRotation" class="w-full">
          <ElOption label="None（无旋转）" value="none" />
          <ElOption label="Varimax（方差最大正交旋转）" value="varimax" />
        </ElSelect>
        <div class="drawer-help-text">Varimax 旋转使因子载荷更清晰，便于因子解释</div>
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
