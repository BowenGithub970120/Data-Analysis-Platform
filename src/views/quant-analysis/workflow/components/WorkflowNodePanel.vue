<template>
  <div class="wf-panel glass-card">
    <h3 class="wf-panel__title"><i class="ri-apps-2-line"></i> 节点</h3>
    <el-collapse
      :model-value="expandedGroups"
      @update:model-value="$emit('update:expandedGroups', $event as string[])"
    >
      <el-collapse-item
        v-for="group in nodeGroups"
        :key="group.key"
        :name="group.key"
        :title="group.label"
      >
        <div
          v-for="node in group.nodes"
          :key="node.type"
          class="wf-node-item"
          draggable="true"
          @dragstart="$emit('drag-start', $event, node)"
        >
          <i :class="node.icon"></i>
          <span>{{ node.label }}</span>
        </div>
      </el-collapse-item>
    </el-collapse>
  </div>
</template>

<script setup lang="ts">
  import type { NodeGroupItem } from '../composables/useNodeDragDrop'

  interface Props {
    nodeGroups: NodeGroupItem[]
    expandedGroups: string[]
  }

  defineProps<Props>()

  defineEmits<{
    'update:expandedGroups': [value: string[]]
    'drag-start': [event: DragEvent, node: { type: string; label: string; icon: string }]
  }>()
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-panel {
    padding: 12px;
    overflow-y: auto;

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 8px;
      font-size: 14px;
      font-weight: 600;
    }
  }

  .wf-node-item {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 10px;
    margin-bottom: 4px;
    font-size: 13px;
    cursor: grab;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 8px;
    transition: all 0.2s;

    &:hover {
      background: rgba(var(--quant-accent-rgb), 0.08);
      border-color: var(--el-color-primary, var(--art-primary));
    }

    &:active {
      cursor: grabbing;
    }

    i {
      color: var(--el-color-primary, var(--art-primary));
    }
  }
</style>
