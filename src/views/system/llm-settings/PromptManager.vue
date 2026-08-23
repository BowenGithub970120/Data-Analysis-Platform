<template>
  <div class="prompt-manager">
    <div class="prompt-grid">
      <div v-for="pt in prompts" :key="pt.id" class="prompt-card glass-card">
        <div class="prompt-card-head">
          <div class="prompt-card-title">{{ pt.name }}</div>
          <ElTag size="small" effect="light">{{ pt.category }}</ElTag>
        </div>
        <div class="prompt-card-body"
          >{{ pt.content?.slice(0, 120) }}{{ pt.content?.length > 120 ? '...' : '' }}</div
        >
        <div class="prompt-card-actions">
          <ElButton
            v-if="!pt.isBuiltin"
            v-auth="'llm:prompt:edit'"
            size="small"
            text
            type="primary"
            @click="$emit('edit', pt)"
            >编辑</ElButton
          >
          <ElButton
            v-if="!pt.isBuiltin"
            v-auth="'llm:prompt:delete'"
            size="small"
            text
            type="danger"
            @click="$emit('delete', pt)"
            >删除</ElButton
          >
          <ElButton v-auth="'llm:prompt:preview'" size="small" text @click="$emit('preview', pt)"
            >预览</ElButton
          >
        </div>
      </div>
    </div>
    <div v-if="!prompts.length" class="empty-table-state"
      ><i class="ri-markdown-line" /><p>暂无模板</p></div
    >

    <!-- 编辑弹窗 -->
    <ElDialog
      :model-value="dialogVisible"
      :title="editingPromptId ? '编辑模板' : '新增模板'"
      width="560px"
      destroy-on-close
      @update:model-value="$emit('update:dialogVisible', $event)"
    >
      <ElForm label-width="80px" style="padding: 8px 0">
        <ElFormItem label="名称"
          ><ElInput
            :model-value="promptForm.name"
            placeholder="如：量化回测分析"
            @update:model-value="updatePromptForm('name', $event)"
        /></ElFormItem>
        <ElFormItem label="分类"
          ><ElInput
            :model-value="promptForm.category"
            placeholder="如：量化"
            @update:model-value="updatePromptForm('category', $event)"
        /></ElFormItem>
        <ElFormItem label="内容"
          ><ElInput
            :model-value="promptForm.content"
            type="textarea"
            :rows="8"
            placeholder="System Prompt 内容..."
            @update:model-value="updatePromptForm('content', $event)"
        /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="$emit('update:dialogVisible', false)">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="$emit('save-prompt')">保存</ElButton>
      </template>
    </ElDialog>

    <!-- 预览弹窗 -->
    <ElDialog
      :model-value="previewVisible"
      title="模板预览"
      width="600px"
      @update:model-value="$emit('update:previewVisible', $event)"
    >
      <div class="prompt-preview-content">
        <div class="preview-name">{{ previewingPrompt?.name }}</div>
        <ElTag size="small" effect="light">{{ previewingPrompt?.category }}</ElTag>
        <div class="preview-body">{{ previewingPrompt?.content }}</div>
      </div>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import type { PromptTemplateItem } from '@/api/system/llm-settings'
  import { reactive } from 'vue'

  defineProps<{
    prompts: PromptTemplateItem[]
    dialogVisible: boolean
    previewVisible: boolean
    editingPromptId: number | null
    previewingPrompt: PromptTemplateItem | null
    saving: boolean
  }>()

  defineEmits<{
    (e: 'edit', p: PromptTemplateItem): void
    (e: 'delete', p: PromptTemplateItem): void
    (e: 'preview', p: PromptTemplateItem): void
    (e: 'save-prompt'): void
    (e: 'update:dialogVisible', v: boolean): void
    (e: 'update:previewVisible', v: boolean): void
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    (e: 'update:promptForm', v: any): void
  }>()

  const promptForm = reactive({ name: '', category: '通用', content: '' })

  const updatePromptForm = (field: string, val: string) => {
    ;(promptForm as any)[field] = val // eslint-disable-line @typescript-eslint/no-explicit-any -- 动态表单键（运行时 schema 未知）
  }
</script>

<style lang="scss" scoped>
  .prompt-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }
  .prompt-card {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 18px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition: all 0.2s ease;
    &:hover {
      border-color: var(--art-primary-color, #409eff);
      box-shadow: var(--shadow-sm);
    }
  }
  .prompt-card-head {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }
  .prompt-card-title {
    overflow: hidden;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .prompt-card-body {
    flex: 1;
    min-height: 36px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--text-muted, #86909c);
  }
  .prompt-card-actions {
    display: flex;
    gap: 4px;
    padding-top: 4px;
    border-top: 1px solid var(--art-border-light, #ebeef5);
  }
  .prompt-preview-content {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 4px 0;
  }
  .preview-name {
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
  }
  .preview-body {
    max-height: 400px;
    padding: 16px;
    overflow-y: auto;
    font-size: 13px;
    line-height: 1.7;
    color: var(--text-secondary, #606266);
    white-space: pre-wrap;
    background: var(--art-bg-light, #f5f7fa);
    border-radius: var(--radius-sm, 6px);
  }
  .empty-table-state {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    padding: 48px 24px;
    font-size: 13px;
    color: var(--text-muted, #86909c);
    i {
      font-size: 32px;
      opacity: 0.4;
    }
  }
</style>
