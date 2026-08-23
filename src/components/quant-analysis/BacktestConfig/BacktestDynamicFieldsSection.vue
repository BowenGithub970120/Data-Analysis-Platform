<template>
  <section class="config-section">
    <div class="section-title">{{ title }}</div>
    <div class="form-grid form-grid--quad responsive-auto-grid">
      <div v-for="field in fields" :key="field.key" class="field-block">
        <label>{{ field.label }}</label>
        <el-input-number
          v-if="field.type === 'number' || field.type === 'integer'"
          :model-value="(params as any)[field.key]"
          :step="resolveStep(field)"
          :precision="field.type === 'integer' ? 0 : undefined"
          :controls="field.type !== 'integer'"
          size="default"
          controls-position="right"
          @update:model-value="(val: unknown) => onFieldChange(field.key, val)"
        />
        <el-switch
          v-else-if="field.type === 'boolean'"
          :model-value="(params as any)[field.key]"
          @update:model-value="(v: unknown) => onFieldChange(field.key, v)"
        />
        <el-select
          v-else-if="field.type === 'select'"
          :model-value="(params as any)[field.key]"
          size="default"
          :placeholder="field.placeholder || `请选择${field.label}`"
          @update:model-value="(v: unknown) => onFieldChange(field.key, v)"
        >
          <el-option
            v-for="option in field.options || []"
            :key="String(option.value)"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-input
          v-else
          :model-value="(params as any)[field.key]"
          :placeholder="field.placeholder || `请输入${field.label}`"
          @update:model-value="(v: unknown) => onFieldChange(field.key, v)"
        />
        <span v-if="field.description" class="field-help">{{ field.description }}</span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
  import { useBacktestConfigFormatters } from './composables'
  import type { StrategyParameterField } from '@/strategies'
  import type { BacktestRequest } from '@/api/quant/backtrader'

  defineOptions({ name: 'BacktestDynamicFieldsSection' })

  defineProps<{
    title: string
    fields: StrategyParameterField[]
    params: BacktestRequest
  }>()

  const emit = defineEmits<{
    'field-change': [key: string, value: unknown]
  }>()

  // 纯函数格式化器（无状态，可安全在子组件中独立调用）
  const { resolveStep } = useBacktestConfigFormatters()

  // 子组件不直接写 props.params：把变更上抛，由父级（params 的真正持有者）统一写入，
  // 避免 vue/no-mutating-props，并保持单一写入源。
  function onFieldChange(key: string, value: unknown) {
    emit('field-change', key, value)
  }
</script>

<style scoped lang="scss">
  @use '../../../views/quant-analysis/quant-common';

  .config-section {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .section-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--art-gray-700);
    text-transform: uppercase;
    letter-spacing: 0.08em;
  }

  .form-grid {
    display: grid;
    gap: 12px;
  }

  .form-grid--quad {
    grid-template-columns: repeat(4, minmax(0, 1fr));

    @media (width <= 1280px) {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    @media (width <= 960px) {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    @media (max-width: ($breakpoint-sm - 1px)) {
      grid-template-columns: 1fr;
    }
  }

  .responsive-auto-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }

  .field-block--span-2 {
    grid-column: span 2;
  }

  .field-block {
    display: flex;
    flex-direction: column;
    gap: 8px;

    label {
      font-size: 12px;
      font-weight: 600;
      color: var(--art-gray-700);
    }

    // 日期选择器、下拉、数字输入框全部撑满格子
    :deep(.el-date-editor),
    :deep(.el-input-number),
    :deep(.el-select),
    :deep(.el-input) {
      width: 100%;
    }
  }

  // 响应式：1280px 以下折为 3 列
  @media (width <= 1280px) {
    .responsive-auto-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  // 响应式：960px 以下折为 2 列
  @media (width <= 960px) {
    .responsive-auto-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .field-block--span-2 {
      grid-column: span 2;
    }
  }

  // 响应式：640px 以下单列
  @media (max-width: ($breakpoint-sm - 1px)) {
    .responsive-auto-grid,
    .form-grid--quad {
      grid-template-columns: 1fr;
    }

    .field-block--span-2 {
      grid-column: span 1;
    }
  }

  .field-help {
    font-size: 11px;
    line-height: 1.5;
    color: var(--art-gray-500);
  }
</style>
