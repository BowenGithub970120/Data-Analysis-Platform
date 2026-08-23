<template>
  <div class="sw-item art-card-hoverable" @click="onClick">
    <div class="sw-item__head">
      <div class="sw-item__title">
        <i class="ri-test-tube-line"></i>
        <span class="sw-item__name">{{ experiment.name }}</span>
      </div>
      <ElTag :type="statusType" size="small" effect="light">
        {{ statusLabel }}
      </ElTag>
    </div>

    <div class="sw-item__meta">
      <span v-if="experiment.strategy_name" class="sw-item__meta-item">
        <i class="ri-stack-line"></i>
        {{ experiment.strategy_name }}
      </span>
      <span class="sw-item__meta-item">
        <i class="ri-time-line"></i>
        {{ formatTime(experiment.updated_at ?? experiment.created_at) }}
      </span>
    </div>

    <div v-if="hasProgress" class="sw-item__progress">
      <ElProgress
        :percentage="progressValue"
        :stroke-width="6"
        :show-text="false"
        :status="progressStatus"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import dayjs from 'dayjs'
  import type {
    Experiment,
    ExperimentStatus,
    ElTagType
  } from '@/views/quant-analysis/experiment/types'

  const props = defineProps<{ experiment: Experiment }>()
  const emit = defineEmits<{ navigate: [id: string] }>()

  const statusMap: Record<ExperimentStatus, { label: string; type: ElTagType }> = {
    pending: { label: '待运行', type: 'info' },
    queued: { label: '排队中', type: 'info' },
    running: { label: '运行中', type: 'warning' },
    analyzing: { label: '分析中', type: 'warning' },
    completed: { label: '已完成', type: 'success' },
    failed: { label: '失败', type: 'danger' }
  }

  const statusLabel = computed(() => statusMap[props.experiment.status]?.label ?? '未知')
  const statusType = computed<ElTagType>(() => statusMap[props.experiment.status]?.type ?? 'info')

  const hasProgress = computed(() => typeof props.experiment.progress === 'number')
  const progressValue = computed(() => Math.max(0, Math.min(100, props.experiment.progress ?? 0)))
  const progressStatus = computed(() => {
    if (props.experiment.status === 'failed') return 'exception' as const
    if (props.experiment.status === 'completed') return 'success' as const
    return undefined
  })

  const formatTime = (iso?: string): string => {
    if (!iso) return '-'
    return dayjs(iso).format('YYYY-MM-DD HH:mm')
  }

  const onClick = (): void => {
    emit('navigate', props.experiment.id)
  }
</script>

<style lang="scss" scoped>
  .sw-item {
    padding: var(--space-md);
    border-radius: var(--radius-md);
    background: var(--bg-card, var(--art-gray-100, #f5f7fa));
    border: 1px solid var(--art-border-color, var(--art-gray-200, #ebeef5));
    cursor: pointer;
    transition:
      transform 0.2s ease,
      box-shadow 0.2s ease;

    &__head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: var(--space-sm);
    }

    &__title {
      display: flex;
      align-items: center;
      gap: var(--space-xs);
      color: var(--text-primary);
      font-weight: 600;
    }

    &__name {
      max-width: 320px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    &__meta {
      margin-top: var(--space-sm);
      display: flex;
      gap: var(--space-md);
      color: var(--text-secondary);
      font-size: 12px;
    }

    &__meta-item {
      display: inline-flex;
      align-items: center;
      gap: var(--space-2, 4px);
    }

    &__progress {
      margin-top: var(--space-sm);
    }
  }
</style>
