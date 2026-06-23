<template>
  <!-- 因子编辑器抽屉（v2.0：从顶级 Tab 降级为右上角工具抽屉） -->
  <el-drawer
    :model-value="modelValue"
    title="因子编辑器"
    direction="rtl"
    size="80%"
    :append-to-body="true"
    class="fed-drawer"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="fed-drawer-header">
        <span class="fed-drawer-title">
          <i class="ri-code-s-slash-line"></i>
          因子编辑器
        </span>
        <span class="fed-drawer-subtitle">编辑/创建因子后，保存即刷新全局因子列表</span>
      </div>
    </template>

    <!-- 直接复用 FactorEditorPanel 内容，无需重写逻辑 -->
    <FactorEditorPanel class="fed-panel" />
  </el-drawer>
</template>

<script setup lang="ts">
  import FactorEditorPanel from './FactorEditorPanel.vue'

  defineProps<{
    modelValue: boolean
  }>()

  const emit = defineEmits<{
    'update:modelValue': [val: boolean]
  }>()
</script>

<style lang="scss" scoped>
  .fed-drawer-header {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }

  .fed-drawer-title {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 700;
    color: var(--art-gray-900);

    i {
      font-size: 18px;
      color: var(--el-color-primary);
    }
  }

  .fed-drawer-subtitle {
    font-size: 12px;
    color: var(--art-gray-500);
    padding-left: 26px;
  }

  .fed-panel {
    height: 100%;
  }
</style>
