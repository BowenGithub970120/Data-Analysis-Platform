<template>
  <Teleport to="body">
    <div v-if="modelValue" class="modal-backdrop" @click.self="cancel">
      <div class="modal-dialog">
        <h3 class="modal-title">{{ initialData.id ? '编辑关键词组' : '新建关键词组' }}</h3>
        <div class="modal-body">
          <div class="form-group">
            <label class="form-label">组名称 <span class="text-danger">*</span></label>
            <input
              v-model="form.name"
              class="input-field w-full"
              placeholder="例：牛肉核心词-中文"
            />
          </div>
          <div class="form-group">
            <label class="form-label">描述</label>
            <input v-model="form.description" class="input-field w-full" placeholder="可选描述" />
          </div>
          <div class="form-row">
            <div class="form-group flex-1">
              <label class="form-label">权重（命中加分）</label>
              <select v-model.number="form.weight" class="input-field w-full">
                <option :value="-3">-3（强排除）</option>
                <option :value="-2">-2（排除）</option>
                <option :value="1">+1（弱匹配）</option>
                <option :value="2">+2（中匹配）</option>
                <option :value="3">+3（强匹配）</option>
              </select>
            </div>
            <div class="form-group flex items-end pb-1">
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="form.is_exclude" type="checkbox" class="w-4 h-4 accent-danger" />
                <span class="text-sm text-text-secondary">排除词组</span>
              </label>
            </div>
          </div>
          <div class="form-group">
            <div class="flex items-center justify-between mb-1.5">
              <label class="form-label !mb-0">关键词列表（每行一个）</label>
              <span class="kgm-muted"
                >{{ form.keywordsText.split('\n').filter((l: string) => l.trim()).length }} 个</span
              >
            </div>
            <textarea
              v-model="form.keywordsText"
              class="input-field w-full font-mono text-xs resize-none"
              rows="12"
              placeholder="每行输入一个关键词，支持中英文及多语言"
            />
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn-ghost btn-sm" @click="cancel">取消</button>
          <button
            :disabled="saving || !form.name.trim()"
            class="btn-primary btn-sm"
            @click="handleSave"
          >
            {{ saving ? '保存中...' : '保存' }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'

  interface InitialData {
    id: number | null
    name: string
    description: string
    weight: number
    is_exclude: boolean
    keywordsText: string
  }

  interface Props {
    modelValue: boolean
    initialData: InitialData
    saving: boolean
  }

  const props = defineProps<Props>()
  const emit = defineEmits<{
    (e: 'update:modelValue', value: boolean): void
    (
      e: 'save',
      payload: {
        id: number | null
        name: string
        description: string
        keywords: string[]
        weight: number
        is_exclude: boolean
      }
    ): void
  }>()

  const form = ref({
    name: '',
    description: '',
    weight: 3,
    is_exclude: false,
    keywordsText: ''
  })

  // 监听 modelValue 和 initialData 变化，同步到本地表单
  watch(
    () => [props.modelValue, props.initialData],
    ([visible]) => {
      if (visible) {
        form.value = {
          name: props.initialData.name,
          description: props.initialData.description,
          weight: props.initialData.weight,
          is_exclude: props.initialData.is_exclude,
          keywordsText: props.initialData.keywordsText
        }
      }
    },
    { deep: true }
  )

  function handleSave() {
    if (!form.value.name.trim()) return
    const keywords = form.value.keywordsText
      .split('\n')
      .map((l: string) => l.trim())
      .filter(Boolean)
    emit('save', {
      id: props.initialData.id,
      name: form.value.name,
      description: form.value.description,
      keywords,
      weight: form.value.weight,
      is_exclude: form.value.is_exclude
    })
  }

  function cancel() {
    emit('update:modelValue', false)
  }
</script>

<style scoped lang="scss">
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 3000;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--el-overlay-color-lighter, var(--el-mask-color));
  }

  .kgm-muted {
    font-size: 12px;
    color: var(--art-gray-600);
  }

  /* Teleport 至 body 后作用域属性仍在，scoped 规则可命中 */
  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .modal-backdrop * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
