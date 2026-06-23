<!--
  ArtFieldEditor - 通用字段编辑器组件
  支持常见字段类型的可视化编辑：text/number/select/date/switch/textarea/password
-->
<template>
  <div class="art-field-editor">
    <ElForm
      ref="formRef"
      :model="formData"
      :rules="rules"
      :label-position="labelPosition"
      :label-width="labelWidth"
      v-bind="$attrs"
    >
      <!-- 动态渲染字段 -->
      <template v-for="field in fields" :key="field.name">
        <ElFormItem :label="field.label" :prop="field.name" :required="field.required">
          <!-- 文本输入 -->
          <template v-if="field.type === 'text' || field.type === 'input'">
            <ElInput
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              :maxlength="field.maxlength"
              :show-word-limit="field.showWordLimit"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 数字输入 -->
          <template v-else-if="field.type === 'number' || field.type === 'inputNumber'">
            <ElInputNumber
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :min="field.min"
              :max="field.max"
              :step="field.step"
              :precision="field.precision"
              :controls="field.controls !== false"
              :placeholder="field.placeholder"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 文本域 -->
          <template v-else-if="field.type === 'textarea'">
            <ElInput
              :model-value="formData[field.name] as any"
              type="textarea"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :rows="field.rows || 3"
              :maxlength="field.maxlength"
              :show-word-limit="field.showWordLimit"
              :clearable="field.clearable !== false"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 密码 -->
          <template v-else-if="field.type === 'password'">
            <ElInput
              :model-value="formData[field.name] as any"
              type="password"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :show-password="field.showPassword !== false"
              :clearable="field.clearable !== false"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 下拉选择 -->
          <template v-else-if="field.type === 'select'">
            <ElSelect
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              :filterable="field.filterable"
              :multiple="field.multiple"
              :collapse-tags="field.collapseTags"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            >
              <ElOption
                v-for="opt in field.options"
                :key="String(opt.value)"
                :label="opt.label"
                :value="opt.value"
                :disabled="opt.disabled"
              />
            </ElSelect>
          </template>

          <!-- 日期 -->
          <template v-else-if="field.type === 'date'">
            <ElDatePicker
              :model-value="formData[field.name] as any"
              type="date"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              :disabled="field.disabled"
              value-format="YYYY-MM-DD"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 日期时间 -->
          <template v-else-if="field.type === 'datetime'">
            <ElDatePicker
              :model-value="formData[field.name] as any"
              type="datetime"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              :disabled="field.disabled"
              value-format="YYYY-MM-DD HH:mm:ss"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 时间 -->
          <template v-else-if="field.type === 'time'">
            <ElTimePicker
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              :disabled="field.disabled"
              value-format="HH:mm:ss"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 开关 -->
          <template v-else-if="field.type === 'switch'">
            <ElSwitch
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :disabled="field.disabled"
              :active-text="field.activeText"
              :inactive-text="field.inactiveText"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 单选 -->
          <template v-else-if="field.type === 'radio'">
            <ElRadioGroup
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :disabled="field.disabled"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            >
              <ElRadio
                v-for="opt in field.options"
                :key="String(opt.value)"
                :label="opt.value"
                :disabled="opt.disabled"
              >
                {{ opt.label }}
              </ElRadio>
            </ElRadioGroup>
          </template>

          <!-- 复选框 -->
          <template v-else-if="field.type === 'checkbox'">
            <ElCheckboxGroup
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :disabled="field.disabled"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            >
              <ElCheckbox
                v-for="opt in field.options"
                :key="String(opt.value)"
                :label="opt.value"
                :disabled="opt.disabled"
              >
                {{ opt.label }}
              </ElCheckbox>
            </ElCheckboxGroup>
          </template>

          <!-- 颜色选择 -->
          <template v-else-if="field.type === 'color'">
            <ElColorPicker
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :disabled="field.disabled"
              :show-alpha="field.showAlpha"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 滑块 -->
          <template v-else-if="field.type === 'slider'">
            <ElSlider
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :min="field.min ?? 0"
              :max="field.max ?? 100"
              :step="field.step ?? 1"
              :disabled="field.disabled"
              :show-input="field.showInput"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>

          <!-- 默认: 文本输入 -->
          <template v-else>
            <ElInput
              :model-value="formData[field.name] as any"
              v-bind="field.props"
              :placeholder="field.placeholder"
              :clearable="field.clearable !== false"
              @update:model-value="
                (v: unknown) => {
                  formData[field.name] = v
                }
              "
            />
          </template>
        </ElFormItem>
      </template>
    </ElForm>
  </div>
</template>

<script setup lang="ts">
  import type { FormInstance, FormRules } from '@/utils/element'

  // ─── 类型定义 ────────────────────────────────────────────────────────────────

  export interface FieldOption {
    label: string
    value: string | number | boolean
    disabled?: boolean
  }

  export interface FieldProps {
    [key: string]: unknown
  }

  export interface FieldDefinition {
    /** 字段名 */
    name: string
    /** 显示标签 */
    label?: string
    /** 字段类型 */
    type:
      | 'text'
      | 'input'
      | 'number'
      | 'inputNumber'
      | 'textarea'
      | 'password'
      | 'select'
      | 'date'
      | 'datetime'
      | 'time'
      | 'switch'
      | 'radio'
      | 'checkbox'
      | 'color'
      | 'slider'
      | string
    /** 默认值 */
    defaultValue?: unknown
    /** 是否必填 */
    required?: boolean
    /** 占位文本 */
    placeholder?: string
    /** 是否可清除 */
    clearable?: boolean
    /** 是否禁用 */
    disabled?: boolean
    /** 最大值 */
    min?: number
    /** 最小值 */
    max?: number
    /** 步进值 */
    step?: number
    /** 精度（数字） */
    precision?: number
    /** 是否显示步进按钮 */
    controls?: boolean
    /** 最大长度 */
    maxlength?: number
    /** 显示字数统计 */
    showWordLimit?: boolean
    /** 文本域行数 */
    rows?: number
    /** 密码显示切换 */
    showPassword?: boolean
    /** 下拉选项 */
    options?: FieldOption[]
    /** 是否可搜索 */
    filterable?: boolean
    /** 是否多选 */
    multiple?: boolean
    /** 多选折叠标签 */
    collapseTags?: boolean
    /** 开关开启文本 */
    activeText?: string
    /** 开关关闭文本 */
    inactiveText?: string
    /** 颜色选择器显示透明度 */
    showAlpha?: boolean
    /** 滑块显示输入框 */
    showInput?: boolean
    /** 自定义属性 */
    props?: FieldProps
  }

  // ─── Props & Emits ────────────────────────────────────────────────────────────

  const props = withDefaults(
    defineProps<{
      /** 字段定义列表 */
      fields: FieldDefinition[]
      /** 表单数据（v-model） */
      modelValue?: Record<string, unknown>
      /** 表单校验规则 */
      rules?: FormRules
      /** 标签位置 */
      labelPosition?: 'left' | 'right' | 'top'
      /** 标签宽度 */
      labelWidth?: string | number
    }>(),
    {
      modelValue: () => ({}),
      labelPosition: 'right',
      labelWidth: '120px'
    }
  )

  const emit = defineEmits<{
    (e: 'update:modelValue', v: Record<string, unknown>): void
  }>()

  // ─── 内部状态 ────────────────────────────────────────────────────────────────

  const formRef = ref<FormInstance>()
  // Internal form data type — fields may hold strings, numbers, booleans, arrays, etc.
  type FormData = Record<string, unknown>

  // 内部表单数据
  const formData = ref<FormData>({})

  // 初始化默认值
  watch(
    () => props.modelValue,
    (val) => {
      const newData: FormData = { ...(val as FormData) }
      let changed = false
      for (const field of props.fields) {
        if (field.name && !(field.name in newData)) {
          if (field.type === 'checkbox') {
            newData[field.name] = (field.defaultValue as string[]) ?? []
          } else if (
            field.type === 'number' ||
            field.type === 'inputNumber' ||
            field.type === 'slider'
          ) {
            newData[field.name] = (field.defaultValue as number) ?? null
          } else if (field.type === 'switch') {
            newData[field.name] = (field.defaultValue as boolean) ?? false
          } else {
            newData[field.name] = (field.defaultValue as string) ?? null
          }
          changed = true
        }
      }
      if (changed) {
        formData.value = newData
        emit('update:modelValue', newData as Record<string, unknown>)
      }
    },
    { immediate: true }
  )

  // 同步变更到父组件
  watch(
    formData,
    (val) => {
      emit('update:modelValue', val as Record<string, unknown>)
    },
    { deep: true }
  )

  // ─── 暴露方法 ────────────────────────────────────────────────────────────────

  defineExpose<{
    validate: () => Promise<boolean>
    validateField: (prop: string) => Promise<void>
    clearValidate: () => void
    resetFields: () => void
  }>({
    validate: async () => {
      if (!formRef.value) return true
      try {
        await formRef.value.validate()
        return true
      } catch (error: unknown) {
        console.error('[index->unknown] error:', error)
        return false
      }
    },
    validateField: async (prop: string) => {
      await formRef.value?.validateField(prop)
    },
    clearValidate: () => {
      formRef.value?.clearValidate()
    },
    resetFields: () => {
      formRef.value?.resetFields()
    }
  })
</script>

<style scoped>
  .art-field-editor {
    width: 100%;
  }
</style>
