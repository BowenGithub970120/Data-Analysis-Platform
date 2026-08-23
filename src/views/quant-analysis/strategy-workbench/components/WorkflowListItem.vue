<template>
  <div class="sw-item art-card-hoverable" @click="onClick">
    <div class="sw-item__head">
      <div class="sw-item__title">
        <i class="ri-flow-chart"></i>
        <span class="sw-item__name">{{ workflow.name }}</span>
      </div>
      <ElTag :type="statusType" size="small" effect="light">
        {{ statusLabel }}
      </ElTag>
    </div>

    <div class="sw-item__meta">
      <span class="sw-item__meta-item">
        <i class="ri-node-tree"></i>
        {{ workflow.nodes?.length ?? 0 }} 节点
      </span>
      <span class="sw-item__meta-item">
        <i class="ri-time-line"></i>
        {{ formatTime(workflow.updated_at) }}
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import dayjs from 'dayjs'
  import type {
    Workflow,
    WorkflowRunStatus,
    ElTagType
  } from '@/views/quant-analysis/workflow/types'

  const props = defineProps<{ workflow: Workflow }>()
  const emit = defineEmits<{ navigate: [id: string] }>()

  const statusMap: Record<WorkflowRunStatus, { label: string; type: ElTagType }> = {
    pending: { label: '待运行', type: 'info' },
    queued: { label: '排队中', type: 'info' },
    running: { label: '运行中', type: 'warning' },
    completed: { label: '已完成', type: 'success' },
    failed: { label: '失败', type: 'danger' },
    cancelled: { label: '已取消', type: 'info' }
  }

  const statusLabel = computed(() => {
    const s = props.workflow.status ?? 'pending'
    return statusMap[s]?.label ?? '未知'
  })

  const statusType = computed<ElTagType>(() => {
    const s = props.workflow.status ?? 'pending'
    return statusMap[s]?.type ?? 'info'
  })

  const formatTime = (iso?: string): string => {
    if (!iso) return '-'
    return dayjs(iso).format('YYYY-MM-DD HH:mm')
  }

  const onClick = (): void => {
    emit('navigate', props.workflow.id)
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
  }
</style>
