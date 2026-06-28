<template>
  <!-- 骨架屏 -->
  <template v-if="store.loading">
    <div style="display: flex; gap: 16px; margin-bottom: 16px">
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="3" animated />
      </ElCard>
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="3" animated />
      </ElCard>
    </div>
    <div style="display: flex; gap: 16px; margin-bottom: 16px">
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="4" animated />
      </ElCard>
      <ElCard shadow="never" class="art-custom-card" style="flex: 1">
        <ElSkeleton :rows="4" animated />
      </ElCard>
    </div>
    <ElCard shadow="never" class="art-custom-card mb-4">
      <ElSkeleton :rows="5" animated />
    </ElCard>
  </template>

  <template v-else-if="emptyStateMessage">
    <ElCard shadow="never" class="art-custom-card mb-4">
      <ElEmpty :description="emptyStateMessage">
        <ElButton type="primary" @click="store.settingsPanelVisible = true">
          打开设置上传数据源
        </ElButton>
      </ElEmpty>
    </ElCard>
  </template>

  <template v-else>
    <!-- 失败模型提示 -->
    <ElAlert
      v-if="failedModelEntries.length"
      :title="`${failedModelEntries.length} 个模型本次训练未成功，结果不完整`"
      type="warning"
      :closable="false"
      show-icon
      class="mb-4"
    >
      <template #default>
        <div class="failed-models-row">
          <span>失败模型：</span>
          <ElTag
            v-for="m in failedModelEntries"
            :key="m.key"
            size="small"
            type="warning"
            effect="plain"
          >
            {{ m.label }}
          </ElTag>
        </div>
      </template>
    </ElAlert>

    <!-- 国别诊断视图（容器组件，含选择器+图表+汇总） -->
    <CountryDiagnosticView
      @open-settings="store.settingsPanelVisible = true"
      @drilldown="handleDiagnosticDrilldown"
    />
  </template>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { ElAlert, ElButton, ElCard, ElEmpty, ElSkeleton, ElTag } from 'element-plus'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import CountryDiagnosticView from './CountryDiagnosticView.vue'

  const props = defineProps<{
    actionsModule?: {
      calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
    }
  }>()

  const store = useMarketInsightStore()
  const { buildMonthRangeFromList } = useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule?.calculateForecastHorizon ?? (() => 1)
  })
  const { emptyStateMessage } = computedResults

  /** 本次训练失败的模型列表 */
  const failedModelEntries = computed<Array<{ key: string; label: string }>>(() => {
    const list = (store.summary as unknown as { failed_models?: string[] } | null)?.failed_models
    if (!Array.isArray(list) || list.length === 0) return []
    return list.map((key) => {
      const detail = store.modelDetailMap?.[key]
      return { key, label: detail?.model_name ?? key }
    })
  })

  /** 诊断图表联动下钻 */
  const handleDiagnosticDrilldown = (payload: {
    chartType: string
    dataPoint: Record<string, unknown>
  }) => {
    console.warn('[DiagnosticTab] drilldown:', payload)
  }
</script>

<style lang="scss" scoped>
  .failed-models-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
    font-size: 12px;
    color: var(--el-text-color-regular);
  }
</style>
