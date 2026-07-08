<template>
  <div class="sw-panel">
    <div v-if="loading" class="sw-panel__loading">
      <el-skeleton :rows="3" animated />
    </div>

    <div v-else-if="error" class="sw-panel__error">
      <el-alert :title="error" type="error" show-icon :closable="false" />
    </div>

    <ExperimentEmptyState v-else-if="items.length === 0" />

    <div v-else class="sw-list">
      <ExperimentListItem
        v-for="exp in items"
        :key="exp.id"
        :experiment="exp"
        @navigate="goTo"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * T6 优化：点击实验项不直接跳父路由，改为原地提示
   * "即将打开实验 XXX 详情"，避免在没有 child route 的情况下误跳。
   * 后续如需真实详情页，可加 :to="`/quant-analysis/experiment/${id}`" 子路由。
   */
  import { ElMessage } from 'element-plus'
  import { useExperimentList } from '../composables/useExperimentList'
  import ExperimentListItem from './ExperimentListItem.vue'
  import ExperimentEmptyState from './ExperimentEmptyState.vue'

  const { items, loading, error } = useExperimentList()

  const goTo = (id: string): void => {
    ElMessage.info(`即将打开实验 ${id} 详情`)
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
