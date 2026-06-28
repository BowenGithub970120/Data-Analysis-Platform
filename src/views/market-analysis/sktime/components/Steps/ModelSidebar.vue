<template>
  <aside class="sktime-sidebar">
    <!-- 状态总览 -->
    <div class="sktime-sidebar__section">
      <div class="sidebar-status">
        <div class="sidebar-status__item">
          <span>任务</span>
          <strong :class="statusClass">{{ activeTaskStatus }}</strong>
        </div>
        <div class="sidebar-status__item">
          <span>样本</span>
          <strong>{{ dataStore.rawRows.length || 0 }}</strong>
        </div>
      </div>
    </div>

    <!-- 当前模型摘要卡片 -->
    <div class="sktime-sidebar__section">
      <div class="sktime-sidebar__title">🧠 当前模型</div>
      <div v-if="currentModel" class="sidebar-model-summary">
        <div class="sidebar-model-summary__name">{{ currentModel.label }}</div>
        <div class="sidebar-model-summary__category">{{ currentModel.category }}</div>
        <div v-if="currentModel.description" class="sidebar-model-summary__desc">
          {{ currentModel.description }}
        </div>
        <div v-if="currentModel.scenario_tags?.length" class="sidebar-model-summary__tags">
          <el-tag
            v-for="tag in currentModel.scenario_tags.slice(0, 3)"
            :key="tag"
            size="small"
            type="info"
            effect="plain"
          >
            {{ tag }}
          </el-tag>
        </div>
        <div v-if="currentSchema" class="sidebar-model-summary__params">
          <span class="sidebar-model-summary__params-label">参数概览</span>
          <div class="sidebar-model-summary__param-list">
            <div
              v-for="group in currentSchema.schema.groups"
              :key="group.key"
              class="sidebar-model-summary__param-group"
            >
              <span
                v-for="field in group.fields.slice(0, 4)"
                :key="field.key"
                class="sidebar-model-summary__param-item"
              >
                {{ field.label }}: {{ formatParamValue(formValues[field.key]) }}
              </span>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="sidebar-empty"> 未选择模型 </div>
    </div>
  </aside>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import {
    useMarketSktimeDataStore,
    useMarketSktimeExecutionStore,
    useMarketSktimeModelStore
  } from '@/store/modules/market-sktime'

  defineProps<{
    selectedModel: string
  }>()

  const dataStore = useMarketSktimeDataStore()
  const executionStore = useMarketSktimeExecutionStore()
  const modelStore = useMarketSktimeModelStore()

  const currentModel = computed(() => modelStore.currentModel)
  const currentSchema = computed(() => modelStore.currentSchema)
  const formValues = computed(() => modelStore.formValues)

  const activeTaskStatus = computed(() => {
    const status = executionStore.activeTaskStatus
    const map: Record<string, string> = {
      idle: '空闲',
      running: '运行中',
      success: '已完成',
      failed: '出错',
      pending: '等待中'
    }
    return map[status] ?? status ?? '—'
  })

  const statusClass = computed(() => {
    const s = executionStore.activeTaskStatus
    if (s === 'success') return 'is-good'
    if (s === 'failed') return 'is-bad'
    if (s === 'running') return 'is-warn'
    return ''
  })

  const formatParamValue = (val: unknown): string => {
    if (val == null) return '—'
    if (typeof val === 'number') return val < 1 ? val.toFixed(4) : val.toFixed(2)
    return String(val)
  }
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  .sidebar-status {
    display: flex;
    flex-direction: column;
    gap: 8px;

    &__item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12px;

      span {
        color: var(--el-text-color-placeholder);
      }

      strong {
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .is-good {
        color: var(--el-color-success);
      }

      .is-bad {
        color: var(--el-color-danger);
      }

      .is-warn {
        color: var(--el-color-warning);
      }
    }
  }

  .sidebar-model-summary {
    &__name {
      margin-bottom: 4px;
      font-size: 15px;
      font-weight: 700;
      color: var(--el-text-color-primary);
    }

    &__category {
      display: inline-block;
      padding: 2px 8px;
      margin-bottom: 8px;
      font-size: 11px;
      color: var(--el-color-primary);
      background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
      border-radius: 6px;
    }

    &__desc {
      margin-bottom: 8px;
      font-size: 12px;
      line-height: 1.5;
      color: var(--el-text-color-secondary);
    }

    &__tags {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      margin-bottom: 8px;
    }

    &__params {
      padding-top: 8px;
      margin-top: 4px;
      border-top: 1px solid var(--el-border-color-lighter);
    }

    &__params-label {
      display: block;
      margin-bottom: 4px;
      font-size: 10px;
      color: var(--el-text-color-placeholder);
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }

    &__param-list {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }

    &__param-group {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }

    &__param-item {
      padding: 2px 6px;
      font-size: 11px;
      color: var(--el-text-color-secondary);
      background: var(--el-fill-color-light);
      border-radius: 4px;
    }
  }

  .sidebar-empty {
    padding: 16px 0;
    font-size: 12px;
    color: var(--el-text-color-placeholder);
    text-align: center;
  }
</style>
