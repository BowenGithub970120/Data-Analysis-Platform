@ts-nocheck
<template>
  <SectionShell title="机器学习特征" badge="8 项" :active="active" @toggle="$emit('toggle')">
    <div class="feature-config-strip">
      <div class="feature-config-strip__label">特征配置摘要</div>
      <p>{{ featureConfigSummary }}</p>
    </div>
    <div class="training-plan-preview">
      <div class="training-plan-preview__header">
        <div>
          <div class="training-plan-preview__title">训练特征计划预览</div>
          <p class="training-plan-preview__desc">
            直接预览当前设置下会保留哪些训练列、哪些列会被剔除，以及预计还能保住多少训练样本。
          </p>
        </div>
      </div>
      <div class="training-plan-preview__stats">
        <div class="training-plan-preview__stat">
          <span class="training-plan-preview__stat-label">保留特征</span>
          <strong>{{ trainingFeatureRetainedCount }}</strong>
        </div>
        <div class="training-plan-preview__stat">
          <span class="training-plan-preview__stat-label">自动剔除</span>
          <strong>{{ trainingFeatureAutoDroppedCount }}</strong>
        </div>
        <div class="training-plan-preview__stat">
          <span class="training-plan-preview__stat-label">当前未纳入</span>
          <strong>{{ trainingFeatureManualExcludedCount }}</strong>
        </div>
      </div>
      <div class="training-plan-preview__sample">
        <span>预计保住训练样本</span>
        <strong>{{ trainingFeatureSampleMonthsLabel }}</strong>
        <span v-if="trainingFeatureSampleHint">{{ trainingFeatureSampleHint }}</span>
      </div>
      <div
        v-if="store.dataSourceMode === 'preset' && trainingFeatureAutoDroppedRows.length"
        class="training-plan-preview__group"
      >
        <div class="training-plan-preview__group-title">系统自动剔除列</div>
        <div class="training-plan-preview__drop-list">
          <div
            v-for="item in trainingFeatureAutoDroppedRows"
            :key="`auto-${item.key}`"
            class="training-plan-preview__drop-item"
          >
            <div class="training-plan-preview__drop-head">
              <span class="training-plan-preview__drop-label">{{ item.label }}</span>
              <span class="training-plan-preview__drop-key">{{ item.key }}</span>
            </div>
            <div class="training-plan-preview__drop-reason">{{ item.reason }}</div>
          </div>
        </div>
      </div>
      <div
        v-if="trainingFeatureManualExcludedRows.length"
        class="training-plan-preview__group"
      >
        <div class="training-plan-preview__group-title">当前设置未纳入训练的列</div>
        <div class="training-plan-preview__drop-list">
          <div
            v-for="item in trainingFeatureManualExcludedRows"
            :key="`manual-${item.key}`"
            class="training-plan-preview__drop-item"
          >
            <div class="training-plan-preview__drop-head">
              <span class="training-plan-preview__drop-label">{{ item.label }}</span>
              <span class="training-plan-preview__drop-key">{{ item.key }}</span>
            </div>
            <div class="training-plan-preview__drop-reason">{{ item.reason }}</div>
          </div>
        </div>
      </div>
      <div
        v-if="
          store.dataSourceMode !== 'preset' &&
          !trainingFeatureAutoDroppedRows.length &&
          !trainingFeatureManualExcludedRows.length
        "
        class="drawer-help-text"
      >
        当前为 Excel
        自定义模式，已保留全部已识别特征列；样本估算会在训练时按上传数据重新计算。
      </div>
      <div
        v-else-if="
          !trainingFeatureAutoDroppedRows.length &&
          !trainingFeatureManualExcludedRows.length
        "
        class="drawer-help-text"
      >
        当前训练计划没有额外剔除列。
      </div>
    </div>
    <ElForm v-if="store.runtimeConfig" label-position="top" @submit.prevent>
      <div class="form-row--2">
        <ElFormItem label="日历特征" class="form-item--switch">
          <ElSwitch v-model="store.runtimeConfig.feature_calendar_enabled" />
        </ElFormItem>
        <ElFormItem label="到港特征" class="form-item--switch">
          <ElSwitch v-model="store.runtimeConfig.feature_include_arrive" />
        </ElFormItem>
      </div>
      <div class="form-row--2">
        <ElFormItem label="装船特征" class="form-item--switch">
          <ElSwitch v-model="store.runtimeConfig.feature_include_shipment" />
        </ElFormItem>
        <ElFormItem label="价格特征" class="form-item--switch">
          <ElSwitch v-model="store.runtimeConfig.feature_include_price" />
        </ElFormItem>
      </div>
      <div class="form-row--2">
        <ElFormItem label="残差修正" class="form-item--switch">
          <ElSwitch v-model="store.runtimeConfig.residual_correction_enabled" />
        </ElFormItem>
      </div>
      <ElFormItem label="滞后阶数">
        <ElCheckboxGroup v-model="store.runtimeConfig.selected_feature_lags">
          <ElCheckbox v-for="lag in featureLagOptions" :key="lag" :label="lag"
            >lag {{ lag }}</ElCheckbox
          >
        </ElCheckboxGroup>
      </ElFormItem>
      <ElFormItem label="滚动窗口">
        <ElCheckboxGroup v-model="store.runtimeConfig.feature_rolling_windows">
          <ElCheckbox
            v-for="window in featureRollingWindowOptions"
            :key="window"
            :label="window"
          >
            {{ window }} 期
          </ElCheckbox>
        </ElCheckboxGroup>
      </ElFormItem>
      <ElFormItem label="集成上限">
        <ElInputNumber
          v-model="store.runtimeConfig.ensemble_max_models"
          :min="2"
          :max="8"
          class="w-full"
        />
      </ElFormItem>
    </ElForm>
  </SectionShell>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightComputed } from '../../composables/useInsightComputed'
  import { useInsightFormatters } from '../../composables/useInsightFormatters'
  import SectionShell from './SectionShell.vue'

  const store = useMarketInsightStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()

  const { buildMonthRangeFromList } = useInsightFormatters()
  const { featureConfigSummary, featureLagOptions, featureRollingWindowOptions } = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => 1
  })

  const trainingFeatureAutoDroppedRows = computed(() => {
    return (store.trainingFeaturePlan?.dropped_columns || []).map((col) => {
      const reasonParts = [
        col.drop_reason,
        col.training_rule,
        typeof col.coverage_ratio === 'number'
          ? `覆盖率 ${(col.coverage_ratio * 100).toFixed(1)}%`
          : ''
      ].filter(Boolean)
      return {
        key: col.col_key,
        label: col.col_label,
        reason: reasonParts.join('；') || '未通过训练特征筛选规则'
      }
    })
  })

  const trainingFeatureManualExcludedRows = computed(() => {
    const availableFeatureColumns =
      store.dataSourceMode === 'preset'
        ? store.trainingFeaturePlan?.columns || []
        : store.availableColumns || []
    const selectedKeys = new Set(store.selectedFeatureColumns)
    return availableFeatureColumns
      .filter((col) => col.col_key !== store.targetCol && !selectedKeys.has(col.col_key))
      .map((col) => ({
        key: col.col_key,
        label: col.col_label,
        reason: '当前设置未勾选，不参与训练'
      }))
  })

  const trainingFeatureRetainedCount = computed(() => {
    return store.selectedFeatureColumns.filter((key) => key && key !== store.targetCol).length
  })

  const trainingFeatureAutoDroppedCount = computed(
    () => trainingFeatureAutoDroppedRows.value.length
  )
  const trainingFeatureManualExcludedCount = computed(
    () => trainingFeatureManualExcludedRows.value.length
  )
  const trainingFeatureSampleMonthsLabel = computed(() => {
    const sampleMonths = store.trainingFeaturePlan?.sample_months
    return typeof sampleMonths === 'number' && sampleMonths > 0
      ? `${sampleMonths} 期`
      : '待训练时计算'
  })
  const trainingFeatureSampleHint = computed(() => {
    const sampleMonths = store.trainingFeaturePlan?.sample_months
    const minTrainSize = store.runtimeConfig?.min_train_size
    if (typeof minTrainSize === 'number' && minTrainSize > 0) {
      if (typeof sampleMonths === 'number' && sampleMonths > 0) {
        return sampleMonths >= minTrainSize
          ? `高于最小训练样本 ${minTrainSize} 期`
          : `低于最小训练样本 ${minTrainSize} 期`
      }
      return `当前最小训练样本要求 ${minTrainSize} 期`
    }
    return ''
  })
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
