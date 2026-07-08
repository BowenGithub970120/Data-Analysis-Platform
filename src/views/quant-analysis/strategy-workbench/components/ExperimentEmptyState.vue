<template>
  <div class="sw-empty">
    <QuantEmptyState
      type="no-data"
      title="暂无实验"
      description="运行你的第一个实验，验证策略表现"
      primary-action="新建实验"
      show-default-action
      @primary-action="goCreate"
    />
  </div>
</template>

<script setup lang="ts">
  import { useRouter } from 'vue-router'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  const router = useRouter()

  // P1 阶段：跳到独立的新建页/打开创建弹窗（当前 experiment 模块无 /new 路由，先落到列表页）
  const goCreate = (): void => {
    router.push('/quant-analysis/experiment')
  }
</script>

<style lang="scss" scoped>
  .sw-empty {
    padding: var(--space-xl) 0;
  }
</style>
