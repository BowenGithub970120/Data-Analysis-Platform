<template>
  <nav class="sktime-step-bar" aria-label="分析流程步骤">
    <div
      v-for="(step, index) in steps"
      :key="step.key"
      class="sktime-step-bar__item"
      :class="{
        'is-done': index < currentIndex,
        'is-active': index === currentIndex,
        'is-pending': index > currentIndex
      }"
      @click="onStepClick(index)"
    >
      <div class="sktime-step-bar__dot">
        <template v-if="index < currentIndex">
          <el-icon><Check /></el-icon>
        </template>
        <template v-else>{{ index + 1 }}</template>
      </div>

      <div class="sktime-step-bar__content">
        <span class="sktime-step-bar__label">{{ step.label }}</span>
        <span class="sktime-step-bar__desc">{{ step.desc }}</span>
      </div>
    </div>
  </nav>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { Check } from '@element-plus/icons-vue'

  interface Step {
    key: string
    label: string
    desc: string
  }

  const props = defineProps<{
    currentStep: string
    steps: readonly Step[]
  }>()

  const emit = defineEmits<{
    'update:currentStep': [value: string]
    stepChange: [step: string]
  }>()

  const currentIndex = computed(() => props.steps.findIndex((s) => s.key === props.currentStep))

  const onStepClick = (index: number) => {
    const step = props.steps[index]
    if (!step) return
    // 只能回退到已完成的步骤
    if (index < currentIndex.value) {
      emit('update:currentStep', step.key)
      emit('stepChange', step.key)
    }
  }
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;
</style>
