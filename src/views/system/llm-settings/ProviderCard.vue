<template>
  <div class="provider-card" :class="{ expanded: editingId === p.id }">
    <div class="card-head" @click="toggleEdit(p)">
      <div class="card-head-left">
        <div class="provider-avatar" :class="p.providerType">
          <i :class="getProviderIcon(p.providerType)" />
        </div>
        <div class="provider-meta">
          <div class="provider-name">{{ p.name || '未命名 Provider' }}</div>
          <div class="provider-slug">{{ p.slug }}</div>
        </div>
      </div>
      <div class="card-head-right">
        <ElTag
          size="small"
          :type="p.providerType === 'ollama' ? 'info' : p.isEnabled ? 'success' : 'info'"
          effect="light"
        >
          {{ p.providerType === 'ollama' ? '本地' : p.isEnabled ? '已启用' : '已禁用' }}
        </ElTag>
        <ElTag v-if="p.apiKeyNeedsReset" size="small" type="warning" effect="light">
          需重新配置Key
        </ElTag>
        <ElButton
          type="danger"
          text
          size="small"
          class="delete-btn"
          @click.stop="$emit('delete', p)"
        >
          <i class="ri-delete-bin-line" />
        </ElButton>
        <div class="expand-icon" :class="{ rotated: editingId === p.id }">
          <i class="ri-arrow-down-s-line" />
        </div>
      </div>
    </div>

    <Transition name="slide-fade">
      <div v-if="editingId === p.id" class="card-body">
        <div class="form-divider" />
        <ElForm label-width="110px" label-position="left" size="default" class="provider-form">
          <div class="form-row">
            <ElFormItem label="Provider 类型" class="form-item-half">
              <ElSelect v-model="p.providerType" style="width: 100%" @change="onTypeChange(p)">
                <ElOption v-for="t in providerTypes" :key="t.type" :label="t.label" :value="t.type" />
              </ElSelect>
            </ElFormItem>
            <ElFormItem label="启用状态" class="form-item-half form-item-switch">
              <ElSwitch v-model="p.isEnabled" />
              <span class="switch-label">{{ p.isEnabled ? '启用' : '禁用' }}</span>
            </ElFormItem>
          </div>
          <div class="form-row">
            <ElFormItem label="名称" class="form-item-half">
              <ElInput v-model="p.name" placeholder="如：火山引擎" maxlength="100" />
            </ElFormItem>
            <ElFormItem label="标识" class="form-item-half">
              <ElInput v-model="p.slug" placeholder="unique-id（字母/数字/下划线/连字符）" maxlength="50" />
            </ElFormItem>
          </div>
          <ElFormItem label="API Base URL">
            <ElInput v-model="p.baseUrl" placeholder="https://api.example.com/v1" />
          </ElFormItem>
          <ElFormItem label="API Key">
            <div class="api-key-field">
              <ElInput
                v-model="apiKeyInputs[p.id]"
                :type="showKeyId === p.id ? 'text' : 'password'"
                :placeholder="
                  p.apiKeyNeedsReset
                    ? '加密密钥已更换，请重新输入'
                    : p.apiKeyMasked
                      ? '已保存（加密存储），留空不修改'
                      : 'sk-...'
                "
                @change="$emit('key-changed')"
              >
                <template #suffix>
                  <ElButton text size="small" tabindex="-1" @click="toggleShowKey(p.id)">
                    {{ showKeyId === p.id ? '隐藏' : '显示' }}
                  </ElButton>
                </template>
              </ElInput>
              <ElButton
                v-if="
                  p.apiKeyMasked &&
                  (!apiKeyInputs[p.id] || apiKeyInputs[p.id] === '__FROM_DB__') &&
                  !p.apiKeyNeedsReset
                "
                size="small"
                text
                @click.stop="$emit('copy-key', p)"
              >复制</ElButton>
            </div>
          </ElFormItem>
          <ElFormItem label="默认模型">
            <ElInput v-model="p.defaultModel" placeholder="如：gpt-4o / doubao-pro-32k" />
          </ElFormItem>
          <ElFormItem label="额外 Headers">
            <ElInput v-model="p.extraHeaders" type="textarea" :rows="2" placeholder='{"X-Custom": "value"}' />
          </ElFormItem>
        </ElForm>

        <div class="card-actions">
          <div class="actions-left">
            <ElButton size="small" :loading="testingId === p.id" v-auth="'llm:provider:test'" @click.stop="$emit('test', p)">
              <i class="ri-plug-line mr-1" />测试连接
            </ElButton>
            <Transition name="fade">
              <span
                v-if="testResults[p.id]"
                class="test-result"
                :class="testResults[p.id]?.success ? 'success' : 'fail'"
              >
                <i :class="testResults[p.id]?.success ? 'ri-check-line' : 'ri-close-line'" />
                {{ testResults[p.id]?.message }}
              </span>
            </Transition>
          </div>
          <div class="actions-right">
            <ElButton size="small" @click.stop="$emit('cancel', p)">取消</ElButton>
            <ElButton size="small" type="primary" v-auth="'llm:provider:save'" @click.stop="$emit('save', p)">
              <i class="ri-save-line mr-1" />保存
            </ElButton>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
  import type { ProviderConfig, ProviderTypeInfo } from '@/api/system/llm-settings'

  defineProps<{
    p: ProviderConfig
    providerTypes: ProviderTypeInfo[]
    editingId: string | null
    testingId: string | null
    showKeyId: string | null
    apiKeyInputs: Record<string, string>
    testResults: Record<string, any>
  }>()

  const emit = defineEmits<{
    (e: 'toggle', p: ProviderConfig): void
    (e: 'type-change', p: ProviderConfig): void
    (e: 'key-changed'): void
    (e: 'show-key-toggle', id: string): void
    (e: 'test', p: ProviderConfig): void
    (e: 'copy-key', p: ProviderConfig): void
    (e: 'save', p: ProviderConfig): void
    (e: 'cancel', p: ProviderConfig): void
    (e: 'delete', p: ProviderConfig): void
  }>()

  const getProviderIcon = (type: string) => {
    const iconMap: Record<string, string> = {
      openai: 'ri-openai-fill', openai_compat: 'ri-cloud-line', ollama: 'ri-computer-line',
      anthropic: 'ri-user-star-line', google: 'ri-google-fill', azure: 'ri-microsoft-fill'
    }
    return iconMap[type] || 'ri-robot-line'
  }

  const toggleEdit = (p: ProviderConfig) => emit('toggle', p)
  const onTypeChange = (p: ProviderConfig) => emit('type-change', p)
  const toggleShowKey = (id: string) => emit('show-key-toggle', id)
</script>

<style lang="scss" scoped>
  .provider-card {
    overflow: hidden;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-lg, 12px);
    transition: all 0.2s ease;
    &:hover { border-color: var(--art-primary-color, #409eff); box-shadow: var(--shadow-sm); }
    &.expanded { border-color: var(--art-primary-color, #409eff); }
  }
  .card-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; cursor: pointer; user-select: none; }
  .card-head-left { display: flex; gap: 12px; align-items: center; }
  .provider-avatar {
    display: flex; align-items: center; justify-content: center; width: 36px; height: 36px; font-size: 18px;
    color: var(--text-secondary, #606266); background: var(--art-bg-light, #f5f7fa); border-radius: var(--radius-sm, 6px);
    &.openai, &.openai_compat { color: #10a37f; background: var(--el-color-primary-light-9); }
    &.ollama { color: #0055d4; background: var(--el-color-primary-light-9); }
    &.anthropic { color: #d97757; background: var(--el-color-danger-light-9); }
    &.google { color: #4285f4; background: var(--el-color-success-light-9); }
    &.azure { color: #0078d4; background: var(--el-color-primary-light-9); }
  }
  .provider-meta { display: flex; flex-direction: column; gap: 1px; }
  .provider-name { font-size: 14px; font-weight: 600; line-height: 1.4; color: var(--text-primary, #1d2129); }
  .provider-slug { font-family: var(--font-mono); font-size: 11px; color: var(--text-muted, #86909c); }
  .card-head-right { display: flex; gap: 8px; align-items: center; }
  .delete-btn { opacity: 0; transition: opacity 0.15s ease; }
  .provider-card:hover .delete-btn { opacity: 1; }
  .expand-icon { font-size: 18px; color: var(--text-muted, #86909c); transition: transform 0.2s ease; &.rotated { transform: rotate(180deg); } }
  .card-body { padding: 0 20px 20px; }
  .form-divider { height: 1px; margin-bottom: 20px; background: var(--art-border-light, #ebeef5); }
  .provider-form { :deep(.el-form-item) { margin-bottom: 18px; } }
  .form-row { display: flex; gap: 24px; .form-item-half { flex: 1; min-width: 0; } }
  .form-item-switch { :deep(.el-form-item__content) { display: flex; gap: 8px; align-items: center; } }
  .switch-label { font-size: 12px; color: var(--text-muted, #86909c); }
  .api-key-field { display: flex; gap: 8px; align-items: center; width: 100%; }
  .card-actions { display: flex; gap: 12px; align-items: center; justify-content: space-between; padding-top: 4px; }
  .actions-left { display: flex; gap: 12px; align-items: center; }
  .test-result { padding: 3px 10px; font-size: 12px; border-radius: var(--radius-xs, 4px);
    &.success { color: var(--art-success, #67c23a); background: rgb(103 194 58 / 8%); }
    &.fail { color: var(--art-error, #f56c6c); background: rgb(245 108 108 / 8%); }
  }
  .slide-fade-enter-active, .slide-fade-leave-active { transition: all 0.2s ease; }
  .slide-fade-enter-from, .slide-fade-leave-to { max-height: 0; padding-top: 0; padding-bottom: 0; opacity: 0; }
  .fade-enter-active, .fade-leave-active { transition: opacity 0.15s ease; }
  .fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
