@ts-nocheck
<template>
  <SectionShell
    title="高级设置（算法调优）"
    badge="专业"
    :active="active"
    @toggle="$emit('toggle')"
  >
    <div class="drawer-guide" style="color: var(--el-color-warning)">
      <i class="ri:alert-line" style="margin-right: 4px"></i>
      非专业人员请保持默认设置，随意更改可能导致预测结果失真。
    </div>
    <!-- 模型参数（独立区域） -->
    <div v-if="hasSchemaParams" class="model-params-panel">
      <div class="model-params-panel__title">
        <span class="model-params-panel__accent"></span>
        模型参数
      </div>
      <ElForm label-position="top" size="small" @submit.prevent>
        <template v-for="group in modelStore.currentSchema?.schema.groups" :key="group.name">
          <ElFormItem v-for="field in group.fields" :key="field.key" :label="field.label">
            <ElInputNumber
              v-if="field.component === 'input-number' || !field.component"
              :model-value="(modelStore.formValues[field.key] ?? undefined) as number"
              :min="field.min"
              :max="field.max"
              :step="field.step ?? 1"
              controls-position="right"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <ElSelect
              v-else-if="field.component === 'select' && field.options"
              :model-value="modelStore.formValues[field.key] as any"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            >
              <ElOption
                v-for="opt in field.options"
                :key="String(opt.value)"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
            <ElSwitch
              v-else-if="field.component === 'switch'"
              :model-value="Boolean(modelStore.formValues[field.key])"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <ElInput
              v-else
              :model-value="String(modelStore.formValues[field.key] ?? '')"
              class="w-full"
              @update:model-value="modelStore.updateField(field.key, $event)"
            />
            <div v-if="field.description" class="drawer-help-text">{{ field.description }}</div>
          </ElFormItem>
        </template>
      </ElForm>
    </div>
    <div v-else class="drawer-help-text"> 当前分国模型使用 auto 模式，无需手动配置参数。 </div>
  </SectionShell>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useMarketInsightModelStore } from '@/store/modules/market-insight'
  import SectionShell from './SectionShell.vue'

  const modelStore = useMarketInsightModelStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()

  const hasSchemaParams = computed(() => {
    const groups = modelStore.currentSchema?.schema.groups
    return groups && groups.length > 0 && groups.some((g) => g.fields.length > 0)
  })
</script>

<style lang="scss" scoped>
  @use './shared';
</style>
