<template>
  <div class="sr-form-grid">
    <!-- Row 1: 策略名称 + 策略分类 + 版本号 -->
    <div>
      <label class="quant-label quant-label--prominent"
        >策略名称 <span class="label-required">*</span></label
      >
      <el-input
        v-model="localName"
        placeholder="例如：双均线趋势策略"
        maxlength="50"
        show-word-limit
      />
    </div>
    <div>
      <label class="quant-label quant-label--prominent">策略分类</label>
      <el-select v-model="localCategory" class="w-full" placeholder="选择分类">
        <el-option v-for="option in categories" :key="option" :label="option" :value="option" />
      </el-select>
    </div>
    <div>
      <label class="quant-label quant-label--prominent">版本号</label>
      <el-input v-model="localVersion" placeholder="v1.0.0" />
    </div>

    <!-- Row 2: 适用资产 + 策略标签 (span 2) -->
    <div>
      <label class="quant-label quant-label--prominent">适用资产</label>
      <el-select v-model="localAssetType" class="w-full">
        <el-option label="股票" value="股票" />
        <el-option label="期货" value="期货" />
        <el-option label="期权" value="期权" />
      </el-select>
    </div>
    <div class="sr-field--span-2">
      <TagsManager
        :model-value="draftTags"
        :max-tags="10"
        @update:model-value="$emit('update:tags', $event)"
      />
    </div>

    <!-- Row 3: 策略说明 (全宽) -->
    <div class="sr-field--full">
      <label class="quant-label quant-label--prominent">策略说明</label>
      <el-input
        v-model="localSummary"
        type="textarea"
        :rows="3"
        placeholder="描述策略思路、信号规则与适用场景"
        maxlength="500"
        show-word-limit
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { ResearchStrategy, StrategyAssetType } from '@/strategies'
  import TagsManager from './TagsManager.vue'

  const props = defineProps<{
    modelValue: ResearchStrategy
    categories: string[]
    draftTags: string[]
  }>()

  const emit = defineEmits<{
    'update:modelValue': [value: ResearchStrategy]
    'update:tags': [value: string[]]
  }>()

  const categories = props.categories

  const localName = computed({
    get: () => props.modelValue?.name ?? '',
    set: (val: string) => emit('update:modelValue', { ...props.modelValue, name: val })
  })

  const localCategory = computed({
    get: () => props.modelValue?.category ?? '趋势',
    set: (val: string) => emit('update:modelValue', { ...props.modelValue, category: val })
  })

  const localAssetType = computed({
    get: () => props.modelValue?.assetType ?? ('股票' as StrategyAssetType),
    set: (val: string) =>
      emit('update:modelValue', { ...props.modelValue, assetType: val as StrategyAssetType })
  })

  const localVersion = computed({
    get: () => props.modelValue?.version ?? 'v1.0.0',
    set: (val: string) => emit('update:modelValue', { ...props.modelValue, version: val })
  })

  const localSummary = computed({
    get: () => props.modelValue?.summary ?? '',
    set: (val: string) => emit('update:modelValue', { ...props.modelValue, summary: val })
  })
</script>

<style lang="scss" scoped>
  .sr-form-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;

    .sr-field--span-2 {
      grid-column: span 2;
    }

    .sr-field--full {
      grid-column: 1 / -1;
    }
  }

  .w-full {
    width: 100%;
  }
</style>
