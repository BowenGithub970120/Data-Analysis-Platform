<!--
  TemplateCloneDialog.vue — 克隆策略模板对话框
  
  输入新策略名称后确认克隆操作。
  必填校验：策略名称不能为空。
  T04 P1-3
-->
<template>
  <el-dialog
    :model-value="visible"
    :title="dialogTitle"
    width="480px"
    :close-on-click-modal="false"
    destroy-on-close
    @update:model-value="handleVisibleChange"
    @close="handleClose"
  >
    <div class="clone-dialog__body">
      <p v-if="template" class="clone-dialog__hint">
        将「<strong>{{ template.name }}</strong
        >」克隆为新策略，请为新策略命名：
      </p>
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        @submit.prevent="handleConfirm"
      >
        <el-form-item label="新策略名称" prop="newStrategyName">
          <el-input
            v-model="form.newStrategyName"
            placeholder="请输入新策略名称"
            maxlength="60"
            show-word-limit
            clearable
            @keyup.enter="handleConfirm"
          />
        </el-form-item>
      </el-form>
    </div>

    <template #footer>
      <el-button @click="handleClose">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="handleConfirm"> 确认克隆 </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { ref, reactive, computed, watch } from 'vue'
  import type { FormInstance, FormRules } from 'element-plus'
  import type { StrategyTemplate } from '../types'

  interface Props {
    /** 对话框可见性 */
    visible: boolean
    /** 当前选中的模板 */
    template: StrategyTemplate | null
  }

  interface Emits {
    /** 确认克隆，携带新策略名称 */
    (e: 'confirm', newStrategyName: string): void
    /** 关闭对话框 */
    (e: 'close'): void
  }

  const props = defineProps<Props>()
  const emit = defineEmits<Emits>()

  const formRef = ref<FormInstance>()
  const submitting = ref<boolean>(false)

  let form = reactive({
    newStrategyName: ''
  })

  const rules: FormRules = {
    newStrategyName: [
      { required: true, message: '请输入新策略名称', trigger: 'blur' },
      { min: 2, max: 60, message: '策略名称长度需在 2-60 个字符之间', trigger: 'blur' },
      {
        pattern: /^[a-zA-Z0-9_\u4e00-\u9fa5\s()（）-]+$/,
        message: '策略名称包含不允许的字符',
        trigger: 'blur'
      }
    ]
  }

  const dialogTitle = computed<string>(() => {
    return props.template ? `克隆策略模板：${props.template.name}` : '克隆策略模板'
  })

  // ── 当模板变化时重置表单 ──────────────────

  watch(
    () => props.template?.id,
    () => {
      form.newStrategyName = ''
      formRef.value?.resetFields()
    }
  )

  // ── 事件处理 ──────────────────────────────

  function handleVisibleChange(val: boolean): void {
    if (!val) {
      handleClose()
    }
  }

  function handleClose(): void {
    form.newStrategyName = ''
    formRef.value?.resetFields()
    emit('close')
  }

  async function handleConfirm(): Promise<void> {
    if (!formRef.value) return
    try {
      await formRef.value.validate()
      const name = form.newStrategyName.trim()
      if (!name) {
        return
      }
      emit('confirm', name)
      form.newStrategyName = ''
      formRef.value.resetFields()
    } catch {
      // 校验不通过，不做任何操作
    }
  }
</script>

<style scoped lang="scss">
  .clone-dialog {
    &__body {
      padding: 4px 0;
    }

    &__hint {
      margin: 0 0 16px;
      font-size: 0.875rem;
      color: var(--text-secondary);
      line-height: 1.6;

      strong {
        color: var(--text-primary);
        font-weight: 600;
      }
    }
  }
</style>
