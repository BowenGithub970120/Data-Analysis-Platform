<template>
  <!-- 保存为模板对话框 -->
  <el-dialog
    :model-value="showSaveDialog"
    title="保存为模板"
    width="min(420px, calc(100vw - 32px))"
    @update:model-value="emit('update:showSaveDialog', $event)"
  >
    <el-form label-width="80px">
      <el-form-item label="模板名称">
        <el-input
          :model-value="templateName"
          placeholder="输入模板名称"
          @update:model-value="emit('update:templateName', $event)"
        />
      </el-form-item>
      <el-form-item label="描述">
        <el-input
          :model-value="templateDesc"
          type="textarea"
          :rows="3"
          placeholder="可选描述"
          @update:model-value="emit('update:templateDesc', $event)"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="emit('update:showSaveDialog', false)">取消</el-button>
      <el-button type="primary" @click="emit('save')">保存</el-button>
    </template>
  </el-dialog>

  <!-- 从模板创建对话框 -->
  <el-dialog
    :model-value="showListDialog"
    title="从模板创建"
    width="min(480px, calc(100vw - 32px))"
    @update:model-value="emit('update:showListDialog', $event)"
  >
    <div v-if="templateList.length === 0" class="wf-empty-history">
      <i class="ri-inbox-line"></i>
      <p>暂无可用模板</p>
    </div>
    <div v-else class="wf-history-list">
      <div
        v-for="tpl in templateList"
        :key="tpl.id as string"
        class="wf-history-item"
        @click="emit('createFromTemplate', tpl)"
      >
        <div class="wf-history-item__header">
          <strong>{{ (tpl.name as string) || '未命名模板' }}</strong>
        </div>
        <div class="wf-history-item__meta">
          <span v-if="tpl.description">{{ tpl.description as string }}</span>
          <span>{{ formatQuantTime(tpl.created_at as string) }}</span>
        </div>
      </div>
    </div>
  </el-dialog>
</template>

<script setup lang="ts">
  import { formatQuantTime } from '../../quant-common'

  defineOptions({ name: 'WorkflowTemplateDialog' })

  defineProps<{
    showSaveDialog: boolean
    showListDialog: boolean
    templateName: string
    templateDesc: string
    templateList: Record<string, unknown>[]
  }>()

  const emit = defineEmits<{
    'update:showSaveDialog': [value: boolean]
    'update:showListDialog': [value: boolean]
    'update:templateName': [value: string]
    'update:templateDesc': [value: string]
    save: []
    createFromTemplate: [tpl: Record<string, unknown>]
  }>()

  const _handleCreateFromTemplate = (tpl: Record<string, unknown>) =>
    emit('createFromTemplate', tpl as Record<string, unknown>)
</script>

<style lang="scss" scoped>
  @use '../../quant-common' as *;

  .wf-empty-history {
    padding: 40px 0;
    color: var(--quant-text-muted, var(--art-gray-700));
    text-align: center;

    i {
      display: block;
      margin-bottom: 8px;
      font-size: 36px;
      opacity: 0.4;
    }

    p {
      font-size: 13px;
    }
  }

  .wf-history-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .wf-history-item {
    padding: 12px;
    cursor: pointer;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);
    transition: all 0.2s;

    &:hover {
      border-color: var(--el-color-primary, var(--art-primary));
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
      font-size: 13px;
    }

    &__meta {
      display: flex;
      gap: 12px;
      align-items: center;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }
</style>
