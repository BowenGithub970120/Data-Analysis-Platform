<template>
  <div class="sw-panel">
    <div v-if="loading" class="sw-panel__loading">
      <el-skeleton :rows="3" animated />
    </div>

    <div v-else-if="error" class="sw-panel__error">
      <el-alert :title="error" type="error" show-icon :closable="false" />
    </div>

    <WorkflowEmptyState v-else-if="items.length === 0" />

    <div v-else class="sw-list">
      <WorkflowListItem
        v-for="wf in items"
        :key="wf.id"
        :workflow="wf"
        @navigate="goTo"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * T6 优化：点击工作流项不直接跳父路由，改为原地提示
   * "即将打开工作流 XXX 详情"，避免在没有 child route 的情况下误跳。
   * 后续如需真实详情页，可加 :to="`/quant-analysis/workflow/${id}`" 子路由。
   */
  import { ElMessage } from 'element-plus'
  import { useWorkflowList } from '../composables/useWorkflowList'
  import WorkflowListItem from './WorkflowListItem.vue'
  import WorkflowEmptyState from './WorkflowEmptyState.vue'

  const { items, loading, error } = useWorkflowList()

  const goTo = (id: string): void => {
    ElMessage.info(`即将打开工作流 ${id} 详情`)
  }
</script>

<style lang="scss" scoped>
  .sw-panel {
    width: 100%;
  }

  .sw-list {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(var(--sw-card-min-width, 360px), 1fr));
    gap: var(--space-md);
  }

  .sw-panel__loading,
  .sw-panel__error {
    padding: var(--space-md) 0;
  }
</style>
