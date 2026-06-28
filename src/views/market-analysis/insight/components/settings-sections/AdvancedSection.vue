@ts-nocheck
<template>
  <SectionShell
    title="高级设置（算法调优）"
    badge="专业"
    :active="active"
    @toggle="$emit('toggle')"
  >
    <div class="drawer-guide" style="color: var(--el-color-warning)">
      <i class="ri:alert-line" style="margin-right: 4px"></i>
      非专业人员请保持默认设置，随意更改可能导致预测结果失真。
    </div>
    <ElForm label-position="top" @submit.prevent>
      <ElFormItem label="模型策略">
        <div class="model-strategy-picker">
          <div class="model-strategy-quick">
            <button
              class="strategy-chip"
              :class="{ active: store.modelMode === '自动优选' }"
              @click="store.modelMode = '自动优选'"
            >
              自动优选
            </button>
            <button
              class="strategy-chip"
              :class="{ active: store.modelMode === '系统推荐' }"
              @click="store.modelMode = '系统推荐'"
            >
              系统推荐
            </button>
          </div>
          <div class="model-strategy-manual">
            <ElSelect
              v-model="store.modelMode"
              class="w-full"
              filterable
              placeholder="手动选择模型"
              @change="onManualModelChange"
            >
              <ElOptionGroup
                v-for="[cat, items] in modelCategoryEntries"
                :key="cat"
                :label="categoryLabels[cat] || cat"
              >
                <ElOption
                  v-for="item in items"
                  :key="item.key"
                  :label="item.label"
                  :value="item.key"
                >
                  <span>{{ item.label }}</span>
                  <span v-if="item.scenario_tags.length" class="model-tag-hint">
                    {{ item.scenario_tags.slice(0, 2).join('·') }}
                  </span>
                </ElOption>
              </ElOptionGroup>
            </ElSelect>
          </div>
          <div v-if="currentControls?.recommended_model_reason" class="drawer-help-text">
            推荐依据：{{ currentControls.recommended_model_reason }}
          </div>
        </div>
      </ElFormItem>
    </ElForm>
    <!-- 模型信息卡片 -->
    <div v-if="currentModelInfo" class="model-info-card">
      <div class="model-info-card__header">
        <span class="model-info-card__name">{{ currentModelInfo.label }}</span>
        <span class="model-info-card__category">{{ currentModelInfo.category }}</span>
      </div>
      <p class="model-info-card__desc">{{ currentModelInfo.description }}</p>
      <div v-if="currentModelInfo.scenario_tags.length" class="model-info-card__tags">
        <span v-for="tag in currentModelInfo.scenario_tags" :key="tag" class="model-tag">{{
          tag
        }}</span>
      </div>
    </div>
    <!-- 模型参数（独立区域） -->
    <div v-if="hasSchemaParams" class="model-params-panel">
      <div class="model-params-panel__title">
        <span class="model-params-panel__accent"></span>
        模型参数
      </div>
      <ElForm label-position="top" size="small" @submit.prevent>
        <template v-for="group in modelStore.currentSchema?.schema.groups" :key="group.name">
          <ElFormItem v-for="field in group.fields" :key="field.key" :label="field.label">
            <ElInputNumber
              v-if="field.component === 'input-number' || !field.component"
              :model-value="(modelStore.formValues[field.key] ?? undefined) as number"
              :min="field.min"
              :max="field.max"
              :step="field.step ?? 1"
              controls-position="right"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <ElSelect
              v-else-if="field.component === 'select' && field.options"
              :model-value="modelStore.formValues[field.key] as any"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            >
              <ElOption
                v-for="opt in field.options"
                :key="String(opt.value)"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
            <ElSwitch
              v-else-if="field.component === 'switch'"
              :model-value="Boolean(modelStore.formValues[field.key])"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <ElInput
              v-else
              :model-value="String(modelStore.formValues[field.key] ?? '')"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <div v-if="field.description" class="drawer-help-text">{{ field.description }}</div>
          </ElFormItem>
        </template>
      </ElForm>
    </div>
  </SectionShell>
</template>

<script setup lang="ts">
  import { computed, watch } from 'vue'
  import { useMarketInsightStore, useMarketInsightModelStore } from '@/store/modules/market-insight'
  import type { InsightModelInfo } from '@/api/market/market-insight'
  import { useInsightComputed } from '../../composables/useInsightComputed'
  import { useInsightFormatters } from '../../composables/useInsightFormatters'
  import SectionShell from './SectionShell.vue'
  import { ElMessage } from '@/utils/element'

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()

  const { buildMonthRangeFromList } = useInsightFormatters()
  const { currentControls } = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => 1
  })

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

  const currentModelInfo = computed(() => {
    const key = store.modelMode
    if (!key || key === '自动优选' || key === '系统推荐') return null
    return modelStore.models.find((m) => m.key === key) || null
  })

  const hasSchemaParams = computed(() => {
    const groups = modelStore.currentSchema?.schema.groups
    return groups && groups.length > 0 && groups.some((g) => g.fields.length > 0)
  })

  const onManualModelChange = (val: string | number | undefined) => {
    const key = val == null ? '' : String(val)
    if (!key || key === '自动优选' || key === '系统推荐') {
      if (modelStore.selectedModel) {
        modelStore.selectedModel = ''
        modelStore.currentSchema = null
      }
      return
    }
    if (key !== modelStore.selectedModel) {
      modelStore.selectedModel = key
    }
    if (store.modelDetailMap[key]) {
      store.switchDisplayedModel(key)
    } else {
      const meta = modelStore.models.find((m) => m.key === key)
      ElMessage.warning(`模型「${meta?.label || key}」暂无缓存结果，请先点击「训练模型」`)
    }
  }

  watch(
    () => store.modelMode,
    (newVal, oldVal) => {
      if (newVal === oldVal) return
      onManualModelChange(newVal)
    }
  )
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
