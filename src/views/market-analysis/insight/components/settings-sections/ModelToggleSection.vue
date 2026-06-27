@ts-nocheck
<template>
  <SectionShell
    :title="'模型开关'"
    :badge="`${enabledCount} / ${modelStore.models.length} 个`"
    :active="active"
    @toggle="$emit('toggle')"
  >
    <div class="model-toggle-toolbar">
      <ElCheckbox
        :model-value="allModelsEnabled"
        :indeterminate="isIndeterminate"
        label="全选 / 全不选"
        @change="(val: any) => toggleAllModels(Boolean(val))"
      />
      <span class="model-toggle-toolbar__hint"
        >仅勾选的模型在结果中显示（训练始终运行全部模型）</span
      >
    </div>
    <div
      v-for="catEntry in modelCategoryEntries"
      :key="catEntry[0]"
      class="model-toggle-category"
    >
      <div class="model-toggle-category__head">
        <span class="model-toggle-category__label">{{
          categoryLabels[catEntry[0]] || catEntry[0]
        }}</span>
        <span class="model-toggle-category__count">{{ catEntry[1].length }} 个</span>
      </div>
      <div class="model-toggle-category__grid">
        <label
          v-for="item in catEntry[1]"
          :key="item.key"
          class="model-toggle-chip"
          :class="{ 'is-on': store.enabledModels.includes(item.key) }"
        >
          <ElCheckbox
            :model-value="store.enabledModels.includes(item.key)"
            @change="(val: any) => toggleModel(item.key, Boolean(val))"
          />
          <span class="model-toggle-chip__label">{{ item.label }}</span>
        </label>
      </div>
    </div>
  </SectionShell>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useMarketInsightStore, useMarketInsightModelStore } from '@/store/modules/market-insight'
  import type { InsightModelInfo } from '@/api/market/market-insight'
  import SectionShell from './SectionShell.vue'

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()

  const categoryLabels: Record<string, string> = {
    seasonal_baseline: '季节基线',
    moving_average: '移动平均',
    regression: '回归',
    feature_regression: '特征回归',
    residual_regression: '残差回归',
    autoregressive: '自回归',
    seasonal_trend: '季节趋势',
    arima: 'ARIMA 族',
    ensemble: '集成',
    general: '通用'
  }

  const modelCategoryEntries = computed(() => {
    const entries = Array.from(modelStore.modelCategories.entries())
    return entries as [string, InsightModelInfo[]][]
  })

  const enabledCount = computed(() => store.enabledModels.length)

  const allModelsEnabled = computed(() => {
    const allKeys = modelStore.models.map((m) => m.key)
    return allKeys.length > 0 && allKeys.every((k) => store.enabledModels.includes(k))
  })

  const isIndeterminate = computed(() => {
    const allKeys = modelStore.models.map((m) => m.key)
    const cnt = allKeys.filter((k) => store.enabledModels.includes(k)).length
    return cnt > 0 && cnt < allKeys.length
  })

  const toggleModel = (key: string, enabled: boolean) => {
    if (enabled) {
      if (!store.enabledModels.includes(key)) {
        store.enabledModels.push(key)
      }
    } else {
      store.enabledModels = store.enabledModels.filter((k) => k !== key)
    }
  }

  const toggleAllModels = (enabled: boolean) => {
    if (enabled) {
      store.enabledModels = modelStore.models.map((m) => m.key)
    } else {
      store.enabledModels = []
    }
  }
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
